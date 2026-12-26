"""Cross-cutting HTTP concerns, written as plain ASGI so they also cover error responses."""

import logging
import re
import time
import uuid
import zlib

from prometheus_client import Counter, Histogram
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

from .core.errors import AppError
from .core.logging import request_id

logger = logging.getLogger("app.access")

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["method", "route"])

_SAFE_ID = re.compile(r"^[A-Za-z0-9\-]{8,64}$")
_DOCS_PATHS = ("/docs", "/openapi.json")
_SERVICE_PATHS = ("/api/", "/healthz", "/readyz", "/metrics", *_DOCS_PATHS)
# What the pages need when this process serves them; the same policy as deploy/nginx/security-headers.conf.
_PAGE_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; "
    "form-action 'self'; frame-ancestors 'none'",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Embedder-Policy": "require-corp",
}


class SecurityHeadersMiddleware:
    def __init__(self, app, hsts: bool, site: bool = False):
        self.app, self.hsts, self.site = app, hsts, site

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                headers["Cross-Origin-Resource-Policy"] = "same-origin"
                headers["Cache-Control"] = "no-store"
                if self.site and not scope["path"].startswith(_SERVICE_PATHS):
                    headers.update(_PAGE_HEADERS)
                    # Built files carry a hash in their name, so they never change.
                    hashed = scope["path"].startswith("/assets/") and message["status"] == 200
                    headers["Cache-Control"] = "public, max-age=31536000, immutable" if hashed else "no-cache"
                elif not scope["path"].startswith(_DOCS_PATHS):
                    headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
                if self.hsts:
                    headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
            await send(message)

        await self.app(scope, receive, send_with_headers)


class BodyLimitMiddleware:
    """Reject oversized bodies, whether or not the client declares a length, and unpack compressed ones.

    A compressed upload is limited twice: as sent, and again as unpacked.
    """

    def __init__(self, app, max_bytes: int):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        declared = headers.get("content-length", "0")
        if not declared.isdigit() or int(declared) > self.max_bytes:
            return await self._too_large(scope, receive, send)

        body, more = bytearray(), True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > self.max_bytes:
                return await self._too_large(scope, receive, send)

        if (encoding := headers.get("content-encoding", "identity").lower()) != "identity":
            unpack = zlib.decompressobj(16 + zlib.MAX_WBITS)  # gzip
            try:
                if encoding != "gzip":
                    raise zlib.error
                # One byte past the limit is enough to know, however far the body would expand.
                body = unpack.decompress(bytes(body), self.max_bytes + 1)
                if len(body) > self.max_bytes:
                    return await self._too_large(scope, receive, send)
                if not unpack.eof or unpack.unused_data:
                    raise zlib.error
            except zlib.error:
                unreadable = AppError("The upload could not be read. Please try again.")
                return await self._reject(unreadable, 400, scope, receive, send)
            kept = [h for h in scope["headers"] if h[0] not in (b"content-encoding", b"content-length")]
            scope = scope | {"headers": [*kept, (b"content-length", str(len(body)).encode())]}

        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)

    async def _too_large(self, scope, receive, send):
        await self._reject(
            AppError("The file is too large. Choose a smaller one."), 413, scope, receive, send
        )

    async def _reject(self, error: AppError, status: int, scope, receive, send):
        body = {"detail": error.detail, "message": error.message}
        await JSONResponse(body, status)(scope, receive, send)


class ObservabilityMiddleware:
    """Request id, structured access log and Prometheus metrics."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        incoming = Headers(scope=scope).get("x-request-id", "")
        identifier = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        token = request_id.set(identifier)
        started, status = time.perf_counter(), 500

        async def capture(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Request-ID"] = identifier
            await send(message)

        try:
            await self.app(scope, receive, capture)
        finally:
            elapsed = time.perf_counter() - started
            # The route template, not the raw path, keeps label cardinality bounded.
            route = getattr(scope.get("route"), "path", "unmatched")
            REQUESTS.labels(scope["method"], route, status).inc()
            LATENCY.labels(scope["method"], route).observe(elapsed)
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round(elapsed * 1000, 1),
                    "client": scope["client"][0] if scope.get("client") else "-",
                },
            )
            request_id.reset(token)

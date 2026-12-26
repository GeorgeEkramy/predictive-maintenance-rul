"""Application factory: wire settings, infrastructure and routes together."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import generate_latest
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from foresight_ml import __version__

from . import bootstrap
from .api.messages import explain
from .api.routes import (
    account,
    admin,
    auth,
    bearings,
    checks,
    disks,
    engines,
    fleet,
    health,
    logs,
    parts,
    tools,
    vibration,
)
from .core.config import Settings, get_settings
from .core.errors import AppError, ConflictError, InvalidInputError, UnavailableError
from .core.logging import configure_logging, request_id
from .core.security import Argon2Hasher, SecretBox, TokenService
from .infrastructure.db import build_sessions
from .infrastructure.models import load_all
from .infrastructure.rate_limit import build_rate_limiter
from .middleware import BodyLimitMiddleware, ObservabilityMiddleware, SecurityHeadersMiddleware
from .site import Site

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.models = load_all(Path(settings.artifacts_dir))
        bootstrap.run(settings, app.state.sessions, app.state.hasher)
        yield

    app = FastAPI(
        title="Foresight API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.docs_enabled else None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.sessions = build_sessions(settings.database_url)
    app.state.hasher = Argon2Hasher()
    app.state.secrets = SecretBox(settings.jwt_secret.get_secret_value())
    app.state.tokens = TokenService(settings.jwt_secret.get_secret_value(), settings.access_token_minutes)
    app.state.limiter = build_rate_limiter(settings.rate_limit_storage, app.state.sessions)

    # Added innermost first: observability wraps everything, including rejections.
    app.add_middleware(BodyLimitMiddleware, max_bytes=settings.max_body_bytes)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Encoding", "Content-Type", "X-Requested-With"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.production, site=bool(settings.static_dir))
    app.add_middleware(ObservabilityMiddleware)

    _add_error_handlers(app)
    routers = (auth, account, checks, admin, bearings, disks, engines, fleet, logs, parts, tools, vibration)
    for router in (module.router for module in routers):
        app.include_router(router, prefix="/api/v1")
    app.include_router(health.router)

    if settings.static_dir:
        # One public container: no proxy hides /metrics, so it is not offered at all.
        app.mount("/", Site(directory=settings.static_dir, html=True), name="site")
    else:

        @app.get("/metrics", include_in_schema=False)
        def metrics() -> PlainTextResponse:
            return PlainTextResponse(generate_latest())

    return app


def _answer(error: AppError, **extra: object) -> JSONResponse:
    body = {"detail": error.detail, "message": error.message, "values": error.values, **extra}
    return JSONResponse(body, error.status, error.headers)


def _add_error_handlers(app: FastAPI) -> None:
    """Every failure leaves as a sentence a person can act on. What went wrong inside goes to the log."""

    @app.exception_handler(AppError)
    async def app_error(_: Request, error: AppError):
        return _answer(error)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError):
        # Never echo the submitted values: they may hold passwords or script payloads.
        return _answer(InvalidInputError(), errors=[explain(e) for e in error.errors()[:10]])

    @app.exception_handler(HTTPException)
    async def not_served(_: Request, error: HTTPException):
        unknown = AppError("This function is not available. Reload the page to get the latest version.")
        unknown.status, unknown.headers = error.status_code, error.headers
        return _answer(unknown)

    @app.exception_handler(IntegrityError)
    async def conflict(_: Request, error: IntegrityError):
        return _answer(ConflictError())

    @app.exception_handler(OperationalError)
    async def database_down(_: Request, error: OperationalError):
        logger.error("database unavailable", exc_info=error)
        return _answer(
            UnavailableError("The database cannot be reached right now. Please try again in a minute.")
        )

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception):
        logger.error("unhandled error", exc_info=error)
        failure = AppError(
            "Something went wrong on our side. Please try again. If it keeps happening, "
            "give your administrator this code: {reference}",
            reference=request_id.get(),
        )
        failure.status = 500
        return _answer(failure, request_id=request_id.get())

"""Sessions. The refresh token lives in an HttpOnly cookie that scripts cannot read."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response

from ...core.errors import AuthenticationError, NotFoundError, PermissionDeniedError
from ...services.auth import AuthService, Session
from ..deps import User, auth_service, client_ip, enforce_limit, ip_limit
from ..schemas import LoginRequest, SessionResponse

router = APIRouter(prefix="/auth", tags=["auth"])
Auth = Annotated[AuthService, Depends(auth_service)]
COOKIE, COOKIE_PATH = "refresh_token", "/api/v1/auth"


def csrf_guard(x_requested_with: Annotated[str | None, Header()] = None) -> None:
    """A cross-site page cannot add this header without a CORS preflight, which is refused."""
    if x_requested_with != "foresight":
        raise PermissionDeniedError("This request did not come from the app, so it was refused.")


def respond(
    request: Request, response: Response, session: Session, recovery_code: str | None = None
) -> SessionResponse:
    settings = request.app.state.settings
    response.set_cookie(
        COOKIE,
        session.refresh_token,
        max_age=settings.refresh_token_days * 86_400,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.production,
        samesite="strict",
    )
    return SessionResponse(
        access_token=session.access_token,
        expires_in=int(request.app.state.tokens.access_lifetime.total_seconds()),
        username=session.user.username,
        role=session.user.role,
        recovery_code=recovery_code,
    )


@router.post("/login", dependencies=[ip_limit("limit_login")])
def login(body: LoginRequest, request: Request, response: Response, auth: Auth) -> SessionResponse:
    # Also limit per account, so a distributed guessing attack is slowed too.
    enforce_limit(request, f"login-user:{body.username.lower()}", request.app.state.settings.limit_login)
    session = auth.login(body.username, body.password, client_ip(request), body.code)
    return respond(request, response, session)


@router.get("/options")
def options(request: Request) -> dict:
    """What a visitor can do without being given an account."""
    settings = request.app.state.settings
    return {"demo": settings.demo, "signup": settings.signup}


@router.post("/demo", dependencies=[Depends(csrf_guard), ip_limit("limit_login")])
def demo(request: Request, response: Response, auth: Auth) -> SessionResponse:
    if not request.app.state.settings.demo:
        raise NotFoundError("The demo is not open on this server.")
    return respond(request, response, auth.demo_login(client_ip(request)))


@router.post("/refresh", dependencies=[Depends(csrf_guard), ip_limit("limit_default")])
def refresh(
    request: Request,
    response: Response,
    auth: Auth,
    refresh_token: Annotated[str | None, Cookie()] = None,
) -> SessionResponse:
    if not refresh_token:
        raise AuthenticationError("Your session has ended. Please sign in again.")
    return respond(request, response, auth.refresh(refresh_token, client_ip(request)))


@router.post("/logout", status_code=204, dependencies=[Depends(csrf_guard)])
def logout(response: Response, auth: Auth, refresh_token: Annotated[str | None, Cookie()] = None) -> None:
    if refresh_token:
        auth.logout(refresh_token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/me")
def me(user: User) -> dict:
    return {"username": user.username, "role": user.role}

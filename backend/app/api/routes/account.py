"""Self-service: sign up, reset a forgotten password, change it, delete the account."""

from dataclasses import asdict
from typing import Annotated

import segno
from fastapi import APIRouter, Depends, Request, Response

from ...core.errors import PermissionDeniedError
from ...services.account import AccountService
from ..deps import Keys, Second, User, account_service, client_ip, enforce_limit, ip_limit
from ..schemas import (
    ApiKeyCreated,
    ApiKeyView,
    CodeConfirm,
    NewApiKey,
    PasswordAndCode,
    PasswordChange,
    PasswordConfirm,
    RecoveryCodeResponse,
    RegisterRequest,
    ResetRequest,
    SessionResponse,
    TwoStepSetup,
    TwoStepStatus,
)
from .auth import COOKIE, COOKIE_PATH, csrf_guard, respond

router = APIRouter(prefix="/auth", tags=["account"])
Accounts = Annotated[AccountService, Depends(account_service)]


@router.post("/register", status_code=201, dependencies=[Depends(csrf_guard), ip_limit("limit_signup")])
def register(
    body: RegisterRequest, request: Request, response: Response, accounts: Accounts
) -> SessionResponse:
    if not request.app.state.settings.signup:
        raise PermissionDeniedError("Creating accounts is turned off on this server.")
    session, code = accounts.register(body.username, body.password, client_ip(request))
    return respond(request, response, session, code)


@router.post("/reset", dependencies=[Depends(csrf_guard), ip_limit("limit_login")])
def reset(body: ResetRequest, request: Request, response: Response, accounts: Accounts) -> SessionResponse:
    enforce_limit(request, f"reset-user:{body.username.lower()}", request.app.state.settings.limit_login)
    session, code = accounts.reset_password(
        body.username, body.recovery_code, body.new_password, client_ip(request)
    )
    return respond(request, response, session, code)


# The three below ask for the password again, so a borrowed, open session is not enough.
@router.post("/password", dependencies=[ip_limit("limit_login")])
def change_password(
    body: PasswordChange, request: Request, response: Response, user: User, accounts: Accounts
) -> SessionResponse:
    session = accounts.change_password(user, body.current_password, body.new_password, client_ip(request))
    return respond(request, response, session)


@router.post("/recovery-code", dependencies=[ip_limit("limit_login")])
def recovery_code(body: PasswordConfirm, user: User, accounts: Accounts) -> RecoveryCodeResponse:
    return RecoveryCodeResponse(recovery_code=accounts.replace_recovery_code(user, body.password))


@router.post("/delete", status_code=204, dependencies=[ip_limit("limit_login")])
def delete_account(
    body: PasswordConfirm, request: Request, response: Response, user: User, accounts: Accounts
) -> None:
    accounts.delete(user, body.password, client_ip(request))
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.get("/two-step")
def two_step(user: User, second: Second) -> TwoStepStatus:
    return TwoStepStatus(enabled=second.enabled(user.id))


@router.post("/two-step/start", dependencies=[ip_limit("limit_login")])
def start_two_step(body: PasswordConfirm, user: User, accounts: Accounts) -> TwoStepSetup:
    secret, uri = accounts.start_two_step(user, body.password)
    picture = segno.make(uri, error="m").svg_data_uri(scale=5, dark="#000", light="#fff")
    return TwoStepSetup(secret=secret, uri=uri, qr=picture)


@router.post("/two-step/confirm", status_code=204, dependencies=[ip_limit("limit_login")])
def confirm_two_step(body: CodeConfirm, user: User, accounts: Accounts) -> None:
    accounts.confirm_two_step(user, body.code)


@router.post("/two-step/off", status_code=204, dependencies=[ip_limit("limit_login")])
def stop_two_step(body: PasswordAndCode, user: User, accounts: Accounts) -> None:
    accounts.stop_two_step(user, body.password, body.code)


@router.get("/keys")
def api_keys(user: User, keys: Keys) -> list[ApiKeyView]:
    return [ApiKeyView(**asdict(key)) for key in keys.list(user.id)]


@router.post("/keys", status_code=201, dependencies=[ip_limit("limit_login")])
def create_api_key(body: NewApiKey, user: User, accounts: Accounts) -> ApiKeyCreated:
    key, secret = accounts.create_key(user, body.password, body.name)
    return ApiKeyCreated(**asdict(key), key=secret)


@router.delete("/keys/{key_id}", status_code=204, dependencies=[ip_limit("limit_login")])
def delete_api_key(key_id: int, user: User, keys: Keys) -> None:
    keys.revoke(user, key_id)

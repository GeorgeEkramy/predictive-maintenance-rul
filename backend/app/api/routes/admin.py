"""Users and the audit trail. Only administrators change anything."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from ...domain.entities import Role
from ...infrastructure.repositories import SqlAuditLog, SqlUserRepository
from ...services.auth import AuthService
from ..deps import Admin, DbSession, Reader, auth_service, user_limit
from ..schemas import AuditResponse, UserCreate, UserResponse, UserState

router = APIRouter(tags=["admin"], dependencies=[user_limit("limit_default")])


@router.get("/users")
def list_users(reader: Reader, session: DbSession) -> list[UserResponse]:
    users = SqlUserRepository(session).all()
    if reader.role is not Role.ADMIN:  # real people's names are not for visitors
        users = [u for u in users if u.id == reader.id]
    return [UserResponse.model_validate(u) for u in users]


@router.post("/users", status_code=201)
def create_user(
    body: UserCreate, admin: Admin, auth: Annotated[AuthService, Depends(auth_service)]
) -> UserResponse:
    user = auth.create_user(body.username, body.password, body.role, admin.username)
    return UserResponse.model_validate(user)


@router.patch("/users/{user_id}")
def change_user(
    user_id: int, body: UserState, admin: Admin, auth: Annotated[AuthService, Depends(auth_service)]
) -> UserResponse:
    return UserResponse.model_validate(auth.set_active(user_id, body.active, admin))


@router.get("/audit")
def audit_trail(
    reader: Reader, session: DbSession, limit: Annotated[int, Query(ge=1, le=500)] = 100
) -> list[AuditResponse]:
    actor = None if reader.role is Role.ADMIN else reader.username
    events = [AuditResponse.model_validate(e) for e in SqlAuditLog(session).recent(limit, actor)]
    if actor is None:
        return events
    # The demo is shared: visitors must not learn each other's addresses or mistyped sign-ins.
    return [e.model_copy(update={"ip": ""}) for e in events if e.action != "login_failed"]

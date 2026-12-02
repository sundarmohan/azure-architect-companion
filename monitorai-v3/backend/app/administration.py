from __future__ import annotations

import asyncio
import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.identity import (
    Identity, Membership, UserSession, authentication_required, list_memberships, tenant_permission,
)
from app.local_sessions import (
    LOCAL_ISSUER, PASSWORD_MAXIMUM, PASSWORD_MINIMUM, clear_cookie, issue_cookie,
    normalize_username, require_browser_write, session_digest, token_hash,
)
from app.models import application_settings, local_account, membership as membership_table


router = APIRouter(tags=["administration"])
ReadTenant = Annotated[Membership, Depends(tenant_permission("tenant.read"))]
ManageUsers = Annotated[Membership, Depends(tenant_permission("memberships.manage"))]
ManageSettings = Annotated[Membership, Depends(tenant_permission("settings.manage"))]
Role = Literal["administrator", "operator", "viewer"]


class LocalCredentials(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    username: str = Field(max_length=120)
    password: SecretStr = Field(min_length=1, max_length=PASSWORD_MAXIMUM)

    @field_validator("username")
    @classmethod
    def username_format(cls, value: str) -> str:
        return normalize_username(value)


class NewUser(LocalCredentials):
    password: SecretStr = Field(min_length=PASSWORD_MINIMUM, max_length=PASSWORD_MAXIMUM)
    role: Role


class RoleAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Role


class UserRecord(BaseModel):
    id: UUID
    username: str
    role: Role


class UserPage(BaseModel):
    items: list[UserRecord]


class ApplicationSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=1, max_length=120)
    timezone: str = Field(min_length=1, max_length=128)

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        clean = value.strip()
        if not clean or any(ord(character) < 32 or ord(character) == 127 for character in clean):
            raise ValueError("Enter a display name")
        return clean

    @field_validator("timezone")
    @classmethod
    def valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("Enter an IANA timezone") from exc
        return value


@asynccontextmanager
async def storage(request: Request, response: Response, tenant_id: UUID | None = None):
    response.headers["Cache-Control"] = "no-store"
    database = request.app.state.database
    if database.engine is None:
        raise HTTPException(503, "Administration storage is temporarily unavailable")
    try:
        async with asyncio.timeout(8), database.transaction(tenant_id) as connection:
            yield connection
    except (OSError, SQLAlchemyError, TimeoutError):
        raise HTTPException(503, "Administration storage is temporarily unavailable") from None


def require_local_auth(request: Request) -> None:
    if not request.app.state.settings.local_auth:
        raise HTTPException(404, "Local authentication is not enabled")


@router.post("/auth/login")
async def login(request: Request, response: Response, body: LocalCredentials) -> UserSession:
    require_local_auth(request)
    require_browser_write(request)
    password_work = request.app.state.password_work
    password_work.limit_login(request)
    async with storage(request, response) as connection:
        result = await connection.execute(text("SELECT * FROM public.v3_local_credentials(:name)"), {"name": body.username})
        account = result.mappings().one_or_none()
    digest = account["password_hash"] if account else None
    if not await password_work.verify(digest, body.password.get_secret_value()) or account is None:
        raise authentication_required()
    subject = account["principal_id"]
    memberships = await list_memberships(request.app.state.database, Identity(LOCAL_ISSUER, subject))
    if not memberships:
        raise authentication_required()
    token = secrets.token_urlsafe(32)
    async with storage(request, response) as connection:
        existing = session_digest(request)
        if existing is not None:
            await connection.execute(text("SELECT public.v3_local_session_delete(:digest)"), {"digest": existing})
        await connection.execute(
            text("SELECT public.v3_local_session_create(:digest, :subject)"),
            {"digest": token_hash(token), "subject": subject},
        )
    issue_cookie(request, response, token)
    return UserSession(subject=subject, memberships=memberships)


@router.post("/auth/logout", status_code=204)
async def logout(request: Request, response: Response) -> None:
    require_local_auth(request)
    require_browser_write(request)
    digest = session_digest(request)
    if digest is not None:
        async with storage(request, response) as connection:
            await connection.execute(text("SELECT public.v3_local_session_delete(:digest)"), {"digest": digest})
    clear_cookie(request, response)
    response.headers["Cache-Control"] = "no-store"


@router.get("/tenants/{tenant_id}/users")
async def list_users(request: Request, response: Response, membership: ManageUsers) -> UserPage:
    a, m = local_account.c, membership_table.c
    query = (
        select(a.principal_id.label("id"), a.username, m.role_key.label("role"))
        .select_from(local_account)
        .join(membership_table, (m.tenant_id == a.tenant_id) & (m.principal_id == a.principal_id))
        .where(a.tenant_id == membership.tenant_id)
        .order_by(a.username)
        .limit(200)
    )
    async with storage(request, response, membership.tenant_id) as connection:
        result = await connection.execute(query)
        return UserPage(items=[UserRecord(**row) for row in result.mappings()])


@router.post("/tenants/{tenant_id}/users", status_code=201)
async def create_user(request: Request, response: Response, membership: ManageUsers, body: NewUser) -> UserRecord:
    require_local_auth(request)
    digest = await request.app.state.password_work.hash(body.password.get_secret_value())
    user = UserRecord(id=uuid4(), username=body.username, role=body.role)
    async with storage(request, response, membership.tenant_id) as connection:
        created = await connection.scalar(text("""
            SELECT public.v3_local_user_create(:id, :name, :digest, :role)
        """), {"id": user.id, "name": user.username, "digest": digest, "role": user.role})
        if not created:
            raise HTTPException(409, "This username cannot be assigned")
    return user


@router.patch("/tenants/{tenant_id}/users/{user_id}")
async def update_role(
    request: Request, response: Response, membership: ManageUsers, user_id: UUID, body: RoleAssignment,
) -> UserRecord:
    require_local_auth(request)
    params = {"id": user_id, "role": body.role, "tenant_id": membership.tenant_id}
    async with storage(request, response, membership.tenant_id) as connection:
        updated = await connection.scalar(text("SELECT public.v3_local_user_role(:id, :role)"), params)
        if updated == "missing":
            raise HTTPException(404, "User not found")
        if updated == "last_administrator":
            raise HTTPException(409, "Each workspace must retain an administrator")
        username = await connection.scalar(text("""
            SELECT username FROM public.local_account WHERE principal_id = :id AND tenant_id = :tenant_id
        """), params)
    return UserRecord(id=user_id, username=username, role=body.role)


@router.get("/tenants/{tenant_id}/settings/application")
async def get_settings(request: Request, response: Response, membership: ReadTenant) -> ApplicationSettings:
    columns = application_settings.c
    query = select(columns.display_name, columns.timezone).where(columns.tenant_id == membership.tenant_id)
    async with storage(request, response, membership.tenant_id) as connection:
        result = await connection.execute(query)
        settings = result.mappings().one_or_none()
    return ApplicationSettings(**settings) if settings else ApplicationSettings(display_name=membership.tenant_name, timezone="UTC")


@router.patch("/tenants/{tenant_id}/settings/application")
async def set_settings(
    request: Request, response: Response, membership: ManageSettings, body: ApplicationSettings,
) -> ApplicationSettings:
    params = {"tenant_id": membership.tenant_id, **body.model_dump()}
    initial = insert(application_settings).values(**params)
    async with storage(request, response, membership.tenant_id) as connection:
        await connection.execute(initial.on_conflict_do_update(
            index_elements=[application_settings.c.tenant_id],
            set_={"display_name": initial.excluded.display_name, "timezone": initial.excluded.timezone},
        ))
        await connection.execute(text("""
            INSERT INTO public.outbox_event (tenant_id, event_type, payload)
            VALUES (:tenant_id, 'application_settings.updated', '{}'::jsonb)
        """), params)
    return body

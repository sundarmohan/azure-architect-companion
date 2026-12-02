from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.config import EntraSettings
from app.db import Database
from app.local_sessions import LOCAL_ISSUER, require_browser_write, session_digest, session_subject


router = APIRouter(prefix="/auth", tags=["identity"])
bearer = HTTPBearer(auto_error=False)
ACCESS_SCOPE = "access_as_user"

class InvalidIdentity(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Identity:
    issuer: str
    subject: UUID


class EntraTokenVerifier:
    def __init__(self, settings: EntraSettings) -> None:
        self.settings = settings
        self.jwks = jwt.PyJWKClient(settings.jwks_url, timeout=3, lifespan=300)

    def verify(self, token: str) -> Identity:
        settings = self.settings
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str) or not header["kid"]:
            raise InvalidIdentity
        key = self.jwks.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=settings.issuer,
            audience=str(settings.audience),
            options={
                "require": ["exp", "iat", "nbf", "iss", "aud", "oid", "tid", "azp", "scp", "ver"],
                "strict_aud": True,
            },
            leeway=30,
        )
        scope = claims["scp"]
        if (
            claims["tid"] != str(settings.tenant_id)
            or claims["azp"] != str(settings.client_id)
            or claims["ver"] != "2.0"
            or not isinstance(scope, str)
            or ACCESS_SCOPE not in scope.split()
            or not isinstance(claims["oid"], str)
        ):
            raise InvalidIdentity
        try:
            return Identity(settings.issuer, UUID(claims["oid"]))
        except ValueError as exc:
            raise InvalidIdentity from exc


class PublicAuthConfig(BaseModel):
    enabled: bool
    tenant_id: UUID | None = None
    client_id: UUID | None = None
    scope: str | None = None
    local_enabled: bool | None = None


class Membership(BaseModel):
    tenant_id: UUID
    tenant_slug: str
    tenant_name: str
    role: str
    permissions: list[str]


class UserSession(BaseModel):
    subject: UUID
    memberships: list[Membership]


class MembershipAuditEvent(BaseModel):
    id: UUID
    principal_id: UUID
    actor_role: str
    previous_role: str | None
    assigned_role: str | None
    occurred_at: datetime


def authentication_required() -> HTTPException:
    return HTTPException(401, "Valid authentication is required", headers={"WWW-Authenticate": "Bearer"})


async def authenticated_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Identity:
    verifier = request.app.state.identity_verifier
    if credentials is None and request.app.state.settings.local_auth and "authorization" not in request.headers:
        digest = session_digest(request)
        if digest is None:
            raise authentication_required()
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            require_browser_write(request)
        subject = await session_subject(request.app.state.database, digest)
        if subject is None:
            raise authentication_required()
        return Identity(LOCAL_ISSUER, subject)
    if verifier is None:
        raise HTTPException(503, "Identity provider is not configured")
    if credentials is None or len(credentials.credentials) > 16384:
        raise authentication_required()
    try:
        return await run_in_threadpool(verifier.verify, credentials.credentials)
    except jwt.PyJWKClientConnectionError as exc:
        raise HTTPException(503, "Identity provider is temporarily unavailable") from exc
    except (InvalidIdentity, jwt.PyJWTError, ValueError, TypeError, RecursionError) as exc:
        raise authentication_required() from exc


async def list_memberships(database: Database, identity: Identity) -> list[Membership]:
    if database.engine is None:
        raise HTTPException(503, "Memberships are temporarily unavailable")
    try:
        async with asyncio.timeout(5):
            async with database.transaction() as connection:
                result = await connection.execute(
                    text("""
                        SELECT m.*, ARRAY(
                            SELECT p.permission_key
                            FROM public.role_permission AS p
                            WHERE p.role_key = m.role
                            ORDER BY p.permission_key
                        ) AS permissions
                        FROM public.v3_identity_memberships(:issuer, :subject) AS m
                    """),
                    {"issuer": identity.issuer, "subject": str(identity.subject)},
                )
                return [Membership(**row) for row in result.mappings()]
    except (SQLAlchemyError, TimeoutError) as exc:
        raise HTTPException(503, "Memberships are temporarily unavailable") from exc


@router.get("/config", response_model_exclude_none=True)
async def auth_config(request: Request, response: Response) -> PublicAuthConfig:
    response.headers["Cache-Control"] = "no-store"
    local_enabled = request.app.state.settings.local_auth or None
    settings = request.app.state.settings.entra
    if settings is None:
        return PublicAuthConfig(enabled=False, local_enabled=local_enabled)
    return PublicAuthConfig(
        enabled=True,
        tenant_id=settings.tenant_id,
        client_id=settings.client_id,
        scope=f"api://{settings.audience}/{ACCESS_SCOPE}",
        local_enabled=local_enabled,
    )


@router.get("/session")
async def user_session(
    request: Request,
    response: Response,
    identity: Annotated[Identity, Depends(authenticated_identity)],
) -> UserSession:
    response.headers["Cache-Control"] = "no-store"
    memberships = await list_memberships(request.app.state.database, identity)
    return UserSession(subject=identity.subject, memberships=memberships)


def tenant_permission(permission: str):
    async def require_permission(
        request: Request,
        tenant_id: UUID,
        identity: Annotated[Identity, Depends(authenticated_identity)],
    ) -> Membership:
        memberships = await list_memberships(request.app.state.database, identity)
        membership = next((item for item in memberships if item.tenant_id == tenant_id), None)
        if membership is None or permission not in membership.permissions:
            raise HTTPException(403, "Tenant permission is required")
        return membership

    return require_permission


@router.get("/tenants/{tenant_id}/access")
async def tenant_access(
    response: Response,
    membership: Annotated[Membership, Depends(tenant_permission("tenant.read"))],
) -> Membership:
    response.headers["Cache-Control"] = "no-store"
    return membership


@router.get("/tenants/{tenant_id}/membership-audit")
async def membership_audit(
    request: Request,
    response: Response,
    membership: Annotated[Membership, Depends(tenant_permission("audit.read"))],
) -> list[MembershipAuditEvent]:
    response.headers["Cache-Control"] = "no-store"
    database: Database = request.app.state.database
    try:
        async with asyncio.timeout(5):
            async with database.transaction(membership.tenant_id) as connection:
                events = await connection.execute(text("""
                    SELECT id, principal_id, actor_role, previous_role, assigned_role, occurred_at
                    FROM public.membership_audit
                    WHERE tenant_id = :tenant_id
                    ORDER BY occurred_at DESC, id DESC
                    LIMIT 100
                """), {"tenant_id": membership.tenant_id})
                return [MembershipAuditEvent(**row) for row in events.mappings()]
    except (SQLAlchemyError, TimeoutError) as exc:
        raise HTTPException(503, "Membership audit is temporarily unavailable") from exc

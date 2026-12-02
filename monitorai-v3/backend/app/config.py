from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit
from uuid import UUID


class ConfigurationError(RuntimeError):
    """Raised when V3 configuration could cross an isolation boundary."""


def validate_v3_database_url(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    value = value.strip()
    parsed = urlsplit(value)
    if parsed.scheme not in {"postgresql+asyncpg", "postgresql"}:
        raise ConfigurationError("MONITORAI_V3_DATABASE_URL must use PostgreSQL")
    database = unquote(parsed.path.removeprefix("/"))
    if not re.fullmatch(r"monitorai_v3(?:_[a-z0-9_]+)?", database):
        raise ConfigurationError(
            "The database name must be monitorai_v3 or start with monitorai_v3_"
        )
    connection_overrides = {"host", "port", "database", "dbname", "user", "password", "dsn"}
    if any(key.lower() in connection_overrides for key, _ in parse_qsl(parsed.query, keep_blank_values=True)):
        raise ConfigurationError("Database credentials and destination must be in the primary URL")
    return value.replace("postgresql://", "postgresql+asyncpg://", 1) if parsed.scheme == "postgresql" else value


def env_flag(name: str) -> bool:
    value = os.getenv(name, "0")
    if value not in {"0", "1"}:
        raise ConfigurationError(f"{name} must be 0 or 1")
    return value == "1"


def public_origin_from_environment(insecure_cookie: bool) -> str | None:
    origin = os.getenv("MONITORAI_V3_PUBLIC_ORIGIN", "").strip()
    if not origin:
        return None
    try:
        parsed = urlsplit(origin)
        allowed_scheme = parsed.scheme == "https" or (
            insecure_cookie and parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
        )
        if (allowed_scheme and parsed.hostname and not parsed.username and not parsed.password
            and origin == f"{parsed.scheme}://{parsed.netloc}"):
            return origin
    except ValueError:
        pass
    raise ConfigurationError("MONITORAI_V3_PUBLIC_ORIGIN must be a single HTTPS origin")


@dataclass(frozen=True, slots=True)
class EntraSettings:
    issuer: str
    tenant_id: UUID
    audience: UUID
    client_id: UUID

    @property
    def jwks_url(self) -> str:
        return f"https://login.microsoftonline.com/{self.tenant_id}/discovery/v2.0/keys"

    @classmethod
    def from_environment(cls) -> EntraSettings | None:
        issuer = os.getenv("MONITORAI_V3_OIDC_ISSUER", "").strip()
        audience = os.getenv("MONITORAI_V3_OIDC_AUDIENCE", "").strip()
        client_id = os.getenv("MONITORAI_V3_OIDC_CLIENT_ID", "").strip()
        if not any((issuer, audience, client_id)):
            return None
        try:
            tenant_id = UUID(urlsplit(issuer).path.split("/")[1])
            audience_id = UUID(audience)
            spa_client_id = UUID(client_id)
        except (ValueError, IndexError) as exc:
            raise ConfigurationError("Set a tenant-specific Entra issuer and both application IDs") from exc
        expected = f"https://login.microsoftonline.com/{tenant_id}/v2.0"
        if issuer != expected or audience_id == spa_client_id:
            raise ConfigurationError("Use a tenant-specific Entra v2.0 issuer and separate SPA and API applications")
        return cls(issuer, tenant_id, audience_id, spa_client_id)


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str | None
    frontend_dist: Path | None
    expected_revision: str = "v3_0004"
    readiness_timeout_seconds: float = 2.0
    worker_poll_seconds: float = 1.0
    worker_lease_seconds: int = 60
    entra: EntraSettings | None = None
    require_identity: bool = False
    local_auth: bool = False
    insecure_local_cookie: bool = False
    public_origin: str | None = None
    enable_cloud_module: bool = False

    @classmethod
    def from_environment(cls) -> "Settings":
        frontend = os.getenv("MONITORAI_V3_FRONTEND_DIST", "").strip()
        insecure_cookie = env_flag("MONITORAI_V3_INSECURE_LOCAL_COOKIE")
        return cls(
            database_url=validate_v3_database_url(os.getenv("MONITORAI_V3_DATABASE_URL")),
            frontend_dist=Path(frontend).resolve() if frontend else None,
            readiness_timeout_seconds=float(os.getenv("MONITORAI_V3_READINESS_TIMEOUT_SECONDS", "2")),
            worker_poll_seconds=float(os.getenv("MONITORAI_V3_WORKER_POLL_SECONDS", "1")),
            worker_lease_seconds=int(os.getenv("MONITORAI_V3_WORKER_LEASE_SECONDS", "60")),
            entra=EntraSettings.from_environment(),
            require_identity=env_flag("MONITORAI_V3_REQUIRE_IDENTITY"),
            local_auth=env_flag("MONITORAI_V3_LOCAL_AUTH"),
            insecure_local_cookie=insecure_cookie,
            public_origin=public_origin_from_environment(insecure_cookie),
            enable_cloud_module=env_flag("MONITORAI_V3_ENABLE_CLOUD_MODULE"),
        )


from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import __version__


router = APIRouter(tags=["health"])


@dataclass(frozen=True, slots=True)
class ReadinessResult:
    ready: bool
    checks: dict[str, str]


async def check_readiness(request: Request) -> ReadinessResult:
    database = request.app.state.database
    settings = request.app.state.settings
    if database.engine is None:
        return ReadinessResult(False, {"database": "not_configured", "migration": "unknown"})

    async def query() -> tuple[int, str | None]:
        async with database.engine.connect() as connection:
            database_value = await connection.scalar(text("SELECT 1"))
            revision = await connection.scalar(
                text("SELECT version_num FROM public.alembic_version ORDER BY version_num DESC LIMIT 1")
            )
            return int(database_value or 0), revision

    try:
        database_value, revision = await asyncio.wait_for(
            query(), timeout=settings.readiness_timeout_seconds
        )
    except TimeoutError:
        return ReadinessResult(False, {"database": "timeout", "migration": "unknown"})
    except Exception:
        return ReadinessResult(False, {"database": "unavailable", "migration": "unknown"})

    migration_ok = revision == settings.expected_revision
    return ReadinessResult(
        database_value == 1 and migration_ok,
        {"database": "ok" if database_value == 1 else "unavailable", "migration": "current" if migration_ok else "required"},
    )


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    return {"status": "alive", "version": __version__}


@router.get("/health/ready")
async def readiness(request: Request) -> JSONResponse:
    result = await check_readiness(request)
    body: dict[str, Any] = {
        "status": "ready" if result.ready else "not_ready",
        "version": __version__,
        "checks": result.checks,
    }
    return JSONResponse(status_code=200 if result.ready else 503, content=body)


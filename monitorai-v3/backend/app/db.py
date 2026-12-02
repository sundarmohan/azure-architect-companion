from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.config import validate_v3_database_url


class Database:
    def __init__(self, url: str | None) -> None:
        self.url = validate_v3_database_url(url)
        self.engine: AsyncEngine | None = (
            create_async_engine(self.url, pool_pre_ping=True, pool_recycle=300, hide_parameters=True) if self.url else None
        )

    async def close(self) -> None:
        if self.engine is not None:
            await self.engine.dispose()

    @asynccontextmanager
    async def transaction(self, tenant_id: UUID | None = None) -> AsyncIterator[AsyncConnection]:
        if self.engine is None:
            raise RuntimeError("V3 database is not configured")
        async with self.engine.begin() as connection:
            if tenant_id is not None:
                await set_tenant_context(connection, tenant_id)
            yield connection


async def set_tenant_context(connection: AsyncConnection, tenant_id: UUID) -> None:
    # Transaction-local context prevents tenant state leaking through the connection pool.
    await connection.execute(
        text("SELECT set_config('app.tenant_id', :tenant_id, true)"),
        {"tenant_id": str(tenant_id)},
    )


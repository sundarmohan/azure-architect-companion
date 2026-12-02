from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.identity import Membership, tenant_permission


router = APIRouter(prefix="/tenants/{tenant_id}", tags=["cloud-inventory"])
ReadTenant = Annotated[Membership, Depends(tenant_permission("tenant.read"))]
ManageConnections = Annotated[Membership, Depends(tenant_permission("connections.manage"))]
SyncInventory = Annotated[Membership, Depends(tenant_permission("inventory.sync"))]

CONNECTION_FIELDS = """
    id, name, provider, subscription_id, azure_tenant_id, client_id,
    status, last_success_at, last_attempt_at, last_error
"""


class NewConnection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80, pattern=r"^[^\x00-\x1f\x7f]+$")]
    subscription_id: UUID
    azure_tenant_id: UUID
    client_id: UUID


class CloudConnection(NewConnection):
    id: UUID
    provider: Literal["azure"]
    status: Literal["pending", "verified", "error"]
    last_success_at: datetime | None
    last_attempt_at: datetime | None
    last_error: str | None


class CloudConnections(BaseModel):
    items: list[CloudConnection]


class InventoryResource(BaseModel):
    id: UUID
    connection_id: UUID
    native_id: str
    name: str
    resource_type: str
    region: str
    last_seen_at: datetime


class InventoryPage(BaseModel):
    items: list[InventoryResource]
    next_offset: int | None


class SyncRequest(BaseModel):
    job_id: UUID


class SyncStatus(SyncRequest):
    state: Literal["queued", "running", "succeeded", "failed", "cancelled"]
    attempt: int
    error: str | None


@asynccontextmanager
async def tenant_transaction(request: Request, response: Response, tenant_id: UUID):
    response.headers["Cache-Control"] = "no-store"
    database = request.app.state.database
    if database.engine is None:
        raise HTTPException(503, "Cloud inventory is temporarily unavailable")
    try:
        async with asyncio.timeout(5):
            async with database.transaction(tenant_id) as connection:
                yield connection
    except (SQLAlchemyError, TimeoutError, OSError):
        raise HTTPException(503, "Cloud inventory is temporarily unavailable") from None


@router.get("/cloud-connections")
async def list_connections(request: Request, response: Response, membership: ReadTenant) -> CloudConnections:
    async with tenant_transaction(request, response, membership.tenant_id) as connection:
        result = await connection.execute(text(f"""
            SELECT {CONNECTION_FIELDS} FROM public.cloud_connection
            WHERE tenant_id = :tenant_id ORDER BY lower(name), id
        """), {"tenant_id": membership.tenant_id})
        return CloudConnections(items=[CloudConnection(**row) for row in result.mappings()])


@router.post("/cloud-connections", status_code=201)
async def create_connection(
    request: Request, response: Response, membership: ManageConnections, body: NewConnection,
) -> CloudConnection:
    async with tenant_transaction(request, response, membership.tenant_id) as connection:
        row = (await connection.execute(text(f"""
            INSERT INTO public.cloud_connection (tenant_id, name, subscription_id, azure_tenant_id, client_id)
            VALUES (:tenant_id, :name, :subscription_id, :azure_tenant_id, :client_id)
            ON CONFLICT (tenant_id, provider, subscription_id) DO NOTHING
            RETURNING {CONNECTION_FIELDS}
        """), {"tenant_id": membership.tenant_id, **body.model_dump()})).mappings().one_or_none()
        if row is None:
            raise HTTPException(409, "This Azure subscription already has a connection in this workspace")
        await connection.execute(text("""
            INSERT INTO public.outbox_event (tenant_id, event_type, payload)
            VALUES (:tenant_id, 'cloud_connection.created', jsonb_build_object('connection_id', CAST(:id AS text)))
        """), {"tenant_id": membership.tenant_id, "id": str(row["id"])})
        return CloudConnection(**row)


@router.post("/cloud-connections/{connection_id}/sync", status_code=202)
async def queue_sync(
    request: Request, response: Response, membership: SyncInventory, connection_id: UUID,
) -> SyncRequest:
    params = {
        "tenant_id": membership.tenant_id,
        "connection_id": connection_id,
        "connection_key": str(connection_id),
        "key": str(uuid4()),
    }
    async with tenant_transaction(request, response, membership.tenant_id) as connection:
        exists = await connection.scalar(text("""
            SELECT id FROM public.cloud_connection WHERE tenant_id = :tenant_id AND id = :connection_id
        """), params)
        if exists is None:
            raise HTTPException(404, "Cloud connection not found")
        job_id = await connection.scalar(text("""
            INSERT INTO public.job (tenant_id, job_type, payload, idempotency_key)
            VALUES (:tenant_id, 'inventory.azure.sync',
                jsonb_build_object('connection_id', CAST(:connection_key AS text)), :key)
            ON CONFLICT DO NOTHING RETURNING id
        """), params)
        if job_id is None:
            job_id = await connection.scalar(text("""
                SELECT id FROM public.job
                WHERE tenant_id = :tenant_id AND job_type = 'inventory.azure.sync'
                    AND payload->>'connection_id' = :connection_key
                ORDER BY created_at DESC, id DESC LIMIT 1
            """), params)
        if job_id is None:
            raise HTTPException(409, "Inventory job changed. Try again.")
        return SyncRequest(job_id=job_id)


@router.get("/inventory/syncs/{job_id}")
async def get_sync_status(
    request: Request, response: Response, membership: ReadTenant, job_id: UUID,
) -> SyncStatus:
    async with tenant_transaction(request, response, membership.tenant_id) as connection:
        row = (await connection.execute(text("""
            SELECT j.id AS job_id, j.state, j.attempt, (
                SELECT e.error_category FROM public.job_event AS e
                WHERE e.tenant_id = j.tenant_id AND e.job_id = j.id AND e.error_category IS NOT NULL
                ORDER BY e.created_at DESC, e.id DESC LIMIT 1
            ) AS error
            FROM public.job AS j
            WHERE j.tenant_id = :tenant_id AND j.id = :job_id AND j.job_type = 'inventory.azure.sync'
        """), {"tenant_id": membership.tenant_id, "job_id": job_id})).mappings().one_or_none()
        if row is None:
            raise HTTPException(404, "Inventory sync not found")
        return SyncStatus(**row)


@router.get("/inventory/resources")
async def list_resources(
    request: Request, response: Response, membership: ReadTenant,
    connection_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=2_147_483_647)] = 0,
) -> InventoryPage:
    params = {
        "tenant_id": membership.tenant_id,
        "connection_id": connection_id,
        "limit": limit + 1,
        "offset": offset,
    }
    async with tenant_transaction(request, response, membership.tenant_id) as connection:
        rows = (await connection.execute(text("""
            SELECT id, connection_id, native_id, name, resource_type, region, last_seen_at
            FROM public.inventory_resource
            WHERE tenant_id = :tenant_id
                AND (CAST(:connection_id AS uuid) IS NULL OR connection_id = CAST(:connection_id AS uuid))
            ORDER BY connection_id, id LIMIT :limit OFFSET :offset
        """), params)).mappings().all()
    return InventoryPage(
        items=[InventoryResource(**row) for row in rows[:limit]],
        next_offset=offset + limit if len(rows) > limit else None,
    )

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping
from dataclasses import asdict
from uuid import UUID

import httpx
from pydantic import SecretStr
from sqlalchemy import text

from app.azure_inventory import CredentialKey, InventoryFailure, InventoryResource, fetch_azure_inventory
from app.db import Database
from app.jobs import ClaimedJob, record_job_event


AZURE_SYNC_JOB = "inventory.azure.sync"


def lease_params(job: ClaimedJob, worker_id: str) -> dict:
    return {"tenant_id": job.tenant_id, "job_id": job.id, "worker_id": worker_id, "attempt": job.attempt}


LIVE_LEASE = """
    j.tenant_id = :tenant_id AND j.id = :job_id AND j.state = 'running'
    AND j.lease_owner = :worker_id AND j.attempt = :attempt
    AND j.lease_until > clock_timestamp() AND j.execution_deadline > clock_timestamp()
"""


async def finish_sync(
    database: Database, job: ClaimedJob, worker_id: str, connection_id: UUID | None,
    resources: list[InventoryResource], error: str | None,
) -> bool:
    params = {**lease_params(job, worker_id), "state": "failed" if error else "succeeded"}
    async with database.transaction(job.tenant_id) as connection:
        # Fence the attempt before touching the snapshot. The scheduler cannot
        # reassign the locked job while this transaction publishes the result.
        published_at = await connection.scalar(text(f"""
            UPDATE public.job AS j
            SET state = :state, lease_owner = NULL, lease_until = NULL
            WHERE {LIVE_LEASE} RETURNING clock_timestamp()
        """), params)
        if published_at is None:
            return False
        if connection_id is not None:
            params = {
                **params, "connection_id": connection_id, "published_at": published_at, "error": error,
            }
            if error is None:
                await connection.execute(text("""
                    INSERT INTO public.inventory_resource (
                        tenant_id, connection_id, native_id, native_key, name,
                        resource_type, region, last_seen_at, last_seen_job
                    )
                    SELECT :tenant_id, :connection_id, r.native_id, r.native_key, r.name,
                        r.resource_type, r.region, :published_at, :job_id
                    FROM jsonb_to_recordset(CAST(:records AS jsonb)) AS r(
                        native_id text, native_key text, name text, resource_type text, region text
                    )
                    ON CONFLICT (tenant_id, connection_id, native_key) DO UPDATE SET
                        native_id = excluded.native_id, name = excluded.name,
                        resource_type = excluded.resource_type, region = excluded.region,
                        last_seen_at = excluded.last_seen_at, last_seen_job = excluded.last_seen_job
                """), {**params, "records": json.dumps([asdict(item) for item in resources])})
                await connection.execute(text("""
                    DELETE FROM public.inventory_resource
                    WHERE tenant_id = :tenant_id AND connection_id = :connection_id AND last_seen_job <> :job_id
                """), params)
            await connection.execute(text("""
                UPDATE public.cloud_connection
                SET status = CASE WHEN CAST(:error AS text) IS NULL THEN 'verified' ELSE 'error' END,
                    last_attempt_at = :published_at,
                    last_success_at = CASE WHEN CAST(:error AS text) IS NULL
                        THEN :published_at ELSE last_success_at END,
                    last_error = :error
                WHERE tenant_id = :tenant_id AND id = :connection_id
            """), params)
        await record_job_event(
            connection,
            tenant_id=job.tenant_id, job_id=job.id, event_type=params["state"],
            details={} if error else {"resource_count": len(resources)},
            error_category=error,
        )
        return True


async def run_azure_sync(
    database: Database, client: httpx.AsyncClient, credentials: Mapping[CredentialKey, SecretStr],
    job: ClaimedJob, worker_id: str,
) -> bool:
    try:
        connection_id = UUID(job.payload["connection_id"])
    except (KeyError, ValueError, TypeError, AttributeError):
        return await finish_sync(database, job, worker_id, None, [], "invalid_sync_request")
    async with database.transaction(job.tenant_id) as connection:
        target = (await connection.execute(text(f"""
            SELECT c.azure_tenant_id, c.client_id, c.subscription_id,
                extract(epoch FROM least(j.lease_until, j.execution_deadline) - clock_timestamp()) AS remaining
            FROM public.job AS j
            JOIN public.cloud_connection AS c ON c.tenant_id = j.tenant_id AND c.id = :connection_id
            WHERE {LIVE_LEASE}
        """), {**lease_params(job, worker_id), "connection_id": connection_id})).mappings().one_or_none()
    if target is None:
        return await finish_sync(database, job, worker_id, None, [], "connection_unavailable")
    key = CredentialKey(job.tenant_id, target["azure_tenant_id"], target["client_id"], target["subscription_id"])
    secret = credentials.get(key)
    if secret is None:
        return await finish_sync(database, job, worker_id, connection_id, [], "credential_not_configured")
    remaining = min(45.0, float(target["remaining"]) - 2.0)
    if remaining <= 0:
        return await finish_sync(database, job, worker_id, connection_id, [], "sync_timeout")
    try:
        async with asyncio.timeout(remaining):
            resources = await fetch_azure_inventory(client, key, secret)
    except TimeoutError:
        return await finish_sync(database, job, worker_id, connection_id, [], "sync_timeout")
    except InventoryFailure as exc:
        return await finish_sync(database, job, worker_id, connection_id, [], exc.category)
    return await finish_sync(database, job, worker_id, connection_id, resources, None)

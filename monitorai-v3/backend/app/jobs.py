from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


@dataclass(frozen=True, slots=True)
class ClaimedJob:
    id: UUID
    tenant_id: UUID
    job_type: str
    payload: dict[str, Any]
    attempt: int
    execution_deadline: datetime


async def claim_next_job(connection: AsyncConnection, worker_id: str, lease_seconds: int) -> ClaimedJob | None:
    row = (
        await connection.execute(
            text("SELECT * FROM claim_v3_job(:worker_id, :lease_seconds)"),
            {"worker_id": worker_id, "lease_seconds": lease_seconds},
        )
    ).mappings().one_or_none()
    if row is None:
        return None
    return ClaimedJob(
        id=row["id"],
        tenant_id=row["tenant_id"],
        job_type=row["job_type"],
        payload=row["payload"],
        attempt=row["attempt"],
        execution_deadline=row["execution_deadline"],
    )


async def record_job_event(
    connection: AsyncConnection,
    *,
    tenant_id: UUID,
    job_id: UUID,
    event_type: str,
    details: dict[str, Any] | None = None,
    error_category: str | None = None,
) -> None:
    await connection.execute(
        text(
            """
            INSERT INTO job_event (tenant_id, job_id, event_type, details, error_category)
            VALUES (:tenant_id, :job_id, :event_type, CAST(:details AS jsonb), :error_category)
            """
        ),
        {
            "tenant_id": tenant_id,
            "job_id": job_id,
            "event_type": event_type,
            "details": json.dumps(details or {}),
            "error_category": error_category,
        },
    )


async def reject_unhandled_job(connection: AsyncConnection, job: ClaimedJob, worker_id: str) -> bool:
    result = await connection.execute(
        text("""
            UPDATE public.job
            SET state = 'failed', lease_owner = NULL, lease_until = NULL
            WHERE tenant_id = :tenant_id AND id = :job_id AND state = 'running'
                AND lease_owner = :worker_id AND attempt = :attempt AND lease_until > now()
        """),
        {"tenant_id": job.tenant_id, "job_id": job.id, "worker_id": worker_id, "attempt": job.attempt},
    )
    if result.rowcount != 1:
        return False
    await record_job_event(
        connection,
        tenant_id=job.tenant_id,
        job_id=job.id,
        event_type="handler_unavailable",
        error_category="platform.not_implemented",
    )
    return True


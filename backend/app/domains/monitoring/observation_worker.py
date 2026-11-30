import asyncio
import logging
import time
from contextlib import suppress
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.db.session import SessionLocal
from .observation_models import AzureObservation, AzureObservationSchedule
from .observations import KINDS, observation_context, refresh_observations

logger = logging.getLogger(__name__)
UTILIZATION_INTERVAL = timedelta(hours=24)
JOB_TIMEOUT_SECONDS = 600
# Shared, in-process worker visibility for Collection Health (one worker, one job at a time).
WORKER_STATS = {
    "started_at": None, "last_tick_at": None, "last_job_started_at": None, "last_job_duration_seconds": None,
    "jobs_completed": 0, "jobs_failed": 0, "last_failure": None, "running": False,
}


async def claim_due_schedule():
    async with SessionLocal() as db:
        now = datetime.now(timezone.utc)
        schedule = await db.scalar(select(AzureObservationSchedule).where(
            AzureObservationSchedule.enabled.is_(True), AzureObservationSchedule.next_run_at <= now
        ).order_by(AzureObservationSchedule.next_run_at).limit(1).with_for_update(skip_locked=True))
        if schedule is None:
            return None
        selected = (schedule.client_id, schedule.subscription_id, schedule.generation, schedule.include_security)
        schedule.next_run_at = now + timedelta(minutes=schedule.interval_minutes)
        await db.commit()
        return selected


async def utilization_due(db, client_id, subscription_id) -> bool:
    """90-day utilization changes slowly; collect it at most once per day."""
    snapshot = await db.get(AzureObservation, (client_id, subscription_id, "utilization"))
    return snapshot is None or datetime.now(timezone.utc) - snapshot.last_attempt_at >= UTILIZATION_INTERVAL


async def run_job(client_id, subscription_id, generation, include_security):
    from .traffic import evaluate_traffic_sources
    async with SessionLocal() as db:
        kinds = (*KINDS, "security") if include_security else KINDS
        if await utilization_due(db, client_id, subscription_id):
            kinds = (*kinds, "utilization")
        if not await refresh_observations(db, client_id, subscription_id, kinds, schedule_generation=generation):
            return  # schedule disabled, replaced or its connection changed: do not reuse old credentials
        context = await observation_context(db, client_id, subscription_id)
        if context is not None:
            await evaluate_traffic_sources(db, client_id, subscription_id, context.credentials)
            from .notifications import safe_deliver
            await safe_deliver(client_id, subscription_id)


async def run_worker():
    # Allow startup and immediate user requests to finish before scheduled work.
    WORKER_STATS["started_at"] = datetime.now(timezone.utc).isoformat()
    await asyncio.sleep(10)
    while True:
        WORKER_STATS["last_tick_at"] = datetime.now(timezone.utc).isoformat()
        started = None
        try:
            selected = await claim_due_schedule()
            if selected:
                started = time.monotonic()
                WORKER_STATS["running"] = True
                WORKER_STATS["last_job_started_at"] = datetime.now(timezone.utc).isoformat()
                async with asyncio.timeout(JOB_TIMEOUT_SECONDS):
                    await run_job(*selected)
                WORKER_STATS["jobs_completed"] += 1
        except Exception as error:
            # Provider credentials and remote response bodies are outside worker logs.
            WORKER_STATS["jobs_failed"] += 1
            WORKER_STATS["last_failure"] = {"at": datetime.now(timezone.utc).isoformat(), "error": type(error).__name__}
            logger.warning("Scheduled Azure observation failed (%s)", type(error).__name__)
        finally:
            WORKER_STATS["running"] = False
            if started is not None:
                WORKER_STATS["last_job_duration_seconds"] = round(time.monotonic() - started, 2)
        await asyncio.sleep(10)


async def stop_worker(task):
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

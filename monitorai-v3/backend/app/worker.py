from __future__ import annotations

import asyncio
import logging
import os
import socket
from uuid import uuid4

import httpx
from sqlalchemy.exc import SQLAlchemyError

from app.azure_inventory import parse_credentials
from app.config import Settings
from app.db import Database, set_tenant_context
from app.inventory_jobs import AZURE_SYNC_JOB, run_azure_sync
from app.jobs import claim_next_job, reject_unhandled_job


logger = logging.getLogger("monitorai.worker")


async def run() -> None:
    settings = Settings.from_environment()
    database = Database(settings.database_url)
    if database.engine is None:
        raise RuntimeError("MONITORAI_V3_DATABASE_URL is required for the worker")
    credentials = parse_credentials(os.getenv("MONITORAI_V3_AZURE_CREDENTIALS"))
    worker_id = f"{socket.gethostname()}:{os.getpid()}:{uuid4()}"
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False, trust_env=False) as client:
            while True:
                try:
                    async with database.engine.begin() as connection:
                        job = await claim_next_job(connection, worker_id, settings.worker_lease_seconds)
                    if job is None:
                        await asyncio.sleep(settings.worker_poll_seconds)
                        continue
                    if job.job_type == AZURE_SYNC_JOB:
                        await run_azure_sync(database, client, credentials, job, worker_id)
                        continue
                    async with database.engine.begin() as connection:
                        await set_tenant_context(connection, job.tenant_id)
                        recorded = await reject_unhandled_job(connection, job, worker_id)
                    if recorded:
                        logger.warning("V3 job %s has no registered handler", job.id)
                except (SQLAlchemyError, OSError, TimeoutError) as exc:
                    logger.warning("V3 worker database operation failed (%s)", type(exc).__name__)
                    await asyncio.sleep(5.0)
    finally:
        await database.close()


if __name__ == "__main__":
    logging.basicConfig(level=os.getenv("MONITORAI_V3_LOG_LEVEL", "INFO"))
    asyncio.run(run())


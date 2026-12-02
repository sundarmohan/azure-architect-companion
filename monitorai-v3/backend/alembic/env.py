from __future__ import annotations

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import ConfigurationError, validate_v3_database_url

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

url = validate_v3_database_url(os.getenv("MONITORAI_V3_MIGRATION_DATABASE_URL"))
if url is None:
    raise ConfigurationError("MONITORAI_V3_MIGRATION_DATABASE_URL is required for migrations")


def migrate(connection):
    context.configure(connection=connection, version_table_schema="public")
    with context.begin_transaction():
        context.run_migrations()


async def migrate_online():
    engine = create_async_engine(url, poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise ConfigurationError("V3 migrations require an isolated online database")
else:
    asyncio.run(migrate_online())

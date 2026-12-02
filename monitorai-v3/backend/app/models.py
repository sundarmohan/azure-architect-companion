from sqlalchemy import Column, MetaData, Table, Text, Uuid


# These mappings support Phase 1 administration queries. Alembic owns DDL,
# including database grants, tenant policies and protected SQL functions.
metadata = MetaData(schema="public")

local_account = Table(
    "local_account", metadata,
    Column("principal_id", Uuid, primary_key=True),
    Column("tenant_id", Uuid, nullable=False),
    Column("username", Text, nullable=False),
)

membership = Table(
    "membership", metadata,
    Column("tenant_id", Uuid, primary_key=True),
    Column("principal_id", Uuid, primary_key=True),
    Column("role_key", Text, nullable=False),
)

application_settings = Table(
    "application_settings", metadata,
    Column("tenant_id", Uuid, primary_key=True),
    Column("display_name", Text, nullable=False),
    Column("timezone", Text, nullable=False),
)

import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app.config import validate_v3_database_url
from app.db import Database
from app.identity import Identity, list_memberships
from app.jobs import claim_next_job, reject_unhandled_job


def isolated_database(env_name: str, expected_user: str | None = None) -> Database:
    url = validate_v3_database_url(os.getenv(env_name))
    if not url:
        pytest.skip("Requires a separately provisioned and migrated monitorai_v3_test database")
    parsed = make_url(url)
    if parsed.database is None or not parsed.database.startswith("monitorai_v3_test"):
        pytest.fail(f"{env_name} must target an isolated monitorai_v3_test database")
    if expected_user is not None and parsed.username != expected_user:
        pytest.fail(f"{env_name} must connect as {expected_user}")
    return Database(url)


async def test_rls_and_worker_claim():
    admin = isolated_database("MONITORAI_V3_TEST_DATABASE_URL")
    web = isolated_database("MONITORAI_V3_TEST_WEB_DATABASE_URL", "monitorai_v3_web")
    worker = isolated_database("MONITORAI_V3_TEST_WORKER_DATABASE_URL", "monitorai_v3_worker")
    first, second = uuid4(), uuid4()
    worker_id = str(uuid4())
    try:
        async with admin.transaction() as connection:
            for tenant in (first, second):
                await connection.execute(
                    text("INSERT INTO public.tenant (id, slug, name) VALUES (:id, :slug, 'Test tenant')"),
                    {"id": tenant, "slug": str(tenant)},
                )
        async with web.transaction(first) as connection:
            await connection.execute(text("""
                INSERT INTO public.job (tenant_id, job_type, idempotency_key)
                VALUES (:tenant_id, 'test.foundation', 'unique')
            """), {"tenant_id": first})
            assert await connection.scalar(text("SELECT count(*) FROM public.job")) == 1
        async with web.transaction(second) as connection:
            assert await connection.scalar(text("SELECT count(*) FROM public.job")) == 0
        async with web.transaction() as connection:
            assert await connection.scalar(text("SELECT count(*) FROM public.job")) == 0
            assert not await connection.scalar(text("""
                SELECT has_function_privilege('public.claim_v3_job(text, integer)', 'EXECUTE')
            """))
        async with worker.transaction() as connection:
            claimed = await claim_next_job(connection, worker_id, 60)
            assert claimed is not None and claimed.tenant_id == first and claimed.attempt == 1
        async with worker.transaction(first) as connection:
            assert not await reject_unhandled_job(connection, claimed, "different-worker")
            assert await reject_unhandled_job(connection, claimed, worker_id)
        async with web.transaction(first) as connection:
            assert await connection.scalar(text("SELECT state FROM public.job")) == "failed"
            assert set((await connection.scalars(text("SELECT event_type FROM public.job_event"))).all()) == {
                "claimed", "handler_unavailable"
            }
        async with web.transaction(second) as connection:
            assert await connection.scalar(text("SELECT count(*) FROM public.job_event")) == 0
    finally:
        for database in (admin, web, worker):
            await database.close()


async def test_membership_lookup_and_audit_are_scoped():
    admin = isolated_database("MONITORAI_V3_TEST_DATABASE_URL")
    web = isolated_database("MONITORAI_V3_TEST_WEB_DATABASE_URL", "monitorai_v3_web")
    worker = isolated_database("MONITORAI_V3_TEST_WORKER_DATABASE_URL", "monitorai_v3_worker")
    tenant_id, other_tenant_id, principal_id, subject = (uuid4() for _ in range(4))
    issuer = "https://directory.invalid/v2.0"
    try:
        async with admin.transaction() as con:
            await con.execute(text("""
                INSERT INTO public.tenant (id, slug, name)
                VALUES (:id, :slug, 'Identity test tenant')
            """), {"id": tenant_id, "slug": str(tenant_id)})
            await con.execute(text("""
                INSERT INTO public.principal (id, issuer, subject)
                VALUES (:principal_id, :issuer, :subject)
            """), {"principal_id": principal_id, "issuer": issuer, "subject": str(subject)})
            await con.execute(text("""
                INSERT INTO public.membership (tenant_id, principal_id, role_key)
                VALUES (:tenant_id, :principal_id, 'administrator')
            """), {"tenant_id": tenant_id, "principal_id": principal_id})
        memberships = await list_memberships(web, Identity(issuer, subject))
        assert len(memberships) == 1
        assert memberships[0].tenant_id == tenant_id
        assert "audit.read" in memberships[0].permissions
        assert await list_memberships(web, Identity("https://other.invalid/v2.0", subject)) == []
        async with web.transaction(tenant_id) as con:
            assert await con.scalar(text("SELECT assigned_role FROM public.membership_audit")) == "administrator"
            assert not await con.scalar(text("SELECT has_table_privilege('public.membership_audit', 'UPDATE')"))
        async with web.transaction(other_tenant_id) as con:
            assert await con.scalar(text("SELECT count(*) FROM public.membership_audit")) == 0
        async with worker.transaction() as con:
            assert not await con.scalar(text("""
                SELECT has_function_privilege('public.v3_identity_memberships(text, text)', 'EXECUTE')
            """))
    finally:
        for database in (admin, web, worker):
            await database.close()

from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.bootstrap import provision
from app.config import Settings
from app.local_sessions import HASHER
from app.main import create_app
from test_tenant_jobs import isolated_database


def test_phase1_routes_and_same_origin_write_requirement():
    settings = Settings(
        database_url=None, frontend_dist=None, local_auth=True, public_origin="https://monitorai.test",
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v3/auth/config").json() == {"enabled": False, "local_enabled": True}
        assert client.get("/api/v3/auth/session").status_code == 401
        assert client.get(f"/api/v3/tenants/{uuid4()}/cloud-connections").status_code == 404
        credentials = {"username": "admin@example.test", "password": "local-only-test-password"}
        assert client.post("/api/v3/auth/login", json=credentials).status_code == 403
        assert client.post("/api/v3/auth/login", json=credentials, headers={
            "Origin": "https://wrong.test", "X-MonitorAI-Request": "1",
        }).status_code == 403
        assert client.post("/api/v3/auth/logout", headers={
            "Origin": "https://monitorai.test", "X-MonitorAI-Request": "1",
        }).status_code == 204


async def test_local_auth_roles_settings_and_revocation(monkeypatch):
    provisioner = isolated_database("MONITORAI_V3_TEST_DATABASE_URL")
    web = isolated_database("MONITORAI_V3_TEST_WEB_DATABASE_URL", "monitorai_v3_web")
    monkeypatch.setenv("MONITORAI_V3_MIGRATION_DATABASE_URL", provisioner.url)
    username = f"admin-{uuid4()}"
    workspace_slug = f"workspace-{uuid4()}"
    viewer_name = f"viewer-{uuid4()}"
    password = "test-password-only-47"
    password_digest = HASHER.hash(password)
    assert await provision(workspace_slug, "Workspace", username, password_digest)
    assert not await provision(workspace_slug, "Workspace", username, password_digest)
    settings = Settings(
        database_url=web.url, frontend_dist=None, local_auth=True,
        require_identity=True, public_origin="https://monitorai.test",
    )
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    writes = {"Origin": "https://monitorai.test", "X-MonitorAI-Request": "1"}
    try:
        async with web.transaction() as connection:
            grants = (await connection.execute(text("""
                SELECT role_key, permission_key FROM public.role_permission ORDER BY role_key, permission_key
            """))).all()
            assert {permission for role, permission in grants if role == "viewer"} == {"tenant.read"}
            assert {permission for role, permission in grants if role == "operator"} == {
                "tenant.read", "operations.manage", "inventory.sync",
            }
            assert {permission for role, permission in grants if role == "administrator"} == {
                "tenant.read", "operations.manage", "inventory.sync", "memberships.manage",
                "audit.read", "connections.manage", "settings.manage",
            }
            assert not await connection.scalar(text("""
                SELECT has_table_privilege('public.role_permission', 'INSERT,UPDATE,DELETE')
                    OR has_table_privilege('public.role', 'INSERT,UPDATE,DELETE')
                    OR has_table_privilege('public.permission', 'INSERT,UPDATE,DELETE')
            """))
            assert await connection.scalar(text("""
                SELECT EXISTS (
                    SELECT FROM pg_catalog.pg_constraint
                    WHERE conname = 'membership_role_fkey' AND contype = 'f'
                    AND conrelid = 'public.membership'::regclass
                    AND confrelid = 'public.role'::regclass
                )
            """))
        async with (
            httpx.AsyncClient(transport=transport, base_url="https://monitorai.test") as admin,
            httpx.AsyncClient(transport=transport, base_url="https://monitorai.test") as viewer,
        ):
            login = await admin.post("/api/v3/auth/login", headers=writes, json={
                "username": username, "password": password,
            })
            assert login.status_code == 200, login.json()
            cookie = login.headers["set-cookie"]
            assert cookie.startswith("__Host-monitorai_v3_session=")
            assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=strict"))
            membership = login.json()["memberships"][0]
            root = f'/api/v3/tenants/{membership["tenant_id"]}'
            assert membership["role"] == "administrator"
            assert (await admin.get(f"/api/v3/tenants/{uuid4()}/users")).status_code == 403
            assert (await admin.patch(f'{root}/users/{login.json()["subject"]}', headers=writes, json={
                "role": "viewer",
            })).status_code == 409
            user = await admin.post(f"{root}/users", headers=writes, json={
                "username": viewer_name, "password": password, "role": "viewer",
            })
            assert user.status_code == 201, user.json()
            assert set(user.json()) == {"id", "username", "role"}
            assert {record["username"] for record in (await admin.get(f"{root}/users")).json()["items"]} == {
                username, viewer_name,
            }
            assert (await viewer.post("/api/v3/auth/login", headers=writes, json={
                "username": viewer_name, "password": password,
            })).status_code == 200
            assert (await viewer.get(f"{root}/users")).status_code == 403
            assert (await viewer.patch(f"{root}/settings/application", headers=writes, json={
                "display_name": "Local test", "timezone": "UTC",
            })).status_code == 403
            assert (await admin.patch(f'{root}/users/{user.json()["id"]}', headers=writes, json={
                "role": "operator",
            })).json()["role"] == "operator"
            changed_access = (await viewer.get("/api/v3/auth/session")).json()["memberships"][0]
            assert changed_access["role"] == "operator"
            assert set(changed_access["permissions"]) == {"tenant.read", "operations.manage", "inventory.sync"}
            assert (await admin.patch(f"{root}/settings/application", headers=writes, json={
                "display_name": "Updated workspace", "timezone": "Asia/Kolkata",
            })).status_code == 200
            assert (await viewer.get(f"{root}/settings/application")).json() == {
                "display_name": "Updated workspace", "timezone": "Asia/Kolkata",
            }
            audit_url = f'{root.replace("/api/v3", "/api/v3/auth")}/membership-audit'
            audit = await admin.get(audit_url)
            assert audit.status_code == 200
            assert "operator" in {event["assigned_role"] for event in audit.json()}
            token = admin.cookies.get("__Host-monitorai_v3_session")
            assert (await admin.post("/api/v3/auth/logout", headers=writes)).status_code == 204
            assert (await admin.get("/api/v3/auth/session", headers={
                "Cookie": f"__Host-monitorai_v3_session={token}",
            })).status_code == 401
    finally:
        for database in (provisioner, web, app.state.database):
            await database.close()

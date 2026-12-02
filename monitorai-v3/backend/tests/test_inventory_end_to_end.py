import asyncio
from uuid import uuid4

import httpx
from cryptography.hazmat.primitives.asymmetric import rsa
from pydantic import SecretStr
from sqlalchemy import text

from app.azure_inventory import CredentialKey
from app.config import Settings
from app.inventory_jobs import run_azure_sync
from app.jobs import claim_next_job
from app.main import create_app
from test_identity import ENTRA, signed_access_token
from test_tenant_jobs import isolated_database


async def test_inventory_workflow_with_mock_azure_and_restricted_database(monkeypatch):
    provisioner = isolated_database("MONITORAI_V3_TEST_DATABASE_URL")
    web = isolated_database("MONITORAI_V3_TEST_WEB_DATABASE_URL", "monitorai_v3_web")
    worker = isolated_database("MONITORAI_V3_TEST_WORKER_DATABASE_URL", "monitorai_v3_worker")
    tenant, foreign_tenant, subject, subscription, client_id = (uuid4() for _ in range(5))
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    app = create_app(Settings(database_url=web.url, frontend_dist=None, entra=ENTRA, enable_cloud_module=True))
    monkeypatch.setattr(app.state.identity_verifier.jwks, "get_signing_key_from_jwt", lambda _: signing_key.public_key())
    headers = {"Authorization": f"Bearer {signed_access_token(signing_key, oid=str(subject))}"}
    root = f"/api/v3/tenants/{tenant}"
    native_id = f"/subscriptions/{subscription}/resourceGroups/Test/providers/Microsoft.Compute/virtualMachines/One"
    credential = CredentialKey(tenant, ENTRA.tenant_id, client_id, subscription)
    fail_provider = False

    def provider(request: httpx.Request) -> httpx.Response:
        if request.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "local-test-token"})
        assert request.url.host == "management.azure.com"
        if fail_provider:
            return httpx.Response(403)
        return httpx.Response(200, json={"value": [{
            "id": native_id, "name": "One", "type": "Microsoft.Compute/virtualMachines", "location": "eastus",
        }]})

    try:
        async with provisioner.transaction() as connection:
            for workspace in (tenant, foreign_tenant):
                await connection.execute(text("""
                    INSERT INTO public.tenant (id, slug, name) VALUES (:id, :slug, 'Inventory test')
                """), {"id": workspace, "slug": str(workspace)})
            principal_id = await connection.scalar(text("""
                INSERT INTO public.principal (issuer, subject)
                VALUES (:issuer, :subject) RETURNING id
            """), {"issuer": ENTRA.issuer, "subject": str(subject)})
            await connection.execute(text("""
                INSERT INTO public.membership (tenant_id, principal_id, role_key)
                VALUES (:tenant, :principal, 'administrator')
            """), {"tenant": tenant, "principal": principal_id})

        async with (
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver", headers=headers) as client,
            httpx.AsyncClient(transport=httpx.MockTransport(provider)) as azure,
        ):
            create = await client.post(f"{root}/cloud-connections", json={
                "name": "Local Azure fixture", "subscription_id": str(subscription),
                "azure_tenant_id": str(ENTRA.tenant_id), "client_id": str(client_id),
            })
            assert create.status_code == 201, create.json()
            connection_id = create.json()["id"]
            assert create.json()["status"] == "pending"
            assert (await client.get(f"/api/v3/tenants/{foreign_tenant}/inventory/resources")).status_code == 403
            sync_url = f"{root}/cloud-connections/{connection_id}/sync"

            async def synchronize(expected_state: str) -> None:
                queued = await client.post(sync_url)
                assert queued.status_code == 202, queued.json()
                repeat = await client.post(sync_url)
                assert repeat.json() == queued.json()

                async def claim(worker_id: str):
                    async with worker.transaction() as connection:
                        return await claim_next_job(connection, worker_id, 60)

                worker_ids = ["inventory-test-worker-a", "inventory-test-worker-b"]
                claims = await asyncio.gather(*(claim(worker_id) for worker_id in worker_ids))
                assert sum(job is not None for job in claims) == 1
                index = next(index for index, job in enumerate(claims) if job is not None)
                job, worker_id = claims[index], worker_ids[index]
                assert job is not None and str(job.id) == queued.json()["job_id"]
                credentials = {credential: SecretStr("test-only")}
                assert not await run_azure_sync(worker, azure, credentials, job, "different-worker")
                assert await run_azure_sync(worker, azure, credentials, job, worker_id)
                job_status = await client.get(f"{root}/inventory/syncs/{job.id}")
                assert job_status.status_code == 200
                assert job_status.json()["state"] == expected_state

            await synchronize("succeeded")
            success = (await client.get(f"{root}/cloud-connections")).json()["items"][0]
            assert success["status"] == "verified"
            inventory = (await client.get(f"{root}/inventory/resources")).json()
            assert inventory["items"][0]["native_id"] == native_id

            fail_provider = True
            await synchronize("failed")
            after_failure = (await client.get(f"{root}/cloud-connections")).json()["items"][0]
            assert after_failure["status"] == "error"
            assert after_failure["last_error"] == "provider_access_denied"
            assert after_failure["last_success_at"] == success["last_success_at"]
            assert (await client.get(f"{root}/inventory/resources")).json() == inventory
    finally:
        for database in (provisioner, web, worker, app.state.database):
            await database.close()

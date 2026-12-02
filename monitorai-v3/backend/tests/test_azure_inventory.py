import json
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from app.azure_inventory import CredentialKey, InventoryFailure, fetch_azure_inventory, parse_credentials
from app.config import ConfigurationError


def fixture_key():
    return CredentialKey(uuid4(), uuid4(), uuid4(), uuid4())


def fixture_resource(key, name):
    return {
        "id": f"/subscriptions/{key.subscription_id}/resourceGroups/test/providers/Microsoft.Storage/storageAccounts/{name}",
        "name": name,
        "type": "Microsoft.Storage/storageAccounts",
        "location": "westus2",
    }


def test_worker_credentials_are_bound_to_all_four_ids_and_hidden_in_errors():
    key = fixture_key()
    entry = {
        "tenant_id": str(key.tenant_id), "azure_tenant_id": str(key.azure_tenant_id),
        "client_id": str(key.client_id), "subscription_id": str(key.subscription_id),
        "client_secret": "synthetic-test-secret",
    }
    bindings = parse_credentials(json.dumps([entry]))
    assert bindings.get(key) == SecretStr("synthetic-test-secret")
    assert bindings.get(CredentialKey(uuid4(), key.azure_tenant_id, key.client_id, key.subscription_id)) is None
    assert "synthetic-test-secret" not in repr(bindings)
    with pytest.raises(ConfigurationError, match="Duplicate"):
        parse_credentials(json.dumps([entry, entry]))
    with pytest.raises(ConfigurationError, match="Invalid") as exc_info:
        parse_credentials(json.dumps([{**entry, "tenant_id": "invalid"}]))
    assert "synthetic-test-secret" not in str(exc_info.value)


async def test_uses_readonly_management_routes_and_combines_all_pages():
    key = fixture_key()
    first = fixture_resource(key, "examplefirst")
    second = fixture_resource(key, "examplesecond")
    first_page = f"https://management.azure.com/subscriptions/{key.subscription_id}/resources"
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.host == "login.microsoftonline.com":
            assert request.method == "POST"
            assert request.url.path == f"/{key.azure_tenant_id}/oauth2/v2.0/token"
            return httpx.Response(200, json={"access_token": "test-token"})
        assert request.url.host == "management.azure.com"
        assert request.method == "GET"
        assert request.headers["Authorization"] == "Bearer test-token"
        if request.url.params.get("$skiptoken") is None:
            return httpx.Response(200, json={
                "value": [first], "nextLink": f"{first_page}?api-version=2021-04-01&%24skiptoken=next",
            })
        return httpx.Response(200, json={"value": [{**first, "id": first["id"].upper()}, second]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        results = await fetch_azure_inventory(client, key, SecretStr("synthetic"))
    assert [item.name for item in results] == [first["name"], second["name"]]
    assert [item.native_key for item in results] == [first["id"].casefold(), second["id"].casefold()]
    assert len(requests) == 3


@pytest.mark.parametrize("bad_target", [
    "https://outside.invalid/resources?page=2",
    "https://management.azure.com/subscriptions/{other}/resources?page=2",
])
async def test_inventory_stops_when_continuation_is_outside_connection_scope(bad_target):
    key = fixture_key()
    hosts = []

    def respond(request):
        hosts.append(request.url.host)
        if request.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "test-token"})
        return httpx.Response(200, json={"value": [], "nextLink": bad_target.format(other=uuid4())})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(InventoryFailure, match="invalid_provider_response"):
            await fetch_azure_inventory(client, key, SecretStr("synthetic"))
    assert hosts == ["login.microsoftonline.com", "management.azure.com"]


@pytest.mark.parametrize("status, category", [(403, "provider_access_denied"), (429, "provider_throttled")])
async def test_provider_failures_remain_safe_categories(status, category):
    key = fixture_key()

    def respond(request):
        if request.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "test-token"})
        return httpx.Response(status, json={"provider_detail": "private"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(InventoryFailure, match=category) as exc_info:
            await fetch_azure_inventory(client, key, SecretStr("synthetic"))
    assert "private" not in str(exc_info.value)


async def test_page_budget_failure_does_not_return_partial_inventory(monkeypatch):
    key = fixture_key()
    monkeypatch.setattr("app.azure_inventory.MAX_PAGES", 1)

    def respond(request):
        if request.url.host == "login.microsoftonline.com":
            return httpx.Response(200, json={"access_token": "test-token"})
        return httpx.Response(200, json={
            "value": [fixture_resource(key, "example")],
            "nextLink": f"https://management.azure.com{request.url.path}?api-version=2021-04-01&page=2",
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with pytest.raises(InventoryFailure, match="inventory_limit_exceeded"):
            await fetch_azure_inventory(client, key, SecretStr("synthetic"))

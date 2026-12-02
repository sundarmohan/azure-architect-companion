from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, SecretStr, TypeAdapter, ValidationError

from app.config import ConfigurationError


ARM_HOST = "management.azure.com"
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
MAX_PAGES = 20
MAX_RESOURCES = 10_000


class InventoryFailure(Exception):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class CredentialKey:
    tenant_id: UUID
    azure_tenant_id: UUID
    client_id: UUID
    subscription_id: UUID


class CredentialEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    tenant_id: UUID
    azure_tenant_id: UUID
    client_id: UUID
    subscription_id: UUID
    client_secret: SecretStr = Field(min_length=1, max_length=4096)


def parse_credentials(value: str | None) -> dict[CredentialKey, SecretStr]:
    if not value:
        return {}
    try:
        entries = TypeAdapter(list[CredentialEntry]).validate_json(value)
    except ValidationError:
        raise ConfigurationError("Invalid V3 Azure worker credential configuration") from None
    credentials = {}
    for item in entries:
        key = CredentialKey(item.tenant_id, item.azure_tenant_id, item.client_id, item.subscription_id)
        if key in credentials:
            raise ConfigurationError("Duplicate V3 Azure worker credential binding")
        credentials[key] = item.client_secret
    return credentials


@dataclass(frozen=True, slots=True)
class InventoryResource:
    native_id: str
    native_key: str
    name: str
    resource_type: str
    region: str


def next_page_url(value: object, path: str) -> str | None:
    if value is None or value == "":
        return None
    if not isinstance(value, str) or len(value) > 16_384:
        raise InventoryFailure("invalid_provider_response")
    try:
        parsed = urlsplit(value)
    except ValueError:
        raise InventoryFailure("invalid_provider_response") from None
    if parsed.scheme != "https" or parsed.netloc.lower() != ARM_HOST or parsed.path.lower() != path:
        raise InventoryFailure("invalid_provider_response")
    if not parsed.query or parsed.fragment or any(ord(char) < 32 for char in value):
        raise InventoryFailure("invalid_provider_response")
    return value


def bounded_text(resource: dict, field: str, limit: int) -> str:
    value = resource.get(field)
    if not isinstance(value, str) or not 1 <= len(value) <= limit or not value.strip() or "\0" in value:
        raise InventoryFailure("invalid_provider_response")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise InventoryFailure("invalid_provider_response") from None
    return value


def normalize_resource(resource: object, subscription_id: UUID) -> InventoryResource:
    if not isinstance(resource, dict):
        raise InventoryFailure("invalid_provider_response")
    native_id = bounded_text(resource, "id", 1600)
    key = native_id.casefold()
    if (not key.startswith(f"/subscriptions/{subscription_id}/")
        or len(native_id.encode()) > 1600 or len(key.encode()) > 1600):
        raise InventoryFailure("invalid_provider_response")
    return InventoryResource(
        native_id, key, bounded_text(resource, "name", 512),
        bounded_text(resource, "type", 256), bounded_text(resource, "location", 128),
    )


async def request_json(client: httpx.AsyncClient, method: str, url: str, **kwargs) -> dict:
    try:
        async with client.stream(method, url, **kwargs) as response:
            if response.status_code == 429:
                raise InventoryFailure("provider_throttled")
            if response.status_code in (401, 403) or (method == "POST" and response.status_code == 400):
                raise InventoryFailure("provider_access_denied")
            if not response.is_success:
                raise InventoryFailure("provider_unavailable")
            data = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=16_384):
                if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise InventoryFailure("inventory_limit_exceeded")
                data.extend(chunk)
        result = json.loads(data)
    except httpx.RequestError:
        raise InventoryFailure("provider_unavailable") from None
    except (ValueError, RecursionError, httpx.InvalidURL):
        raise InventoryFailure("invalid_provider_response") from None
    if not isinstance(result, dict):
        raise InventoryFailure("invalid_provider_response")
    return result


async def fetch_azure_inventory(
    client: httpx.AsyncClient, key: CredentialKey, secret: SecretStr,
) -> list[InventoryResource]:
    token_data = await request_json(
        client, "POST", f"https://login.microsoftonline.com/{key.azure_tenant_id}/oauth2/v2.0/token",
        data={
            "grant_type": "client_credentials",
            "client_id": str(key.client_id),
            "client_secret": secret.get_secret_value(),
            "scope": f"https://{ARM_HOST}/.default",
        },
        follow_redirects=False,
    )
    token = token_data.get("access_token")
    if not isinstance(token, str) or not 1 <= len(token) <= 16_384 or not token.isascii() or any(
        ord(char) <= 32 or ord(char) == 127 for char in token
    ):
        raise InventoryFailure("invalid_provider_response")
    path = f"/subscriptions/{key.subscription_id}/resources"
    url = f"https://{ARM_HOST}{path}?api-version=2021-04-01"
    seen_urls: set[str] = set()
    resources: dict[str, InventoryResource] = {}
    observed = 0
    for _ in range(MAX_PAGES):
        if url in seen_urls:
            raise InventoryFailure("invalid_provider_response")
        seen_urls.add(url)
        page = await request_json(
            client, "GET", url, headers={"Authorization": f"Bearer {token}"}, follow_redirects=False,
        )
        records = page.get("value")
        if not isinstance(records, list):
            raise InventoryFailure("invalid_provider_response")
        observed += len(records)
        if observed > MAX_RESOURCES:
            raise InventoryFailure("inventory_limit_exceeded")
        for record in records:
            item = normalize_resource(record, key.subscription_id)
            resources[item.native_key] = item
        url = next_page_url(page.get("nextLink"), path)
        if url is None:
            return list(resources.values())
    raise InventoryFailure("inventory_limit_exceeded")

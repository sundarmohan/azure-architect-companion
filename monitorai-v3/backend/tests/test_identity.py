import time
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app.config import ConfigurationError, EntraSettings, Settings
from app.identity import EntraTokenVerifier, Identity, Membership
from app.main import create_app


ENTRA_TENANT = UUID("bcb9f485-c1c6-475d-a6d6-262699847c8d")
API_ID = UUID("e73254d8-bc9e-467b-870a-847d2d909533")
SPA_ID = UUID("9082ea52-d974-40ee-be45-bced387d3940")
SUBJECT = UUID("e3f46c5a-6d1f-4929-bd83-ea161505bd78")
ENTRA = EntraSettings(f"https://login.microsoftonline.com/{ENTRA_TENANT}/v2.0", ENTRA_TENANT, API_ID, SPA_ID)


def test_unconfigured_auth_is_disabled():
    with TestClient(create_app(Settings(database_url=None, frontend_dist=None))) as client:
        assert client.get("/api/v3/auth/config").json() == {"enabled": False}
        assert client.get("/api/v3/auth/session").status_code == 503


def test_auth_configuration_is_all_or_none(monkeypatch):
    monkeypatch.setenv("MONITORAI_V3_OIDC_ISSUER", ENTRA.issuer)
    monkeypatch.delenv("MONITORAI_V3_OIDC_AUDIENCE", raising=False)
    monkeypatch.delenv("MONITORAI_V3_OIDC_CLIENT_ID", raising=False)
    with pytest.raises(ConfigurationError):
        EntraSettings.from_environment()
    monkeypatch.setenv("MONITORAI_V3_OIDC_AUDIENCE", str(API_ID))
    monkeypatch.setenv("MONITORAI_V3_OIDC_CLIENT_ID", str(SPA_ID))
    assert EntraSettings.from_environment() == ENTRA


@pytest.fixture
def signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def signed_access_token(signing_key, **overrides):
    now = int(time.time())
    claims = {
        "iss": ENTRA.issuer,
        "aud": str(API_ID),
        "oid": str(SUBJECT),
        "tid": str(ENTRA_TENANT),
        "azp": str(SPA_ID),
        "scp": "access_as_user",
        "iat": now,
        "exp": now + 300,
        "nbf": now,
        "ver": "2.0",
        **overrides,
    }
    return jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": "test-provider-key"})


def test_authorized_session_and_tenant_access(monkeypatch, signing_key):
    tenant_id = uuid4()
    settings = Settings(database_url=None, frontend_dist=None, entra=ENTRA)
    app = create_app(settings)
    monkeypatch.setattr(app.state.identity_verifier.jwks, "get_signing_key_from_jwt", lambda _: signing_key.public_key())

    async def memberships(_database, identity):
        assert identity == Identity(ENTRA.issuer, SUBJECT)
        return [Membership(
            tenant_id=tenant_id, tenant_slug="test-ops", tenant_name="Test operations",
            role="viewer", permissions=["tenant.read"],
        )]

    monkeypatch.setattr("app.identity.list_memberships", memberships)
    with TestClient(app) as client:
        config = client.get("/api/v3/auth/config")
        assert config.json() == {
            "enabled": True, "tenant_id": str(ENTRA_TENANT), "client_id": str(SPA_ID),
            "scope": f"api://{API_ID}/access_as_user",
        }
        assert config.headers["cache-control"] == "no-store"
        assert client.get("/api/v3/auth/session").headers["www-authenticate"] == "Bearer"
        headers = {"Authorization": f"Bearer {signed_access_token(signing_key)}"}
        response = client.get("/api/v3/auth/session", headers=headers)
        assert response.status_code == 200
        assert response.json()["memberships"][0]["tenant_id"] == str(tenant_id)
        access = client.get(f"/api/v3/auth/tenants/{tenant_id}/access", headers=headers)
        assert access.status_code == 200
        assert access.json()["permissions"] == ["tenant.read"]
        assert client.get(f"/api/v3/auth/tenants/{uuid4()}/access", headers=headers).status_code == 403
        assert client.get(f"/api/v3/auth/tenants/{tenant_id}/membership-audit", headers=headers).status_code == 403


@pytest.mark.parametrize("claims", [
    {"aud": "unexpected-api"},
    {"iss": "https://issuer.invalid/v2.0"},
    {"tid": "unexpected-tenant"},
    {"azp": "unexpected-client"},
    {"scp": "unexpected-scope"},
    {"exp": 1},
])
def test_session_refuses_token_with_invalid_claim(monkeypatch, signing_key, claims):
    app = create_app(Settings(database_url=None, frontend_dist=None, entra=ENTRA))
    monkeypatch.setattr(app.state.identity_verifier.jwks, "get_signing_key_from_jwt", lambda _: signing_key.public_key())
    with TestClient(app) as client:
        headers = {"Authorization": f"Bearer {signed_access_token(signing_key, **claims)}"}
        response = client.get("/api/v3/auth/session", headers=headers)
        assert response.status_code == 401


def test_verifier_detects_failed_signature(monkeypatch, signing_key):
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    verifier = EntraTokenVerifier(ENTRA)
    monkeypatch.setattr(verifier.jwks, "get_signing_key_from_jwt", lambda _: other_key.public_key())
    with pytest.raises(jwt.InvalidSignatureError):
        verifier.verify(signed_access_token(signing_key))

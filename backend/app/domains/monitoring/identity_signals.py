"""Read-only Entra ID Protection and Microsoft 365 Defender signals correlated with network evidence.

Signals are retrieved on demand and not stored. Microsoft-reported detections are labeled as
provider evidence; MonitorAI only adds correlation indicators and never declares an account
compromised unless Microsoft reports it as confirmed.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from uuid import UUID

import httpx
from azure.core.exceptions import AzureError
from azure.identity.aio import ClientSecretCredential
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.access.azure import confirm_active_connection, connection_values, select_subscription
from app.domains.access.models import AzureConnection
from app.domains.access.routes import audit, client_access, get_db
from .alerts import publish_signals
from .engine import Signal
from .intelligence_models import MonitoringIpRecord, MonitoringSettings

router = APIRouter()
GRAPH = "https://graph.microsoft.com/v1.0"
FEEDS = {
    "risky_users": ("/identityProtection/riskyUsers", "IdentityRiskyUser.Read.All"),
    "risk_detections": ("/identityProtection/riskDetections", "IdentityRiskEvent.Read.All"),
    "security_alerts": ("/security/alerts_v2", "SecurityAlert.Read.All"),
}
EMAIL_SOURCES = {"microsoftdefenderforoffice365"}
IDENTITY_SOURCES = {"azureadidentityprotection", "microsoftdefenderforidentity", "microsoftdefenderforcloudapps",
                    "microsoft365defender", "microsoftdefenderxdr"}
RESPONSE_STEPS = [
    "Review the user's Entra sign-in logs for the reported time and IP.",
    "Verify the activity with the user through a trusted channel.",
    "Inspect registered authentication methods and recent MFA changes.",
    "Inspect mailbox forwarding rules, delegation and recent inbox rules.",
    "Review recent OAuth application consents for the user.",
    "Review suspicious outbound email in Defender for Office 365.",
    "Revoke active sessions where appropriate (requires approval).",
    "Reset credentials only where compromise is confirmed (requires approval).",
    "Escalate to Dedicated Core incident management for correlation and response.",
]


def text(value, limit=200):
    return str(value)[:limit] if isinstance(value, (str, int, float)) and str(value) else None


async def read_feed(http, token, path, params):
    try:
        response = await http.get(f"{GRAPH}{path}", params=params, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError:
        return "provider_error", []
    if response.status_code != 200:
        return {401: "authentication_failure", 403: "permission_failure", 400: "unsupported",
                404: "unsupported"}.get(response.status_code, "provider_error"), []
    try:
        body = response.json()
    except ValueError:
        return "provider_error", []
    rows = body.get("value") if isinstance(body, dict) else None
    return "synced", [row for row in rows if isinstance(row, dict)][:200] if isinstance(rows, list) else []


def evidence_values(alert: dict, odata_type: str, path: tuple[str, ...]) -> list[str]:
    values = []
    for item in alert.get("evidence") or []:
        if not isinstance(item, dict) or str(item.get("@odata.type", "")).casefold() != odata_type:
            continue
        current = item
        for key in path:
            current = current.get(key) if isinstance(current, dict) else None
        if isinstance(current, str) and current:
            values.append(current[:200])
    return values[:10]


def correlate(risky_users: list[dict], detections: list[dict], alerts: list[dict], observed: dict[str, str]) -> dict:
    users = [{
        "user": text(row.get("userPrincipalName")), "display_name": text(row.get("userDisplayName")),
        "risk_level": text(row.get("riskLevel"), 20), "risk_state": text(row.get("riskState"), 40),
        "risk_detail": text(row.get("riskDetail"), 80), "updated_at": text(row.get("riskLastUpdatedDateTime"), 40),
        "source": "Microsoft Entra ID Protection",
        "provider_confirmed_compromise": str(row.get("riskState", "")).casefold() == "confirmedcompromised",
    } for row in risky_users if str(row.get("riskState", "")).casefold() in {"atrisk", "confirmedcompromised"}]
    sign_ins = []
    by_ip, by_user = defaultdict(set), defaultdict(set)
    for row in detections:
        location = row.get("location") if isinstance(row.get("location"), dict) else {}
        ip = text(row.get("ipAddress"), 45)
        user = text(row.get("userPrincipalName"))
        if ip and user:
            by_ip[ip].add(user)
            by_user[user].add(ip)
        sign_ins.append({
            "user": user, "risk_event_type": text(row.get("riskEventType"), 80),
            "risk_level": text(row.get("riskLevel"), 20), "risk_state": text(row.get("riskState"), 40),
            "detected_at": text(row.get("detectedDateTime"), 40), "ip": ip,
            "location": ", ".join(filter(None, [text(location.get("city"), 80), text(location.get("countryOrRegion"), 80)])) or None,
            "activity": text(row.get("activity"), 40), "source": "Microsoft Entra ID Protection",
            "observed_in_traffic": observed.get(ip) if ip else None,
        })
    security_alerts = []
    for row in alerts:
        service = str(row.get("serviceSource") or "").casefold()
        if service not in EMAIL_SOURCES | IDENTITY_SOURCES:
            continue
        security_alerts.append({
            "id": text(row.get("id"), 120), "title": text(row.get("title"), 300),
            "severity": text(row.get("severity"), 20), "status": text(row.get("status"), 30),
            "category": text(row.get("category"), 80), "created_at": text(row.get("createdDateTime"), 40),
            "service_source": text(row.get("serviceSource"), 80),
            "signal_type": "email_security_signal" if service in EMAIL_SOURCES else "identity_signal",
            "users": evidence_values(row, "#microsoft.graph.security.userevidence", ("userAccount", "userPrincipalName")),
            "ips": evidence_values(row, "#microsoft.graph.security.ipevidence", ("ipAddress",)),
            "mailboxes": evidence_values(row, "#microsoft.graph.security.mailboxevidence", ("primaryAddress",)),
            "source": "Microsoft Defender (Graph security API)",
        })
    indicators = []
    for ip, accounts in by_ip.items():
        if len(accounts) >= 3:
            indicators.append({
                "kind": "ip_multiple_accounts", "ip": ip, "users": sorted(accounts)[:10],
                "detail": f"One IP ({ip}) is associated with risk detections for {len(accounts)} accounts "
                          f"(possible password spray). Requires investigation.",
                "observed_in_traffic": observed.get(ip),
            })
    for user, ips in by_user.items():
        if len(ips) >= 3:
            indicators.append({
                "kind": "user_multiple_ips", "user": user, "ips": sorted(ips)[:10],
                "detail": f"{user} has risk detections from {len(ips)} different IP addresses.",
            })
    for ip, classification in observed.items():
        if ip in by_ip and classification in {"suspicious", "unusual", "confirmed_malicious", "blocked"}:
            indicators.append({
                "kind": "suspicious_ip_with_identity_risk", "ip": ip, "users": sorted(by_ip[ip])[:10],
                "detail": f"IP {ip} is classified {classification} in network traffic and also appears in identity "
                          f"risk detections.",
                "observed_in_traffic": classification,
            })
    alert_users = {user.casefold() for item in security_alerts for user in item["users"]}
    for user in users:
        reasons = []
        if user["user"] and user["user"].casefold() in alert_users:
            reasons.append("Defender alert references this user")
        if user["user"] in by_user:
            reasons.append(f"{len(by_user[user['user']])} risky sign-in IP(s)")
        user["correlation"] = reasons
        user["assessment"] = ("Provider-confirmed compromise (Microsoft)" if user["provider_confirmed_compromise"]
                              else "Requires investigation" if reasons else "Provider risk only")
    return {"risky_users": users[:100], "risk_detections": sign_ins[:200], "security_alerts": security_alerts[:100],
            "indicators": indicators[:50]}


def identity_signals_for_alerts(result: dict) -> list[Signal]:
    signals = []
    for item in result["indicators"]:
        if item["kind"] == "user_multiple_ips":
            continue
        signals.append(Signal(
            key_parts=(item["kind"], item.get("ip")), category="identity_signal",
            severity="high" if item["kind"] == "suspicious_ip_with_identity_risk" else "medium",
            method="correlated_metric", source="monitorai", title=f"Identity correlation: {item['detail'][:200]}",
            summary=item["detail"] + " MonitorAI does not conclude that an account is compromised.",
            evidence={"ip": item.get("ip"), "users": item.get("users", [])[:5], "kind": item["kind"],
                      "observed_in_traffic": item.get("observed_in_traffic")},
            recommendation={"problem": item["detail"], "immediate_action": RESPONSE_STEPS[0],
                            "investigation": RESPONSE_STEPS[1:6], "remediation": RESPONSE_STEPS[6],
                            "verification": ["No new risk detections for the affected accounts."],
                            "confidence": "medium", "portal_link": "https://entra.microsoft.com/#view/Microsoft_AAD_IAM/IdentityProtectionMenuBlade/~/RiskyUsers",
                            "portal_navigation": "Entra admin center > Protection > Identity Protection > Risky users",
                            "automated_action": False},
        ))
    return signals


class IdentitySignals(BaseModel):
    status: str
    feeds: dict[str, str]
    missing_permissions: list[str] = Field(default_factory=list)
    risky_users: list[dict] = Field(default_factory=list)
    risk_detections: list[dict] = Field(default_factory=list)
    security_alerts: list[dict] = Field(default_factory=list)
    indicators: list[dict] = Field(default_factory=list)
    response_steps: list[str] = Field(default_factory=lambda: list(RESPONSE_STEPS))
    limitations: list[str] = Field(default_factory=list)
    retrieved_at: datetime | None = None


async def collect_identity(credentials: dict, days: int) -> tuple[dict, dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    async with asyncio.timeout(40):
        async with ClientSecretCredential(
            tenant_id=credentials["tenant_id"], client_id=credentials["client_id"],
            client_secret=credentials["client_secret"],
        ) as credential:
            token = (await credential.get_token("https://graph.microsoft.com/.default")).token
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as http:
            results = await asyncio.gather(
                read_feed(http, token, FEEDS["risky_users"][0], {"$top": "100"}),
                read_feed(http, token, FEEDS["risk_detections"][0],
                          {"$top": "200", "$filter": f"detectedDateTime ge {since}"}),
                read_feed(http, token, FEEDS["security_alerts"][0],
                          {"$top": "200", "$filter": f"createdDateTime ge {since}"}),
            )
    statuses = {name: status for name, (status, _) in zip(FEEDS, results)}
    rows = {name: data for name, (_, data) in zip(FEEDS, results)}
    return statuses, rows


@router.get("/network/identity-signals", response_model=IdentitySignals)
async def identity_signals(request: Request, subscription_id: UUID | None = None,
                           days: int = Query(default=7, ge=1, le=30), client_id: UUID = Depends(client_access),
                           db: AsyncSession = Depends(get_db)):
    if days not in {1, 7, 30}:
        raise HTTPException(422, "Look-back must be 1, 7 or 30 days")
    connection = await db.get(AzureConnection, client_id)
    values = await connection_values(db, client_id, connection) if connection else None
    selected = select_subscription(values, subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    selected_id = UUID(selected)
    observed = {ip: classification or auto for ip, classification, auto in (await db.execute(select(
        MonitoringIpRecord.ip, MonitoringIpRecord.classification, MonitoringIpRecord.auto_classification,
    ).where(MonitoringIpRecord.client_id == client_id, MonitoringIpRecord.subscription_id == selected_id)
        .limit(5000))).all()}
    settings = await db.get(MonitoringSettings, (client_id, selected_id))
    cooldown = settings.alert_cooldown_minutes if settings else 60
    ciphertext = connection.ciphertext
    await db.rollback()
    try:
        statuses, rows = await collect_identity(values, days)
    except AzureError:
        statuses, rows = {name: "authentication_failure" for name in FEEDS}, {name: [] for name in FEEDS}
    except (httpx.HTTPError, TimeoutError):
        statuses, rows = {name: "provider_error" for name in FEEDS}, {name: [] for name in FEEDS}
    account = await confirm_active_connection(db, request, client_id, ciphertext)
    synced = [name for name, status in statuses.items() if status == "synced"]
    status = "synced" if len(synced) == len(FEEDS) else ("partial_failure" if synced else next(iter(statuses.values())))
    audit(db, "read_identity_signals", account, client_id, selected, "success" if synced else "failed")
    result = correlate(rows["risky_users"], rows["risk_detections"], rows["security_alerts"], observed)
    # Only the standard 7-day look-back maintains the shared alerts, and only for editors: a viewer's read,
    # or a shorter/longer window, must not create or auto-resolve alerts.
    if synced and days == 7 and getattr(request.state, "client_role", None) in {"admin", "editor"}:
        await publish_signals(db, client_id, selected_id, "identity", identity_signals_for_alerts(result),
                              cooldown_minutes=cooldown, complete=status == "synced")
    await db.commit()
    missing = [FEEDS[name][1] for name, feed_status in statuses.items() if feed_status == "permission_failure"]
    limitations = [
        "Signals are read on demand from Microsoft Graph and are not stored in MonitorAI.",
        "Entra ID Protection risk data requires Entra ID P2; Defender alerts require the corresponding licenses.",
        "Mailbox forwarding and delegation are shown only when Defender alerts include mailbox evidence.",
        "Identity is never inferred from an IP address alone.",
    ]
    if missing:
        limitations.append("Grant the application Graph permissions (admin consent): " + ", ".join(missing))
    return IdentitySignals(status=status, feeds=statuses, missing_permissions=missing, limitations=limitations,
                           retrieved_at=datetime.now(timezone.utc), **result)

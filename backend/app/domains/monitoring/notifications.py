"""Monitoring alert notifications through one outbound webhook per client subscription.

MonitorAI has no shared notification service yet, so this module provides the channel the
specification requires (MONITORNETWORK.md "Notifications"): Microsoft Teams (Workflows webhook),
Slack (incoming webhook) or a generic JSON endpoint.

Messages carry only the alert title, severity, affected resource, detection time, a short
explanation, the recommended immediate action and a MonitorAI link. Evidence, logs, IP lists,
credentials and tokens are never sent.
"""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import os
import socket
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.access.azure import cipher
from app.domains.access.routes import audit, client_access, client_admin, get_db
from .engine import SEVERITY_RANK
from .intelligence_models import MonitoringAlert, MonitoringNotificationChannel

logger = logging.getLogger(__name__)
router = APIRouter()
BATCH = 10
TIMEOUT_SECONDS = 10
ChannelFormat = Literal["teams", "slack", "generic"]
Severity = Literal["critical", "high", "medium", "low"]


class UnsafeDestination(ValueError):
    pass


async def public_destination(url: str) -> str:
    """Accept only HTTPS on port 443 to hosts that resolve exclusively to public addresses."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise UnsafeDestination("Use an https:// webhook URL without embedded credentials.")
    if parts.port not in (None, 443):
        raise UnsafeDestination("The webhook must use the standard HTTPS port 443.")
    host = parts.hostname
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        addresses = [literal]
    else:
        try:
            infos = await asyncio.wait_for(
                asyncio.get_running_loop().getaddrinfo(host, 443, type=socket.SOCK_STREAM), timeout=5)
        except (OSError, asyncio.TimeoutError):
            raise UnsafeDestination("The webhook host could not be resolved.") from None
        addresses = [ipaddress.ip_address(info[4][0].split("%", 1)[0]) for info in infos]
    if not addresses or not all(address.is_global for address in addresses):
        raise UnsafeDestination("The webhook host must resolve only to public Internet addresses.")
    return host.casefold()


def binding(client_id, subscription_id) -> str:
    return f"monitoring-webhook/{client_id}/{subscription_id}/"


def encrypt_url(client_id, subscription_id, url: str) -> str:
    return cipher().encrypt(f"{binding(client_id, subscription_id)}{url}".encode()).decode()


def decrypt_url(channel: MonitoringNotificationChannel) -> str | None:
    prefix = binding(channel.client_id, channel.subscription_id)
    try:
        plaintext = cipher().decrypt(channel.ciphertext.encode()).decode()
    except (InvalidToken, UnicodeError, HTTPException):
        return None
    return plaintext[len(prefix):] if plaintext.startswith(prefix) else None


def alert_link(alert: MonitoringAlert) -> str | None:
    base = os.getenv("MONITORAI_PUBLIC_URL", "").rstrip("/")
    return f"{base}/?workspace=monitoring" if base.startswith("https://") else None


def message_fields(alert: MonitoringAlert) -> dict:
    recommendation = alert.recommendation or {}
    return {
        "title": alert.title[:300],
        "severity": alert.severity,
        "resource": (alert.resource_name or alert.resource_id or "Subscription")[:300],
        "detected_at": alert.first_detected_at.isoformat(),
        "summary": (alert.summary or "")[:500],
        "recommended_action": str(recommendation.get("immediate_action") or "Review the alert in MonitorAI.")[:400],
        "link": alert_link(alert),
    }


def render(channel_format: str, fields: dict) -> dict:
    lines = [f"Severity: {fields['severity']}", f"Resource: {fields['resource']}",
             f"Detected: {fields['detected_at']}", fields["summary"], f"Next step: {fields['recommended_action']}"]
    if fields["link"]:
        lines.append(f"Open in MonitorAI: {fields['link']}")
    if channel_format == "slack":
        return {"text": f"*{fields['title']}*\n" + "\n".join(lines)}
    if channel_format == "teams":
        body = [{"type": "TextBlock", "text": fields["title"], "weight": "Bolder", "size": "Medium", "wrap": True}]
        body += [{"type": "TextBlock", "text": line, "wrap": True, "spacing": "Small"} for line in lines]
        return {"type": "message", "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {"$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard",
                        "version": "1.4", "body": body},
        }]}
    return {"source": "MonitorAI", "kind": "monitoring_alert", **fields}


async def send(url: str, payload: dict) -> str:
    try:
        await public_destination(url)
    except UnsafeDestination:
        return "blocked_destination"
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, follow_redirects=False, trust_env=False) as http:
            response = await http.post(url, json=payload)
    except (httpx.HTTPError, TimeoutError):
        return "delivery_failed"
    return "delivered" if 200 <= response.status_code < 300 else f"rejected_{response.status_code}"


def due_alerts_query(channel: MonitoringNotificationChannel, now: datetime):
    allowed = [name for name, rank in SEVERITY_RANK.items() if rank >= SEVERITY_RANK[channel.min_severity]]
    return select(MonitoringAlert).where(
        MonitoringAlert.client_id == channel.client_id, MonitoringAlert.subscription_id == channel.subscription_id,
        MonitoringAlert.status.in_(("new", "acknowledged", "investigating", "action_required")),
        MonitoringAlert.severity.in_(allowed),
        or_(MonitoringAlert.suppressed_until.is_(None), MonitoringAlert.suppressed_until <= now),
        or_(MonitoringAlert.notified_severity.is_(None), MonitoringAlert.notified_severity != MonitoringAlert.severity),
    ).order_by(MonitoringAlert.first_detected_at).limit(BATCH)


async def deliver(db: AsyncSession, client_id: UUID, subscription_id: UUID) -> dict:
    """Notify new alerts and severity increases once. Claims rows before sending; failures are retried later."""
    now = datetime.now(timezone.utc)
    channel = await db.get(MonitoringNotificationChannel, (client_id, subscription_id))
    if channel is None or not channel.enabled:
        return {"sent": 0}
    url = decrypt_url(channel)
    if url is None:
        channel.last_status, channel.last_attempt_at = "channel_unreadable", now
        await db.commit()
        return {"sent": 0}
    rows = (await db.scalars(due_alerts_query(channel, now).with_for_update(skip_locked=True))).all()
    claimed = []
    for alert in rows:
        previous = alert.notified_severity
        if previous and SEVERITY_RANK.get(alert.severity, 0) <= SEVERITY_RANK.get(previous, 0):
            alert.notified_severity = alert.severity  # severity fell: record it, do not notify again
            continue
        claimed.append((alert.id, previous, message_fields(alert)))
        alert.notified_severity, alert.notified_at = alert.severity, now
    await db.commit()
    sent, last = 0, channel.last_status
    for alert_id, previous, fields in claimed:
        last = await send(url, render(channel.channel_format, fields))
        if last == "delivered":
            sent += 1
            continue
        alert = await db.get(MonitoringAlert, alert_id)
        if alert is not None:  # release the claim so the next evaluation retries
            alert.notified_severity, alert.notified_at = previous, None
        break
    channel = await db.get(MonitoringNotificationChannel, (client_id, subscription_id))
    if channel is not None and claimed:
        channel.last_status, channel.last_attempt_at = last, datetime.now(timezone.utc)
    await db.commit()
    return {"sent": sent, "status": last}


async def safe_deliver(client_id: UUID, subscription_id: UUID) -> dict:
    from app.db.session import SessionLocal
    async with SessionLocal() as session:
        try:
            return await deliver(session, client_id, subscription_id)
        except Exception as error:  # notifications never break collection or evaluation
            await session.rollback()
            logger.warning("Monitoring notification delivery failed (%s)", type(error).__name__)
            return {"sent": 0}


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

class ChannelWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    channel_format: ChannelFormat
    url: SecretStr | None = None  # omit to keep the stored URL
    min_severity: Severity = "high"
    enabled: bool = True


class ChannelRead(BaseModel):
    configured: bool
    channel_format: ChannelFormat | None = None
    host: str | None = None
    min_severity: Severity = "high"
    enabled: bool = False
    last_status: str | None = None
    last_attempt_at: datetime | None = None
    public_link_configured: bool = False


def channel_read(channel: MonitoringNotificationChannel | None) -> ChannelRead:
    linked = os.getenv("MONITORAI_PUBLIC_URL", "").startswith("https://")
    if channel is None:
        return ChannelRead(configured=False, public_link_configured=linked)
    return ChannelRead(configured=True, channel_format=channel.channel_format, host=channel.host,
                       min_severity=channel.min_severity, enabled=channel.enabled, last_status=channel.last_status,
                       last_attempt_at=channel.last_attempt_at, public_link_configured=linked)


async def subscription_for(db, client_id, subscription_id) -> UUID:
    from .intelligence_routes import selected_subscription
    return await selected_subscription(db, client_id, subscription_id)


@router.get("/monitoring/notifications", response_model=ChannelRead)
async def read_channel(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                       db: AsyncSession = Depends(get_db)):
    selected = await subscription_for(db, client_id, subscription_id)
    return channel_read(await db.get(MonitoringNotificationChannel, (client_id, selected)))


@router.put("/monitoring/notifications", response_model=ChannelRead)
async def write_channel(payload: ChannelWrite, request: Request, subscription_id: UUID | None = None,
                        client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await subscription_for(db, client_id, subscription_id)
    existing = await db.get(MonitoringNotificationChannel, (client_id, selected))
    values = {"channel_format": payload.channel_format, "min_severity": payload.min_severity,
              "enabled": payload.enabled, "updated_at": datetime.now(timezone.utc)}
    if payload.url is not None:
        url = payload.url.get_secret_value().strip()
        if len(url) > 2048:
            raise HTTPException(422, "The webhook URL is too long.")
        try:
            values["host"] = await public_destination(url)
        except UnsafeDestination as error:
            raise HTTPException(422, str(error)) from None
        values["ciphertext"] = encrypt_url(client_id, selected, url)
        values["last_status"] = None
    elif existing is None:
        raise HTTPException(422, "Provide the webhook URL.")
    await db.execute(insert(MonitoringNotificationChannel).values(client_id=client_id, subscription_id=selected,
                                                                  **values)
                     .on_conflict_do_update(index_elements=[MonitoringNotificationChannel.client_id,
                                                            MonitoringNotificationChannel.subscription_id],
                                            set_=values))
    audit(db, "save_monitoring_notifications", request.state.account, client_id,
          f"{selected}:{payload.channel_format}:{values.get('host') or 'unchanged'}"[:200])
    await db.commit()
    return channel_read(await db.get(MonitoringNotificationChannel, (client_id, selected)))


@router.delete("/monitoring/notifications", status_code=204)
async def delete_channel(request: Request, subscription_id: UUID | None = None,
                         client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await subscription_for(db, client_id, subscription_id)
    channel = await db.get(MonitoringNotificationChannel, (client_id, selected))
    if channel is not None:
        await db.delete(channel)
    audit(db, "delete_monitoring_notifications", request.state.account, client_id, str(selected))
    await db.commit()


@router.post("/monitoring/notifications/test")
async def test_channel(request: Request, subscription_id: UUID | None = None,
                       client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await subscription_for(db, client_id, subscription_id)
    channel = await db.get(MonitoringNotificationChannel, (client_id, selected))
    if channel is None:
        raise HTTPException(404, "Configure a notification channel first.")
    url = decrypt_url(channel)
    if url is None:
        raise HTTPException(503, "The stored webhook cannot be read. Save the URL again.")
    channel_format = channel.channel_format
    await db.rollback()
    fields = {"title": "MonitorAI test notification", "severity": "informational", "resource": "Notification channel",
              "detected_at": datetime.now(timezone.utc).isoformat(),
              "summary": "This confirms MonitorAI can deliver monitoring alerts to this channel.",
              "recommended_action": "No action is required.", "link": None}
    status = await send(url, render(channel_format, fields))
    channel = await db.get(MonitoringNotificationChannel, (client_id, selected))
    if channel is not None:
        channel.last_status, channel.last_attempt_at = status, datetime.now(timezone.utc)
    audit(db, "test_monitoring_notifications", request.state.account, client_id, f"{selected}:{status}",
          "success" if status == "delivered" else "failed")
    await db.commit()
    return {"status": status}

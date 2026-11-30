"""Shared monitoring alert lifecycle: publishing, deduplication, hysteresis and status history."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.access.azure import connection_values, select_subscription
from app.domains.access.routes import audit, client_access, get_db
from .engine import SEVERITY_RANK, Signal
from .intelligence_models import MonitoringAlert, MonitoringAlertEvent
from .observation_models import AzureHealthIncident

router = APIRouter()
AlertStatus = Literal["new", "acknowledged", "investigating", "action_required", "resolved", "closed"]
ACTIVE = ("new", "acknowledged", "investigating", "action_required")
MAX_SIGNALS = 300
CLEAR_EVALUATIONS = 2  # hysteresis: a condition must be absent twice before auto-resolution
PAGE_SIZE = 25
TRANSITIONS = {
    "new": {"acknowledged", "investigating", "action_required", "resolved", "closed"},
    "acknowledged": {"investigating", "action_required", "resolved", "closed"},
    "investigating": {"action_required", "acknowledged", "resolved", "closed"},
    "action_required": {"investigating", "resolved", "closed"},
    "resolved": {"new", "closed"},
    "closed": set(),
}


def add_event(db, alert, kind, *, from_status=None, to_status=None, actor_id=None, note=None):
    db.add(MonitoringAlertEvent(alert_id=alert.id, kind=kind, from_status=from_status, to_status=to_status,
                                actor_id=actor_id, note=note[:2000] if note else None))


async def publish_signals(db: AsyncSession, client_id: UUID, subscription_id: UUID, source_kind: str,
                          signals: list[Signal], *, now: datetime | None = None, cooldown_minutes: int = 60,
                          complete: bool = True, retain: frozenset[str] | set[str] = frozenset()) -> dict:
    """Create, update, reopen and auto-resolve alerts for one evaluation source.

    `complete=False` means the evidence was partial; existing alerts are then never auto-resolved
    because missing evidence must not be read as a recovered condition. `retain` lists dedup keys whose
    evidence is stale in this evaluation; they are neither updated nor counted as cleared.
    """
    now = now or datetime.now(timezone.utc)
    # Serialize publishers for one scope: row locks cannot cover alerts that do not exist yet, and two
    # concurrent evaluations would otherwise both insert the same active dedup key.
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:scope))"),
                     {"scope": f"monitoring-alerts:{client_id}:{subscription_id}"})
    unique: dict[str, Signal] = {}
    for signal in signals[:MAX_SIGNALS]:
        current = unique.get(signal.dedup_key)
        if current is None or SEVERITY_RANK[signal.severity] > SEVERITY_RANK[current.severity]:
            unique[signal.dedup_key] = signal
    cooldown_start = now - timedelta(minutes=cooldown_minutes)
    rows = (await db.scalars(select(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == subscription_id,
        MonitoringAlert.source_kind == source_kind,
        or_(MonitoringAlert.status.in_(ACTIVE),
            and_(MonitoringAlert.status == "resolved", MonitoringAlert.resolved_at >= cooldown_start)),
    ).order_by(MonitoringAlert.last_detected_at.desc()).limit(2000).with_for_update())).all()
    active = {row.dedup_key: row for row in rows if row.status in ACTIVE}
    recent_resolved = {}
    for row in rows:
        if row.status == "resolved":
            recent_resolved.setdefault(row.dedup_key, row)
    counts = {"created": 0, "updated": 0, "reopened": 0, "resolved": 0}
    for key, signal in unique.items():
        alert = active.get(key)
        if alert is None and key in recent_resolved:
            alert = recent_resolved[key]
            add_event(db, alert, "reopened", from_status="resolved", to_status="new",
                      note="The condition returned within the cooldown period.")
            alert.status, alert.resolved_at, alert.updated_at = "new", None, now
            alert.notified_severity, alert.notified_at = None, None  # a returning condition is notified again
            counts["reopened"] += 1
        if alert is None:
            alert = MonitoringAlert(
                client_id=client_id, subscription_id=subscription_id, dedup_key=key, source_kind=source_kind,
                category=signal.category, severity=signal.severity, detection_method=signal.method,
                signal_source=signal.source, resource_id=signal.resource_id,
                resource_name=(signal.resource_name or "")[:300] or None, title=signal.title[:300],
                summary=signal.summary, evidence=signal.evidence, recommendation=signal.recommendation,
                status="new", occurrence_count=1, clear_count=0, first_detected_at=now, last_detected_at=now,
                updated_at=now,
            )
            db.add(alert)
            await db.flush()
            add_event(db, alert, "detected", to_status="new", note=signal.summary)
            counts["created"] += 1
            continue
        if SEVERITY_RANK[signal.severity] > SEVERITY_RANK.get(alert.severity, 0):
            add_event(db, alert, "escalated", note=f"Severity increased from {alert.severity} to {signal.severity}.")
            alert.severity = signal.severity
        elif SEVERITY_RANK[signal.severity] < SEVERITY_RANK.get(alert.severity, 0) and alert.status == "new":
            alert.severity = signal.severity
        alert.title, alert.summary = signal.title[:300], signal.summary
        alert.evidence, alert.recommendation = signal.evidence, signal.recommendation
        alert.detection_method = signal.method
        # updated_at is the optimistic-lock token for user edits; repeat detections only move last_detected_at.
        alert.last_detected_at = now
        alert.occurrence_count += 1
        alert.clear_count = 0
        counts["updated"] += 1
    if complete:
        for key, alert in active.items():
            if key in unique or key in retain:
                continue
            alert.clear_count += 1
            if alert.clear_count >= CLEAR_EVALUATIONS:
                add_event(db, alert, "auto_resolved", from_status=alert.status, to_status="resolved",
                          note=f"The condition was not detected in {CLEAR_EVALUATIONS} consecutive evaluations.")
                alert.status, alert.resolved_at, alert.updated_at = "resolved", now, now
                counts["resolved"] += 1
    return counts


async def escalate_unattended(db: AsyncSession, client_id: UUID, subscription_id: UUID, now: datetime) -> int:
    """Escalate alerts that stay new for too long; each alert escalates at most once per day."""
    threshold = now - timedelta(hours=4)
    rows = (await db.scalars(select(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == subscription_id,
        MonitoringAlert.status == "new", MonitoringAlert.first_detected_at <= threshold,
        MonitoringAlert.severity.in_(("medium", "high")), MonitoringAlert.last_detected_at >= threshold,
    ).limit(100).with_for_update())).all()
    escalated = 0
    for alert in rows:
        last = await db.scalar(select(func.max(MonitoringAlertEvent.created_at)).where(
            MonitoringAlertEvent.alert_id == alert.id, MonitoringAlertEvent.kind == "unattended_escalation",
        ))
        if last and now - last < timedelta(days=1):
            continue
        new = "high" if alert.severity == "medium" else "critical"
        add_event(db, alert, "unattended_escalation",
                  note=f"Unacknowledged for more than 4 hours while the condition persists; severity {alert.severity} -> {new}.")
        alert.severity, alert.updated_at = new, now
        escalated += 1
    return escalated


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    category: str
    severity: str
    detection_method: str
    signal_source: str
    source_kind: str
    resource_id: str | None
    resource_name: str | None
    title: str
    summary: str
    status: str
    assigned_to: str | None
    incident_id: UUID | None
    occurrence_count: int
    first_detected_at: datetime
    last_detected_at: datetime
    suppressed_until: datetime | None
    resolved_at: datetime | None
    updated_at: datetime


class AlertEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    kind: str
    from_status: str | None
    to_status: str | None
    actor_id: UUID | None
    note: str | None
    created_at: datetime


class AlertDetail(AlertRead):
    evidence: dict
    recommendation: dict
    events: list[AlertEventRead]
    related: list[AlertRead]


class AlertPage(BaseModel):
    alerts: list[AlertRead]
    has_next: bool
    counts: dict[str, int]


class AlertUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: AlertStatus | None = None
    assigned_to: str | None = Field(default=None, max_length=120)
    note: str | None = Field(default=None, max_length=2000)
    suppress_minutes: int | None = Field(default=None, ge=0, le=10080)
    incident_id: UUID | None = None
    updated_at: AwareDatetime


def require_editor(request: Request):
    if getattr(request.state, "client_role", None) not in {"admin", "editor"}:
        raise HTTPException(403, "Editor or administrator role required")


async def selected_subscription(db, client_id, subscription_id) -> UUID | None:
    selected = select_subscription(await connection_values(db, client_id), subscription_id)
    return UUID(selected) if selected else None


@router.get("/monitoring/alerts", response_model=AlertPage)
async def list_alerts(
    subscription_id: UUID | None = None,
    status: Literal["active", "all", "new", "acknowledged", "investigating", "action_required", "resolved",
                    "closed"] = "active",
    severity: str | None = Query(default=None, max_length=16), category: str | None = Query(default=None, max_length=40),
    resource_id: str | None = Query(default=None, max_length=2048), page: int = Query(default=1, ge=1, le=400),
    client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db),
):
    selected = await selected_subscription(db, client_id, subscription_id)
    if selected is None:
        return AlertPage(alerts=[], has_next=False, counts={})
    scope = (MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == selected)
    query = select(MonitoringAlert).where(*scope)
    if status == "active":
        query = query.where(MonitoringAlert.status.in_(ACTIVE))
    elif status != "all":
        query = query.where(MonitoringAlert.status == status)
    if severity:
        query = query.where(MonitoringAlert.severity == severity)
    if category:
        query = query.where(MonitoringAlert.category == category)
    if resource_id:
        query = query.where(func.lower(MonitoringAlert.resource_id) == resource_id.casefold())
    rows = (await db.scalars(query.order_by(MonitoringAlert.last_detected_at.desc(), MonitoringAlert.id)
                             .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1))).all()
    count_rows = (await db.execute(select(MonitoringAlert.status, MonitoringAlert.severity, func.count()).where(
        *scope, or_(MonitoringAlert.status.in_(ACTIVE), MonitoringAlert.updated_at >= datetime.now(timezone.utc) - timedelta(days=7)),
    ).group_by(MonitoringAlert.status, MonitoringAlert.severity))).all()
    counts: dict[str, int] = {}
    for row_status, row_severity, count in count_rows:
        counts[row_status] = counts.get(row_status, 0) + count
        if row_status in ACTIVE:
            counts[f"active_{row_severity}"] = counts.get(f"active_{row_severity}", 0) + count
            counts["active"] = counts.get("active", 0) + count
    return AlertPage(alerts=[AlertRead.model_validate(row) for row in rows[:PAGE_SIZE]],
                     has_next=len(rows) > PAGE_SIZE, counts=counts)


async def scoped_alert(db, client_id, subscription_id, alert_id, *, for_update=False):
    selected = await selected_subscription(db, client_id, subscription_id)
    query = select(MonitoringAlert).where(MonitoringAlert.id == alert_id, MonitoringAlert.client_id == client_id,
                                          MonitoringAlert.subscription_id == selected)
    alert = await db.scalar(query.with_for_update() if for_update else query) if selected else None
    if alert is None:
        raise HTTPException(404, "Monitoring alert not found")
    return alert


async def alert_detail(db, alert) -> AlertDetail:
    events = (await db.scalars(select(MonitoringAlertEvent).where(MonitoringAlertEvent.alert_id == alert.id)
                               .order_by(MonitoringAlertEvent.created_at.desc()).limit(100))).all()
    related = []
    if alert.resource_id:
        window = timedelta(hours=24)
        related = (await db.scalars(select(MonitoringAlert).where(
            MonitoringAlert.client_id == alert.client_id, MonitoringAlert.subscription_id == alert.subscription_id,
            MonitoringAlert.id != alert.id, func.lower(MonitoringAlert.resource_id) == alert.resource_id.casefold(),
            MonitoringAlert.last_detected_at >= alert.first_detected_at - window,
            MonitoringAlert.first_detected_at <= alert.last_detected_at + window,
        ).order_by(MonitoringAlert.last_detected_at.desc()).limit(20))).all()
    return AlertDetail(
        **AlertRead.model_validate(alert).model_dump(), evidence=alert.evidence or {},
        recommendation=alert.recommendation or {},
        events=[AlertEventRead.model_validate(event) for event in events],
        related=[AlertRead.model_validate(row) for row in related],
    )


@router.get("/monitoring/alerts/{alert_id}", response_model=AlertDetail)
async def read_alert(alert_id: UUID, subscription_id: UUID | None = None,
                     client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    return await alert_detail(db, await scoped_alert(db, client_id, subscription_id, alert_id))


@router.put("/monitoring/alerts/{alert_id}", response_model=AlertDetail)
async def update_alert(alert_id: UUID, payload: AlertUpdate, request: Request, subscription_id: UUID | None = None,
                       client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    require_editor(request)
    alert = await scoped_alert(db, client_id, subscription_id, alert_id, for_update=True)
    if payload.updated_at != alert.updated_at:
        raise HTTPException(409, "The alert changed. Reload it before editing.")
    actor = request.state.account
    now = datetime.now(timezone.utc)
    changed = []
    if payload.status and payload.status != alert.status:
        if payload.status not in TRANSITIONS[alert.status]:
            raise HTTPException(409, f"An alert cannot move from {alert.status} to {payload.status}")
        if payload.status in {"resolved", "closed"} and not payload.note:
            raise HTTPException(422, "A resolution note is required")
        if payload.status in ACTIVE and alert.status not in ACTIVE and await db.scalar(select(MonitoringAlert.id).where(
            MonitoringAlert.client_id == alert.client_id, MonitoringAlert.subscription_id == alert.subscription_id,
            MonitoringAlert.dedup_key == alert.dedup_key, MonitoringAlert.status.in_(ACTIVE),
        ).limit(1)):
            raise HTTPException(409, "A newer active alert already tracks this condition")
        add_event(db, alert, "status_changed", from_status=alert.status, to_status=payload.status,
                  actor_id=actor.id, note=payload.note)
        alert.status = payload.status
        alert.resolved_at = now if payload.status in {"resolved", "closed"} else None
        alert.clear_count = 0
        changed.append("status")
    assignee = payload.assigned_to or None
    if "assigned_to" in payload.model_fields_set and assignee != alert.assigned_to:
        add_event(db, alert, "assigned", actor_id=actor.id, note=f"Assigned to {assignee or 'nobody'}.")
        alert.assigned_to = assignee
        changed.append("assignment")
    if payload.suppress_minutes is not None:
        alert.suppressed_until = now + timedelta(minutes=payload.suppress_minutes) if payload.suppress_minutes else None
        add_event(db, alert, "suppressed", actor_id=actor.id,
                  note=f"Notifications suppressed for {payload.suppress_minutes} minutes." if payload.suppress_minutes
                  else "Suppression cleared.")
        changed.append("suppression")
    if "incident_id" in payload.model_fields_set and payload.incident_id != alert.incident_id:
        if payload.incident_id is not None:
            incident = await db.scalar(select(AzureHealthIncident.id).where(
                AzureHealthIncident.id == payload.incident_id, AzureHealthIncident.client_id == client_id,
                AzureHealthIncident.subscription_id == alert.subscription_id,
            ))
            if incident is None:
                raise HTTPException(404, "Incident not found for this subscription")
        add_event(db, alert, "incident_linked", actor_id=actor.id,
                  note=f"Linked to incident {payload.incident_id}." if payload.incident_id else "Incident link removed.")
        alert.incident_id = payload.incident_id
        changed.append("incident")
    if payload.note and "status" not in changed:
        add_event(db, alert, "note", actor_id=actor.id, note=payload.note)
        changed.append("note")
    if changed:
        alert.updated_at = now
        audit(db, "update_monitoring_alert", actor, client_id, f"{alert.id}:{','.join(changed)}"[:200])
    await db.flush()
    result = await alert_detail(db, alert)
    await db.commit()
    return result


# ---------------------------------------------------------------------------
# Incident correlation (MONITORNETWORK.md "Incident correlation")
# ---------------------------------------------------------------------------

CORRELATION_WINDOW = timedelta(hours=24)
MAX_CORRELATED = 500


def correlation_groups(alerts: list, now: datetime) -> list[dict]:
    """Group active alerts that point at the same resource within the correlation window.

    Related indicators (for example a traffic spike, high CPU, HTTP 5xx and WAF events on one
    resource) become one group with a shared timeline instead of unrelated alerts. Grouping is
    evidence-based on the affected resource only; it never claims a common root cause.
    """
    buckets: dict[str, list] = {}
    for alert in alerts:
        if alert.resource_id and now - alert.last_detected_at <= CORRELATION_WINDOW:
            buckets.setdefault(alert.resource_id.casefold(), []).append(alert)
    groups = []
    for key, members in buckets.items():
        if len(members) < 2:
            continue
        members.sort(key=lambda item: item.first_detected_at)
        top = max(members, key=lambda item: SEVERITY_RANK.get(item.severity, 0))
        groups.append({
            "key": key, "resource_id": members[0].resource_id,
            "resource_name": next((item.resource_name for item in members if item.resource_name), None),
            "alert_count": len(members), "categories": sorted({item.category for item in members}),
            "top_severity": top.severity, "first_detected_at": members[0].first_detected_at,
            "last_detected_at": max(item.last_detected_at for item in members),
            "incident_ids": sorted({str(item.incident_id) for item in members if item.incident_id}),
            "alerts": members,
        })
    groups.sort(key=lambda group: (-SEVERITY_RANK.get(group["top_severity"], 0), -group["alert_count"]))
    return groups


class CorrelationEvent(BaseModel):
    alert_id: UUID
    alert_title: str
    kind: str
    to_status: str | None
    note: str | None
    created_at: datetime


class CorrelationGroup(BaseModel):
    key: str
    resource_id: str
    resource_name: str | None
    alert_count: int
    categories: list[str]
    top_severity: str
    first_detected_at: datetime
    last_detected_at: datetime
    incident_ids: list[str]
    alerts: list[AlertRead]
    timeline: list[CorrelationEvent] = Field(default_factory=list)


class CorrelationLink(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alert_ids: list[UUID] = Field(min_length=1, max_length=50)
    incident_id: UUID


@router.get("/monitoring/correlations", response_model=list[CorrelationGroup])
async def list_correlations(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                            db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    now = datetime.now(timezone.utc)
    alerts = (await db.scalars(select(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == selected,
        MonitoringAlert.status.in_(ACTIVE), MonitoringAlert.last_detected_at >= now - CORRELATION_WINDOW,
    ).order_by(MonitoringAlert.last_detected_at.desc()).limit(MAX_CORRELATED))).all()
    groups = correlation_groups(list(alerts), now)[:50]
    ids = [alert.id for group in groups for alert in group["alerts"]]
    titles = {alert.id: alert.title for group in groups for alert in group["alerts"]}
    events: dict[UUID, list] = {}
    if ids:
        for event in (await db.scalars(select(MonitoringAlertEvent).where(MonitoringAlertEvent.alert_id.in_(ids))
                                       .order_by(MonitoringAlertEvent.created_at.desc()).limit(1000))).all():
            events.setdefault(event.alert_id, []).append(event)
    result = []
    for group in groups:
        timeline = sorted((event for alert in group["alerts"] for event in events.get(alert.id, [])),
                          key=lambda event: event.created_at)[-40:]
        result.append(CorrelationGroup(
            **{**group, "alerts": [AlertRead.model_validate(alert) for alert in group["alerts"]]},
            timeline=[CorrelationEvent(alert_id=event.alert_id, alert_title=titles[event.alert_id], kind=event.kind,
                                       to_status=event.to_status, note=(event.note or "")[:300] or None,
                                       created_at=event.created_at) for event in timeline],
        ))
    return result


@router.post("/monitoring/correlations/link")
async def link_correlated(payload: CorrelationLink, request: Request, subscription_id: UUID | None = None,
                          client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    """Attach a correlated group of alerts to one existing incident so they share its timeline."""
    require_editor(request)
    selected = await selected_subscription(db, client_id, subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    incident = await db.scalar(select(AzureHealthIncident.id).where(
        AzureHealthIncident.id == payload.incident_id, AzureHealthIncident.client_id == client_id,
        AzureHealthIncident.subscription_id == selected,
    ))
    if incident is None:
        raise HTTPException(404, "Incident not found for this subscription")
    alerts = (await db.scalars(select(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == selected,
        MonitoringAlert.id.in_(payload.alert_ids),
    ).with_for_update())).all()
    if len(alerts) != len(set(payload.alert_ids)):
        raise HTTPException(404, "One or more alerts were not found for this subscription")
    actor = request.state.account
    now = datetime.now(timezone.utc)
    linked = 0
    for alert in alerts:
        if alert.incident_id == payload.incident_id:
            continue
        add_event(db, alert, "incident_linked", actor_id=actor.id,
                  note=f"Linked to incident {payload.incident_id} as part of a correlated group.")
        alert.incident_id, alert.updated_at = payload.incident_id, now
        linked += 1
    audit(db, "link_correlated_alerts", actor, client_id, f"{payload.incident_id}:{linked}"[:200])
    await db.commit()
    return {"linked": linked, "incident_id": payload.incident_id}

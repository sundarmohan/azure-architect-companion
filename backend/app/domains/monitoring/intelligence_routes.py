"""Infrastructure Monitoring & Network Intelligence APIs and post-collection evaluation."""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.access.azure import connection_values, select_subscription
from app.domains.access.models import AuditEvent, AzureInventorySnapshot
from app.domains.access.routes import audit, client_access, client_admin, get_db
from . import engine
from .alerts import ACTIVE, escalate_unattended, publish_signals, require_editor
from .intelligence_models import MonitoringAlert, MonitoringSettings, MonitoringThresholdRule, MonitoringUnusedReview
from .metric_thresholds import AzureMetricThreshold
from .observation_models import (
    AzureHealthAcknowledgement, AzureHealthIncident, AzureObservation, AzureObservationSchedule,
)
from .traffic import VISIBILITY

logger = logging.getLogger(__name__)
router = APIRouter()
OBSERVATION_KINDS = ("monitoring", "network", "security", "utilization")
MAX_RULES = 100
SETTING_DEFAULTS = {
    "use_default_thresholds": True, "anomaly_enabled": True, "anomaly_sensitivity": 3.0,
    "prediction_horizon_days": 7, "prediction_min_days": 7, "unused_period_days": 90,
    "alert_cooldown_minutes": 60, "excluded_resource_ids": [], "critical_resource_ids": [], "traffic_sources": [],
}
COLLECTION_STATS: dict[tuple, dict] = {}


def settings_values(row: MonitoringSettings | None) -> dict:
    if row is None:
        return {key: (list(value) if isinstance(value, list) else value) for key, value in SETTING_DEFAULTS.items()}
    return {key: getattr(row, key) if getattr(row, key) is not None else value for key, value in SETTING_DEFAULTS.items()}


async def selected_subscription(db, client_id, subscription_id) -> UUID:
    selected = select_subscription(await connection_values(db, client_id), subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    return UUID(selected)


def record_collection(client_id, subscription_id, kind, started: float, status: str):
    COLLECTION_STATS[(client_id, subscription_id, kind)] = {
        "duration_seconds": round(time.monotonic() - started, 2), "status": status,
        "finished_at": datetime.now(timezone.utc).isoformat(),
    }


class EvaluationContext:
    def __init__(self, settings, rules, inventory, observations, environments, tags, critical_ids, excluded_ids,
                 schedule):
        self.settings = settings
        self.rules = rules
        self.inventory = inventory
        self.observations = observations
        self.environments = environments
        self.tags = tags
        self.critical_ids = critical_ids
        self.excluded_ids = excluded_ids
        self.schedule = schedule

    def resources(self, kind: str) -> list[dict]:
        snapshot = self.observations.get(kind)
        if snapshot is None or not snapshot.payload:
            return []
        return [{**item, "tags": item.get("tags") or self.tags.get(str(item.get("id", "")).casefold())}
                for item in snapshot.payload.get("resources", [])
                if isinstance(item, dict) and str(item.get("id", "")).casefold() not in self.excluded_ids]

    def by_id(self, kind: str) -> dict[str, dict]:
        return {str(item.get("id", "")).casefold(): item for item in self.resources(kind)}


async def load_context(db, client_id: UUID, subscription_id: UUID) -> EvaluationContext:
    settings = settings_values(await db.get(MonitoringSettings, (client_id, subscription_id)))
    rows = (await db.scalars(select(MonitoringThresholdRule).where(
        MonitoringThresholdRule.client_id == client_id, MonitoringThresholdRule.subscription_id == subscription_id,
    ).limit(MAX_RULES))).all()
    rules = [engine.ThresholdRule(row.scope_type, row.scope_value, row.metric, row.aggregation, row.direction,
                                  row.warning, row.critical, row.consecutive_samples, row.enabled, str(row.id))
             for row in rows]
    legacy = await db.get(AzureMetricThreshold, (client_id, subscription_id))
    if legacy is not None:
        rules.append(engine.ThresholdRule(
            "legacy", legacy.resource_id, legacy.metric, legacy.aggregation, legacy.direction, None, legacy.limit,
            legacy.consecutive_samples or 1,
        ))
    inventory = await db.get(AzureInventorySnapshot, (client_id, subscription_id))
    observations = {row.kind: row for row in (await db.scalars(select(AzureObservation).where(
        AzureObservation.client_id == client_id, AzureObservation.subscription_id == subscription_id,
    ))).all()}
    tags = {str(item.get("id", "")).casefold(): item.get("tags") for item in (inventory.resources if inventory else [])}
    environments = {key: engine.environment_of(value) for key, value in tags.items()}
    schedule = await db.get(AzureObservationSchedule, (client_id, subscription_id))
    return EvaluationContext(
        settings, rules, inventory, observations, environments, tags,
        {str(item).casefold() for item in settings["critical_resource_ids"]},
        {str(item).casefold() for item in settings["excluded_resource_ids"]}, schedule,
    )


def unused_records(context: EvaluationContext, period: int) -> list[dict]:
    snapshot = context.observations.get("utilization")
    if snapshot is None or not snapshot.payload:
        return []
    payload = snapshot.payload
    costs = payload.get("costs") or {}
    records = []
    for resource in context.resources("utilization"):
        result = engine.classify_unused(resource, period, payload.get("plan_site_counts"))
        if result is None:
            continue
        rid = str(resource.get("id"))
        last_active = None
        summary = {}
        for series in resource.get("metrics") or []:
            periods = series.get("periods") or {}
            summary[f"{series.get('name')} ({series.get('aggregation')})"] = {
                key: periods.get(key) for key in ("30", "60", "90")
            }
            candidate = (periods.get(str(period)) or {}).get("last_active")
            if candidate and (last_active is None or candidate > last_active):
                last_active = candidate
        cost = costs.get(rid.casefold())
        savings = cost if result["classification"] in {"potentially_unused", "inactive_association"} else None
        category_recommendation = engine.recommendation(
            "unused_resource", resource, problem="; ".join(result["reasons"]), evidence=result["reasons"],
            confidence=result["confidence"],
        )
        records.append({
            "resource_key": engine.stable_key(rid), "resource_id": rid, "name": engine.resource_label(resource),
            "type": resource.get("type"), "resource_group": resource.get("resource_group") or (
                rid.split("/")[4] if len(rid.split("/")) > 4 else None),
            "location": resource.get("location"), "environment": context.environments.get(rid.casefold()),
            "state": resource.get("state") or {}, **result, "last_activity": last_active,
            "utilization": summary, "cost_last_30_days": cost, "cost_currency": payload.get("cost_currency"),
            "cost_type": "actual_billed" if cost is not None else None,
            "potential_monthly_savings": savings,
            "savings_note": ("Estimated from the last 30 days of actual billed cost; validate before acting."
                             if savings is not None else
                             "Rightsizing savings require SKU pricing review." if result["classification"] == "underutilized"
                             else None),
            "recommended_action": category_recommendation["immediate_action"],
            "portal_link": category_recommendation["portal_link"],
        })
    order = {name: index for index, name in enumerate(engine.UNUSED_CLASSES)}
    records.sort(key=lambda item: (order.get(item["classification"], 9), -(item["potential_monthly_savings"] or 0)))
    return records


def unused_signals(records: list[dict]) -> list[engine.Signal]:
    signals = []
    for record in records:
        if record["classification"] not in {"potentially_unused", "inactive_association"} or record["confidence"] != "high":
            continue
        problem = f"{record['name']} appears unused: {'; '.join(record['reasons'])}"
        signals.append(engine.Signal(
            key_parts=(record["resource_id"], "unused"), category="unused_resource", severity="informational",
            method="utilization_analysis", source="monitorai", title=f"Potentially unused: {record['name']}"[:300],
            summary=problem, resource_id=record["resource_id"], resource_name=record["name"],
            evidence={"classification": record["classification"], "reasons": record["reasons"],
                      "cost_last_30_days": record["cost_last_30_days"], "currency": record["cost_currency"]},
            recommendation=engine.recommendation("unused_resource", {"id": record["resource_id"], "name": record["name"],
                                                                     "type": record["type"]},
                                                 problem=problem, evidence=record["reasons"], confidence="high"),
        ))
    return signals


def observation_rows(context: EvaluationContext) -> list[dict]:
    return [{"kind": row.kind, "status": row.status,
             "last_attempt_at": row.last_attempt_at.isoformat() if row.last_attempt_at else None,
             "last_success_at": row.last_success_at.isoformat() if row.last_success_at else None}
            for row in context.observations.values()]


async def evaluate_subscription(db: AsyncSession, client_id: UUID, subscription_id: UUID, kinds) -> dict:
    """Run detection over freshly saved evidence and publish the results to the shared alert lifecycle."""
    context = await load_context(db, client_id, subscription_id)
    settings = context.settings
    now = datetime.now(timezone.utc)
    cooldown = settings["alert_cooldown_minutes"]
    results = {}

    def complete(kind):
        snapshot = context.observations.get(kind)
        return snapshot is not None and snapshot.status == "synced"

    def usable(kind):
        snapshot = context.observations.get(kind)
        return snapshot is not None and snapshot.status in {"synced", "partial_failure"} and bool(snapshot.payload)

    if "monitoring" in kinds and usable("monitoring"):
        resources = context.resources("monitoring")
        evaluations, signals = engine.evaluate_rules(resources, context.rules, settings["use_default_thresholds"],
                                                     now, context.critical_ids, context.environments)
        held = {item["hold_key"] for item in evaluations if item.get("hold_key")}
        signals += engine.health_signals(resources, context.critical_ids, now)
        if settings["anomaly_enabled"]:
            anomalies = engine.detect_anomalies(resources, settings["anomaly_sensitivity"], context.critical_ids)
            signals += engine.anomaly_signals(anomalies, context.by_id("monitoring"))
        results["monitoring"] = await publish_signals(db, client_id, subscription_id, "monitoring", signals, now=now,
                                                      cooldown_minutes=cooldown, complete=complete("monitoring"),
                                                      retain=held)
    if "network" in kinds and usable("network"):
        snapshot = context.observations["network"]
        findings = engine.exposure_findings(snapshot.payload.get("resources", []), snapshot.payload.get("links", []))
        results["network"] = await publish_signals(db, client_id, subscription_id, "network",
                                                   engine.exposure_signals(findings), now=now,
                                                   cooldown_minutes=cooldown, complete=complete("network"))
    if "utilization" in kinds and usable("utilization"):
        predictions = engine.capacity_predictions(
            context.resources("utilization"), context.rules, settings["use_default_thresholds"],
            settings["prediction_horizon_days"], settings["prediction_min_days"], now.date(),
        )
        signals = engine.prediction_signals(predictions, context.by_id("utilization"))
        signals += unused_signals(unused_records(context, settings["unused_period_days"]))
        results["utilization"] = await publish_signals(db, client_id, subscription_id, "utilization", signals, now=now,
                                                       cooldown_minutes=cooldown, complete=complete("utilization"))
    interval = context.schedule.interval_minutes if context.schedule and context.schedule.enabled else None
    results["collection"] = await publish_signals(
        db, client_id, subscription_id, "collection", engine.collection_signals(observation_rows(context), now, interval),
        now=now, cooldown_minutes=cooldown,
    )
    await escalate_unattended(db, client_id, subscription_id, now)
    await db.commit()
    return results


async def safe_evaluate(_db, client_id, subscription_id, kinds):
    """Evaluate in an isolated session so a detection failure never affects saved collection evidence."""
    from app.db.session import SessionLocal
    async with SessionLocal() as session:
        try:
            results = await evaluate_subscription(session, client_id, subscription_id, kinds)
        except Exception as error:  # evaluation never breaks collection
            await session.rollback()
            logger.warning("Monitoring evaluation failed (%s)", type(error).__name__)
            return {}
    from .notifications import safe_deliver
    await safe_deliver(client_id, subscription_id)
    return results


# ---------------------------------------------------------------------------
# Settings and threshold rules
# ---------------------------------------------------------------------------

class TrafficSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: str = Field(min_length=1, max_length=1024)
    source: Literal["app_gateway", "waf", "firewall", "app_service", "flow_logs"]


class SettingsWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    use_default_thresholds: bool = True
    anomaly_enabled: bool = True
    anomaly_sensitivity: float = Field(default=3.0, ge=1.5, le=8)
    prediction_horizon_days: Literal[1, 3, 7, 14, 30] = 7
    prediction_min_days: int = Field(default=7, ge=3, le=60)
    unused_period_days: Literal[30, 60, 90] = 90
    alert_cooldown_minutes: int = Field(default=60, ge=0, le=10080)
    excluded_resource_ids: list[str] = Field(default_factory=list, max_length=500)
    critical_resource_ids: list[str] = Field(default_factory=list, max_length=500)
    traffic_sources: list[TrafficSource] = Field(default_factory=list, max_length=5)

    @field_validator("excluded_resource_ids", "critical_resource_ids")
    @classmethod
    def bounded_ids(cls, values):
        cleaned = []
        for value in values:
            if not isinstance(value, str) or not value.startswith("/subscriptions/") or len(value) > 1024:
                raise ValueError("Resource IDs must be Azure resource IDs")
            if value.casefold() not in {item.casefold() for item in cleaned}:
                cleaned.append(value)
        return cleaned


class SettingsRead(SettingsWrite):
    subscription_id: UUID
    defaults: list[dict]
    traffic_source_types: dict[str, list[str]]


def defaults_listing():
    return [{"resource_type": kind, "metric": metric, "aggregation": aggregation, "direction": direction,
             "warning": warning, "critical": critical, "consecutive_samples": engine.DEFAULT_CONSECUTIVE_SAMPLES}
            for (kind, metric, aggregation), (direction, warning, critical) in engine.DEFAULT_THRESHOLDS.items()]


def settings_read(subscription_id, values):
    from .traffic import SOURCE_TYPES
    return SettingsRead(subscription_id=subscription_id, defaults=defaults_listing(),
                        traffic_source_types={key: sorted(value) for key, value in SOURCE_TYPES.items()}, **values)


@router.get("/monitoring/settings", response_model=SettingsRead)
async def read_settings(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                        db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    return settings_read(selected, settings_values(await db.get(MonitoringSettings, (client_id, selected))))


@router.put("/monitoring/settings", response_model=SettingsRead)
async def write_settings(payload: SettingsWrite, request: Request, subscription_id: UUID | None = None,
                         client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    prefix = f"/subscriptions/{selected}/"
    for value in [*payload.excluded_resource_ids, *payload.critical_resource_ids,
                  *[item.resource_id for item in payload.traffic_sources]]:
        if not value.casefold().startswith(prefix):
            raise HTTPException(422, "Resources must belong to the selected subscription")
    values = payload.model_dump()
    values["traffic_sources"] = [item.model_dump() for item in payload.traffic_sources]
    values["updated_at"] = datetime.now(timezone.utc)
    await db.execute(insert(MonitoringSettings).values(client_id=client_id, subscription_id=selected, **values)
                     .on_conflict_do_update(index_elements=[MonitoringSettings.client_id,
                                                            MonitoringSettings.subscription_id], set_=values))
    audit(db, "save_monitoring_settings", request.state.account, client_id, str(selected))
    await db.commit()
    return settings_read(selected, settings_values(await db.get(MonitoringSettings, (client_id, selected))))


class RuleWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    scope_type: Literal["resource_type", "resource"]
    scope_value: str = Field(min_length=3, max_length=1024)
    metric: str = Field(min_length=1, max_length=100)
    aggregation: Literal["average", "total"]
    direction: Literal["above", "below"]
    warning: float | None = Field(default=None, ge=-1e30, le=1e30, allow_inf_nan=False)
    critical: float = Field(ge=-1e30, le=1e30, allow_inf_nan=False)
    consecutive_samples: int = Field(default=2, ge=1, le=24)
    enabled: bool = True


class RuleRead(RuleWrite):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    updated_at: datetime


class RulesWorkspace(BaseModel):
    rules: list[RuleRead]
    defaults: list[dict]
    use_default_thresholds: bool
    evaluations: list[dict]
    metric_choices: list[dict]


def validate_rule(payload: RuleWrite, subscription_id: UUID) -> RuleWrite:
    if payload.warning is not None:
        if payload.direction == "above" and payload.warning >= payload.critical:
            raise HTTPException(422, "The warning level must be below the critical level for 'above' rules")
        if payload.direction == "below" and payload.warning <= payload.critical:
            raise HTTPException(422, "The warning level must be above the critical level for 'below' rules")
    if payload.scope_type == "resource" and not payload.scope_value.casefold().startswith(f"/subscriptions/{subscription_id}/"):
        raise HTTPException(422, "The resource must belong to the selected subscription")
    if payload.scope_type == "resource_type":
        return payload.model_copy(update={"scope_value": payload.scope_value.casefold()})
    return payload


async def rules_workspace(db, client_id, subscription_id) -> RulesWorkspace:
    context = await load_context(db, client_id, subscription_id)
    rows = (await db.scalars(select(MonitoringThresholdRule).where(
        MonitoringThresholdRule.client_id == client_id, MonitoringThresholdRule.subscription_id == subscription_id,
    ).order_by(MonitoringThresholdRule.created_at).limit(MAX_RULES))).all()
    resources = context.resources("monitoring")
    evaluations, _ = engine.evaluate_rules(resources, context.rules, context.settings["use_default_thresholds"],
                                           datetime.now(timezone.utc), context.critical_ids, context.environments)
    choices = {}
    for resource in resources:
        for series in resource.get("metrics") or []:
            key = (engine.resource_type(resource), series.get("name"), series.get("aggregation"))
            choices.setdefault(key, {"resource_type": key[0], "metric": key[1], "aggregation": key[2],
                                     "unit": series.get("unit"), "resources": []})
            if len(choices[key]["resources"]) < 50:
                choices[key]["resources"].append({"id": resource.get("id"), "name": engine.resource_label(resource)})
    return RulesWorkspace(rules=[RuleRead.model_validate(row) for row in rows], defaults=defaults_listing(),
                          use_default_thresholds=context.settings["use_default_thresholds"],
                          evaluations=evaluations[:500], metric_choices=list(choices.values())[:200])


@router.get("/monitoring/threshold-rules", response_model=RulesWorkspace)
async def list_rules(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                     db: AsyncSession = Depends(get_db)):
    return await rules_workspace(db, client_id, await selected_subscription(db, client_id, subscription_id))


@router.post("/monitoring/threshold-rules", response_model=RulesWorkspace)
async def create_rule(payload: RuleWrite, request: Request, subscription_id: UUID | None = None,
                      client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    payload = validate_rule(payload, selected)
    count = await db.scalar(select(func.count()).select_from(MonitoringThresholdRule).where(
        MonitoringThresholdRule.client_id == client_id, MonitoringThresholdRule.subscription_id == selected,
    ))
    if count >= MAX_RULES:
        raise HTTPException(409, f"A subscription can have at most {MAX_RULES} threshold rules")
    rule = MonitoringThresholdRule(client_id=client_id, subscription_id=selected, **payload.model_dump())
    db.add(rule)
    await db.flush()
    audit(db, "create_monitoring_threshold_rule", request.state.account, client_id, str(rule.id))
    await db.commit()
    return await rules_workspace(db, client_id, selected)


@router.put("/monitoring/threshold-rules/{rule_id}", response_model=RulesWorkspace)
async def update_rule(rule_id: UUID, payload: RuleWrite, request: Request, subscription_id: UUID | None = None,
                      client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    payload = validate_rule(payload, selected)
    rule = await db.scalar(select(MonitoringThresholdRule).where(
        MonitoringThresholdRule.id == rule_id, MonitoringThresholdRule.client_id == client_id,
        MonitoringThresholdRule.subscription_id == selected,
    ).with_for_update())
    if rule is None:
        raise HTTPException(404, "Threshold rule not found")
    for key, value in payload.model_dump().items():
        setattr(rule, key, value)
    rule.updated_at = datetime.now(timezone.utc)
    audit(db, "update_monitoring_threshold_rule", request.state.account, client_id, str(rule.id))
    await db.commit()
    return await rules_workspace(db, client_id, selected)


@router.delete("/monitoring/threshold-rules/{rule_id}", response_model=RulesWorkspace)
async def delete_rule(rule_id: UUID, request: Request, subscription_id: UUID | None = None,
                      client_id: UUID = Depends(client_admin), db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    rule = await db.scalar(select(MonitoringThresholdRule).where(
        MonitoringThresholdRule.id == rule_id, MonitoringThresholdRule.client_id == client_id,
        MonitoringThresholdRule.subscription_id == selected,
    ))
    if rule is None:
        raise HTTPException(404, "Threshold rule not found")
    await db.delete(rule)
    audit(db, "delete_monitoring_threshold_rule", request.state.account, client_id, str(rule_id))
    await db.commit()
    return await rules_workspace(db, client_id, selected)


@router.post("/monitoring/evaluate")
async def evaluate_now(request: Request, subscription_id: UUID | None = None,
                       client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    require_editor(request)
    selected = await selected_subscription(db, client_id, subscription_id)
    audit(db, "evaluate_monitoring", request.state.account, client_id, str(selected))
    await db.commit()
    return await evaluate_subscription(db, client_id, selected, ("monitoring", "network", "utilization"))


# ---------------------------------------------------------------------------
# Read models
# ---------------------------------------------------------------------------

@router.get("/monitoring/overview")
async def overview(subscription_id: UUID | None = None, resource_type: str | None = Query(default=None, max_length=200),
                   region: str | None = Query(default=None, max_length=80),
                   environment: str | None = Query(default=None, max_length=60),
                   client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    context = await load_context(db, client_id, selected)
    now = datetime.now(timezone.utc)
    inventory = context.inventory.resources if context.inventory else []
    monitoring = context.resources("monitoring")

    def keep(resource):
        rid = str(resource.get("id", "")).casefold()
        return ((not resource_type or str(resource.get("type", "")).casefold() == resource_type.casefold())
                and (not region or str(resource.get("location", "")).casefold() == region.casefold())
                and (not environment or (context.environments.get(rid) or "").casefold() == environment.casefold()))

    filtered = [item for item in monitoring if keep(item)]
    alerts = (await db.scalars(select(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == selected,
        MonitoringAlert.status.in_(ACTIVE),
    ).order_by(MonitoringAlert.last_detected_at.desc()).limit(2000))).all()
    by_resource: dict[str, list] = {}
    for alert in alerts:
        if alert.resource_id:
            by_resource.setdefault(alert.resource_id.casefold(), []).append(alert)
    incidents = (await db.execute(select(AzureHealthAcknowledgement.resource_id, func.count()).join(
        AzureHealthIncident, (AzureHealthIncident.client_id == AzureHealthAcknowledgement.client_id)
        & (AzureHealthIncident.subscription_id == AzureHealthAcknowledgement.subscription_id)
        & (AzureHealthIncident.evidence_id == AzureHealthAcknowledgement.evidence_id),
    ).where(AzureHealthIncident.client_id == client_id, AzureHealthIncident.subscription_id == selected,
            AzureHealthIncident.status != "resolved").group_by(AzureHealthAcknowledgement.resource_id))).all()
    incidents_by_resource = {str(rid).casefold(): count for rid, count in incidents}
    health_counts = {"available": 0, "degraded": 0, "unavailable": 0, "unknown": 0}
    rows = []
    for resource in filtered:
        rid = str(resource.get("id", ""))
        health = resource.get("health") if resource.get("health_status") == "synced" else None
        health_counts[health if health in health_counts else "unknown"] += 1
        latest = None
        for series in resource.get("metrics") or []:
            samples = engine.numeric_points(series.get("points"))
            if samples:
                latest = max(latest, samples[-1][0]) if latest else samples[-1][0]
        resource_alerts = sorted(by_resource.get(rid.casefold(), []),
                                 key=lambda item: engine.SEVERITY_RANK.get(item.severity, 0), reverse=True)
        action = (resource_alerts[0].recommendation or {}).get("immediate_action") if resource_alerts else (
            "Review Resource health in the Azure portal." if health in {"degraded", "unavailable"} else
            "Confirm telemetry collection; missing data is not treated as healthy." if health is None else None)
        rows.append({
            "id": rid, "name": engine.resource_label(resource), "type": resource.get("type"),
            "location": resource.get("location"), "environment": context.environments.get(rid.casefold()),
            "health": health or "unknown", "health_status": resource.get("health_status"),
            "metrics_status": resource.get("metrics_status"), "last_metric_at": latest.isoformat() if latest else None,
            "alert_count": len(resource_alerts), "top_severity": resource_alerts[0].severity if resource_alerts else None,
            "open_incidents": incidents_by_resource.get(rid.casefold(), 0), "recommended_action": action,
            "critical": rid.casefold() in context.critical_ids,
        })
    rows.sort(key=lambda row: (-engine.SEVERITY_RANK.get(row["top_severity"] or "", -1),
                               {"unavailable": 0, "degraded": 1, "unknown": 2}.get(row["health"], 3), row["name"]))
    severity_counts = {name: 0 for name in engine.SEVERITIES}
    for alert in alerts:
        severity_counts[alert.severity] = severity_counts.get(alert.severity, 0) + 1
    predictions = engine.capacity_predictions(
        context.resources("utilization"), context.rules, context.settings["use_default_thresholds"],
        context.settings["prediction_horizon_days"], context.settings["prediction_min_days"], now.date(),
    )
    unused = [item for item in unused_records(context, context.settings["unused_period_days"])
              if item["classification"] != "insufficient_data"]
    collection = [{"kind": row["kind"], "status": row["status"], "last_success_at": row["last_success_at"]}
                  for row in observation_rows(context)]
    with_metrics = sum(1 for item in filtered if item.get("metrics"))
    return {
        "subscription_id": selected,
        "totals": {
            "inventory_resources": len(inventory), "monitored_resources": len(filtered),
            "excluded_resources": len(context.excluded_ids), **health_counts,
            "resources_with_critical_alerts": len({alert.resource_id for alert in alerts
                                                   if alert.severity in {"critical", "high"} and alert.resource_id}),
            "predicted_risks": sum(1 for item in predictions if item.get("status") in {"at_risk", "threshold_exceeded"}),
            "unused_resources": len(unused),
            "network_anomalies": sum(1 for alert in alerts if alert.category in {
                "network_traffic_anomaly", "unusual_outbound_traffic", "suspicious_ip", "network_exposure"}),
            "active_alerts": len(alerts), "active_incidents": sum(incidents_by_resource.values()),
            "collection_failures": sum(1 for row in collection if row["status"] not in {"synced"}),
            "monitoring_coverage_percent": round(with_metrics / len(filtered) * 100) if filtered else 0,
        },
        "alert_severity": severity_counts,
        "collection": collection,
        "resources": rows[:300],
        "facets": {
            "types": sorted({str(item.get("type")) for item in monitoring if item.get("type")}),
            "regions": sorted({str(item.get("location")) for item in monitoring if item.get("location")}),
            "environments": sorted({value for value in context.environments.values() if value}),
        },
        "generated_at": now,
    }


@router.get("/monitoring/anomalies")
async def anomalies(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                    db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    context = await load_context(db, client_id, selected)
    rows = engine.detect_anomalies(context.resources("monitoring"), context.settings["anomaly_sensitivity"],
                                   context.critical_ids)
    snapshot = context.observations.get("monitoring")
    return {
        "enabled": context.settings["anomaly_enabled"], "sensitivity": context.settings["anomaly_sensitivity"],
        "anomalies": [row for row in rows if row["status"] == "anomaly"],
        "insufficient_baseline": [row for row in rows if row["status"] != "anomaly"][:100],
        "collected_at": snapshot.last_success_at if snapshot else None,
        "method": ("Each metric's latest hourly sample is compared with the mean and standard deviation of the "
                   "earlier samples in the last 24 hours for the same resource. At least 8 samples are required."),
        "note": engine.ANOMALY_NOTE,
    }


@router.get("/monitoring/capacity")
async def capacity(subscription_id: UUID | None = None, horizon: int | None = Query(default=None, ge=1, le=30),
                   client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    if horizon is not None and horizon not in {1, 3, 7, 14, 30}:
        raise HTTPException(422, "Prediction horizon must be 1, 3, 7, 14 or 30 days")
    selected = await selected_subscription(db, client_id, subscription_id)
    context = await load_context(db, client_id, selected)
    snapshot = context.observations.get("utilization")
    horizon_days = horizon or context.settings["prediction_horizon_days"]
    predictions = engine.capacity_predictions(
        context.resources("utilization"), context.rules, context.settings["use_default_thresholds"], horizon_days,
        context.settings["prediction_min_days"], datetime.now(timezone.utc).date(),
    )
    return {
        "status": snapshot.status if snapshot else "not_synced",
        "last_success_at": snapshot.last_success_at if snapshot else None,
        "limitations": snapshot.limitations if snapshot else [],
        "horizon_days": horizon_days, "min_days": context.settings["prediction_min_days"],
        "predictions": predictions,
    }


@router.get("/monitoring/unused")
async def unused(subscription_id: UUID | None = None, period: int | None = Query(default=None, ge=30, le=90),
                 client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    if period is not None and period not in {30, 60, 90}:
        raise HTTPException(422, "Assessment period must be 30, 60 or 90 days")
    selected = await selected_subscription(db, client_id, subscription_id)
    context = await load_context(db, client_id, selected)
    snapshot = context.observations.get("utilization")
    period_days = period or context.settings["unused_period_days"]
    records = unused_records(context, period_days)
    reviews = {row.resource_key: row for row in (await db.scalars(select(MonitoringUnusedReview).where(
        MonitoringUnusedReview.client_id == client_id, MonitoringUnusedReview.subscription_id == selected,
    ).limit(5000))).all()}
    for record in records:
        review = reviews.get(record["resource_key"])
        record["review"] = {"status": review.status, "note": review.note, "updated_at": review.updated_at} \
            if review else {"status": "open", "note": None, "updated_at": None}
    counts = {}
    for record in records:
        counts[record["classification"]] = counts.get(record["classification"], 0) + 1
    currency = snapshot.payload.get("cost_currency") if snapshot and snapshot.payload else None
    return {
        "status": snapshot.status if snapshot else "not_synced",
        "last_success_at": snapshot.last_success_at if snapshot else None,
        "limitations": snapshot.limitations if snapshot else [],
        "period_days": period_days, "counts": counts, "records": records,
        "cost_status": snapshot.payload.get("cost_status") if snapshot and snapshot.payload else "unavailable",
        "cost_currency": currency,
        "potential_monthly_savings": round(sum(item["potential_monthly_savings"] or 0 for item in records), 2),
        "safety": ["MonitorAI never stops, deallocates or deletes resources.",
                   "Missing metrics are classified as Insufficient Data, never as zero utilization.",
                   "Validate disaster-recovery, standby and scheduled workloads before any cost-saving action."],
    }


class UnusedReviewWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    resource_id: str = Field(min_length=3, max_length=2048)
    status: Literal["open", "keep", "planned_action", "dismissed"]
    note: str | None = Field(default=None, max_length=2000)


@router.put("/monitoring/unused/{resource_key}/review")
async def review_unused(resource_key: str, payload: UnusedReviewWrite, request: Request,
                        subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                        db: AsyncSession = Depends(get_db)):
    require_editor(request)
    selected = await selected_subscription(db, client_id, subscription_id)
    if engine.stable_key(payload.resource_id) != resource_key or \
            not payload.resource_id.casefold().startswith(f"/subscriptions/{selected}/"):
        raise HTTPException(422, "The resource does not match this review")
    values = {"resource_id": payload.resource_id, "status": payload.status, "note": payload.note,
              "actor_id": request.state.account.id, "updated_at": datetime.now(timezone.utc)}
    await db.execute(insert(MonitoringUnusedReview).values(
        client_id=client_id, subscription_id=selected, resource_key=resource_key, **values,
    ).on_conflict_do_update(index_elements=[MonitoringUnusedReview.client_id, MonitoringUnusedReview.subscription_id,
                                            MonitoringUnusedReview.resource_key], set_=values))
    audit(db, f"review_unused_resource:{payload.status}", request.state.account, client_id, resource_key)
    await db.commit()
    return {"resource_key": resource_key, "status": payload.status, "note": payload.note,
            "updated_at": values["updated_at"]}


@router.get("/monitoring/collection-health")
async def collection_health(request: Request, subscription_id: UUID | None = None,
                            client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    from .observation_worker import WORKER_STATS
    selected = await selected_subscription(db, client_id, subscription_id)
    context = await load_context(db, client_id, selected)
    now = datetime.now(timezone.utc)
    since = now - timedelta(hours=24)
    failures = dict((await db.execute(select(AuditEvent.action, func.count()).where(
        AuditEvent.client_id == client_id, AuditEvent.target == str(selected), AuditEvent.outcome == "failed",
        AuditEvent.action.in_([f"refresh_azure_{kind}" for kind in OBSERVATION_KINDS]), AuditEvent.occurred_at >= since,
    ).group_by(AuditEvent.action))).all())
    schedule = context.schedule
    kinds = []
    for kind in OBSERVATION_KINDS:
        row = context.observations.get(kind)
        stats = COLLECTION_STATS.get((client_id, selected, kind), {})
        stale = bool(row and row.last_success_at and now - row.last_success_at > timedelta(hours=24))
        kinds.append({
            "kind": kind, "status": row.status if row else "not_synced",
            "last_attempt_at": row.last_attempt_at if row else None,
            "last_success_at": row.last_success_at if row else None, "stale": stale,
            "failed_last_24h": failures.get(f"refresh_azure_{kind}", 0),
            "last_duration_seconds": stats.get("duration_seconds"),
            "limitations": (row.limitations or [])[:10] if row else [],
            "issue": engine.FAILURE_TEXT.get(row.status) if row else None,
        })
    coverage = engine.telemetry_coverage(context.resources("monitoring"), now)
    # Whole-database size spans every client, so only platform administrators see it.
    database_bytes = (await db.scalar(text("SELECT pg_database_size(current_database())"))
                      if request.state.account.is_platform_admin else None)
    alert_rows = await db.scalar(select(func.count()).select_from(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id))
    rss = None
    try:
        import resource as process_resource
        rss = process_resource.getrusage(process_resource.RUSAGE_SELF).ru_maxrss * 1024
    except (ImportError, AttributeError):
        pass
    return {
        "subscription_id": selected,
        "schedule": {"enabled": bool(schedule and schedule.enabled),
                     "interval_minutes": schedule.interval_minutes if schedule else None,
                     "next_run_at": schedule.next_run_at if schedule and schedule.enabled else None,
                     "include_security": bool(schedule and schedule.include_security)},
        "kinds": kinds,
        "missing_telemetry": coverage["resources"],
        "excluded_resources": sorted(context.excluded_ids),
        "worker": {**WORKER_STATS, "enabled": os.getenv("MONITORAI_OBSERVATION_WORKER", "1") == "1",
                   "concurrency": 1, "poll_seconds": 10},
        "platform": {"database_bytes": database_bytes, "process_max_rss_bytes": rss, "client_alert_rows": alert_rows},
        "required_permissions": [
            "Reader and Monitoring Reader on the subscription (inventory, metrics, Resource Health, network).",
            "Log Analytics Reader on workspaces that receive Application Gateway, WAF, Firewall, App Service or flow logs.",
            "Cost Management Reader for unused-resource cost and savings estimates.",
            "Microsoft Graph application permissions IdentityRiskyUser.Read.All, IdentityRiskEvent.Read.All and "
            "SecurityAlert.Read.All for identity and email signals.",
            "No write permissions are required or used.",
        ],
    }


@router.get("/network/exposure")
async def exposure(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                   db: AsyncSession = Depends(get_db)):
    selected = await selected_subscription(db, client_id, subscription_id)
    snapshot = await db.get(AzureObservation, (client_id, selected, "network"))
    if snapshot is None or not snapshot.payload:
        return {"status": snapshot.status if snapshot else "not_synced", "findings": [], "counts": {},
                "public_endpoints": []}
    findings = engine.exposure_findings(snapshot.payload.get("resources", []), snapshot.payload.get("links", []))
    counts = {}
    for finding in findings:
        counts[finding["severity"]] = counts.get(finding["severity"], 0) + 1
    return {
        "status": snapshot.status, "last_success_at": snapshot.last_success_at, "findings": findings, "counts": counts,
        "public_endpoints": [item for item in findings if item["code"] in {"public_endpoint", "app_public_access"}],
        "note": "Findings describe configured intent from Azure Resource Manager. They do not verify reachability or "
                "traffic flow; use Network Watcher connection troubleshoot or IP flow verify to confirm.",
        "traffic_sources": VISIBILITY,
    }

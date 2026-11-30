"""Provider-independent detection logic for Infrastructure Monitoring & Network Intelligence.

Everything in this module is a pure function over saved evidence so it can be tested
without Azure. Provider adapters (telemetry, network, utilization, traffic) produce the
evidence; this module turns it into thresholds, anomalies, predictions, unused-resource
classifications, exposure findings, alert signals and recommendations.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from statistics import median

SEVERITIES = ("informational", "low", "medium", "high", "critical")
SEVERITY_RANK = {name: rank for rank, name in enumerate(SEVERITIES)}
CATEGORIES = (
    "resource_health", "cpu_risk", "memory_risk", "disk_capacity", "database_capacity",
    "application_performance", "service_availability", "network_traffic_anomaly", "network_exposure",
    "suspicious_ip", "unusual_outbound_traffic", "predictive_resource_risk", "unused_resource",
    "monitoring_failure", "identity_signal", "email_security_signal",
)
PORTAL = "https://portal.azure.com/#resource"
ANOMALY_NOTE = ("Operational anomaly only. It is not classified as a security threat unless correlated "
                "security evidence supports that conclusion.")

# Initial defaults from the requirements. They are configurable per subscription:
# rules override them and `use_default_thresholds` disables them entirely.
DEFAULT_THRESHOLDS = {
    ("microsoft.compute/virtualmachines", "Percentage CPU", "average"): ("above", 75.0, 90.0),
    ("microsoft.web/serverfarms", "CpuPercentage", "average"): ("above", 75.0, 90.0),
    ("microsoft.web/serverfarms", "MemoryPercentage", "average"): ("above", 80.0, 90.0),
    ("microsoft.sql/servers/databases", "cpu_percent", "average"): ("above", 75.0, 90.0),
    ("microsoft.sql/servers/databases", "storage_percent", "average"): ("above", 80.0, 90.0),
    ("microsoft.sql/servers/databases", "dtu_consumption_percent", "average"): ("above", 75.0, 90.0),
    ("microsoft.dbforpostgresql/flexibleservers", "cpu_percent", "average"): ("above", 75.0, 90.0),
    ("microsoft.dbforpostgresql/flexibleservers", "memory_percent", "average"): ("above", 80.0, 90.0),
    ("microsoft.dbforpostgresql/flexibleservers", "storage_percent", "average"): ("above", 80.0, 90.0),
    ("microsoft.dbformysql/flexibleservers", "cpu_percent", "average"): ("above", 75.0, 90.0),
    ("microsoft.dbformysql/flexibleservers", "memory_percent", "average"): ("above", 80.0, 90.0),
    ("microsoft.dbformysql/flexibleservers", "storage_percent", "average"): ("above", 80.0, 90.0),
    ("microsoft.web/sites", "Http5xx", "total"): ("above", 20.0, 100.0),
    ("microsoft.web/sites", "HttpResponseTime", "average"): ("above", 2.0, 5.0),
    ("microsoft.network/azurefirewalls", "SNATPortUtilization", "average"): ("above", 70.0, 90.0),
    ("microsoft.storage/storageaccounts", "Availability", "average"): ("below", 99.9, 99.0),
}
DEFAULT_CONSECUTIVE_SAMPLES = 2

METRIC_CATEGORY = {
    "percentage cpu": "cpu_risk", "cpupercentage": "cpu_risk", "usagenanocores": "cpu_risk",
    "memorypercentage": "memory_risk", "memory_percent": "memory_risk", "available memory bytes": "memory_risk",
    "workingsetbytes": "memory_risk",
    "storage_percent": "database_capacity", "dtu_consumption_percent": "database_capacity",
    "log_write_percent": "database_capacity", "physical_data_read_percent": "database_capacity",
    "active_connections": "database_capacity", "connection_failed": "database_capacity",
    "connections_failed": "database_capacity", "aborted_connections": "database_capacity",
    "usedcapacity": "disk_capacity",
    "requests": "application_performance", "http5xx": "application_performance", "http4xx": "application_performance",
    "httpresponsetime": "application_performance", "failedrequests": "application_performance",
    "successe2elatency": "application_performance",
    "availability": "service_availability", "vmavailabilitymetric": "service_availability",
    "network in total": "network_traffic_anomaly", "network out total": "unusual_outbound_traffic",
    "ingress": "network_traffic_anomaly", "egress": "unusual_outbound_traffic", "bytecount": "network_traffic_anomaly",
    "throughput": "network_traffic_anomaly", "snatportutilization": "network_traffic_anomaly",
}
DATABASE_TYPES = {
    "microsoft.sql/servers/databases", "microsoft.dbforpostgresql/flexibleservers", "microsoft.dbformysql/flexibleservers",
}
DECREASE_METRICS = {"availability", "vmavailabilitymetric", "available memory bytes"}
PERCENT_UNITS = {"percent"}
ANOMALY_PATTERNS = {
    "cpu_risk": "Sudden CPU increase",
    "memory_risk": "Sudden memory increase",
    "network_traffic_anomaly": "Unexpected network ingress increase",
    "unusual_outbound_traffic": "Unexpected network egress increase",
    "application_performance": "Unexpected application request or error increase",
    "database_capacity": "Unusual database utilization or connection growth",
    "disk_capacity": "Unusual storage growth",
    "service_availability": "Sudden service availability degradation",
}


@dataclass
class Signal:
    """A detection result before it is published to the shared alert lifecycle."""

    key_parts: tuple
    category: str
    severity: str
    method: str
    source: str
    title: str
    summary: str
    resource_id: str | None = None
    resource_name: str | None = None
    evidence: dict = field(default_factory=dict)
    recommendation: dict = field(default_factory=dict)

    @property
    def dedup_key(self) -> str:
        return signal_key(self.category, *self.key_parts)


def signal_key(category: str, *key_parts) -> str:
    parts = [category, *[str(part).casefold() for part in key_parts]]
    return sha256(json.dumps(parts).encode()).hexdigest()


def stable_key(*parts) -> str:
    return sha256(json.dumps([str(part).casefold() for part in parts]).encode()).hexdigest()


def max_severity(*values: str) -> str:
    return max(values, key=lambda value: SEVERITY_RANK.get(value, 0))


def raise_severity(severity: str, steps: int = 1) -> str:
    return SEVERITIES[min(len(SEVERITIES) - 1, SEVERITY_RANK.get(severity, 0) + steps)]


def resource_type(resource: dict) -> str:
    return str(resource.get("type") or "").casefold()


def resource_label(resource: dict) -> str:
    return str(resource.get("name") or str(resource.get("id", "")).rsplit("/", 1)[-1] or "Unknown resource")[:300]


def environment_of(tags) -> str | None:
    if not isinstance(tags, dict):
        return None
    for key, value in tags.items():
        if str(key).casefold() in {"environment", "env", "stage"} and isinstance(value, str) and value.strip():
            return value.strip()[:60]
    return None


def is_production(environment: str | None) -> bool:
    return bool(environment) and environment.casefold() in {"prod", "production", "prd", "live"}


def metric_category(resource: dict, metric: str) -> str:
    name = metric.casefold()
    category = METRIC_CATEGORY.get(name, "application_performance")
    if category == "cpu_risk" and resource_type(resource) in DATABASE_TYPES:
        return "database_capacity"
    return category


def portal_link(resource_id: str | None) -> str | None:
    return f"{PORTAL}{resource_id}/overview" if resource_id else None


def parse_time(value) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment.astimezone(timezone.utc) if moment.tzinfo else None


def numeric_points(points) -> list[tuple[datetime, float]]:
    """Return sorted, de-duplicated, finite samples. Missing values are never converted to zero."""
    samples = {}
    for point in points if isinstance(points, list) else []:
        if not isinstance(point, dict):
            continue
        value = point.get("value")
        moment = parse_time(point.get("timestamp"))
        if moment is None or type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e30:
            continue
        samples.setdefault(moment, float(value))
    return sorted(samples.items())


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

def recommendation(category: str, resource: dict | None, *, problem: str, evidence: list[str],
                   confidence: str = "medium", likely_cause: str | None = None) -> dict:
    """Build specific, evidence-grounded guidance. It never claims an action has been taken."""
    resource = resource or {}
    resource_id = resource.get("id")
    name = resource_label(resource) if resource else "the affected resource"
    kind = resource_type(resource)
    portal = portal_link(resource_id)
    guides = {
        "cpu_risk": (
            f"Confirm whether the CPU increase on {name} matches expected load before changing capacity.",
            ["Open Monitoring > Metrics and compare CPU with request and network volume for the same period.",
             "Review recent deployments or configuration changes in the Activity log.",
             "Identify the processes or application endpoints consuming CPU."],
            "If the load is legitimate and sustained, plan scale-out or right-sizing through the approved change process.",
            ["CPU returns below the warning threshold for several consecutive samples.",
             "Application response time and error rate remain normal."],
        ),
        "memory_risk": (
            f"Review memory pressure on {name} and check for recent restarts.",
            ["Review guest OS or platform memory metrics (guest metrics require Azure Monitor Agent).",
             "Inspect process or container memory usage and configured memory limits.",
             "Check for memory-leak indicators such as steadily increasing memory without matching load."],
            "Fix the leaking component or increase memory capacity after validating the workload requirement.",
            ["Memory stabilizes below the warning threshold.", "No out-of-memory restarts are reported."],
        ),
        "disk_capacity": (
            f"Review storage growth on {name}.",
            ["Review the capacity growth trend over the last 30 days.",
             "Identify high-volume containers, shares or paths where telemetry permits.",
             "Check retention and lifecycle management settings."],
            "Apply lifecycle or retention policies, or plan additional capacity through the approved change process.",
            ["Growth rate decreases or projected time to threshold extends beyond the prediction horizon."],
        ),
        "database_capacity": (
            f"Review database utilization on {name}.",
            ["Open Query Performance Insight or Intelligent Performance to identify the most expensive queries.",
             "Compare DTU/vCore, storage and connection metrics for the same period.",
             "Check for blocking, long-running transactions or connection leaks."],
            "Tune the identified queries or indexes, or scale the database tier after validating the workload.",
            ["Database CPU, storage and connection metrics return below their warning thresholds."],
        ),
        "application_performance": (
            f"Investigate application behaviour on {name}.",
            ["Review HTTP 5xx and response-time metrics alongside request volume.",
             "Query App Service HTTP logs or Application Insights failures for the affected period.",
             "Check recent deployments, slot swaps and dependency availability."],
            "Roll back or fix the faulty release or dependency; scale out only if the cause is legitimate load.",
            ["Error rate and response time return to their baseline."],
        ),
        "service_availability": (
            f"Confirm the availability of {name}.",
            ["Open Resource health for the resource and check Azure Service Health for platform incidents.",
             "Review the Activity log for stop, restart, or configuration operations.",
             "Test the service endpoint from a trusted location."],
            "Follow the Resource health recommended steps; open an Azure support case for platform-side issues.",
            ["Resource health reports Available and availability metrics return to normal."],
        ),
        "resource_health": (
            f"Investigate the Azure Resource Health state reported for {name}.",
            ["Open Resource health and review the reported reason and recommended actions.",
             "Check Azure Service Health for regional or service incidents.",
             "Review recent operations in the Activity log."],
            "Resolve the reported cause (restart, redeploy, or wait for platform recovery) through the approved process.",
            ["Resource health returns to Available in the next collection."],
        ),
        "network_traffic_anomaly": (
            f"Determine whether the traffic change on {name} is expected.",
            ["Identify source IPs and destination endpoints using Traffic Analysis where logs are configured.",
             "Review WAF and firewall events for the same window.",
             "Compare application error rates, CPU and memory for the same window."],
            "Contain only after investigation: apply rate limiting or WAF rules at the correct layer through approval.",
            ["Traffic returns to its baseline and no related WAF or firewall alerts remain open."],
        ),
        "unusual_outbound_traffic": (
            f"Identify the destinations of the outbound traffic from {name}.",
            ["Identify destination IPs and ports from firewall or flow logs.",
             "Check whether backups, replication or integrations explain the traffic.",
             "Escalate suspicious outbound activity to Dedicated Core for security correlation."],
            "Restrict unexpected egress paths with firewall or NSG rules after approval.",
            ["Outbound volume returns to baseline and destinations are confirmed as expected."],
        ),
        "network_exposure": (
            f"Review the network exposure of {name}.",
            ["Confirm the business need for the exposed port, address or endpoint.",
             "Check whether access can be limited to known source ranges, Bastion, VPN or Private Link.",
             "Review effective security rules with Network Watcher IP flow verify."],
            "Restrict the rule or remove the public endpoint through the approved change process.",
            ["The configuration no longer appears in the next network collection.",
             "Network Watcher IP flow verify confirms the intended access."],
        ),
        "suspicious_ip": (
            "Validate the ownership and purpose of the source IP before taking any blocking action.",
            ["Check whether the IP belongs to a trusted integration, corporate NAT/VPN, or monitoring service.",
             "Review WAF and firewall events and the endpoints the IP accessed.",
             "Check related identity evidence in Dedicated Core."],
            "If investigation confirms abuse, request a block at the correct layer (WAF for HTTP, Firewall/NSG for network).",
            ["No further activity from the IP after the approved control is applied."],
        ),
        "predictive_resource_risk": (
            f"Plan capacity for {name} before the projected threshold is reached.",
            ["Review the trend and assumptions shown with the prediction.",
             "Confirm whether expected business events explain the growth."],
            "Schedule right-sizing, scaling or cleanup through the approved change process.",
            ["The prediction recalculates with a later or no threshold crossing."],
        ),
        "unused_resource": (
            f"Validate whether {name} is still required before any cost-saving action.",
            ["Confirm ownership using tags and the resource group owner.",
             "Check disaster recovery, standby and scheduled workload requirements.",
             "Review dependencies before deallocating or deleting."],
            "After manual validation and approval, deallocate, downsize or delete the resource.",
            ["Cost Management shows reduced charges in the following billing period."],
        ),
        "monitoring_failure": (
            "Restore monitoring collection. This is a monitoring failure, not a resource failure.",
            ["Check that the Azure connection credentials are valid and not expired.",
             "Confirm the service principal has Reader and Monitoring Reader on the subscription.",
             "Review the collection health page for the failed stage."],
            "Renew credentials or grant the missing read-only role; then refresh collection.",
            ["The next collection completes successfully."],
        ),
    }
    immediate, investigation, remediation, verification = guides.get(category, guides["resource_health"])
    navigation = "Open the Azure portal link, then use the resource menu"
    if category in {"cpu_risk", "memory_risk", "application_performance", "network_traffic_anomaly",
                    "unusual_outbound_traffic", "disk_capacity", "database_capacity", "predictive_resource_risk"}:
        navigation += " > Monitoring > Metrics to inspect the metric over the same window."
    elif category in {"resource_health", "service_availability"}:
        navigation += " > Help > Resource health."
    elif category == "network_exposure":
        navigation += (" > Settings > Inbound security rules" if kind == "microsoft.network/networksecuritygroups"
                       else " > Settings > Networking.")
    else:
        navigation += "."
    return {
        "problem": problem[:600],
        "evidence": [item[:400] for item in evidence[:8]],
        "likely_cause": likely_cause,
        "confidence": confidence,
        "immediate_action": immediate,
        "investigation": investigation,
        "remediation": remediation,
        "portal_link": portal,
        "portal_navigation": navigation if portal else None,
        "verification": verification,
        "rollback": "Revert the approved change using the recorded before-state if the verification fails.",
        "automated_action": False,
    }


# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------

@dataclass
class ThresholdRule:
    scope_type: str  # resource_type | resource | default | legacy
    scope_value: str
    metric: str
    aggregation: str
    direction: str
    warning: float | None
    critical: float
    consecutive_samples: int = DEFAULT_CONSECUTIVE_SAMPLES
    enabled: bool = True
    rule_id: str | None = None


def effective_rule(resource: dict, metric: str, aggregation: str, rules: list[ThresholdRule],
                   use_defaults: bool) -> ThresholdRule | None:
    """Resource rules override legacy and resource-type rules, which override built-in defaults."""
    rid = str(resource.get("id", "")).casefold()
    kind = resource_type(resource)
    candidates = [rule for rule in rules if rule.metric == metric and rule.aggregation == aggregation]
    for scope, value in (("resource", rid), ("legacy", rid), ("resource_type", kind)):
        for rule in candidates:
            if rule.scope_type == scope and rule.scope_value.casefold() == value:
                return rule if rule.enabled else None
    if use_defaults and (kind, metric, aggregation) in DEFAULT_THRESHOLDS:
        direction, warning, critical = DEFAULT_THRESHOLDS[(kind, metric, aggregation)]
        return ThresholdRule("default", kind, metric, aggregation, direction, warning, critical)
    return None


def sustained_breach(samples: list[tuple[datetime, float]], limit: float, direction: str, required: int):
    """Count consecutive hourly breaches ending at the latest sample (gaps break the streak)."""
    if not samples:
        return "missing_sample", 0
    by_time = dict(samples)
    latest = samples[-1][0]
    streak = 0
    for index in range(required):
        value = by_time.get(latest - timedelta(hours=index))
        if value is None:
            return ("insufficient_samples" if streak else "within"), streak
        breached = value > limit if direction == "above" else value < limit
        if not breached:
            return ("pending" if streak else "within"), streak
        streak += 1
    return "breached", streak


def evaluate_rules(resources: list[dict], rules: list[ThresholdRule], use_defaults: bool, now: datetime,
                   critical_ids: set[str], environments: dict[str, str | None]) -> tuple[list[dict], list[Signal]]:
    evaluations, signals = [], []
    for resource in resources:
        rid = resource.get("id")
        if not isinstance(rid, str):
            continue
        critical_resource = rid.casefold() in critical_ids
        environment = environments.get(rid.casefold())
        for series in resource.get("metrics") or []:
            metric, aggregation = series.get("name"), series.get("aggregation")
            if not isinstance(metric, str) or not isinstance(aggregation, str):
                continue
            rule = effective_rule(resource, metric, aggregation, rules, use_defaults)
            if rule is None:
                continue
            samples = numeric_points(series.get("points"))
            level, streak, limit = None, 0, None
            status, streak = sustained_breach(samples, rule.critical, rule.direction, rule.consecutive_samples)
            if status == "breached":
                level, limit = "critical", rule.critical
            elif rule.warning is not None:
                warning_status, warning_streak = sustained_breach(samples, rule.warning, rule.direction,
                                                                  rule.consecutive_samples)
                if warning_status == "breached":
                    level, limit, status, streak = "warning", rule.warning, warning_status, warning_streak
            latest_at, latest = samples[-1] if samples else (None, None)
            stale = latest_at is not None and now - latest_at > timedelta(hours=3)
            evaluations.append({
                "resource_id": rid, "resource_name": resource_label(resource), "metric": metric,
                "aggregation": aggregation, "unit": series.get("unit"), "direction": rule.direction,
                "warning": rule.warning, "critical": rule.critical, "consecutive_samples": rule.consecutive_samples,
                "rule_scope": rule.scope_type, "rule_id": rule.rule_id, "status": status, "level": level,
                "breach_streak": streak, "latest_value": latest,
                "latest_at": latest_at.isoformat() if latest_at else None, "stale": stale,
            })
            category = metric_category(resource, metric)
            if stale:
                # Old samples are missing evidence, not recovery: keep any open alert as it is.
                evaluations[-1]["hold_key"] = signal_key(category, rid, metric, aggregation)
                continue
            if level is None:
                continue
            severity = "high" if level == "critical" else "medium"
            if critical_resource or is_production(environment):
                severity = raise_severity(severity)
            unit = series.get("unit") or ""
            comparison = "above" if rule.direction == "above" else "below"
            problem = (f"{metric} on {resource_label(resource)} has been {comparison} the {level} threshold "
                       f"of {limit:g} {unit} for {streak} consecutive hourly samples (latest {latest:g} {unit}).")
            evidence = [f"Latest sample {latest:g} {unit} at {latest_at.isoformat()}",
                        f"Rule: {rule.scope_type} {comparison} {limit:g} for {rule.consecutive_samples} samples",
                        f"Source: Azure Monitor platform metric ({aggregation})"]
            signals.append(Signal(
                key_parts=(rid, metric, aggregation), category=category, severity=severity,
                method="static_threshold" if rule.consecutive_samples <= 1 else "sustained_threshold",
                source="azure_monitor", title=f"{metric} {level} threshold breached on {resource_label(resource)}"[:300],
                summary=problem, resource_id=rid, resource_name=resource_label(resource),
                evidence={"metric": metric, "aggregation": aggregation, "unit": unit, "latest_value": latest,
                          "latest_at": latest_at.isoformat(), "limit": limit, "level": level,
                          "consecutive_samples": streak, "environment": environment,
                          "critical_resource": critical_resource},
                recommendation=recommendation(category, resource, problem=problem, evidence=evidence,
                                              confidence="high"),
            ))
    return evaluations, signals


# ---------------------------------------------------------------------------
# Resource health and telemetry coverage
# ---------------------------------------------------------------------------

def health_signals(resources: list[dict], critical_ids: set[str], now: datetime) -> list[Signal]:
    signals = []
    for resource in resources:
        rid = resource.get("id")
        if not isinstance(rid, str):
            continue
        critical_resource = rid.casefold() in critical_ids
        health = resource.get("health")
        if resource.get("health_status") == "synced" and health in {"degraded", "unavailable"}:
            severity = "high" if health == "unavailable" else "medium"
            if critical_resource:
                severity = raise_severity(severity)
            problem = f"Azure Resource Health reports {resource_label(resource)} as {health}."
            signals.append(Signal(
                key_parts=(rid, "health"), category="resource_health", severity=severity,
                method="resource_health_event", source="azure_resource_health",
                title=f"{resource_label(resource)} is {health}", summary=problem, resource_id=rid,
                resource_name=resource_label(resource), evidence={"health": health, "provider_reported": True},
                recommendation=recommendation("resource_health", resource, problem=problem,
                                              evidence=[f"Azure Resource Health availabilityState: {health}"],
                                              confidence="high", likely_cause="Provider-reported health state"),
            ))
        if not critical_resource:
            continue
        # Only important resources raise missing-telemetry alerts; all gaps appear in Collection Health.
        latest = None
        for series in resource.get("metrics") or []:
            samples = numeric_points(series.get("points"))
            if samples:
                latest = max(latest, samples[-1][0]) if latest else samples[-1][0]
        missing = resource.get("metrics_status") in {"no_data", "permission_failure", "provider_error"}
        stale = latest is not None and now - latest > timedelta(hours=3)
        if missing or stale:
            problem = (f"{resource_label(resource)} stopped reporting platform metrics. Missing telemetry is not "
                       f"treated as healthy.")
            signals.append(Signal(
                key_parts=(rid, "telemetry"), category="resource_health", severity="medium",
                method="missing_telemetry", source="monitorai", title=f"Telemetry missing for {resource_label(resource)}",
                summary=problem, resource_id=rid, resource_name=resource_label(resource),
                evidence={"metrics_status": resource.get("metrics_status"),
                          "latest_sample_at": latest.isoformat() if latest else None},
                recommendation=recommendation("monitoring_failure", resource, problem=problem,
                                              evidence=[f"Metrics collection state: {resource.get('metrics_status')}"]),
            ))
    return signals


def telemetry_coverage(resources: list[dict], now: datetime) -> dict:
    """Summarize collection coverage and stale/missing telemetry per resource."""
    rows = []
    for resource in resources:
        latest = None
        for series in resource.get("metrics") or []:
            samples = numeric_points(series.get("points"))
            if samples:
                latest = max(latest, samples[-1][0]) if latest else samples[-1][0]
        missing = [f"{item.get('name')} ({item.get('aggregation')})" for item in resource.get("missing_metrics") or []
                   if isinstance(item, dict)]
        state = resource.get("metrics_status") or "unknown"
        stale = latest is not None and now - latest > timedelta(hours=3)
        if state in {"synced", "partial_failure"} and not stale and not missing:
            continue
        rows.append({
            "resource_id": resource.get("id"), "resource_name": resource_label(resource),
            "type": resource.get("type"), "metrics_status": state, "health_status": resource.get("health_status"),
            "latest_sample_at": latest.isoformat() if latest else None, "stale": stale,
            "missing_metrics": missing[:20],
            "dependency": guest_dependency(resource),
        })
    return {"resources": rows[:200]}


def guest_dependency(resource: dict) -> str | None:
    if resource_type(resource) == "microsoft.compute/virtualmachines":
        return ("Memory percentage and disk capacity require Azure Monitor Agent with a data collection rule "
                "(VM Insights). Platform metrics do not include guest memory or file-system usage.")
    return None


# ---------------------------------------------------------------------------
# Anomaly detection
# ---------------------------------------------------------------------------

def anomaly_floor(metric: str, unit: str | None, mean: float) -> float:
    if str(unit or "").casefold() in PERCENT_UNITS or metric.casefold().endswith("percent") or "percentage" in metric.casefold():
        return 10.0
    if str(unit or "").casefold() == "bytes":
        return max(abs(mean) * 0.5, 50 * 1024 * 1024)
    if str(unit or "").casefold() == "seconds":
        return max(abs(mean) * 0.5, 0.5)
    return max(abs(mean) * 0.5, 10.0)


def detect_anomalies(resources: list[dict], sensitivity: float = 3.0, critical_ids: set[str] | None = None,
                     limit: int = 300) -> list[dict]:
    """Compare the latest hourly sample with the resource-specific baseline from earlier samples."""
    critical_ids = critical_ids or set()
    results = []
    for resource in resources:
        rid = resource.get("id")
        if not isinstance(rid, str):
            continue
        for series in resource.get("metrics") or []:
            metric = series.get("name")
            if not isinstance(metric, str):
                continue
            samples = numeric_points(series.get("points"))
            base = {"resource_id": rid, "resource_name": resource_label(resource), "type": resource.get("type"),
                    "metric": metric, "aggregation": series.get("aggregation"), "unit": series.get("unit"),
                    "category": metric_category(resource, metric)}
            if len(samples) < 8:
                results.append({**base, "status": "insufficient_baseline", "sample_count": len(samples)})
                continue
            values = [value for _, value in samples]
            baseline = values[:-3]
            mean = sum(baseline) / len(baseline)
            deviation = math.sqrt(sum((value - mean) ** 2 for value in baseline) / len(baseline))
            sigma = max(deviation, abs(mean) * 0.05, 1e-9)
            latest = values[-1]
            z_score = (latest - mean) / sigma
            decrease_metric = metric.casefold() in DECREASE_METRICS
            directional = -z_score if decrease_metric else z_score
            floor = anomaly_floor(metric, series.get("unit"), mean)
            if directional < sensitivity - 1 or abs(latest - mean) < floor:
                continue
            duration = 0
            for value in reversed(values):
                score = (value - mean) / sigma
                if (-score if decrease_metric else score) >= sensitivity - 1:
                    duration += 1
                else:
                    break
            if directional >= sensitivity + 2 and duration >= 2 and len(baseline) >= 12:
                confidence = "high"
            elif directional >= sensitivity:
                confidence = "medium"
            else:
                confidence = "low"
            change = ((latest - mean) / abs(mean) * 100) if abs(mean) > 1e-9 else None
            method = "sustained_degradation" if duration >= 3 else "historical_baseline"
            pattern = ANOMALY_PATTERNS.get(base["category"], "Unusual metric behaviour")
            if decrease_metric:
                pattern = "Sudden service availability degradation"
            results.append({
                **base, "status": "anomaly", "pattern": pattern, "confidence": confidence, "method": method,
                "latest_value": latest, "latest_at": samples[-1][0].isoformat(),
                "baseline_mean": mean, "baseline_min": min(baseline), "baseline_max": max(baseline),
                "baseline_samples": len(baseline), "z_score": round(z_score, 2),
                "change_percent": round(change, 1) if change is not None else None,
                "duration_hours": duration, "critical_resource": rid.casefold() in critical_ids,
                "explanation": (
                    f"{metric} is {latest:g} {series.get('unit') or ''} versus a baseline average of {mean:g} "
                    f"(range {min(baseline):g}–{max(baseline):g}) from {len(baseline)} earlier hourly samples; "
                    f"the deviation has continued for {duration} hour(s)."
                ),
                "note": ANOMALY_NOTE,
            })
    order = {"high": 0, "medium": 1, "low": 2}
    results.sort(key=lambda row: (row["status"] != "anomaly", order.get(row.get("confidence"), 3)))
    return results[:limit]


def anomaly_signals(anomalies: list[dict], resources_by_id: dict[str, dict]) -> list[Signal]:
    signals, per_resource = [], {}
    for anomaly in anomalies:
        if anomaly.get("status") != "anomaly" or anomaly["confidence"] == "low":
            continue
        resource = resources_by_id.get(anomaly["resource_id"].casefold(), {"id": anomaly["resource_id"]})
        severity = "medium" if anomaly["confidence"] == "high" else "low"
        if anomaly.get("critical_resource"):
            severity = raise_severity(severity)
        evidence = [anomaly["explanation"], f"z-score {anomaly['z_score']}", anomaly["note"]]
        signals.append(Signal(
            key_parts=(anomaly["resource_id"], anomaly["metric"], "anomaly"), category=anomaly["category"],
            severity=severity, method=anomaly["method"], source="monitorai",
            title=f"{anomaly['pattern']}: {anomaly['metric']} on {anomaly['resource_name']}"[:300],
            summary=anomaly["explanation"], resource_id=anomaly["resource_id"], resource_name=anomaly["resource_name"],
            evidence={key: anomaly.get(key) for key in (
                "metric", "latest_value", "latest_at", "baseline_mean", "baseline_min", "baseline_max",
                "baseline_samples", "z_score", "change_percent", "duration_hours", "confidence", "unit")},
            recommendation=recommendation(anomaly["category"], resource, problem=anomaly["explanation"],
                                          evidence=evidence, confidence=anomaly["confidence"]),
        ))
        per_resource.setdefault(anomaly["resource_id"], []).append(anomaly)
    for rid, items in per_resource.items():
        categories = {item["category"] for item in items}
        if len(categories) < 2:
            continue
        resource = resources_by_id.get(rid.casefold(), {"id": rid})
        metrics = ", ".join(sorted({item["metric"] for item in items}))
        problem = (f"Several metrics changed together on {resource_label(resource)} ({metrics}). Correlated changes "
                   f"usually indicate one underlying cause such as a load surge, a faulty release or a dependency failure.")
        category = "network_traffic_anomaly" if categories & {"network_traffic_anomaly", "unusual_outbound_traffic"} \
            else "application_performance"
        signals.append(Signal(
            key_parts=(rid, "correlated"), category=category, severity="high" if len(categories) >= 3 else "medium",
            method="correlated_metric", source="monitorai",
            title=f"Correlated metric changes on {resource_label(resource)}"[:300], summary=problem,
            resource_id=rid, resource_name=resource_label(resource),
            evidence={"metrics": [item["metric"] for item in items], "categories": sorted(categories)},
            recommendation=recommendation(category, resource, problem=problem,
                                          evidence=[item["explanation"] for item in items], confidence="medium"),
        ))
    return signals


# ---------------------------------------------------------------------------
# Prediction (lightweight linear trend)
# ---------------------------------------------------------------------------

CAPACITY_TARGETS = {
    ("microsoft.compute/virtualmachines", "Percentage CPU", "average"): ("cpu_risk", 90.0),
    ("microsoft.web/serverfarms", "CpuPercentage", "average"): ("cpu_risk", 90.0),
    ("microsoft.web/serverfarms", "MemoryPercentage", "average"): ("memory_risk", 90.0),
    ("microsoft.sql/servers/databases", "cpu_percent", "average"): ("database_capacity", 90.0),
    ("microsoft.sql/servers/databases", "storage_percent", "maximum"): ("database_capacity", 90.0),
    ("microsoft.dbforpostgresql/flexibleservers", "cpu_percent", "average"): ("database_capacity", 90.0),
    ("microsoft.dbforpostgresql/flexibleservers", "storage_percent", "maximum"): ("database_capacity", 90.0),
    ("microsoft.dbforpostgresql/flexibleservers", "memory_percent", "average"): ("memory_risk", 90.0),
    ("microsoft.dbformysql/flexibleservers", "cpu_percent", "average"): ("database_capacity", 90.0),
    ("microsoft.dbformysql/flexibleservers", "storage_percent", "maximum"): ("database_capacity", 90.0),
    ("microsoft.dbformysql/flexibleservers", "memory_percent", "average"): ("memory_risk", 90.0),
    ("microsoft.web/sites", "HttpResponseTime", "average"): ("application_performance", 5.0),
    ("microsoft.storage/storageaccounts", "UsedCapacity", "average"): ("disk_capacity", None),
}


def linear_fit(xs: list[float], ys: list[float]):
    n = len(xs)
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mean_x) ** 2 for x in xs)
    if sxx == 0:
        return 0.0, mean_y, 0.0
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / sxx
    intercept = mean_y - slope * mean_x
    total = sum((y - mean_y) ** 2 for y in ys)
    residual = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
    r_squared = 1 - residual / total if total > 0 else 0.0
    return slope, intercept, max(0.0, min(1.0, r_squared))


def forecast(daily: list, limit: float | None, horizon_days: int, min_days: int, today: date) -> dict:
    """Estimate time to a capacity threshold from daily values, refusing to predict from weak evidence."""
    points = []
    for row in daily if isinstance(daily, list) else []:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            continue
        try:
            day = date.fromisoformat(str(row[0])[:10])
        except ValueError:
            continue
        value = row[1]
        if type(value) in (int, float) and math.isfinite(value):
            points.append((day, float(value)))
    points = sorted(dict(points).items())[-30:]
    result = {"sample_days": len(points), "horizon_days": horizon_days, "limit": limit,
              "first_day": points[0][0].isoformat() if points else None,
              "last_day": points[-1][0].isoformat() if points else None}
    if len(points) < min_days:
        return {**result, "status": "insufficient_data",
                "reason": f"{len(points)} daily samples available; at least {min_days} are required."}
    if (today - points[-1][0]).days > 2:
        return {**result, "status": "stale", "reason": "The latest daily sample is older than two days."}
    origin = points[0][0]
    xs = [float((day - origin).days) for day, _ in points]
    ys = [value for _, value in points]
    slope, _intercept, r_squared = linear_fit(xs, ys)
    current = median(ys[-3:])
    result.update({
        "current": ys[-1], "current_smoothed": current, "growth_per_day": slope, "r_squared": round(r_squared, 3),
        "peak": max(ys), "average": sum(ys) / len(ys),
    })
    if len(points) >= 14 and r_squared >= 0.7:
        confidence = "high"
    elif r_squared >= 0.4:
        confidence = "medium"
    else:
        confidence = "low"
    result["confidence"] = confidence
    assumptions = [
        f"Based on {len(points)} daily values from {result['first_day']} to {result['last_day']}.",
        "Assumes the observed linear growth rate continues; daily aggregation smooths short peaks.",
        "Predictions are estimates, not guaranteed outcomes, and are recalculated after each collection.",
    ]
    result["assumptions"] = assumptions
    if limit is None:
        return {**result, "status": "growth_only", "days_to_threshold": None, "risk_level": "none"}
    if current >= limit:
        return {**result, "status": "threshold_exceeded", "days_to_threshold": 0, "risk_level": "high"}
    if slope <= max(abs(sum(ys) / len(ys)) * 0.002, 1e-9):
        return {**result, "status": "stable", "days_to_threshold": None, "risk_level": "none"}
    days = (limit - current) / slope
    within = days <= horizon_days
    risk = ("high" if days <= 3 else "medium") if within else "low"
    assumptions.append(
        f"At {slope:.3g} per day from {current:.3g}, the threshold of {limit:g} is reached in about {days:.1f} days."
    )
    return {**result, "status": "at_risk" if within else "within_horizon_safe", "days_to_threshold": round(days, 1),
            "estimated_date": (today + timedelta(days=math.floor(days))).isoformat(), "risk_level": risk}


def capacity_predictions(util_resources: list[dict], rules: list[ThresholdRule], use_defaults: bool,
                         horizon_days: int, min_days: int, today: date) -> list[dict]:
    predictions = []
    for resource in util_resources:
        kind = resource_type(resource)
        for series in resource.get("metrics") or []:
            metric, aggregation = series.get("name"), series.get("aggregation")
            target = CAPACITY_TARGETS.get((kind, metric, aggregation))
            if not target:
                continue
            category, limit = target
            rule = effective_rule(resource, metric, "average", rules, use_defaults)
            if rule and rule.direction == "above":
                limit = rule.critical
            result = forecast(series.get("daily") or [], limit, horizon_days, min_days, today)
            predictions.append({
                "resource_id": resource.get("id"), "resource_name": resource_label(resource),
                "type": resource.get("type"), "metric": metric, "aggregation": aggregation,
                "unit": series.get("unit"), "category": category, **result,
                "recommended_action": recommendation("predictive_resource_risk", resource, problem="",
                                                     evidence=[])["immediate_action"]
                if result.get("status") in {"at_risk", "threshold_exceeded"} else None,
            })
    order = {"threshold_exceeded": 0, "at_risk": 1}
    predictions.sort(key=lambda row: (order.get(row.get("status"), 2), row.get("days_to_threshold") or 1e9))
    return predictions


def prediction_signals(predictions: list[dict], resources_by_id: dict[str, dict]) -> list[Signal]:
    signals = []
    for item in predictions:
        if item.get("status") not in {"at_risk", "threshold_exceeded"} or item.get("confidence") == "low":
            continue
        resource = resources_by_id.get(str(item["resource_id"]).casefold(), {"id": item["resource_id"]})
        if item["status"] == "threshold_exceeded":
            problem = (f"Daily {item['metric']} on {item['resource_name']} is already at or above the capacity "
                       f"threshold of {item['limit']:g}.")
        else:
            problem = (f"{item['metric']} on {item['resource_name']} is projected to reach {item['limit']:g} in about "
                       f"{item['days_to_threshold']} days (growth {item['growth_per_day']:.3g}/day).")
        signals.append(Signal(
            key_parts=(item["resource_id"], item["metric"], "forecast"), category=item["category"],
            severity=item["risk_level"] if item["risk_level"] in {"high", "medium"} else "low",
            method="predictive_risk" if item["status"] == "at_risk" else "capacity_trend", source="monitorai",
            title=f"Capacity risk: {item['metric']} on {item['resource_name']}"[:300], summary=problem,
            resource_id=item["resource_id"], resource_name=item["resource_name"],
            evidence={key: item.get(key) for key in (
                "metric", "current", "limit", "growth_per_day", "days_to_threshold", "estimated_date",
                "confidence", "r_squared", "sample_days", "horizon_days", "assumptions")},
            recommendation=recommendation("predictive_resource_risk", resource, problem=problem,
                                          evidence=item.get("assumptions", []), confidence=item["confidence"]),
        ))
    return signals


# ---------------------------------------------------------------------------
# Unused and underutilized resources
# ---------------------------------------------------------------------------

UNUSED_CLASSES = ("potentially_unused", "underutilized", "low_activity", "inactive_association",
                  "insufficient_data", "requires_manual_review")
PROTECTED_TAG_WORDS = ("dr", "disaster", "standby", "backup", "failover", "scheduled", "batch", "critical")


def _summary(resource: dict, metric: str, aggregation: str, period: int):
    for series in resource.get("metrics") or []:
        if series.get("name") == metric and series.get("aggregation") == aggregation:
            return (series.get("periods") or {}).get(str(period)), series
    return None, None


def _enough(summary, period: int) -> bool:
    return bool(summary) and summary.get("days", 0) >= math.ceil(period * 0.8)


def protected_reason(tags) -> str | None:
    if not isinstance(tags, dict):
        return None
    for key, value in tags.items():
        text = f"{key}={value}".casefold()
        for word in PROTECTED_TAG_WORDS:
            if any(part == word or part.startswith(word) for part in text.replace("=", " ").replace("-", " ").split()):
                return f"Tag {key}={value} suggests a standby, disaster-recovery, scheduled or critical workload."
    return None


def classify_unused(resource: dict, period: int = 90, plan_site_counts: dict[str, int] | None = None) -> dict | None:
    """Apply resource-specific evidence. Missing metrics produce insufficient_data, never zero usage."""
    kind = resource_type(resource)
    state = resource.get("state") or {}
    rid = str(resource.get("id", ""))
    reasons, classification, confidence = [], None, "medium"

    def metric(name, aggregation):
        summary, _ = _summary(resource, name, aggregation, period)
        return summary

    if kind == "microsoft.compute/disks":
        if state.get("disk_state") == "Unattached" and not state.get("managed_by"):
            classification, confidence = "inactive_association", "high"
            reasons.append("Managed disk is unattached (diskState Unattached, no managedBy).")
        else:
            return None
    elif kind == "microsoft.network/publicipaddresses":
        if state.get("associated") is False:
            classification, confidence = "inactive_association", "high"
            reasons.append("Public IP is not associated with any IP configuration or NAT gateway.")
        else:
            return None
    elif kind == "microsoft.network/networkinterfaces":
        if state.get("attached") is False:
            classification, confidence = "inactive_association", "high"
            reasons.append("Network interface is not attached to a VM, private endpoint or private link service.")
        else:
            return None
    elif kind in {"microsoft.network/loadbalancers", "microsoft.network/natgateways",
                  "microsoft.network/applicationgateways"}:
        if state.get("associated") is False:
            classification, confidence = "inactive_association", "high"
            reasons.append(state.get("association_detail") or "No backend or subnet association was found.")
        else:
            name, aggregation = ("TotalRequests", "total") if kind.endswith("applicationgateways") else ("ByteCount", "total")
            summary = metric(name, aggregation)
            if not _enough(summary, period):
                classification = "insufficient_data"
                reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of {name} evidence.")
            elif summary["sum"] == 0:
                classification = "potentially_unused"
                reasons.append(f"{name} total is 0 across {summary['days']} days.")
            else:
                return None
    elif kind == "microsoft.compute/virtualmachines":
        power = state.get("power_state")
        if power in {"deallocated", "stopped"}:
            classification = "requires_manual_review"
            reasons.append(f"VM is {power}; attached disks and public IPs may still incur cost.")
        else:
            cpu, peak = metric("Percentage CPU", "average"), metric("Percentage CPU", "maximum")
            network_in, network_out = metric("Network In Total", "total"), metric("Network Out Total", "total")
            if not _enough(cpu, period):
                classification = "insufficient_data"
                reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of CPU evidence.")
            else:
                network_daily = sum(item["sum"] for item in (network_in, network_out) if item) / max(cpu["days"], 1)
                peak_value = peak["max"] if peak else cpu["max"]
                if cpu["avg"] < 2 and peak_value < 5 and network_daily < 5 * 1024 * 1024 and (network_in or network_out):
                    classification, confidence = "potentially_unused", "high" if cpu["days"] >= period - 5 else "medium"
                    reasons.append(f"Average CPU {cpu['avg']:.2f}%, peak {peak_value:.2f}%, network "
                                   f"{network_daily / 1048576:.1f} MB/day over {cpu['days']} days.")
                elif cpu["avg"] < 10 and peak_value < 40:
                    classification = "underutilized"
                    reasons.append(f"Average CPU {cpu['avg']:.1f}% and peak {peak_value:.1f}% over {cpu['days']} days.")
                else:
                    return None
    elif kind == "microsoft.web/sites":
        requests = metric("Requests", "total")
        if not _enough(requests, period):
            classification = "insufficient_data"
            reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of request evidence.")
        elif requests["sum"] == 0:
            classification = "potentially_unused"
            reasons.append(f"No HTTP requests in {requests['days']} days.")
        elif requests["avg"] < 10:
            classification = "low_activity"
            reasons.append(f"Average {requests['avg']:.1f} requests per day.")
        else:
            return None
    elif kind == "microsoft.web/serverfarms":
        sites = (plan_site_counts or {}).get(rid.casefold())
        cpu = metric("CpuPercentage", "average")
        if sites == 0:
            classification, confidence = "inactive_association", "high"
            reasons.append("App Service plan hosts no apps in the saved inventory.")
        elif not _enough(cpu, period):
            classification = "insufficient_data"
            reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of CPU evidence.")
        elif cpu["avg"] < 10 and cpu["max"] < 30:
            classification = "underutilized"
            reasons.append(f"Average CPU {cpu['avg']:.1f}% (daily max {cpu['max']:.1f}%) across hosted apps.")
        else:
            return None
    elif kind in DATABASE_TYPES:
        connection_metric = ("connection_successful", "total") if kind.startswith("microsoft.sql") \
            else ("active_connections", "average")
        connections, cpu = metric(*connection_metric), metric("cpu_percent", "average")
        if not _enough(connections, period) and not _enough(cpu, period):
            classification = "insufficient_data"
            reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of connection and CPU evidence.")
        elif _enough(connections, period) and connections["max"] == 0:
            classification = "potentially_unused"
            reasons.append(f"No {connection_metric[0]} activity in {connections['days']} days.")
        elif _enough(cpu, period) and cpu["avg"] < 5 and cpu["max"] < 20:
            classification = "underutilized"
            reasons.append(f"Average CPU {cpu['avg']:.1f}% (daily max {cpu['max']:.1f}%).")
        else:
            return None
    elif kind == "microsoft.app/containerapps":
        requests, replicas = metric("Requests", "total"), metric("Replicas", "maximum")
        if not _enough(requests, period):
            classification = "insufficient_data"
            reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of request evidence.")
        elif requests["sum"] == 0 and (replicas is None or replicas["max"] == 0):
            classification = "potentially_unused"
            reasons.append(f"No requests and no active replicas in {requests['days']} days.")
        elif requests["avg"] < 10:
            classification = "low_activity"
            reasons.append(f"Average {requests['avg']:.1f} requests per day.")
        else:
            return None
    elif kind == "microsoft.storage/storageaccounts":
        transactions = metric("Transactions", "total")
        if not _enough(transactions, period):
            classification = "insufficient_data"
            reasons.append(f"Fewer than {math.ceil(period * 0.8)} days of transaction evidence.")
        elif transactions["avg"] < 10:
            classification, confidence = "low_activity", "low"
            reasons.append(f"Average {transactions['avg']:.1f} transactions per day. Archive and backup data can be "
                           f"legitimately idle.")
        else:
            return None
    else:
        return None

    protected = protected_reason(resource.get("tags"))
    if protected and classification not in {"insufficient_data"}:
        classification, confidence = "requires_manual_review", "low"
        reasons.append(protected)
    if classification == "insufficient_data":
        confidence = "low"
    return {"classification": classification, "confidence": confidence, "reasons": reasons}


# ---------------------------------------------------------------------------
# Network exposure
# ---------------------------------------------------------------------------

SENSITIVE_PORTS = {22: "SSH", 3389: "RDP", 1433: "SQL Server", 3306: "MySQL", 5432: "PostgreSQL",
                   5985: "WinRM", 5986: "WinRM", 6379: "Redis", 27017: "MongoDB", 9200: "Elasticsearch",
                   445: "SMB", 23: "Telnet", 21: "FTP"}
EXEMPT_SUBNETS = {"gatewaysubnet", "azurefirewallsubnet", "azurefirewallmanagementsubnet",
                  "azurebastionsubnet", "routeserversubnet"}


BROAD_PORT_RANGE = 100


def port_ranges(values) -> list[tuple[int, int]]:
    ranges = []
    for value in values or []:
        text = str(value).strip()
        if text == "*":
            ranges.append((0, 65535))
            continue
        start, _, end = text.partition("-")
        try:
            low, high = int(start), int(end or start)
        except ValueError:
            continue
        ranges.append((low, high))
    return ranges


def exposure_findings(resources: list[dict], links: list[dict]) -> list[dict]:
    """Configuration-based exposure indicators. They describe intent, not verified reachability."""
    findings = []
    linked_sources = {str(link.get("source", "")).casefold() for link in links if link.get("kind") == "protected_by"}
    public_ip_attached = {str(link.get("source", "")).casefold() for link in links if link.get("kind") == "attached_to"}
    public_ip_attached |= {str(link.get("target", "")).casefold() for link in links if link.get("kind") == "uses_public_ip"}

    def add(resource, code, severity, title, detail, evidence):
        rid = resource.get("id")
        findings.append({
            "id": stable_key(rid, code, title), "code": code, "severity": severity, "title": title[:300],
            "detail": detail, "resource_id": rid, "resource_name": resource_label(resource),
            "type": resource.get("type"), "evidence": evidence, "verification": "configuration_only",
            "recommendation": recommendation("network_exposure", resource, problem=detail, evidence=evidence),
        })

    for resource in resources:
        props = resource.get("properties") or {}
        if props.get("topology_context"):
            continue
        kind = resource_type(resource)
        if kind == "microsoft.network/networksecuritygroups":
            for rule in props.get("custom_rules") or []:
                if not (rule.get("internet_source") and str(rule.get("direction", "")).casefold() == "inbound"
                        and str(rule.get("access", "")).casefold() == "allow"):
                    continue
                ranges = port_ranges(rule.get("destination_ports"))
                exposed = sorted({f"{port} ({name})" for port, name in SENSITIVE_PORTS.items()
                                  if any(low <= port <= high for low, high in ranges)})
                any_port = any(low == 0 and high == 65535 for low, high in ranges)
                evidence = [f"Rule {rule.get('name')} priority {rule.get('priority')} allows inbound from Internet "
                            f"to ports {', '.join(rule.get('destination_ports') or ['unknown'])} "
                            f"({rule.get('protocol') or 'any'})."]
                broad = sum(high - low + 1 for low, high in ranges) >= BROAD_PORT_RANGE
                if any_port or exposed:
                    add(resource, "nsg_sensitive_internet_inbound", "high",
                        f"Internet inbound access to {'all ports' if any_port else ', '.join(exposed)} on {resource_label(resource)}",
                        "An NSG rule allows inbound traffic from any Internet source to administrative or data ports.",
                        evidence)
                elif broad:
                    add(resource, "nsg_broad_internet_inbound", "medium",
                        f"Overly permissive Internet inbound port range in rule {rule.get('name')} on {resource_label(resource)}",
                        f"An NSG rule allows inbound traffic from any Internet source to {BROAD_PORT_RANGE} or more ports.",
                        evidence)
                else:
                    add(resource, "nsg_internet_inbound", "medium",
                        f"Internet inbound allow rule {rule.get('name')} on {resource_label(resource)}",
                        "An NSG rule allows inbound traffic from any Internet source. Confirm it is intended.", evidence)
        elif kind == "microsoft.network/virtualnetworks/subnets":
            name = str(resource.get("name") or "").casefold()
            if name not in EXEMPT_SUBNETS and str(resource.get("id", "")).casefold() not in linked_sources:
                add(resource, "subnet_without_nsg", "medium", f"Subnet {resource_label(resource)} has no observed NSG",
                    "No network security group association was observed for this subnet.",
                    ["No protected_by relationship in the collected configuration."])
            if props.get("default_outbound_access") is True:
                add(resource, "default_outbound_access", "low",
                    f"Default outbound Internet access enabled on {resource_label(resource)}",
                    "Implicit default outbound access is enabled; outbound traffic may bypass controlled egress.",
                    ["defaultOutboundAccess is true."])
        elif kind == "microsoft.network/publicipaddresses":
            addresses = props.get("assigned_addresses") or []
            if str(resource.get("id", "")).casefold() in public_ip_attached:
                add(resource, "public_endpoint", "informational",
                    f"Public IP {', '.join(addresses) or resource_label(resource)} is attached",
                    "This resource is reachable from the Internet subject to NSG, firewall and service rules.",
                    [f"Assigned address: {', '.join(addresses) or 'dynamic/unassigned'}",
                     f"DNS name: {props.get('dns_name') or 'none'}"])
            elif addresses:
                add(resource, "public_ip_unattached", "low", f"Public IP {resource_label(resource)} is not attached",
                    "An allocated public IP has no observed association. It may be unused and still incurs cost.",
                    [f"Assigned address: {', '.join(addresses)}"])
        elif kind == "microsoft.network/applicationgateways":
            if props.get("waf_enabled") is False or str(props.get("waf_mode", "")).casefold() == "detection":
                mode = "disabled" if props.get("waf_enabled") is False else "in Detection mode"
                add(resource, "waf_not_preventing", "medium", f"WAF {mode} on {resource_label(resource)}",
                    "The Application Gateway WAF does not block matching requests.",
                    [f"WAF enabled: {props.get('waf_enabled')}", f"WAF mode: {props.get('waf_mode')}"])
        elif kind in {"microsoft.network/azurefirewalls", "microsoft.network/firewallpolicies"}:
            mode = str(props.get("threat_intelligence_mode", "")).casefold()
            if mode in {"off", "alert"}:
                add(resource, "firewall_threat_intel", "medium" if mode == "off" else "low",
                    f"Threat intelligence is {mode} on {resource_label(resource)}",
                    "Traffic to or from known malicious addresses is not denied by threat intelligence.",
                    [f"threatIntelMode: {props.get('threat_intelligence_mode')}"])
        elif kind == "microsoft.web/sites":
            if props.get("https_only") is False:
                add(resource, "app_http_allowed", "medium", f"HTTP allowed on {resource_label(resource)}",
                    "The app accepts unencrypted HTTP requests.", ["httpsOnly is false."])
            if str(props.get("public_network_access", "Enabled")).casefold() != "disabled":
                add(resource, "app_public_access", "informational",
                    f"{resource_label(resource)} accepts public network access",
                    "The app is reachable from the Internet unless access restrictions apply.",
                    [f"publicNetworkAccess: {props.get('public_network_access') or 'not set (enabled)'}"])
        elif kind == "microsoft.network/routetables":
            for route in props.get("routes") or []:
                if route.get("destination") in {"0.0.0.0/0", "Internet"} and \
                        str(route.get("next_hop_type", "")).casefold() == "internet":
                    add(resource, "default_route_internet", "low",
                        f"Default route to Internet in {resource_label(resource)}",
                        "A user-defined default route sends traffic directly to the Internet instead of a firewall.",
                        [f"Route {route.get('name')}: {route.get('destination')} -> {route.get('next_hop_type')}"])
                hop = str(route.get("next_hop_type", "")).casefold()
                if hop == "virtualappliance" and not route.get("next_hop_addresses"):
                    add(resource, "route_missing_next_hop", "medium",
                        f"Route {route.get('name')} in {resource_label(resource)} has no appliance address",
                        "A virtual-appliance route has no valid next-hop IP address; matching traffic may be dropped.",
                        [f"Route {route.get('name')}: {route.get('destination')} -> VirtualAppliance (no address)"])
                elif hop == "none":
                    add(resource, "route_drops_traffic", "low",
                        f"Route {route.get('name')} in {resource_label(resource)} drops traffic",
                        "A route with next hop None discards traffic to its destination. Confirm this is intended.",
                        [f"Route {route.get('name')}: {route.get('destination')} -> None"])
    for link in links:
        if link.get("kind") == "peering_configured":
            source = {"id": link.get("source"), "name": str(link.get("source", "")).rsplit("/", 1)[-1],
                      "type": "microsoft.network/virtualnetworks"}
            add(source, "peering_not_connected", "low", f"VNet peering from {source['name']} is not connected",
                "A configured VNet peering is not in the Connected state; dependent connectivity may fail.",
                [f"Peering target: {link.get('target')}"])
    order = {name: index for index, name in enumerate(reversed(SEVERITIES))}
    findings.sort(key=lambda item: order.get(item["severity"], 9))
    return findings[:500]


def exposure_signals(findings: list[dict]) -> list[Signal]:
    signals = []
    for finding in findings:
        if finding["severity"] not in {"high", "medium"}:
            continue
        signals.append(Signal(
            key_parts=(finding["resource_id"], finding["code"], finding["title"]), category="network_exposure",
            severity=finding["severity"], method="configuration_analysis", source="azure_configuration",
            title=finding["title"], summary=finding["detail"], resource_id=finding["resource_id"],
            resource_name=finding["resource_name"],
            evidence={"code": finding["code"], "evidence": finding["evidence"], "verification": "configuration_only"},
            recommendation=finding["recommendation"],
        ))
    return signals


# ---------------------------------------------------------------------------
# Collection health
# ---------------------------------------------------------------------------

FAILURE_SEVERITY = {"authentication_failure": "high", "permission_failure": "medium", "provider_error": "medium",
                    "partial_failure": "low", "configuration_error": "high", "throttled": "low"}
FAILURE_TEXT = {
    "authentication_failure": "Azure authentication failed. Credentials may have expired or been rotated.",
    "permission_failure": "The Azure connection lacks read permission for part of the requested data.",
    "provider_error": "The Azure API was unavailable or returned an unusable response.",
    "partial_failure": "Some resources could not be collected.",
    "configuration_error": "The Azure connection configuration is incomplete.",
    "throttled": "Azure throttled the monitoring requests; collection will retry on the next run.",
}


def collection_signals(observations: list[dict], now: datetime, interval_minutes: int | None) -> list[Signal]:
    signals = []
    stale_after = timedelta(minutes=max((interval_minutes or 0) * 3, 24 * 60))
    for row in observations:
        kind, status = row["kind"], row["status"]
        last_success = row.get("last_success_at")
        if status in FAILURE_SEVERITY:
            problem = f"{kind.title()} collection failed: {FAILURE_TEXT[status]}"
            signals.append(Signal(
                key_parts=(kind, status), category="monitoring_failure", severity=FAILURE_SEVERITY[status],
                method="collection_failure", source="monitorai", title=f"{kind.title()} collection {status.replace('_', ' ')}",
                summary=problem, evidence={"kind": kind, "status": status,
                                           "last_attempt_at": row.get("last_attempt_at"),
                                           "last_success_at": last_success},
                recommendation=recommendation("monitoring_failure", None, problem=problem,
                                              evidence=[f"Collection status: {status}"]),
            ))
        moment = parse_time(last_success) if isinstance(last_success, str) else last_success
        if kind in {"monitoring", "network"} and moment and now - moment > stale_after:
            problem = f"{kind.title()} evidence is stale; the last successful collection was {moment.isoformat()}."
            signals.append(Signal(
                key_parts=(kind, "stale"), category="monitoring_failure", severity="low", method="missing_telemetry",
                source="monitorai", title=f"Stale {kind} telemetry", summary=problem,
                evidence={"kind": kind, "last_success_at": moment.isoformat()},
                recommendation=recommendation("monitoring_failure", None, problem=problem,
                                              evidence=[f"Last successful collection: {moment.isoformat()}"]),
            ))
    return signals

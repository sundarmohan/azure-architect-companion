"""Query-based network traffic intelligence and IP intelligence.

Traffic is summarized inside Log Analytics (KQL aggregation) and only compact top-N results
are returned. Raw network logs are never copied into MonitorAI. Visibility is reported per
source so the UI never claims IP or user attribution that the telemetry cannot provide.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from typing import Literal
from uuid import UUID

import httpx
from azure.core.exceptions import AzureError
from azure.identity.aio import ClientSecretCredential
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.access.azure import confirm_active_connection, connection_values, select_subscription
from app.domains.access.models import AzureConnection, AzureInventorySnapshot
from app.domains.access.routes import audit, client_access, get_db
from .alerts import AlertRead, publish_signals, require_editor
from .diagnostics import RESOURCE_ID
from .engine import Signal, recommendation, stable_key
from .intelligence_models import MonitoringAlert, MonitoringIpRecord, MonitoringSettings

logger = logging.getLogger(__name__)
router = APIRouter()
Source = Literal["app_gateway", "waf", "firewall", "app_service", "flow_logs"]
RangeKey = Literal["15m", "1h", "6h", "24h", "7d"]
RANGES = {"15m": (15, "1m"), "1h": (60, "5m"), "6h": (360, "15m"), "24h": (1440, "1h"), "7d": (10080, "6h")}
IP_RETENTION_DAYS = 7
SECTIONS = {"period", "timeline", "source", "destination", "port", "path", "status"}
COLUMNS = ["section", "key", "requests", "bytes_in", "bytes_out", "denied", "errors", "auth_failures", "paths"]
WORKSPACE_TYPE = "microsoft.operationalinsights/workspaces"
SOURCE_TYPES = {
    "app_gateway": {"microsoft.network/applicationgateways", WORKSPACE_TYPE},
    "waf": {"microsoft.network/applicationgateways", "microsoft.network/frontdoors", "microsoft.cdn/profiles",
            "microsoft.network/frontdoorwebapplicationfirewallpolicies", WORKSPACE_TYPE},
    "firewall": {"microsoft.network/azurefirewalls", WORKSPACE_TYPE},
    "app_service": {"microsoft.web/sites", WORKSPACE_TYPE},
    "flow_logs": {WORKSPACE_TYPE},
}
VISIBILITY = {
    "app_gateway": ["source_ip", "application_requests"],
    "waf": ["source_ip", "firewall_allow_deny", "application_requests"],
    "firewall": ["source_ip", "destination_ip", "port_protocol", "firewall_allow_deny"],
    "app_service": ["source_ip", "application_requests"],
    "flow_logs": ["source_ip", "destination_ip", "port_protocol", "firewall_allow_deny"],
}
SOURCE_NOTES = {
    "app_gateway": "Application Gateway access logs (AGWAccessLogs or AzureDiagnostics) must be sent to Log Analytics.",
    "waf": "Application Gateway or Front Door WAF logs must be sent to Log Analytics. Detected rows are not blocks.",
    "firewall": "Azure Firewall structured logs (AZFWNetworkRule, AZFWApplicationRule, AZFWNatRule) are required.",
    "app_service": "App Service HTTP logs (AppServiceHTTPLogs) diagnostic setting is required.",
    "flow_logs": "VNet or NSG flow logs with Traffic Analytics (NTANetAnalytics) are required in this workspace. "
                 "Counts are flow records, not HTTP requests.",
}

ACCESS_PROJECT = (
    'project TimeGenerated, SrcIp=tostring(column_ifexists("{src}", "")), DestIp=tostring(column_ifexists("{dest}", "")), '
    'DestPort="", Protocol="HTTP", Path=tostring(column_ifexists("{path}", "")), Action="Allow", '
    'Status=toint(column_ifexists("{status}", real(null))), BytesIn=tolong(column_ifexists("{bytes_in}", real(null))), '
    'BytesOut=tolong(column_ifexists("{bytes_out}", real(null))), Weight=tolong(1)'
)
NORMALIZED = {
    "app_gateway": [
        "AGWAccessLogs | " + ACCESS_PROJECT.format(src="ClientIp", dest="Host", path="RequestUri", status="HttpStatus",
                                                     bytes_in="ReceivedBytes", bytes_out="SentBytes"),
        'AzureDiagnostics | where Category == "ApplicationGatewayAccessLog" | ' + ACCESS_PROJECT.format(
            src="clientIP_s", dest="host_s", path="requestUri_s", status="httpStatus_d",
            bytes_in="receivedBytes_d", bytes_out="sentBytes_d"),
    ],
    "app_service": [
        "AppServiceHTTPLogs | " + ACCESS_PROJECT.format(src="CIp", dest="CsHost", path="CsUriStem", status="ScStatus",
                                                          bytes_in="CsBytes", bytes_out="ScBytes"),
    ],
    "waf": [
        'AGWFirewallLogs | project TimeGenerated, SrcIp=tostring(column_ifexists("ClientIp", "")), '
        'DestIp=tostring(column_ifexists("Hostname", "")), DestPort="", Protocol="HTTP", '
        'Path=tostring(column_ifexists("RequestUri", "")), '
        'Action=iff(tostring(column_ifexists("Action", "")) in~ ("Blocked", "Block"), "Deny", "Detected"), '
        "Status=toint(int(null)), BytesIn=tolong(long(null)), BytesOut=tolong(long(null)), Weight=tolong(1)",
        'AzureDiagnostics | where Category in ("ApplicationGatewayFirewallLog", "FrontDoorWebApplicationFirewallLog", '
        '"WebApplicationFirewallLogs") | extend ClientA=tostring(column_ifexists("clientIp_s", "")), '
        'ClientB=tostring(column_ifexists("clientIP_s", "")) | project TimeGenerated, '
        "SrcIp=iff(isnotempty(ClientA), ClientA, ClientB), DestIp=tostring(column_ifexists(\"hostname_s\", \"\")), "
        'DestPort="", Protocol="HTTP", Path=tostring(column_ifexists("requestUri_s", "")), '
        'Action=iff(tostring(column_ifexists("action_s", "")) in~ ("Blocked", "Block"), "Deny", "Detected"), '
        "Status=toint(int(null)), BytesIn=tolong(long(null)), BytesOut=tolong(long(null)), Weight=tolong(1)",
    ],
    "firewall": [
        f'{table} | project TimeGenerated, SrcIp=tostring(column_ifexists("SourceIp", "")), '
        f'DestIp=tostring(column_ifexists("{dest}", "")), DestPort=tostring(column_ifexists("DestinationPort", int(null))), '
        'Protocol=tostring(column_ifexists("Protocol", "")), Path="", '
        'Action=iff(tostring(column_ifexists("Action", "")) =~ "Deny", "Deny", "Allow"), '
        "Status=toint(int(null)), BytesIn=tolong(long(null)), BytesOut=tolong(long(null)), Weight=tolong(1)"
        for table, dest in (("AZFWNetworkRule", "DestinationIp"), ("AZFWApplicationRule", "Fqdn"),
                            ("AZFWNatRule", "DestinationIp"))
    ],
    "flow_logs": [
        'NTANetAnalytics | where tostring(column_ifexists("SubType", "FlowLog")) == "FlowLog" | project TimeGenerated, '
        'SrcIp=tostring(column_ifexists("SrcIp", "")), DestIp=tostring(column_ifexists("DestIp", "")), '
        'DestPort=tostring(column_ifexists("DestPort", int(null))), Protocol=tostring(column_ifexists("L4Protocol", "")), '
        'Path="", Action=iff(tostring(column_ifexists("FlowStatus", "")) in~ ("D", "Denied"), "Deny", "Allow"), '
        'Status=toint(int(null)), BytesIn=tolong(column_ifexists("BytesSrcToDest", long(null))), '
        'BytesOut=tolong(column_ifexists("BytesDestToSrc", long(null))), Weight=tolong(1)',
        'AzureNetworkAnalytics_CL | where tostring(column_ifexists("SubType_s", "")) == "FlowLog" | project TimeGenerated, '
        'SrcIp=tostring(column_ifexists("SrcIP_s", "")), DestIp=tostring(column_ifexists("DestIP_s", "")), '
        'DestPort=tostring(toint(column_ifexists("DestPort_d", real(null)))), '
        'Protocol=tostring(column_ifexists("L4Protocol_s", "")), Path="", '
        'Action=iff(tostring(column_ifexists("FlowStatus_s", "")) == "D", "Deny", "Allow"), Status=toint(int(null)), '
        'BytesIn=tolong(column_ifexists("InboundBytes_d", real(null))), '
        'BytesOut=tolong(column_ifexists("OutboundBytes_d", real(null))), Weight=tolong(1)',
    ],
}
AGG = ('requests=sum(Weight), bytes_in=sum(BytesIn), bytes_out=sum(BytesOut), denied=sumif(Weight, Action == "Deny"), '
       "errors=countif(Status >= 500), auth_failures=countif(Status in (401, 403)), paths=dcount(Path)")


def build_query(source: str, range_key: str, ip: str | None = None) -> str:
    minutes, bucket = RANGES[range_key]
    tables = ",\n  ".join(f"({item})" for item in NORMALIZED[source])
    ip_filter = f"\n| where SrcIp == {json.dumps(ip)} or DestIp == {json.dumps(ip)}" if ip else ""
    return (
        f"let window = {minutes}m;\n"
        f"let base = materialize(union isfuzzy=true\n  {tables}\n"
        f"| where TimeGenerated >= ago({minutes * 2}m)\n"
        '| extend Path = substring(tostring(split(Path, "?")[0]), 0, 200), '
        "BytesIn = coalesce(BytesIn, long(0)), BytesOut = coalesce(BytesOut, long(0))"
        f"{ip_filter});\n"
        "let current = base | where TimeGenerated >= ago(window);\n"
        "union\n"
        f'(base | summarize {AGG} by key = iff(TimeGenerated >= ago(window), "current", "previous") '
        '| extend section = "period"),\n'
        f"(current | summarize {AGG} by bucket = bin(TimeGenerated, {bucket}) "
        '| extend section = "timeline", key = tostring(bucket) | project-away bucket),\n'
        f'(current | where isnotempty(SrcIp) | summarize {AGG} by key = SrcIp | top 25 by requests desc '
        '| extend section = "source"),\n'
        f'(current | where isnotempty(DestIp) | summarize {AGG} by key = DestIp | top 15 by requests desc '
        '| extend section = "destination"),\n'
        f'(current | where isnotempty(DestPort) or isnotempty(Protocol) | summarize {AGG} '
        'by key = strcat(Protocol, "/", DestPort) | top 15 by requests desc | extend section = "port"),\n'
        f'(current | where isnotempty(Path) | summarize {AGG} by key = Path | top 10 by requests desc '
        '| extend section = "path"),\n'
        f'(current | where Status >= 400 | summarize {AGG} by key = tostring(Status) | top 10 by requests desc '
        '| extend section = "status")\n'
        f"| project {', '.join(COLUMNS)}\n"
        "| take 200"
    )


class TrafficRow(BaseModel):
    key: str
    requests: int = 0
    bytes_in: int = 0
    bytes_out: int = 0
    denied: int = 0
    errors: int = 0
    auth_failures: int = 0
    paths: int = 0


class IpSummary(TrafficRow):
    scope: Literal["public", "private"] = "public"
    auto_classification: str = "normal"
    indicators: list[str] = Field(default_factory=list)
    classification: str | None = None


class TrafficAnomaly(BaseModel):
    kind: str
    classification: str
    confidence: Literal["low", "medium", "high"]
    title: str
    detail: str
    current: float
    baseline: float | None
    multiplier: float | None


class TrafficResult(BaseModel):
    status: str
    source: Source
    range: RangeKey
    resource_id: str
    ip: str | None = None
    visibility: list[str] = Field(default_factory=list)
    current: TrafficRow | None = None
    previous: TrafficRow | None = None
    timeline: list[TrafficRow] = Field(default_factory=list)
    sources: list[IpSummary] = Field(default_factory=list)
    destinations: list[TrafficRow] = Field(default_factory=list)
    ports: list[TrafficRow] = Field(default_factory=list)
    paths: list[TrafficRow] = Field(default_factory=list)
    statuses: list[TrafficRow] = Field(default_factory=list)
    anomalies: list[TrafficAnomaly] = Field(default_factory=list)
    alerts: dict[str, int] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


def as_count(value) -> int:
    if type(value) in (int, float) and 0 <= value < 2 ** 62:
        return int(value)
    return 0


def parse_sections(body) -> tuple[str, dict[str, list[TrafficRow]]]:
    sections: dict[str, list[TrafficRow]] = {name: [] for name in SECTIONS}
    if not isinstance(body, dict) or not isinstance(body.get("tables"), list):
        return "provider_error", sections
    degraded = bool(body.get("error"))
    for table in body["tables"]:
        if not isinstance(table, dict) or table.get("name") != "PrimaryResult":
            continue
        columns = [column.get("name") for column in table.get("columns") or [] if isinstance(column, dict)]
        if columns != COLUMNS:
            return "partial_failure", sections
        for row in (table.get("rows") or [])[:200]:
            if not isinstance(row, list) or len(row) != len(COLUMNS) or row[0] not in SECTIONS:
                degraded = True
                continue
            key = str(row[1] if row[1] is not None else "")[:200]
            sections[row[0]].append(TrafficRow(key=key, **{name: as_count(value) for name, value in zip(COLUMNS[2:], row[2:])}))
        status = "partial_failure" if degraded else ("ok" if any(sections.values()) else "no_data")
        return status, sections
    return "provider_error", sections


def normalize_ip(value: str) -> str | None:
    """Canonical address text (zone/scope ID removed) so stored keys match validated lookups."""
    try:
        return str(ip_address(str(value).split("%", 1)[0].strip()))
    except ValueError:
        return None


def ip_scope(value: str) -> str | None:
    try:
        parsed = ip_address(value)
    except ValueError:
        return None
    return "private" if parsed.is_private or parsed.is_loopback or parsed.is_link_local else "public"


def classify_ip(row: TrafficRow, total_requests: int) -> tuple[str, list[str]]:
    indicators = []
    if row.requests >= max(1000, 0.3 * total_requests):
        indicators.append("high_request_volume")
    if row.denied >= 20:
        indicators.append("repeated_denied_connections")
    if row.auth_failures >= 20:
        indicators.append("repeated_authentication_failures")
    if row.errors >= 50:
        indicators.append("repeated_failed_requests")
    if row.paths >= 30:
        indicators.append("multiple_endpoints_accessed")
    if not indicators:
        return "normal", indicators
    # Volume or geography alone never yields more than "unusual"; nothing is auto-confirmed malicious.
    if len(indicators) >= 2 or row.denied >= 100 or row.auth_failures >= 100:
        return "suspicious", indicators
    return "unusual", indicators


def analyze(source: str, range_key: str, sections: dict[str, list[TrafficRow]],
            manual: dict[str, str] | None = None) -> dict:
    manual = manual or {}
    periods = {row.key: row for row in sections["period"]}
    current = periods.get("current", TrafficRow(key="current"))
    previous = periods.get("previous", TrafficRow(key="previous"))
    sources = []
    for row in sections["source"]:
        key = normalize_ip(row.key)
        if key is None:
            continue
        row = row.model_copy(update={"key": key})
        scope = ip_scope(key)
        auto, indicators = classify_ip(row, current.requests)
        sources.append(IpSummary(**row.model_dump(), scope=scope, auto_classification=auto, indicators=indicators,
                                 classification=manual.get(row.key)))
    anomalies = []
    unit = "flow records" if source == "flow_logs" else "requests"
    multiplier = round(current.requests / previous.requests, 2) if previous.requests else None
    top_share = (sources[0].requests / current.requests) if sources and current.requests else 0
    attack_evidence = bool(current.requests) and (
        current.denied / current.requests >= 0.3 or current.errors / current.requests >= 0.2 or top_share >= 0.5
    )
    if previous.requests >= 50 and current.requests >= 3 * previous.requests and current.requests >= 500:
        anomalies.append(TrafficAnomaly(
            kind="traffic_spike", classification="potential_attack" if attack_evidence else "unusual_traffic_spike",
            confidence="high" if current.requests >= 10 * previous.requests else "medium",
            title=f"Traffic increased {multiplier}x compared with the previous {range_key}",
            detail=(f"{current.requests} {unit} in the last {range_key} versus {previous.requests} in the preceding "
                    f"{range_key}. " + ("Denied traffic, errors or a dominant source IP were also observed; "
                                         "this needs investigation but is not confirmed as an attack."
                                         if attack_evidence else "No corroborating denial or error evidence.")),
            current=current.requests, baseline=previous.requests, multiplier=multiplier,
        ))
    elif previous.requests < 50 and current.requests >= 1000:
        anomalies.append(TrafficAnomaly(
            kind="traffic_spike", classification="unusual_traffic_spike", confidence="low",
            title=f"High traffic without a usable baseline in the previous {range_key}",
            detail=f"{current.requests} {unit} observed; the previous window had too little data for comparison.",
            current=current.requests, baseline=previous.requests, multiplier=None,
        ))
    if previous.bytes_out >= 1_048_576 and current.bytes_out >= 3 * previous.bytes_out and current.bytes_out >= 100 * 1_048_576:
        anomalies.append(TrafficAnomaly(
            kind="outbound_spike", classification="unusual_outbound_traffic", confidence="medium",
            title="Outbound bytes increased sharply",
            detail=f"{current.bytes_out} bytes out in the last {range_key} versus {previous.bytes_out} previously.",
            current=current.bytes_out, baseline=previous.bytes_out,
            multiplier=round(current.bytes_out / previous.bytes_out, 2),
        ))
    if current.requests and current.errors >= 50 and current.errors / current.requests >= 0.1:
        anomalies.append(TrafficAnomaly(
            kind="error_increase", classification="application_errors", confidence="medium",
            title="Server errors in traffic logs",
            detail=f"{current.errors} HTTP 5xx responses out of {current.requests} requests "
                   f"({current.errors / current.requests:.0%}).",
            current=current.errors, baseline=previous.errors, multiplier=None,
        ))
    if current.denied >= 100 and (previous.denied == 0 or current.denied >= 3 * previous.denied):
        anomalies.append(TrafficAnomaly(
            kind="denied_increase", classification="repeated_denied_connections", confidence="medium",
            title="Repeated denied connections",
            detail=f"{current.denied} denied {unit} in the last {range_key} versus {previous.denied} previously.",
            current=current.denied, baseline=previous.denied, multiplier=None,
        ))
    return {"current": current, "previous": previous, "sources": sources, "anomalies": anomalies}


def traffic_signals(result: TrafficResult, resource: dict) -> list[Signal]:
    signals = []
    rid = result.resource_id
    name = resource.get("name") or rid.rsplit("/", 1)[-1]
    categories = {"traffic_spike": "network_traffic_anomaly", "outbound_spike": "unusual_outbound_traffic",
                  "error_increase": "application_performance", "denied_increase": "network_traffic_anomaly"}
    for anomaly in result.anomalies:
        category = categories[anomaly.kind]
        severity = "high" if anomaly.classification == "potential_attack" else (
            "low" if anomaly.confidence == "low" else "medium")
        evidence = [anomaly.detail, f"Source: {result.source} logs in Log Analytics ({result.range} window)."]
        if result.sources:
            top = result.sources[0]
            evidence.append(f"Top source {top.key}: {top.requests} events, {top.denied} denied, {top.errors} errors.")
        signals.append(Signal(
            key_parts=(rid, result.source, anomaly.kind), category=category, severity=severity,
            method="rate_of_change" if anomaly.baseline else "static_threshold", source="log_analytics",
            title=f"{anomaly.title} on {name}"[:300], summary=anomaly.detail, resource_id=rid, resource_name=name,
            evidence={"classification": anomaly.classification, "confidence": anomaly.confidence,
                      "current": anomaly.current, "baseline": anomaly.baseline, "multiplier": anomaly.multiplier,
                      "range": result.range, "source": result.source,
                      "top_sources": [item.model_dump() for item in result.sources[:5]],
                      "top_destinations": [item.model_dump() for item in result.destinations[:5]]},
            recommendation=recommendation(category, resource, problem=anomaly.detail, evidence=evidence,
                                          confidence=anomaly.confidence),
        ))
    for item in result.sources:
        if item.auto_classification != "suspicious" or item.classification in {"trusted", "normal"}:
            continue
        detail = (f"Source IP {item.key} shows {', '.join(item.indicators).replace('_', ' ')} against {name}: "
                  f"{item.requests} events, {item.denied} denied, {item.auth_failures} authentication failures.")
        signals.append(Signal(
            key_parts=(item.key, rid, result.source), category="suspicious_ip",
            severity="high" if len(item.indicators) >= 3 else "medium", method="ip_behaviour", source="log_analytics",
            title=f"Suspicious activity from {item.key}", summary=detail, resource_id=rid, resource_name=name,
            evidence={"ip": item.key, "scope": item.scope, "indicators": item.indicators, "requests": item.requests,
                      "denied": item.denied, "errors": item.errors, "auth_failures": item.auth_failures,
                      "distinct_paths": item.paths, "range": result.range, "source": result.source,
                      "manual_classification": item.classification},
            recommendation=recommendation("suspicious_ip", resource, problem=detail,
                                          evidence=[detail, "Automatic classification never marks an IP as confirmed "
                                                            "malicious."], confidence="medium"),
        ))
    return signals


async def query_traffic(credentials: dict, resource_id: str, source: str, range_key: str, ip: str | None = None,
                        manual: dict[str, str] | None = None) -> TrafficResult:
    base = TrafficResult(status="provider_error", source=source, range=range_key, resource_id=resource_id, ip=ip,
                         visibility=VISIBILITY[source], limitations=[SOURCE_NOTES[source]])
    minutes, _ = RANGES[range_key]
    try:
        async with asyncio.timeout(45):
            async with ClientSecretCredential(
                tenant_id=credentials["tenant_id"], client_id=credentials["client_id"],
                client_secret=credentials["client_secret"],
            ) as credential:
                token = await credential.get_token("https://api.loganalytics.io/.default")
            async with httpx.AsyncClient(timeout=30, follow_redirects=False) as http:
                response = await http.post(
                    f"https://api.loganalytics.azure.com/v1{resource_id}/query",
                    headers={"Authorization": f"Bearer {token.token}", "Prefer": "wait=25"},
                    json={"query": build_query(source, range_key, ip), "timespan": f"PT{minutes * 2}M"},
                )
        if response.status_code != 200:
            base.status = {401: "authentication_failure", 403: "permission_failure", 400: "source_unavailable",
                           404: "source_unavailable"}.get(response.status_code, "provider_error")
            return base
        status, sections = parse_sections(response.json())
    except AzureError:
        base.status = "authentication_failure"
        return base
    except (httpx.HTTPError, TimeoutError, ValueError):
        return base
    analysis = analyze(source, range_key, sections, manual)
    base.status = status
    if status == "no_data":
        base.visibility = ["insufficient_telemetry"]
        base.limitations.append("No matching log records were found for this resource and time range.")
    base.current, base.previous = analysis["current"], analysis["previous"]
    base.sources, base.anomalies = analysis["sources"], analysis["anomalies"]
    base.timeline = sorted(sections["timeline"], key=lambda row: row.key)
    base.destinations, base.ports = sections["destination"], sections["port"]
    base.paths, base.statuses = sections["path"], sections["status"]
    base.limitations.append("Query strings are removed from request paths before they leave Log Analytics.")
    return base


async def manual_classifications(db, client_id, subscription_id, ips: list[str] | None = None) -> dict[str, str]:
    query = select(MonitoringIpRecord.ip, MonitoringIpRecord.classification).where(
        MonitoringIpRecord.client_id == client_id, MonitoringIpRecord.subscription_id == subscription_id,
        MonitoringIpRecord.classification.is_not(None),
    )
    if ips is not None:
        query = query.where(MonitoringIpRecord.ip.in_(ips[:200]))
    return {ip: classification for ip, classification in (await db.execute(query.limit(5000))).all()}


async def store_ip_records(db, client_id, subscription_id, result: TrafficResult, now: datetime):
    for item in result.sources[:25]:
        values = dict(
            last_seen_at=now, requests=item.requests, bytes_total=item.bytes_in + item.bytes_out, denied=item.denied,
            errors=item.errors, auth_failures=item.auth_failures, distinct_paths=min(item.paths, 2 ** 31 - 1),
            last_resource_id=result.resource_id, last_source=result.source,
            auto_classification=item.auto_classification, indicators=item.indicators,
        )
        await db.execute(insert(MonitoringIpRecord).values(
            client_id=client_id, subscription_id=subscription_id, ip=item.key, first_seen_at=now, **values,
        ).on_conflict_do_update(index_elements=[MonitoringIpRecord.client_id, MonitoringIpRecord.subscription_id,
                                                MonitoringIpRecord.ip], set_=values))
    # Unclassified IP summaries are transient and re-derivable from Log Analytics; reviewed IPs are kept.
    await db.execute(delete(MonitoringIpRecord).where(
        MonitoringIpRecord.client_id == client_id, MonitoringIpRecord.subscription_id == subscription_id,
        MonitoringIpRecord.classification.is_(None),
        MonitoringIpRecord.last_seen_at < now - timedelta(days=IP_RETENTION_DAYS),
    ))


def source_kind_for(resource_id: str, source: str) -> str:
    return f"traffic:{stable_key(resource_id, source)[:48]}"


SCHEDULED_RANGE = "1h"


async def record_traffic(db, client_id, subscription_id, result: TrafficResult, resource: dict, cooldown: int):
    """Persist IP summaries and publish traffic alerts in their own transaction.

    Only the scheduled window (1 hour, all IPs) maintains alerts and IP counters, so an ad-hoc query over a
    different range or a single IP cannot overwrite evidence or auto-resolve the scheduled alerts.
    """
    if result.status not in {"ok", "partial_failure"} or result.range != SCHEDULED_RANGE or result.ip is not None:
        return {}
    now = datetime.now(timezone.utc)
    await store_ip_records(db, client_id, subscription_id, result, now)
    counts = await publish_signals(db, client_id, subscription_id, source_kind_for(result.resource_id, result.source),
                                   traffic_signals(result, resource), now=now, cooldown_minutes=cooldown,
                                   complete=result.status == "ok")
    await db.commit()
    return counts


def validate_ip(value: str) -> str:
    try:
        return str(ip_address(value))
    except ValueError:
        raise HTTPException(422, "Enter a valid IPv4 or IPv6 address") from None


async def inventory_resource(db, client_id, subscription_id: str, resource_id: str) -> dict:
    prefix = f"/subscriptions/{subscription_id}/"
    if (not resource_id.casefold().startswith(prefix) or not RESOURCE_ID.fullmatch(resource_id)
            or any(segment in {".", ".."} for segment in resource_id.split("/"))):
        raise HTTPException(404, "Resource not found in this subscription inventory")
    snapshot = await db.get(AzureInventorySnapshot, (client_id, UUID(subscription_id)))
    resource = next((item for item in (snapshot.resources if snapshot and snapshot.last_success_at else [])
                     if str(item.get("id", "")).casefold() == resource_id.casefold()), None)
    if resource is None:
        raise HTTPException(404, "Resource not found in this subscription inventory")
    return resource


async def evaluate_traffic_sources(db: AsyncSession, client_id: UUID, subscription_id: UUID, credentials: dict):
    """Scheduled evaluation of the configured traffic sources (bounded, sequential, 1-hour window)."""
    settings = await db.get(MonitoringSettings, (client_id, subscription_id))
    if settings is None or not settings.traffic_sources:
        return
    snapshot = await db.get(AzureInventorySnapshot, (client_id, subscription_id))
    inventory = {str(item.get("id", "")).casefold(): item for item in (snapshot.resources if snapshot else [])}
    configured = [dict(item) for item in settings.traffic_sources[:5]]
    cooldown = settings.alert_cooldown_minutes
    await db.rollback()
    for item in configured:
        resource = inventory.get(str(item.get("resource_id", "")).casefold())
        if resource is None or item.get("source") not in VISIBILITY:
            continue
        manual = await manual_classifications(db, client_id, subscription_id)
        await db.rollback()
        result = await query_traffic(credentials, resource["id"], item["source"], SCHEDULED_RANGE, manual=manual)
        try:
            await record_traffic(db, client_id, subscription_id, result, resource, cooldown)
        except Exception as error:  # keep other sources running
            await db.rollback()
            logger.warning("Scheduled traffic evaluation failed (%s)", type(error).__name__)


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

class TrafficQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: str = Field(min_length=1, max_length=1024)
    source: Source
    range: RangeKey = "1h"
    ip: str | None = Field(default=None, max_length=45)


@router.post("/network/traffic/query", response_model=TrafficResult)
async def traffic_query(payload: TrafficQuery, request: Request, subscription_id: UUID | None = None,
                        client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    connection = await db.get(AzureConnection, client_id)
    values = await connection_values(db, client_id, connection) if connection else None
    selected = select_subscription(values, subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    resource = await inventory_resource(db, client_id, selected, payload.resource_id)
    if str(resource.get("type") or "").casefold() not in SOURCE_TYPES[payload.source]:
        raise HTTPException(422, "Select a resource that produces the chosen log source, or its Log Analytics workspace")
    ip = validate_ip(payload.ip) if payload.ip else None
    settings = await db.get(MonitoringSettings, (client_id, UUID(selected)))
    cooldown = settings.alert_cooldown_minutes if settings else 60
    manual = await manual_classifications(db, client_id, UUID(selected))
    ciphertext = connection.ciphertext
    await db.rollback()
    result = await query_traffic(values, resource["id"], payload.source, payload.range, ip, manual)
    account = await confirm_active_connection(db, request, client_id, ciphertext)
    audit(db, "query_azure_traffic", account, client_id, f"{selected}:{payload.source}:{payload.range}",
          "success" if result.status in {"ok", "no_data"} else "failed")
    await db.commit()
    result.alerts = await record_traffic(db, client_id, UUID(selected), result, resource, cooldown)
    return result


class IpRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    ip: str
    first_seen_at: datetime
    last_seen_at: datetime
    requests: int
    bytes_total: int
    denied: int
    errors: int
    auth_failures: int
    distinct_paths: int
    last_resource_id: str | None
    last_source: str | None
    auto_classification: str
    indicators: list
    classification: str | None
    classification_note: str | None
    classified_at: datetime | None


class IpDetail(IpRecordRead):
    scope: str
    alerts: list[AlertRead]
    recommended_response: list[str]


class IpPage(BaseModel):
    ips: list[IpRecordRead]
    has_next: bool


class IpClassificationWrite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    classification: Literal["normal", "unusual", "suspicious", "confirmed_malicious", "trusted", "blocked", "unknown"]
    note: str = Field(min_length=3, max_length=2000)


async def subscription_uuid(db, client_id, subscription_id) -> UUID:
    selected = select_subscription(await connection_values(db, client_id), subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    return UUID(selected)


@router.get("/network/ips", response_model=IpPage)
async def list_ips(subscription_id: UUID | None = None,
                   classification: str | None = Query(default=None, max_length=24),
                   search: str | None = Query(default=None, max_length=45), page: int = Query(default=1, ge=1, le=200),
                   client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    selected = await subscription_uuid(db, client_id, subscription_id)
    query = select(MonitoringIpRecord).where(MonitoringIpRecord.client_id == client_id,
                                             MonitoringIpRecord.subscription_id == selected)
    if classification:
        query = query.where(or_(MonitoringIpRecord.classification == classification,
                                and_(MonitoringIpRecord.classification.is_(None),
                                     MonitoringIpRecord.auto_classification == classification)))
    if search:
        query = query.where(MonitoringIpRecord.ip.startswith(search.strip()))
    rows = (await db.scalars(query.order_by(MonitoringIpRecord.last_seen_at.desc(), MonitoringIpRecord.requests.desc())
                             .offset((page - 1) * 50).limit(51))).all()
    return IpPage(ips=[IpRecordRead.model_validate(row) for row in rows[:50]], has_next=len(rows) > 50)


def ip_response_steps(record) -> list[str]:
    steps = [
        "Validate IP ownership (WHOIS/ASN) and whether it is a trusted integration, corporate NAT/VPN, or monitoring service.",
        "Review WAF and firewall events and the endpoints this IP accessed in Traffic Analysis.",
        "Check Dedicated Core for related identity evidence (sign-ins from this IP).",
    ]
    if record.auto_classification == "suspicious" or record.classification in {"suspicious", "confirmed_malicious"}:
        steps.append("If abuse is confirmed, request a block at the layer on the traffic path: WAF custom rule for "
                     "HTTP traffic, Azure Firewall or NSG deny rule for network traffic. Blocking requires approval.")
        steps.append("Before blocking, confirm the IP is not shared by legitimate customers or multiple applications.")
    return steps


@router.get("/network/ips/{ip}", response_model=IpDetail)
async def read_ip(ip: str = Path(max_length=45), subscription_id: UUID | None = None,
                  client_id: UUID = Depends(client_access), db: AsyncSession = Depends(get_db)):
    ip = validate_ip(ip)
    selected = await subscription_uuid(db, client_id, subscription_id)
    record = await db.get(MonitoringIpRecord, (client_id, selected, ip))
    if record is None:
        raise HTTPException(404, "No traffic has been recorded for this IP in the last 7 days")
    alerts = (await db.scalars(select(MonitoringAlert).where(
        MonitoringAlert.client_id == client_id, MonitoringAlert.subscription_id == selected,
        MonitoringAlert.category == "suspicious_ip", MonitoringAlert.evidence["ip"].astext == ip,
    ).order_by(MonitoringAlert.last_detected_at.desc()).limit(20))).all()
    return IpDetail(**IpRecordRead.model_validate(record).model_dump(), scope=ip_scope(ip) or "public",
                    alerts=[AlertRead.model_validate(alert) for alert in alerts],
                    recommended_response=ip_response_steps(record))


@router.put("/network/ips/{ip}/classification", response_model=IpRecordRead)
async def classify(payload: IpClassificationWrite, request: Request, ip: str = Path(max_length=45),
                   subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                   db: AsyncSession = Depends(get_db)):
    require_editor(request)
    ip = validate_ip(ip)
    selected = await subscription_uuid(db, client_id, subscription_id)
    record = await db.get(MonitoringIpRecord, (client_id, selected, ip), with_for_update=True)
    if record is None:
        raise HTTPException(404, "No traffic has been recorded for this IP in the last 7 days")
    record.classification = None if payload.classification == "unknown" else payload.classification
    record.classification_note = payload.note
    record.classified_by = request.state.account.id
    record.classified_at = datetime.now(timezone.utc)
    audit(db, f"classify_ip:{payload.classification}", request.state.account, client_id, ip)
    result = IpRecordRead.model_validate(record)
    await db.commit()
    return result


@router.get("/network/ips-summary")
async def ip_summary(subscription_id: UUID | None = None, client_id: UUID = Depends(client_access),
                     db: AsyncSession = Depends(get_db)):
    selected = await subscription_uuid(db, client_id, subscription_id)
    rows = (await db.execute(select(
        func.coalesce(MonitoringIpRecord.classification, MonitoringIpRecord.auto_classification), func.count(),
    ).where(MonitoringIpRecord.client_id == client_id, MonitoringIpRecord.subscription_id == selected)
        .group_by(func.coalesce(MonitoringIpRecord.classification, MonitoringIpRecord.auto_classification)))).all()
    return {name: count for name, count in rows}

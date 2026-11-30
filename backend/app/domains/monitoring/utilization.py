"""Read-only 90-day utilization summaries for capacity forecasting and unused-resource analysis.

Azure Monitor keeps platform metrics for 93 days, so the 90-day view is retrieved from the
provider at daily granularity and reduced to compact 30/60/90-day summaries plus the last
30 daily values. No raw metric history is stored.
"""

from __future__ import annotations

import asyncio
import math
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

from app.domains.cost.azure_cost_management_adapter import AzureCostManagementAdapter
from .azure_monitor_adapter import AzureMonitorAdapter
from .network import NETWORK_API
from .telemetry import ARM, ARM_RESOURCE_ID, METRIC_DEFINITIONS_API_VERSION, metric_definitions, request_json, summarize_states

MAX_RESOURCES = 80
CONCURRENCY = 6
PERIODS = (30, 60, 90)
DISK_API = "2024-03-02"
VM_API = "2024-07-01"
DAILY_PROFILES = {
    "microsoft.compute/virtualmachines": {
        "Average": ("Percentage CPU",), "Maximum": ("Percentage CPU",),
        "Total": ("Network In Total", "Network Out Total"),
    },
    "microsoft.web/sites": {"Total": ("Requests", "Http5xx", "BytesSent"), "Average": ("HttpResponseTime",)},
    "microsoft.web/serverfarms": {"Average": ("CpuPercentage", "MemoryPercentage")},
    "microsoft.sql/servers/databases": {
        "Average": ("cpu_percent",), "Maximum": ("storage_percent",), "Total": ("connection_successful",),
    },
    "microsoft.dbforpostgresql/flexibleservers": {
        "Average": ("cpu_percent", "memory_percent", "active_connections"), "Maximum": ("storage_percent",),
    },
    "microsoft.dbformysql/flexibleservers": {
        "Average": ("cpu_percent", "memory_percent", "active_connections"), "Maximum": ("storage_percent",),
    },
    "microsoft.storage/storageaccounts": {"Average": ("UsedCapacity",), "Total": ("Transactions",)},
    "microsoft.app/containerapps": {"Total": ("Requests",), "Maximum": ("Replicas",)},
    "microsoft.network/loadbalancers": {"Total": ("ByteCount",)},
    "microsoft.network/natgateways": {"Total": ("ByteCount",)},
    "microsoft.network/applicationgateways": {"Total": ("TotalRequests",)},
}
STATE_PROBES = {
    "microsoft.compute/disks": DISK_API,
    "microsoft.network/publicipaddresses": NETWORK_API,
    "microsoft.network/networkinterfaces": NETWORK_API,
    "microsoft.network/loadbalancers": NETWORK_API,
    "microsoft.network/natgateways": NETWORK_API,
    "microsoft.network/applicationgateways": NETWORK_API,
}
# Activity floors used to find the last meaningful day of activity per metric.
ACTIVITY_FLOOR = {"percentage cpu": 5.0, "cpupercentage": 5.0, "cpu_percent": 5.0}


def compact(value: float) -> float:
    return float(f"{value:.6g}")


def daily_values(payload: dict, name: str, aggregation: str) -> tuple[list[tuple[date, float]], str | None]:
    for item in payload.get("value") or []:
        if not isinstance(item, dict) or str((item.get("name") or {}).get("value", "")).casefold() != name.casefold():
            continue
        series = item.get("timeseries")
        if not isinstance(series, list) or len(series) != 1 or not isinstance(series[0], dict):
            return [], None
        values = {}
        for row in series[0].get("data") or []:
            if not isinstance(row, dict):
                continue
            value = row.get(aggregation.lower())
            try:
                moment = datetime.fromisoformat(str(row.get("timeStamp")).replace("Z", "+00:00"))
            except ValueError:
                continue
            if moment.tzinfo is None or type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e30:
                continue
            values[moment.astimezone(timezone.utc).date()] = float(value)
        unit = item.get("unit")
        return sorted(values.items()), unit[:40] if isinstance(unit, str) else None
    return [], None


def summarize_daily(points: list[tuple[date, float]], end: date, metric: str) -> dict:
    floor = ACTIVITY_FLOOR.get(metric.casefold(), 0.0)
    periods = {}
    for period in PERIODS:
        start = end - timedelta(days=period)
        values = [(day, value) for day, value in points if start < day <= end]
        if not values:
            periods[str(period)] = {"days": 0}
            continue
        numbers = [value for _, value in values]
        active = [day for day, value in values if value > floor]
        periods[str(period)] = {
            "days": len(values), "avg": compact(sum(numbers) / len(numbers)), "max": compact(max(numbers)),
            "min": compact(min(numbers)), "sum": compact(sum(numbers)),
            "last_active": active[-1].isoformat() if active else None,
        }
    return periods


def state_from_payload(kind: str, payload: dict) -> dict:
    props = payload.get("properties") if isinstance(payload.get("properties"), dict) else {}
    if kind == "microsoft.compute/disks":
        sku = payload.get("sku") if isinstance(payload.get("sku"), dict) else {}
        return {
            "disk_state": str(props.get("diskState") or "")[:40] or None,
            "managed_by": bool(payload.get("managedBy")),
            "size_gb": props.get("diskSizeGB") if type(props.get("diskSizeGB")) is int else None,
            "sku": str(sku.get("name") or "")[:40] or None,
            "created_at": str(props.get("timeCreated") or "")[:40] or None,
        }
    if kind == "microsoft.network/publicipaddresses":
        return {"associated": bool(props.get("ipConfiguration") or props.get("natGateway"))}
    if kind == "microsoft.network/networkinterfaces":
        return {"attached": bool(props.get("virtualMachine") or props.get("privateEndpoint")
                                 or props.get("privateLinkService"))}
    if kind in {"microsoft.network/loadbalancers", "microsoft.network/applicationgateways"}:
        backends = 0
        for pool in props.get("backendAddressPools") or []:
            details = pool.get("properties") if isinstance(pool, dict) and isinstance(pool.get("properties"), dict) else {}
            for key in ("backendIPConfigurations", "loadBalancerBackendAddresses", "backendAddresses"):
                if isinstance(details.get(key), list):
                    backends += len(details[key])
        return {"associated": backends > 0, "backend_count": backends,
                "association_detail": None if backends else "No backend pool members were found."}
    if kind == "microsoft.network/natgateways":
        subnets = props.get("subnets") if isinstance(props.get("subnets"), list) else []
        return {"associated": bool(subnets), "subnet_count": len(subnets),
                "association_detail": None if subnets else "NAT gateway is not associated with any subnet."}
    return {}


def power_state(payload: dict) -> str | None:
    for status in payload.get("statuses") or []:
        code = str(status.get("code") or "") if isinstance(status, dict) else ""
        if code.startswith("PowerState/"):
            return code.removeprefix("PowerState/")[:30]
    return None


async def collect_resource(resource, http, semaphore, headers, timespan, end_day):
    row = {key: resource.get(key) for key in ("id", "name", "type", "location", "resource_group", "tags")}
    resource_id = row["id"]
    kind = str(row.get("type") or "").casefold()
    url = f"{ARM}{quote(resource_id, safe='/')}"
    states = []
    state = {}
    if kind in STATE_PROBES:
        status, payload = await request_json(http, semaphore, url, {"api-version": STATE_PROBES[kind]}, headers)
        states.append(status)
        if status == "synced":
            state = state_from_payload(kind, payload)
    if kind == "microsoft.compute/virtualmachines":
        status, payload = await request_json(http, semaphore, f"{url}/instanceView", {"api-version": VM_API}, headers)
        states.append(status)
        if status == "synced":
            state["power_state"] = power_state(payload)
    metrics = []
    profiles = DAILY_PROFILES.get(kind, {})
    if profiles:
        definition_status, definition_payload = await request_json(
            http, semaphore, f"{url}/providers/microsoft.insights/metricDefinitions",
            {"api-version": METRIC_DEFINITIONS_API_VERSION}, headers,
        )
        definitions = metric_definitions(definition_payload) if definition_status == "synced" else None
        states.append(definition_status if definitions is not None or definition_status != "synced" else "provider_error")
        supported = {}
        for aggregation, names in profiles.items():
            allowed = tuple(name for name in names if definitions and name.casefold() in definitions and (
                not definitions[name.casefold()] or aggregation.casefold() in definitions[name.casefold()]))
            if allowed:
                supported[aggregation] = allowed
        responses = await asyncio.gather(*(request_json(
            http, semaphore, f"{url}/providers/microsoft.insights/metrics",
            {"api-version": AzureMonitorAdapter.METRICS_API_VERSION, "metricnames": ",".join(names),
             "timespan": timespan, "interval": "P1D", "aggregation": aggregation}, headers,
        ) for aggregation, names in supported.items()))
        for (aggregation, names), (status, payload) in zip(supported.items(), responses):
            states.append(status)
            if status != "synced":
                continue
            for name in names:
                points, unit = daily_values(payload, name, aggregation)
                metrics.append({
                    "name": name, "aggregation": aggregation.lower(), "unit": unit, "days_with_data": len(points),
                    "periods": summarize_daily(points, end_day, name),
                    "daily": [[day.isoformat(), compact(value)] for day, value in points[-30:]],
                })
    return dict(row, state=state, metrics=metrics, collection_status=summarize_states(states) if states else "unsupported"), states


async def collect_costs(subscription_id: str, http, headers: dict, start: date, end: date) -> dict:
    token = str(headers.get("Authorization", "")).removeprefix("Bearer ")
    try:
        return await AzureCostManagementAdapter().resource_costs(subscription_id=subscription_id, token=token,
                                                                 start_date=start, end_date=end, client=http)
    except Exception:  # cost is optional evidence; never fail utilization collection because of it
        return {"available": False, "error": "Azure Cost Management did not return resource costs"}


async def collect_utilization(subscription_id: str, resources: list[dict], http, headers):
    end = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=90)
    timespan = AzureMonitorAdapter()._format_timespan(start_time=start, end_time=end)
    eligible = [
        resource for resource in resources
        if isinstance(resource.get("id"), str) and ARM_RESOURCE_ID.fullmatch(resource["id"])
        and str(resource.get("type") or "").casefold() in (DAILY_PROFILES.keys() | STATE_PROBES.keys())
    ]
    eligible.sort(key=lambda item: (str(item.get("type") or "").casefold(), str(item.get("id")).casefold()))
    selected = eligible[:MAX_RESOURCES]
    semaphore = asyncio.Semaphore(CONCURRENCY)
    end_day = (end - timedelta(days=1)).date()
    results, costs = await asyncio.gather(
        asyncio.gather(*(collect_resource(item, http, semaphore, headers, timespan, end_day) for item in selected)),
        collect_costs(subscription_id, http, headers, end_day - timedelta(days=29), end_day),
    )
    plan_sites = {}
    for resource in resources:
        if str(resource.get("type") or "").casefold() == "microsoft.web/serverfarms":
            plan_sites.setdefault(str(resource["id"]).casefold(), 0)
    for resource in resources:
        farm = (resource.get("properties") or {}).get("serverFarmId")
        if str(resource.get("type") or "").casefold() == "microsoft.web/sites" and isinstance(farm, str):
            plan_sites[farm.casefold()] = plan_sites.get(farm.casefold(), 0) + 1
    limitations = [
        "Utilization uses Azure Monitor daily aggregates for the previous 90 days; only compact summaries are saved.",
        "Days without a provider value are treated as missing, never as zero utilization.",
        "Attachment and power state reflect the moment of collection.",
    ]
    if len(eligible) > MAX_RESOURCES:
        limitations.append(f"Analyzed the first {MAX_RESOURCES} of {len(eligible)} eligible resources.")
    if not costs.get("available"):
        limitations.append(f"Cost data unavailable: {costs.get('error') or 'not returned'}. "
                           f"Cost Management Reader is required for savings estimates.")
    status = summarize_states([state for _, states in results for state in states]) if results else "synced"
    payload = {
        "resources": [row for row, _ in results], "plan_site_counts": plan_sites,
        "costs": costs.get("costs", {}) if costs.get("available") else {},
        "cost_currency": costs.get("currency"), "cost_period": costs.get("period"),
        "cost_status": "available" if costs.get("available") else "unavailable",
        "period_end": end_day.isoformat(),
    }
    return status, payload, limitations

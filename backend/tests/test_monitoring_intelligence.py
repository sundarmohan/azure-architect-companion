"""Detection rules, threshold evaluation, deduplication keys, prediction and network intelligence."""

import asyncio
from datetime import date, datetime, timedelta, timezone

import httpx

from app.domains.monitoring import engine
from app.domains.monitoring.identity_signals import correlate
from app.domains.monitoring.traffic import TrafficRow, analyze, build_query, classify_ip, parse_sections
from app.domains.monitoring.utilization import collect_utilization, summarize_daily

SUB = "00000000-0000-0000-0000-000000000000"
NOW = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
VM_ID = f"/subscriptions/{SUB}/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/vm"


def hourly(values, end=NOW):
    return [{"timestamp": (end - timedelta(hours=len(values) - 1 - index)).isoformat(), "value": value}
            for index, value in enumerate(values)]


def vm(values, metric="Percentage CPU", aggregation="average", unit="Percent", **extra):
    return {"id": VM_ID, "name": "vm", "type": "Microsoft.Compute/virtualMachines", "health": "available",
            "health_status": "synced", "metrics_status": "synced",
            "metrics": [{"name": metric, "aggregation": aggregation, "unit": unit, "points": hourly(values)}], **extra}


def test_default_threshold_requires_sustained_breach():
    single_spike = vm([40, 40, 95])
    evaluations, signals = engine.evaluate_rules([single_spike], [], True, NOW, set(), {})
    assert evaluations[0]["status"] == "within" or evaluations[0]["level"] is None
    assert signals == []

    sustained = vm([40, 95, 96])
    evaluations, signals = engine.evaluate_rules([sustained], [], True, NOW, set(), {})
    assert evaluations[0]["level"] == "critical"
    assert signals[0].category == "cpu_risk" and signals[0].severity == "high"
    assert signals[0].method == "sustained_threshold"
    assert signals[0].recommendation["portal_link"].endswith("/overview")

    warning = vm([40, 80, 81])
    _, signals = engine.evaluate_rules([warning], [], True, NOW, set(), {})
    assert signals[0].severity == "medium" and signals[0].evidence["level"] == "warning"


def test_resource_rule_overrides_default_and_disabled_rule_suppresses_it():
    resource = vm([95, 95, 95])
    override = engine.ThresholdRule("resource", VM_ID.upper(), "Percentage CPU", "average", "above", None, 99, 1)
    _, signals = engine.evaluate_rules([resource], [override], True, NOW, set(), {})
    assert signals == []
    disabled = engine.ThresholdRule("resource_type", "microsoft.compute/virtualmachines", "Percentage CPU",
                                    "average", "above", 50, 60, 1, enabled=False)
    evaluations, signals = engine.evaluate_rules([resource], [disabled], True, NOW, set(), {})
    assert evaluations == [] and signals == []
    _, signals = engine.evaluate_rules([resource], [], False, NOW, set(), {})
    assert signals == []


def test_critical_resource_and_production_raise_severity():
    resource = vm([95, 95, 95])
    _, signals = engine.evaluate_rules([resource], [], True, NOW, {VM_ID.casefold()}, {})
    assert signals[0].severity == "critical"
    _, signals = engine.evaluate_rules([resource], [], True, NOW, set(), {VM_ID.casefold(): "Production"})
    assert signals[0].severity == "critical"


def test_stale_samples_do_not_alert():
    resource = vm([95, 95, 95])
    evaluations, signals = engine.evaluate_rules([resource], [], True, NOW + timedelta(hours=6), set(), {})
    assert signals == []
    # Stale evidence holds an open alert instead of counting as recovery.
    _, fresh = engine.evaluate_rules([resource], [], True, NOW, set(), {})
    held = {item.get("hold_key") for item in evaluations}
    assert fresh and {signal.dedup_key for signal in fresh} <= held


def test_dedup_key_is_stable_and_case_insensitive():
    first = engine.Signal(("/A/B", "CPU"), "cpu_risk", "high", "m", "s", "t", "s")
    second = engine.Signal(("/a/b", "cpu"), "cpu_risk", "low", "m", "s", "t2", "s2")
    other = engine.Signal(("/a/b", "cpu"), "memory_risk", "low", "m", "s", "t", "s")
    assert first.dedup_key == second.dedup_key != other.dedup_key


def test_health_signals_distinguish_provider_health_and_missing_telemetry():
    degraded = vm([10] * 3, health="degraded")
    signals = engine.health_signals([degraded], set(), NOW)
    assert [signal.source for signal in signals] == ["azure_resource_health"]
    silent = {**vm([10]), "metrics_status": "no_data", "metrics": []}
    assert engine.health_signals([silent], set(), NOW) == []
    signals = engine.health_signals([silent], {VM_ID.casefold()}, NOW)
    assert signals[0].method == "missing_telemetry" and signals[0].category == "resource_health"


def test_anomaly_detection_explains_baseline_and_requires_history():
    baseline = [20, 22, 21, 19, 20, 21, 22, 20, 21, 19, 20, 22, 21, 20]
    rows = engine.detect_anomalies([vm(baseline + [21, 70, 85])], sensitivity=3)
    anomaly = next(row for row in rows if row["status"] == "anomaly")
    assert anomaly["pattern"] == "Sudden CPU increase"
    assert anomaly["confidence"] == "high" and anomaly["duration_hours"] >= 2
    assert "baseline average" in anomaly["explanation"]
    assert "not classified as a security threat" in anomaly["note"]
    assert engine.detect_anomalies([vm([20, 21, 90])])[0]["status"] == "insufficient_baseline"
    quiet = engine.detect_anomalies([vm(baseline + [21, 22, 23])])
    assert all(row["status"] != "anomaly" for row in quiet)


def test_correlated_anomalies_raise_a_combined_signal():
    resource = vm([20] * 14 + [20, 80, 90])
    resource["metrics"].append({"name": "Network In Total", "aggregation": "total", "unit": "Bytes",
                                "points": hourly([1e8] * 14 + [1e8, 9e8, 1e9])})
    anomalies = engine.detect_anomalies([resource])
    signals = engine.anomaly_signals(anomalies, {VM_ID.casefold(): resource})
    assert any(signal.method == "correlated_metric" for signal in signals)


def daily(values, end=date(2026, 11, 29)):
    return [[(end - timedelta(days=len(values) - 1 - index)).isoformat(), value] for index, value in enumerate(values)]


def test_forecast_follows_documented_example_and_refuses_weak_evidence():
    series = daily([66 + 2 * index for index in range(8)])  # reaches 80 today, growing 2/day
    result = engine.forecast(series, 90, 7, 7, date(2026, 11, 30))
    assert result["status"] == "at_risk"
    assert abs(result["days_to_threshold"] - 6) <= 1.1
    assert result["confidence"] in {"medium", "high"} and result["assumptions"]
    assert engine.forecast(series[:3], 90, 7, 7, date(2026, 11, 30))["status"] == "insufficient_data"
    assert engine.forecast(series, 90, 7, 7, date(2026, 12, 10))["status"] == "stale"
    assert engine.forecast(daily([50] * 10), 90, 7, 7, date(2026, 11, 30))["status"] == "stable"
    assert engine.forecast(daily([95] * 10), 90, 7, 7, date(2026, 11, 30))["status"] == "threshold_exceeded"


def period(days, avg, maximum, total=None):
    return {"days": days, "avg": avg, "max": maximum, "min": 0, "sum": total if total is not None else avg * days,
            "last_active": None}


def test_unused_classification_is_resource_specific_and_never_assumes_zero():
    disk = {"id": "/d", "type": "Microsoft.Compute/disks", "state": {"disk_state": "Unattached", "managed_by": False}}
    assert engine.classify_unused(disk)["classification"] == "inactive_association"
    attached = {**disk, "state": {"disk_state": "Attached", "managed_by": True}}
    assert engine.classify_unused(attached) is None
    idle_vm = {"id": VM_ID, "type": "Microsoft.Compute/virtualMachines", "state": {"power_state": "running"},
               "metrics": [
                   {"name": "Percentage CPU", "aggregation": "average", "periods": {"90": period(89, 0.5, 1)}},
                   {"name": "Percentage CPU", "aggregation": "maximum", "periods": {"90": period(89, 2, 3)}},
                   {"name": "Network In Total", "aggregation": "total", "periods": {"90": period(89, 1000, 2000)}},
               ]}
    assert engine.classify_unused(idle_vm) == {
        "classification": "potentially_unused", "confidence": "high", "reasons": engine.classify_unused(idle_vm)["reasons"],
    }
    missing = {**idle_vm, "metrics": []}
    assert engine.classify_unused(missing)["classification"] == "insufficient_data"
    short = {**idle_vm, "metrics": [{"name": "Percentage CPU", "aggregation": "average", "periods": {"90": period(30, 0.5, 1)}}]}
    assert engine.classify_unused(short)["classification"] == "insufficient_data"
    standby = {**idle_vm, "tags": {"role": "dr-standby"}}
    assert engine.classify_unused(standby)["classification"] == "requires_manual_review"
    deallocated = {**idle_vm, "state": {"power_state": "deallocated"}}
    assert engine.classify_unused(deallocated)["classification"] == "requires_manual_review"
    plan = {"id": "/plan", "type": "Microsoft.Web/serverfarms", "metrics": []}
    assert engine.classify_unused(plan, 90, {"/plan": 0})["classification"] == "inactive_association"


def test_exposure_findings_flag_sensitive_ports_and_missing_nsg():
    nsg = {"id": "/nsg", "name": "nsg", "type": "microsoft.network/networksecuritygroups", "properties": {
        "custom_rules": [
            {"name": "ssh", "access": "Allow", "direction": "Inbound", "internet_source": True,
             "destination_ports": ["20-23"], "priority": 100},
            {"name": "web", "access": "Allow", "direction": "Inbound", "internet_source": True,
             "destination_ports": ["443"], "priority": 110},
            {"name": "internal", "access": "Allow", "direction": "Inbound", "internet_source": False,
             "destination_ports": ["*"], "priority": 120},
        ]}}
    subnet = {"id": "/vnet/subnets/app", "name": "app", "type": "microsoft.network/virtualnetworks/subnets",
              "properties": {}}
    bastion = {"id": "/vnet/subnets/AzureBastionSubnet", "name": "AzureBastionSubnet",
               "type": "microsoft.network/virtualnetworks/subnets", "properties": {}}
    findings = engine.exposure_findings([nsg, subnet, bastion], [])
    codes = sorted(item["code"] for item in findings)
    assert codes == ["nsg_internet_inbound", "nsg_sensitive_internet_inbound", "subnet_without_nsg"]
    assert findings[0]["severity"] == "high" and "22 (SSH)" in findings[0]["title"]
    assert all(item["verification"] == "configuration_only" for item in findings)
    assert len(engine.exposure_signals(findings)) == 3


def test_collection_failures_are_monitoring_failures_not_resource_failures():
    signals = engine.collection_signals([
        {"kind": "monitoring", "status": "authentication_failure", "last_success_at": NOW.isoformat()},
        {"kind": "network", "status": "synced", "last_success_at": (NOW - timedelta(days=3)).isoformat()},
    ], NOW, 15)
    assert {signal.category for signal in signals} == {"monitoring_failure"}
    assert {signal.method for signal in signals} == {"collection_failure", "missing_telemetry"}


def test_traffic_query_is_aggregated_and_strips_query_strings():
    query = build_query("app_gateway", "1h", "203.0.113.7")
    assert "summarize" in query and "top 25 by requests" in query and "take 200" in query
    assert 'split(Path, "?")[0]' in query and '"203.0.113.7"' in query
    assert "ago(120m)" in query


def table(rows):
    return {"tables": [{"name": "PrimaryResult", "columns": [{"name": name} for name in (
        "section", "key", "requests", "bytes_in", "bytes_out", "denied", "errors", "auth_failures", "paths")],
        "rows": rows}]}


def test_traffic_spike_is_not_declared_an_attack_without_evidence():
    status, sections = parse_sections(table([
        ["period", "current", 80000, 1, 1, 0, 10, 0, 5],
        ["period", "previous", 5000, 1, 1, 0, 2, 0, 5],
        ["source", "198.51.100.4", 30000, 1, 1, 0, 0, 0, 3],
        ["source", "not-an-ip", 1, 0, 0, 0, 0, 0, 0],
        ["bogus", "x", 1, 0, 0, 0, 0, 0, 0],
    ]))
    assert status == "partial_failure"
    result = analyze("app_gateway", "1h", sections)
    spike = result["anomalies"][0]
    assert spike.kind == "traffic_spike" and spike.classification == "unusual_traffic_spike"
    assert spike.multiplier == 16.0 and spike.confidence == "high"
    assert [item.key for item in result["sources"]] == ["198.51.100.4"]
    assert result["sources"][0].auto_classification == "unusual"


def test_ip_classification_requires_multiple_indicators_and_never_confirms_malice():
    row = TrafficRow(key="198.51.100.9", requests=5000, denied=40, auth_failures=30, paths=40)
    classification, indicators = classify_ip(row, 10000)
    assert classification == "suspicious" and len(indicators) >= 3
    assert classify_ip(TrafficRow(key="x", requests=10), 1000) == ("normal", [])


def test_identity_correlation_labels_provider_evidence():
    detections = [{"userPrincipalName": f"user{index}@example.com", "ipAddress": "203.0.113.5",
                   "riskEventType": "unfamiliarFeatures", "riskLevel": "medium"} for index in range(3)]
    result = correlate(
        [{"userPrincipalName": "user0@example.com", "riskState": "atRisk", "riskLevel": "high"}],
        detections, [{"serviceSource": "microsoftDefenderForOffice365", "title": "Phish", "evidence": [
            {"@odata.type": "#microsoft.graph.security.userEvidence",
             "userAccount": {"userPrincipalName": "user0@example.com"}}]}],
        {"203.0.113.5": "suspicious"},
    )
    kinds = {item["kind"] for item in result["indicators"]}
    assert {"ip_multiple_accounts", "suspicious_ip_with_identity_risk"} <= kinds
    assert result["risky_users"][0]["assessment"] == "Requires investigation"
    assert result["security_alerts"][0]["signal_type"] == "email_security_signal"
    assert result["risk_detections"][0]["observed_in_traffic"] == "suspicious"


def test_daily_summaries_cover_30_60_90_days():
    end = date(2026, 11, 29)
    points = [(end - timedelta(days=offset), 1.0 if offset < 10 else 0.0) for offset in range(90)]
    summary = summarize_daily(sorted(points), end, "Requests")
    assert summary["30"]["days"] == 30 and summary["90"]["days"] == 90
    assert summary["90"]["sum"] == 10 and summary["30"]["last_active"] == end.isoformat()


def test_utilization_collection_uses_daily_interval_and_probes_attachment():
    disk = {"id": f"/subscriptions/{SUB}/resourceGroups/rg/providers/Microsoft.Compute/disks/data",
            "name": "data", "type": "Microsoft.Compute/disks"}
    seen = []

    def respond(request):
        seen.append(request.url.path)
        if "CostManagement" in request.url.path:
            assert request.method == "POST"
            return httpx.Response(403)
        assert request.method == "GET"
        return httpx.Response(200, json={"id": disk["id"], "managedBy": None,
                                         "properties": {"diskState": "Unattached", "diskSizeGB": 128}})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
            return await collect_utilization(SUB, [disk], http, {"Authorization": "Bearer token"})

    status, payload, limitations = asyncio.run(run())
    assert status == "synced"
    assert payload["resources"][0]["state"]["disk_state"] == "Unattached"
    assert payload["cost_status"] == "unavailable"
    assert any("Cost data unavailable" in item for item in limitations)
    assert any("CostManagement" in path for path in seen)

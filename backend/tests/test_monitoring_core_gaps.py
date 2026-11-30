"""Notifications, incident correlation, effective connectivity and topology relationships (MONITORNETWORK.md)."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

from app.db.session import SessionLocal, engine
from app.domains.access.models import Client
from app.domains.monitoring import connectivity, notifications
from app.domains.monitoring import engine as detection
from app.domains.monitoring.alerts import correlation_groups, publish_signals
from app.domains.monitoring.engine import Signal
from app.domains.monitoring.intelligence_models import MonitoringAlert, MonitoringNotificationChannel
from app.domains.monitoring.network import project_network_resource

SUB = "c213dd1e-e2bd-401e-8ef3-cd4fc43879c2"
NET = f"/subscriptions/{SUB}/resourceGroups/rg/providers/Microsoft.Network"
VM = f"/subscriptions/{SUB}/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/vm1"
NOW = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)


def test_topology_links_interfaces_to_vms_and_backend_pools():
    nic = {"id": f"{NET}/networkInterfaces/nic1", "name": "nic1", "type": "Microsoft.Network/networkInterfaces"}
    _, links = project_network_resource(nic, {"properties": {"virtualMachine": {"id": VM}}}, "networkinterfaces", SUB)
    assert (nic["id"], VM, "attached_to_vm") in links

    lb = {"id": f"{NET}/loadBalancers/lb", "name": "lb", "type": "Microsoft.Network/loadBalancers"}
    payload = {"properties": {"backendAddressPools": [{"properties": {"backendIPConfigurations": [
        {"id": f"{nic['id']}/ipConfigurations/ipconfig1"},
        {"id": "/subscriptions/other/resourceGroups/rg/providers/Microsoft.Network/networkInterfaces/x/ipConfigurations/y"},
    ]}}]}}
    _, links = project_network_resource(lb, payload, "loadbalancers", SUB)
    assert links == [(lb["id"], nic["id"], "routes_to_backend")]


def test_exposure_flags_broad_ports_and_broken_routes():
    nsg = {"id": f"{NET}/networkSecurityGroups/nsg", "name": "nsg", "type": "microsoft.network/networksecuritygroups",
           "properties": {"custom_rules": [{"name": "wide", "priority": 200, "direction": "Inbound", "access": "Allow",
                                            "internet_source": True, "destination_ports": ["8000-8999"]}]}}
    routes = {"id": f"{NET}/routeTables/rt", "name": "rt", "type": "microsoft.network/routetables",
              "properties": {"routes": [
                  {"name": "fw", "destination": "10.1.0.0/16", "next_hop_type": "VirtualAppliance", "next_hop_addresses": []},
                  {"name": "drop", "destination": "10.9.0.0/16", "next_hop_type": "None"},
              ]}}
    codes = {item["code"] for item in detection.exposure_findings([nsg, routes], [])}
    assert {"nsg_broad_internet_inbound", "route_missing_next_hop", "route_drops_traffic"} <= codes


def test_effective_routes_and_rules_are_analyzed_as_verified_configuration():
    findings = connectivity.analyze_routes([
        {"source": "Default", "state": "Active", "addressPrefix": ["0.0.0.0/0"], "nextHopType": "Internet"},
        {"source": "User", "state": "Invalid", "addressPrefix": ["10.2.0.0/16"], "nextHopType": "VirtualAppliance",
         "nextHopIpAddress": ["10.0.0.4"]},
    ])
    assert {item["code"] for item in findings} == {"default_route_internet", "route_invalid"}
    rules = connectivity.analyze_rules([{"networkSecurityGroup": {"id": f"{NET}/networkSecurityGroups/nsg"},
                                         "effectiveSecurityRules": [
        {"name": "securityRules/rdp", "direction": "Inbound", "access": "Allow", "sourceAddressPrefix": "Internet",
         "destinationPortRange": "3389-3389"},
        {"name": "defaultSecurityRules/AllowVnetInBound", "direction": "Inbound", "access": "Allow",
         "sourceAddressPrefix": "VirtualNetwork", "destinationPortRange": "0-65535"},
    ]}])
    assert len(rules) == 1 and rules[0]["severity"] == "high" and "3389 (RDP)" in rules[0]["detail"]
    assert connectivity.interface_id(f"{NET}/networkInterfaces/nic1/ipConfigurations/a") == f"{NET}/networkInterfaces/nic1"
    assert connectivity.interface_id(VM) is None


@pytest.mark.parametrize("url", [
    "http://hooks.example.com/x", "https://10.0.0.5/hook", "https://127.0.0.1/hook", "https://8.8.8.8:8443/hook",
    "https://user:secret@8.8.8.8/hook", "https://[::1]/hook",
])
def test_webhook_destinations_must_be_public_https(url):
    with pytest.raises(notifications.UnsafeDestination):
        asyncio.run(notifications.public_destination(url))


def test_webhook_messages_are_minimal():
    assert asyncio.run(notifications.public_destination("https://8.8.8.8/hook")) == "8.8.8.8"
    fields = {"title": "CPU high", "severity": "high", "resource": "vm1", "detected_at": NOW.isoformat(),
              "summary": "CPU above 90%", "recommended_action": "Check load", "link": None}
    teams = notifications.render("teams", fields)
    assert teams["attachments"][0]["content"]["type"] == "AdaptiveCard"
    assert "CPU high" in notifications.render("slack", fields)["text"]
    generic = notifications.render("generic", fields)
    assert set(generic) == {"source", "kind", *fields} and "evidence" not in generic


def test_correlation_groups_alerts_on_one_resource():
    def alert(resource, category, severity, minutes):
        return SimpleNamespace(id=uuid4(), resource_id=resource, resource_name=resource and resource.rsplit("/", 1)[-1],
                               category=category, severity=severity, incident_id=None,
                               first_detected_at=NOW - timedelta(minutes=minutes),
                               last_detected_at=NOW - timedelta(minutes=minutes))
    rows = [alert(VM, "cpu_risk", "high", 30), alert(VM.upper(), "network_traffic_anomaly", "medium", 20),
            alert(f"{NET}/x", "cpu_risk", "low", 10), alert(None, "identity", "high", 5),
            alert(VM, "application_performance", "low", 60 * 30)]
    [group] = correlation_groups(rows, NOW)
    assert group["alert_count"] == 2 and group["top_severity"] == "high"
    assert group["categories"] == ["cpu_risk", "network_traffic_anomaly"]


def signal(resource, severity="high"):
    return Signal(key_parts=("cpu", resource), category="cpu_risk", severity=severity, method="sustained_threshold",
                  source="azure_monitor", title=f"CPU high on {resource}", summary="CPU above threshold",
                  resource_id=f"{VM}{resource}", resource_name=resource,
                  recommendation={"immediate_action": "Confirm the load is expected."})


async def delivery_scenario(sent: list, outcomes: list):
    try:
        async with SessionLocal() as db:
            client = Client(name=f"notify-{uuid4()}")
            db.add(client)
            await db.commit()
            client_id, subscription_id = client.id, uuid4()
            await publish_signals(db, client_id, subscription_id, "test", [signal("a"), signal("b", "low")])
            db.add(MonitoringNotificationChannel(
                client_id=client_id, subscription_id=subscription_id, channel_format="generic", host="8.8.8.8",
                ciphertext=notifications.encrypt_url(client_id, subscription_id, "https://8.8.8.8/hook"),
                min_severity="high", enabled=True))
            await db.commit()

            outcomes.append("delivery_failed")  # first attempt fails and releases the claim
            assert (await notifications.deliver(db, client_id, subscription_id))["sent"] == 0
            db.expire_all()
            [pending] = (await db.scalars(select(MonitoringAlert).where(
                MonitoringAlert.client_id == client_id, MonitoringAlert.severity == "high"))).all()
            assert pending.notified_severity is None

            outcomes.append("delivered")
            assert (await notifications.deliver(db, client_id, subscription_id))["sent"] == 1
            assert (await notifications.deliver(db, client_id, subscription_id))["sent"] == 0  # once only
            assert [payload["title"] for payload in sent] == ["CPU high on a", "CPU high on a"]
            channel = await db.get(MonitoringNotificationChannel, (client_id, subscription_id))
            assert channel.last_status == "delivered"
            await db.delete(await db.get(Client, client_id))
            await db.commit()
    finally:
        await engine.dispose()


def test_notifications_are_sent_once_and_retried_after_failure(monkeypatch):
    monkeypatch.setenv("MONITORAI_AZURE_ENCRYPTION_KEY", Fernet.generate_key().decode())
    sent, outcomes = [], []

    async def fake_send(url, payload):
        assert url == "https://8.8.8.8/hook"
        sent.append(payload)
        return outcomes.pop(0)

    monkeypatch.setattr(notifications, "send", fake_send)
    asyncio.run(delivery_scenario(sent, outcomes))

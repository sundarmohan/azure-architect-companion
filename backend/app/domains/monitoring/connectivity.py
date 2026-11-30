"""On-demand effective route and NSG analysis (MONITORNETWORK.md "Network path analysis").

Azure computes effective routes and effective security rules for a network interface through
ARM POST *actions* that read state and change nothing. They require
Microsoft.Network/networkInterfaces/effectiveRouteTable/action and
.../effectiveNetworkSecurityGroups/action (for example Network Contributor). Results are
returned to the caller and are not stored. They describe what Azure would apply to the NIC,
which is stronger than configured intent but still does not prove that traffic flows.
"""

from __future__ import annotations

import asyncio
from uuid import UUID

import httpx
from azure.core.exceptions import AzureError
from azure.identity.aio import ClientSecretCredential
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.domains.access.azure import confirm_active_connection, connection_values, select_subscription
from app.domains.access.models import AzureConnection
from app.domains.access.routes import audit, client_access, get_db
from .alerts import require_editor
from .engine import SENSITIVE_PORTS, port_ranges
from .observation_models import AzureObservation
from .traffic import inventory_resource

router = APIRouter()
ARM = "https://management.azure.com"
NETWORK_API = "2025-05-01"
MAX_INTERFACES = 3
POLL_ATTEMPTS = 12
INTERNET_PREFIXES = {"*", "internet", "0.0.0.0/0", "::/0"}
FAILURES = {401: "authentication_failure", 403: "permission_failure", 404: "not_found", 429: "throttled"}
LIMITATIONS = [
    "Effective routes and rules are computed by Azure for each network interface at the time of the request.",
    "They show what Azure applies, not that any traffic is flowing. Firewall and appliance rules are not evaluated.",
    "The connection needs effectiveRouteTable and effectiveNetworkSecurityGroups action permission "
    "(for example Network Contributor) on the network interface.",
]


class ConnectivityRequest(BaseModel):
    resource_id: str = Field(min_length=10, max_length=1024)


def interface_id(value) -> str | None:
    parts = str(value or "").split("/")
    if len(parts) >= 9 and parts[6].casefold() == "microsoft.network" and parts[7].casefold() == "networkinterfaces":
        return "/".join(parts[:9])
    return None


def analyze_routes(routes: list[dict]) -> list[dict]:
    findings = []
    for route in routes:
        prefixes = [str(item) for item in route.get("addressPrefix") or []]
        hop = str(route.get("nextHopType") or "")
        state = str(route.get("state") or "")
        label = f"{', '.join(prefixes) or 'unknown'} -> {hop or 'unknown'} ({route.get('source') or 'unknown'} route)"
        if state.casefold() == "invalid":
            findings.append({"code": "route_invalid", "severity": "medium",
                             "title": f"Invalid effective route {label}",
                             "detail": "Azure reports this route as invalid, so it is not applied to traffic."})
        if "0.0.0.0/0" in prefixes and state.casefold() == "active":
            if hop.casefold() == "internet":
                findings.append({"code": "default_route_internet", "severity": "low",
                                 "title": "Internet-bound traffic leaves directly",
                                 "detail": "The active default route sends Internet traffic straight out, not through "
                                           "a firewall or network virtual appliance."})
            elif hop.casefold() == "none":
                findings.append({"code": "default_route_dropped", "severity": "medium",
                                 "title": "Internet-bound traffic is dropped",
                                 "detail": "The active default route has next hop None; outbound Internet "
                                           "connectivity fails for this interface."})
        if hop.casefold() == "virtualappliance" and not route.get("nextHopIpAddress"):
            findings.append({"code": "route_missing_next_hop", "severity": "medium",
                             "title": f"Appliance route without next-hop address {label}",
                             "detail": "Matching traffic may be dropped because no appliance address is set."})
    return findings


def rule_prefixes(rule: dict) -> set[str]:
    values = [rule.get("sourceAddressPrefix"), *(rule.get("sourceAddressPrefixes") or []),
              *(rule.get("expandedSourceAddressPrefix") or [])]
    return {str(value).casefold() for value in values if value}


def analyze_rules(groups: list[dict]) -> list[dict]:
    findings = []
    for group in groups:
        nsg = str((group.get("networkSecurityGroup") or {}).get("id") or "").rsplit("/", 1)[-1] or "unknown NSG"
        for rule in group.get("effectiveSecurityRules") or []:
            if not isinstance(rule, dict):
                continue
            if (str(rule.get("direction", "")).casefold() != "inbound"
                    or str(rule.get("access", "")).casefold() != "allow"
                    or not rule_prefixes(rule) & INTERNET_PREFIXES):
                continue
            ports = [rule.get("destinationPortRange"), *(rule.get("destinationPortRanges") or [])]
            ranges = port_ranges(str(port).replace("0-65535", "*") for port in ports if port)
            exposed = sorted({f"{port} ({name})" for port, name in SENSITIVE_PORTS.items()
                              if any(low <= port <= high for low, high in ranges)})
            every = any(low == 0 and high == 65535 for low, high in ranges)
            name = str(rule.get("name") or "").rsplit("/", 1)[-1]
            findings.append({
                "code": "effective_internet_inbound",
                "severity": "high" if every or exposed else "medium",
                "title": f"Internet inbound allowed by {name} ({nsg})",
                "detail": (f"Effective rule allows Internet sources to "
                           f"{'all ports' if every else ', '.join(exposed) or ', '.join(str(p) for p in ports if p)}."),
            })
    return findings


async def arm_action(http: httpx.AsyncClient, token: str, url: str) -> tuple[str, dict]:
    headers = {"Authorization": f"Bearer {token}"}
    response = await http.post(url, headers=headers, params={"api-version": NETWORK_API})
    for _ in range(POLL_ATTEMPTS):
        if response.status_code != 202:
            break
        location = response.headers.get("location") or response.headers.get("azure-asyncoperation") or ""
        if not location.startswith(f"{ARM}/"):  # never send the token anywhere else
            return "provider_error", {}
        delay = response.headers.get("retry-after", "")
        await asyncio.sleep(min(int(delay), 5) if delay.isdigit() else 3)
        response = await http.get(location, headers=headers)
    if response.status_code != 200:
        return FAILURES.get(response.status_code, "provider_error"), {}
    try:
        body = response.json()
    except ValueError:
        return "provider_error", {}
    return "synced", body if isinstance(body, dict) else {}


async def collect_interface(http, token: str, nic: str) -> dict:
    (route_status, routes), (rule_status, rules) = await asyncio.gather(
        arm_action(http, token, f"{ARM}{nic}/effectiveRouteTable"),
        arm_action(http, token, f"{ARM}{nic}/effectiveNetworkSecurityGroups"),
    )
    route_rows = [row for row in routes.get("value") or [] if isinstance(row, dict)][:400]
    groups = [row for row in rules.get("value") or [] if isinstance(row, dict)][:20]
    return {
        "interface_id": nic,
        "routes_status": route_status,
        "rules_status": rule_status,
        "routes": [{"source": row.get("source"), "state": row.get("state"),
                    "address_prefixes": [str(item) for item in row.get("addressPrefix") or []][:20],
                    "next_hop_type": row.get("nextHopType"),
                    "next_hop_addresses": [str(item) for item in row.get("nextHopIpAddress") or []][:5]}
                   for row in route_rows],
        "security_rules": [{
            "nsg": str((group.get("networkSecurityGroup") or {}).get("id") or "").rsplit("/", 1)[-1] or None,
            "association": "subnet" if (group.get("association") or {}).get("subnet") else "network_interface",
            "rules": [{"name": str(rule.get("name") or "").rsplit("/", 1)[-1], "direction": rule.get("direction"),
                       "access": rule.get("access"), "priority": rule.get("priority"), "protocol": rule.get("protocol"),
                       "source": rule.get("sourceAddressPrefix") or ", ".join(rule.get("sourceAddressPrefixes") or []),
                       "destination_ports": rule.get("destinationPortRange")
                       or ", ".join(rule.get("destinationPortRanges") or [])}
                      for rule in (group.get("effectiveSecurityRules") or [])[:200] if isinstance(rule, dict)],
        } for group in groups],
        "findings": analyze_routes(route_rows) + analyze_rules(groups),
    }


async def interfaces_for(db, client_id: UUID, subscription_id: UUID, resource: dict) -> list[str]:
    own = interface_id(resource.get("id"))
    if own:
        return [own]
    if str(resource.get("type", "")).casefold() != "microsoft.compute/virtualmachines":
        raise HTTPException(422, "Select a network interface or a virtual machine")
    snapshot = await db.get(AzureObservation, (client_id, subscription_id, "network"))
    links = (snapshot.payload or {}).get("links", []) if snapshot else []
    target = str(resource["id"]).casefold()
    nics = [interface_id(link.get("source")) for link in links
            if link.get("kind") == "attached_to_vm" and str(link.get("target", "")).casefold() == target]
    nics = [nic for nic in dict.fromkeys(nics) if nic]
    if not nics:
        raise HTTPException(422, "No network interface is linked to this virtual machine. Refresh the network snapshot.")
    return nics[:MAX_INTERFACES]


@router.post("/network/effective-connectivity")
async def effective_connectivity(payload: ConnectivityRequest, request: Request, subscription_id: UUID | None = None,
                                 client_id: UUID = Depends(client_access), db=Depends(get_db)):
    require_editor(request)
    connection = await db.get(AzureConnection, client_id)
    values = await connection_values(db, client_id, connection) if connection else None
    selected = select_subscription(values, subscription_id)
    if selected is None:
        raise HTTPException(404, "Azure subscription is not configured")
    resource = await inventory_resource(db, client_id, selected, payload.resource_id)
    nics = await interfaces_for(db, client_id, UUID(selected), resource)
    ciphertext = connection.ciphertext
    await db.rollback()
    status = "synced"
    try:
        async with asyncio.timeout(90):
            async with ClientSecretCredential(tenant_id=values["tenant_id"], client_id=values["client_id"],
                                              client_secret=values["client_secret"]) as credential:
                token = (await credential.get_token(f"{ARM}/.default")).token
            async with httpx.AsyncClient(timeout=20, follow_redirects=False) as http:
                interfaces = [await collect_interface(http, token, nic) for nic in nics]
    except AzureError:
        status, interfaces = "authentication_failure", []
    except (httpx.HTTPError, TimeoutError):
        status, interfaces = "provider_error", []
    states = {item[key] for item in interfaces for key in ("routes_status", "rules_status")}
    if interfaces and states != {"synced"}:
        status = "partial_failure" if "synced" in states else next(iter(states))
    account = await confirm_active_connection(db, request, client_id, ciphertext)
    audit(db, "read_effective_connectivity", account, client_id, f"{selected}:{resource['id']}"[:200],
          "success" if status == "synced" else "failed")
    await db.commit()
    return {"status": status, "resource_id": resource["id"], "verification": "effective_configuration",
            "interfaces": interfaces, "limitations": LIMITATIONS}

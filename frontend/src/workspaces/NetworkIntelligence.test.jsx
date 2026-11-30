import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { NetworkExposure, RouteAnalysis, TrafficAnalysis } from "./NetworkIntelligence";
import { checkEffectiveConnectivity, getAzureInventory, getNetworkExposure, queryNetworkTraffic } from "../services/api";

vi.mock("../services/api", () => ({
  checkEffectiveConnectivity: vi.fn(),
  classifyObservedIp: vi.fn(),
  getAzureInventory: vi.fn(),
  getIdentitySignals: vi.fn(),
  getNetworkExposure: vi.fn(),
  getObservedIp: vi.fn(),
  listObservedIps: vi.fn(),
  queryNetworkTraffic: vi.fn(),
}));

beforeEach(() => vi.resetAllMocks());

describe("Network intelligence", () => {
  it("shows exposure findings as configured intent", async () => {
    getNetworkExposure.mockResolvedValue({
      status: "synced", counts: { high: 1 }, note: "Findings describe configured intent.",
      findings: [{ id: "f1", code: "nsg_sensitive_internet_inbound", severity: "high",
        title: "Internet inbound access to 22 (SSH) on nsg", detail: "An NSG rule allows SSH from the Internet.",
        resource_id: "/subscriptions/s/nsg", resource_name: "nsg", type: "microsoft.network/networksecuritygroups",
        evidence: ["Rule ssh allows inbound"], recommendation: { immediate_action: "Restrict the rule." } }],
    });
    render(<NetworkExposure subscription="sub" />);
    const table = within(await screen.findByRole("table", { name: "Exposure findings" }));
    expect(table.getByText("Internet inbound access to 22 (SSH) on nsg")).toBeInTheDocument();
    expect(screen.getByText("Configured intent only.")).toBeInTheDocument();
  });

  it("runs an aggregated traffic query and opens a source IP", async () => {
    getAzureInventory.mockResolvedValue({ resources: [
      { id: "/subscriptions/s/agw", name: "edge-gateway", type: "Microsoft.Network/applicationGateways" },
      { id: "/subscriptions/s/vm", name: "vm", type: "Microsoft.Compute/virtualMachines" },
    ] });
    queryNetworkTraffic.mockResolvedValue({
      status: "ok", source: "app_gateway", range: "1h", resource_id: "/subscriptions/s/agw", ip: null,
      visibility: ["source_ip", "application_requests"],
      current: { key: "current", requests: 80000, bytes_in: 1024, bytes_out: 2048, denied: 0, errors: 10, auth_failures: 0, paths: 4 },
      previous: { key: "previous", requests: 5000, bytes_in: 0, bytes_out: 0, denied: 0, errors: 0, auth_failures: 0, paths: 4 },
      timeline: [], destinations: [], ports: [], paths: [], statuses: [],
      sources: [{ key: "198.51.100.4", requests: 30000, bytes_in: 0, bytes_out: 0, denied: 0, errors: 0, auth_failures: 0,
        paths: 3, scope: "public", auto_classification: "unusual", indicators: ["high_request_volume"], classification: null }],
      anomalies: [{ kind: "traffic_spike", classification: "unusual_traffic_spike", confidence: "high",
        title: "Traffic increased 16x compared with the previous 1h", detail: "80000 requests", current: 80000,
        baseline: 5000, multiplier: 16 }],
      alerts: { created: 1 }, limitations: [],
    });
    const onSelectIp = vi.fn();
    render(<TrafficAnalysis subscription="sub" canQuery onSelectIp={onSelectIp} />);
    const resource = await screen.findByLabelText("Resource or Log Analytics workspace");
    await waitFor(() => expect(within(resource).getByRole("option", { name: /edge-gateway/ })).toBeInTheDocument());
    expect(within(resource).queryByRole("option", { name: /^vm/ })).not.toBeInTheDocument();
    fireEvent.change(resource, { target: { value: "/subscriptions/s/agw" } });
    fireEvent.click(screen.getByRole("button", { name: "Analyze traffic" }));
    await waitFor(() => expect(queryNetworkTraffic).toHaveBeenCalledWith("sub", {
      source: "app_gateway", resource_id: "/subscriptions/s/agw", range: "1h", ip: null,
    }));
    expect(await screen.findByText(/Traffic increased 16x/)).toBeInTheDocument();
    expect(screen.getByText(/not automatically classified as a DDoS attack/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "198.51.100.4" }));
    expect(onSelectIp).toHaveBeenCalledWith("198.51.100.4");
  });
});

describe("Routes and connectivity", () => {
  it("separates configured findings from Azure-verified effective routes", async () => {
    getNetworkExposure.mockResolvedValue({ status: "synced", counts: {}, findings: [
      { id: "r1", code: "route_missing_next_hop", severity: "medium", title: "Route fw in rt has no appliance address",
        detail: "Matching traffic may be dropped.", resource_id: "/subscriptions/s/rt", resource_name: "rt" },
      { id: "x", code: "public_endpoint", severity: "informational", title: "Public IP attached", detail: "",
        resource_id: "/subscriptions/s/pip", resource_name: "pip" },
    ] });
    getAzureInventory.mockResolvedValue({ resources: [
      { id: "/subscriptions/s/nic", name: "vm-nic", type: "Microsoft.Network/networkInterfaces" },
      { id: "/subscriptions/s/kv", name: "vault", type: "Microsoft.KeyVault/vaults" },
    ] });
    checkEffectiveConnectivity.mockResolvedValue({ status: "synced", resource_id: "/subscriptions/s/nic",
      verification: "effective_configuration", limitations: ["Results are not stored."], interfaces: [{
        interface_id: "/subscriptions/s/nic", routes_status: "synced", rules_status: "synced",
        routes: [{ source: "Default", state: "Active", address_prefixes: ["0.0.0.0/0"], next_hop_type: "Internet",
          next_hop_addresses: [] }],
        security_rules: [],
        findings: [{ code: "default_route_internet", severity: "low", title: "Internet-bound traffic leaves directly",
          detail: "Not through a firewall." }],
      }] });
    render(<RouteAnalysis subscription="sub" canEdit />);
    const table = within(await screen.findByRole("table", { name: "Route and access findings" }));
    expect(table.getByText("Route fw in rt has no appliance address")).toBeInTheDocument();
    expect(table.queryByText("Public IP attached")).not.toBeInTheDocument();
    const picker = await screen.findByLabelText("Network interface or VM");
    await waitFor(() => expect(within(picker).getAllByRole("option")).toHaveLength(2));
    fireEvent.change(picker, { target: { value: "/subscriptions/s/nic" } });
    fireEvent.click(screen.getByRole("button", { name: "Check effective routes and rules" }));
    expect(await screen.findByText("Internet-bound traffic leaves directly")).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Effective routes" })).toBeInTheDocument();
    expect(checkEffectiveConnectivity).toHaveBeenCalledWith("sub", "/subscriptions/s/nic");
  });
});

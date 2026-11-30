import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { NetworkExposure, TrafficAnalysis } from "./NetworkIntelligence";
import { getAzureInventory, getNetworkExposure, queryNetworkTraffic } from "../services/api";

vi.mock("../services/api", () => ({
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

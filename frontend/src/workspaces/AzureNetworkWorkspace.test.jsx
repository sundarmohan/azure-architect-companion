import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AzureNetworkWorkspace from "./AzureNetworkWorkspace";
import {
  getAzureConnectionStatus, getAzureMonitoring, getAzureNetwork, getNetworkExposure, refreshAzureNetwork,
} from "../services/api";

vi.mock("../services/api", () => ({
  getAzureConnectionStatus: vi.fn(),
  getAzureMonitoring: vi.fn(),
  getAzureNetwork: vi.fn(),
  getNetworkExposure: vi.fn(),
  refreshAzureNetwork: vi.fn(),
}));

vi.mock("@xyflow/react", () => ({
  Background: () => null,
  Controls: () => null,
  MarkerType: { ArrowClosed: "arrowclosed" },
  ReactFlow: ({ id, nodes, edges, onNodeClick }) => <div data-testid={id || "topology"}>
    {nodes.length} nodes, {edges.length} links
    {id && nodes.map((node) => <button key={node.id} type="button" className={node.className}
      onClick={(event) => onNodeClick?.(event, node)}>{node.data.label}</button>)}
  </div>,
}));

const SUBSCRIPTION = "subscription-a";
const network = {
  status: "synced",
  resources: [
    { id: "vnet", name: "VNet", location: "eastus", type: "Microsoft.Network/virtualNetworks", properties: { dnsServers: ["10.0.0.4"] } },
    { id: "subnet", name: "App subnet", location: "eastus", type: "Microsoft.Network/virtualNetworks/subnets", properties: {} },
    { id: "nsg", name: "Separate NSG", location: "eastus", type: "Microsoft.Network/networkSecurityGroups", properties: {} },
  ],
  links: [{ source: "vnet", target: "subnet", kind: "contains" }],
  limitations: ["Network configuration does not provide observed traffic."],
};

beforeEach(() => {
  vi.resetAllMocks();
  getAzureConnectionStatus.mockResolvedValue({ configured_subscription_id: SUBSCRIPTION, configured_subscription_ids: [SUBSCRIPTION] });
  getAzureNetwork.mockResolvedValue(network);
  getAzureMonitoring.mockResolvedValue({ resources: [] });
  getNetworkExposure.mockResolvedValue({ findings: [] });
});

const VM_ID = "/subscriptions/a/resourceGroups/rg/providers/Microsoft.Compute/virtualMachines/app-vm";
const NIC_TYPE = "Microsoft.Network/networkInterfaces";
const topologyNetwork = {
  status: "synced",
  resources: [
    { id: "vnet", name: "VNet", location: "eastus", type: "Microsoft.Network/virtualNetworks", properties: {} },
    { id: "subnet", name: "App subnet", location: "eastus", type: "Microsoft.Network/virtualNetworks/subnets", properties: {} },
    { id: "nic", name: "App NIC", location: "eastus", type: NIC_TYPE, properties: {} },
    { id: VM_ID, name: "App VM", location: "eastus", type: "Microsoft.Compute/virtualMachines", properties: {} },
    { id: "pip", name: "App IP", location: "eastus", type: "Microsoft.Network/publicIPAddresses",
      properties: { assigned_addresses: ["20.1.1.1"] } },
    { id: "nsg", name: "App NSG", location: "eastus", type: "Microsoft.Network/networkSecurityGroups", properties: {} },
  ],
  links: [
    { source: "vnet", target: "subnet", kind: "contains" },
    { source: "nic", target: VM_ID, kind: "attached_to_vm" },
    { source: "pip", target: "nic", kind: "attached_to" },
  ],
  limitations: [],
};

async function renderTopology() {
  getAzureNetwork.mockResolvedValue(topologyNetwork);
  render(<AzureNetworkWorkspace canRefresh={false} />);
  return within(await screen.findByTestId("subscription-topology"));
}

describe("Azure network workspace", () => {
  it("renders evidence and topology only for links that Azure configuration returned", async () => {
    render(<AzureNetworkWorkspace canRefresh={false} />);
    expect(await screen.findByText("Network configuration does not provide observed traffic.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Network posture from collected configuration" })).toBeInTheDocument();
    expect(screen.getByText(/Connectivity is not validated/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Subnets without observed NSG link" }).nextSibling).toHaveTextContent("1");
    expect(screen.getByTestId("topology")).toHaveTextContent("2 nodes, 1 links");
    const table = within(screen.getByRole("table"));
    expect(table.getByRole("cell", { name: "VNet" })).toBeInTheDocument();
    expect(table.getByRole("cell", { name: "Contains" })).toBeInTheDocument();
    expect(table.getByRole("cell", { name: "App subnet" })).toBeInTheDocument();
    expect(table.queryByRole("cell", { name: "Separate NSG" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Refresh snapshot" })).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Resource"), { target: { value: "nsg" } });
    expect(screen.getByText("No configuration links were returned for this resource.")).toBeInTheDocument();
    expect(screen.queryByTestId("topology")).not.toBeInTheDocument();
  });

  it("reports a provider error while retaining the snapshot returned by refresh", async () => {
    refreshAzureNetwork.mockResolvedValue({ ...network, status: "provider_error", last_success_at: "2026-11-01T00:00:00Z" });
    render(<AzureNetworkWorkspace canRefresh />);
    await screen.findByRole("heading", { name: "VNet" });
    fireEvent.click(screen.getByRole("button", { name: "Refresh snapshot" }));
    expect(await screen.findByText(/Showing the last available data/)).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "App subnet" })).toBeInTheDocument();
    expect(refreshAzureNetwork).toHaveBeenCalledWith(SUBSCRIPTION);
  });

  it("highlights public-facing, unhealthy and finding resources in the subscription topology", async () => {
    getAzureMonitoring.mockResolvedValue({ resources: [{ id: VM_ID.toUpperCase(), health: "degraded" }] });
    getNetworkExposure.mockResolvedValue({ findings: [{ resource_id: "nsg", severity: "high", title: "Open inbound rule" }] });
    const topology = await renderTopology();
    expect(screen.getByText("Lines show configured relationships, not observed traffic.")).toBeInTheDocument();
    const legend = screen.getByRole("list", { name: "Topology highlights" });
    expect(legend).toHaveTextContent("Public-facing: 2");
    await waitFor(() => expect(legend).toHaveTextContent("Unhealthy (degraded or unavailable): 1"));
    await waitFor(() => expect(legend).toHaveTextContent("Security or exposure finding: 1"));
    expect(topology.getByRole("button", { name: "App IP" })).toHaveClass("topology-node", "public");
    expect(topology.getByRole("button", { name: "App NIC" })).toHaveClass("public");
    expect(topology.getByRole("button", { name: "App VM" })).toHaveClass("unhealthy");
    expect(topology.getByRole("button", { name: "App NSG" })).toHaveClass("finding");
    expect(screen.getByTestId("subscription-topology")).toHaveTextContent("6 nodes, 3 links");

    fireEvent.click(screen.getByLabelText("Show only highlighted"));
    expect(screen.getByTestId("subscription-topology")).toHaveTextContent("4 nodes, 2 links");
  });

  it("filters the subscription topology by resource type", async () => {
    await renderTopology();
    fireEvent.change(screen.getByLabelText("Resource type"), { target: { value: NIC_TYPE } });
    expect(screen.getByTestId("subscription-topology")).toHaveTextContent("1 nodes, 0 links");
    expect(screen.getByText(/Showing 1 of 1 matching resources/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Environment")).not.toBeInTheDocument();
  });

  it("shows a selected topology node in the resource details", async () => {
    const topology = await renderTopology();
    expect(screen.getByRole("heading", { name: "VNet" })).toBeInTheDocument();
    fireEvent.click(topology.getByRole("button", { name: "App VM" }));
    expect(screen.getByRole("heading", { name: "App VM" })).toBeInTheDocument();
    expect(screen.getByLabelText("Resource")).toHaveValue(VM_ID);
    expect(topology.getByRole("button", { name: "App VM" })).toHaveClass("selected-node");
  });

  it("still renders the topology when monitoring and exposure data cannot be loaded", async () => {
    getAzureMonitoring.mockRejectedValue(new Error("Monitoring unavailable"));
    getNetworkExposure.mockRejectedValue(new Error("Exposure unavailable"));
    await renderTopology();
    expect(await screen.findByText(/Health highlight unavailable/)).toBeInTheDocument();
    expect(await screen.findByText(/Finding highlight unavailable/)).toBeInTheDocument();
    expect(screen.getByTestId("subscription-topology")).toHaveTextContent("6 nodes, 3 links");
    expect(screen.getByRole("list", { name: "Topology highlights" })).toHaveTextContent("Unhealthy (degraded or unavailable): 0");
  });
});

import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  CorrelatedAlerts, MonitoringAlerts, MonitoringOverview, NotificationSettings, UnusedResources,
} from "./MonitoringIntelligence";
import {
  getAzureHealthIncidents, getMonitoringAlert, getMonitoringOverview, getNotificationChannel, getUnusedResources,
  linkCorrelatedAlerts, listMonitoringAlerts, listMonitoringCorrelations, saveNotificationChannel, updateMonitoringAlert,
} from "../services/api";

vi.mock("../services/api", () => ({
  createThresholdRule: vi.fn(),
  deleteNotificationChannel: vi.fn(),
  deleteThresholdRule: vi.fn(),
  getAzureHealthIncidents: vi.fn(),
  getNotificationChannel: vi.fn(),
  linkCorrelatedAlerts: vi.fn(),
  listMonitoringCorrelations: vi.fn(),
  saveNotificationChannel: vi.fn(),
  testNotificationChannel: vi.fn(),
  evaluateMonitoring: vi.fn(),
  getAzureInventory: vi.fn(),
  getCollectionHealth: vi.fn(),
  getMonitoringAlert: vi.fn(),
  getMonitoringAnomalies: vi.fn(),
  getMonitoringCapacity: vi.fn(),
  getMonitoringOverview: vi.fn(),
  getMonitoringSettings: vi.fn(),
  getThresholdRules: vi.fn(),
  getUnusedResources: vi.fn(),
  listMonitoringAlerts: vi.fn(),
  refreshAzureUtilization: vi.fn(),
  reviewUnusedResource: vi.fn(),
  saveMonitoringSettings: vi.fn(),
  updateMonitoringAlert: vi.fn(),
  updateThresholdRule: vi.fn(),
}));

const ALERT = {
  id: "alert-1", category: "cpu_risk", severity: "high", detection_method: "sustained_threshold",
  signal_source: "azure_monitor", source_kind: "monitoring", resource_id: "/subscriptions/s/vm", resource_name: "vm",
  title: "Percentage CPU critical threshold breached on vm", summary: "CPU above 90 for 3 samples", status: "new",
  assigned_to: null, incident_id: null, occurrence_count: 3, first_detected_at: "2026-11-30T10:00:00Z",
  last_detected_at: "2026-11-30T12:00:00Z", suppressed_until: null, resolved_at: null, updated_at: "2026-11-30T12:00:00Z",
};

beforeEach(() => vi.resetAllMocks());

describe("Monitoring intelligence", () => {
  it("shows overview KPIs and never treats unknown health as healthy", async () => {
    getMonitoringOverview.mockResolvedValue({
      totals: { monitored_resources: 3, available: 1, degraded: 1, unavailable: 0, unknown: 1, active_alerts: 2,
        resources_with_critical_alerts: 1, predicted_risks: 0, unused_resources: 1, network_anomalies: 0,
        active_incidents: 0, collection_failures: 0, monitoring_coverage_percent: 67, inventory_resources: 5,
        excluded_resources: 0 },
      alert_severity: { high: 1, medium: 1 },
      collection: [{ kind: "monitoring", status: "synced", last_success_at: "2026-11-30T12:00:00Z" }],
      resources: [{ id: "/subscriptions/s/vm", name: "vm", type: "Microsoft.Compute/virtualMachines", health: "degraded",
        metrics_status: "synced", last_metric_at: "2026-11-30T12:00:00Z", alert_count: 1, top_severity: "high",
        open_incidents: 0, recommended_action: "Confirm whether the CPU increase matches expected load." }],
      facets: { types: ["Microsoft.Compute/virtualMachines"], regions: ["eastus"], environments: [] },
      generated_at: "2026-11-30T12:00:00Z",
    });
    render(<MonitoringOverview subscription="sub" canEdit={false} />);
    const table = within(await screen.findByRole("table", { name: "Resource health dashboard" }));
    expect(table.getByText("Degraded")).toBeInTheDocument();
    expect(table.getByText(/Confirm whether the CPU increase/)).toBeInTheDocument();
    expect(screen.getByText("67%")).toBeInTheDocument();
    expect(screen.getByText(/never treated as healthy/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Run evaluation now" })).not.toBeInTheDocument();
  });

  it("opens an alert with evidence and recommendation, then acknowledges it", async () => {
    listMonitoringAlerts.mockResolvedValue({ alerts: [ALERT], has_next: false, counts: { new: 1, active_high: 1 } });
    const detail = {
      ...ALERT, evidence: { latest_value: 95, limit: 90 },
      recommendation: { problem: "CPU high", immediate_action: "Confirm the load is expected.",
        investigation: ["Compare CPU with requests."], portal_link: "https://portal.azure.com/#resource/x/overview",
        portal_navigation: "Monitoring > Metrics", verification: ["CPU returns below threshold."] },
      events: [{ kind: "detected", to_status: "new", created_at: "2026-11-30T10:00:00Z", note: "CPU high" }], related: [],
    };
    getMonitoringAlert.mockResolvedValue(detail);
    updateMonitoringAlert.mockResolvedValue({
      ...detail, status: "acknowledged", updated_at: "2026-11-30T12:05:00Z",
      events: [{ kind: "status_changed", to_status: "acknowledged", created_at: "2026-11-30T12:05:00Z" }, ...detail.events],
    });
    render(<MonitoringAlerts subscription="sub" canEdit />);
    fireEvent.click(await screen.findByRole("button", { name: ALERT.title }));
    expect(await screen.findByText("Confirm the load is expected.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open in Azure portal" })).toHaveAttribute("href", detail.recommendation.portal_link);
    fireEvent.change(screen.getByLabelText("Change status"), { target: { value: "acknowledged" } });
    fireEvent.click(screen.getByRole("button", { name: "Save alert" }));
    await waitFor(() => expect(updateMonitoringAlert).toHaveBeenCalledWith("sub", "alert-1", {
      updated_at: ALERT.updated_at, status: "acknowledged",
    }));
    expect(await screen.findByText("Alert updated.")).toBeInTheDocument();
  });

  it("lists unused resources with safety guidance and savings from actual cost", async () => {
    getUnusedResources.mockResolvedValue({
      status: "synced", last_success_at: "2026-11-30T00:00:00Z", limitations: [], period_days: 90,
      counts: { inactive_association: 1 }, cost_status: "available", cost_currency: "USD", potential_monthly_savings: 12.5,
      safety: ["MonitorAI never stops, deallocates or deletes resources."],
      records: [{ resource_key: "k", resource_id: "/subscriptions/s/disk", name: "orphan-disk", type: "Microsoft.Compute/disks",
        resource_group: "rg", location: "eastus", classification: "inactive_association", confidence: "high",
        reasons: ["Managed disk is unattached."], last_activity: null, utilization: {}, cost_last_30_days: 12.5,
        cost_currency: "USD", potential_monthly_savings: 12.5, recommended_action: "Validate ownership.",
        portal_link: "https://portal.azure.com/#resource/disk/overview", review: { status: "open" } }],
    });
    render(<UnusedResources subscription="sub" canEdit={false} />);
    const table = within(await screen.findByRole("table", { name: "Unused and idle resources" }));
    expect(table.getByText("orphan-disk")).toBeInTheDocument();
    expect(table.getByText("Inactive association")).toBeInTheDocument();
    expect(screen.getByText(/never stops, deallocates or deletes/)).toBeInTheDocument();
    expect(table.getAllByText("12.5 USD")).toHaveLength(2);
    expect(screen.getByText("Validate ownership.", { exact: false })).toBeInTheDocument();
  });
});

describe("Correlation and notifications", () => {
  it("groups related alerts and links the group to one incident", async () => {
    const alerts = [
      { id: "a1", severity: "high", title: "CPU high on web", status: "new", incident_id: null },
      { id: "a2", severity: "medium", title: "HTTP 5xx increase on web", status: "new", incident_id: null },
    ];
    listMonitoringCorrelations.mockResolvedValue([{
      key: "web", resource_id: "/subscriptions/s/web", resource_name: "web", alert_count: 2,
      categories: ["cpu_risk", "application_performance"], top_severity: "high", incident_ids: [], alerts,
      timeline: [{ alert_id: "a1", alert_title: "CPU high on web", kind: "detected", to_status: "new",
        note: null, created_at: "2026-11-30T10:00:00Z" }],
    }]);
    getAzureHealthIncidents.mockResolvedValue({ incidents: [{ id: "inc-1", resource_id: "/subscriptions/s/web", status: "open" }] });
    linkCorrelatedAlerts.mockResolvedValue({ linked: 2, incident_id: "inc-1" });
    render(<CorrelatedAlerts subscription="sub" canEdit />);
    expect(await screen.findByText(/2 alerts · Cpu risk, Application performance/)).toBeInTheDocument();
    const select = await screen.findByLabelText("Link group to incident");
    await waitFor(() => expect(within(select).getAllByRole("option")).toHaveLength(2));
    fireEvent.change(select, { target: { value: "inc-1" } });
    fireEvent.click(screen.getByRole("button", { name: "Link 2 alerts" }));
    expect(await screen.findByText("2 alerts linked to the incident.")).toBeInTheDocument();
    expect(linkCorrelatedAlerts).toHaveBeenCalledWith("sub", { alert_ids: ["a1", "a2"], incident_id: "inc-1" });
  });

  it("saves a webhook channel without echoing the stored URL", async () => {
    getNotificationChannel.mockResolvedValue({ configured: true, channel_format: "teams", host: "example.webhook.office.com",
      min_severity: "high", enabled: true, last_status: "delivered", public_link_configured: false });
    saveNotificationChannel.mockResolvedValue({});
    render(<NotificationSettings subscription="sub" />);
    const url = await screen.findByLabelText("Webhook URL");
    expect(url).toHaveValue("");
    expect(url).toHaveAttribute("placeholder", "Saved for example.webhook.office.com (leave blank to keep)");
    fireEvent.change(screen.getByLabelText("Minimum severity"), { target: { value: "medium" } });
    fireEvent.click(screen.getByRole("button", { name: "Save channel" }));
    await waitFor(() => expect(saveNotificationChannel).toHaveBeenCalledWith("sub",
      { channel_format: "teams", min_severity: "medium", enabled: true }));
  });
});

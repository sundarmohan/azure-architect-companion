import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { CloudConnections, ResourceInventory } from "./CloudWorkspace";

afterEach(cleanup);

const connection = {
  id: "azure-one", name: "Azure One", subscription_id: "subscription",
  status: "error", last_success_at: "2026-12-02T06:00:00Z",
  last_attempt_at: "2026-12-02T07:00:00Z", last_error: "provider_unavailable",
};

it("shows sync controls to operators and queues a tenant-scoped refresh", async () => {
  const request = vi.fn(async (_path: string, init?: RequestInit) => init?.method === "POST"
    ? Response.json({ job_id: "job-one" }, { status: 202 })
    : Response.json({ items: [connection] }));
  render(<MemoryRouter><CloudConnections request={request} permissions={["inventory.sync"]} /></MemoryRouter>);
  const sync = await screen.findByRole("button", { name: "Sync Azure One" });
  expect(screen.queryByRole("heading", { name: "Add Azure connection" })).toBeNull();
  fireEvent.click(sync);
  expect(await screen.findByText(/Synchronization queued/)).toBeTruthy();
  expect(request).toHaveBeenCalledWith("/cloud-connections/azure-one/sync", { method: "POST" });
});

it("displays retained resources and leaves health unavailable", async () => {
  const request = vi.fn(async (path: string) => Response.json(path === "/cloud-connections" ? { items: [connection] } : {
    items: [{ id: "vm-one", native_id: "/subscriptions/subscription/vm-one", name: "VM One",
      resource_type: "Microsoft.Compute/virtualMachines", region: "eastus", last_seen_at: connection.last_success_at }],
    next_offset: null,
  }));
  render(<MemoryRouter><ResourceInventory request={request} /></MemoryRouter>);
  expect(await screen.findByText("VM One")).toBeTruthy();
  expect(screen.getByText(/Showing retained inventory/)).toBeTruthy();
  expect(screen.getByText("Unavailable")).toBeTruthy();
});

it("keeps an unverified subscription distinct from an empty inventory", async () => {
  const request = vi.fn(async () => Response.json({ items: [{ ...connection, last_success_at: null }] }));
  render(<MemoryRouter><ResourceInventory request={request} /></MemoryRouter>);
  expect(await screen.findByText(/until the first successful sync/)).toBeTruthy();
  expect(screen.queryByText("No resources on this page.")).toBeNull();
});

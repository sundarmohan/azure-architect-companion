import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { IdentityGate } from "./IdentityGate";

const subject = "e8f32bbb-da7d-4396-bf2a-33a829ab19f8";
const config = {
  enabled: true,
  tenant_id: "29b8e98f-b74e-4d89-a8f0-20dcfa93eae3",
  client_id: "b0d5fae2-69df-462c-a513-6ab7d12cefff",
  scope: "api://55bb2772-1d47-49e9-afdb-cf3ed6fa5eef/access_as_user",
};

vi.mock("@azure/msal-browser", () => ({
  BrowserCacheLocation: { MemoryStorage: "memoryStorage" },
  PublicClientApplication: class {
    async initialize() {}
    async loginPopup() { return { account: { username: "member@example.test" }, accessToken: "test-token" }; }
    async acquireTokenSilent() { return { accessToken: "test-token" }; }
    async logoutPopup() {}
  },
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows roles only after verified workspace membership and clears them on sign-out", async () => {
  const fetchMock = vi.fn().mockResolvedValueOnce(Response.json(config)).mockResolvedValueOnce(Response.json({
    subject,
    memberships: [
      { tenant_id: "first", tenant_name: "First workspace", tenant_slug: "first", role: "viewer", permissions: ["tenant.read"] },
      { tenant_id: "second", tenant_name: "Second workspace", tenant_slug: "second", role: "operator", permissions: ["tenant.read", "inventory.sync"] },
    ],
  }));
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter initialEntries={["/settings/access"]}><IdentityGate /></MemoryRouter>);
  const signIn = await screen.findByRole<HTMLButtonElement>("button", { name: "Sign in with Microsoft" });
  await waitFor(() => expect(signIn.disabled).toBe(false));
  fireEvent.click(signIn);
  expect(await screen.findByText("Role: viewer")).toBeTruthy();
  expect(fetchMock.mock.calls[1][1].headers.Authorization).toBe("Bearer test-token");
  fireEvent.change(screen.getByRole("combobox", { name: "Workspace" }), { target: { value: "second" } });
  expect(await screen.findByText("Role: operator")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(await screen.findByRole("button", { name: "Sign in with Microsoft" })).toBeTruthy();
  expect(screen.queryByText("Role: operator")).toBeNull();
});

it("keeps workspace routes closed when the sign-in configuration request fails", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("", { status: 503 })));
  render(<MemoryRouter><IdentityGate /></MemoryRouter>);
  expect(await screen.findByRole("alert")).toBeTruthy();
  expect(screen.queryByRole("navigation")).toBeNull();
});

it("loads membership audit history for an authorized workspace", async () => {
  const fetchMock = vi.fn().mockResolvedValueOnce(Response.json(config)).mockResolvedValueOnce(Response.json({
    subject,
    memberships: [
      { tenant_id: "workspace", tenant_name: "Workspace", tenant_slug: "workspace", role: "administrator", permissions: ["tenant.read", "audit.read"] },
    ],
  })).mockResolvedValueOnce(Response.json([{
    id: "event", principal_id: "user-id", actor_role: "provisioner", previous_role: "viewer",
    assigned_role: "operator", occurred_at: "2026-12-02T10:00:00Z",
  }]));
  vi.stubGlobal("fetch", fetchMock);
  render(<MemoryRouter initialEntries={["/settings/audit"]}><IdentityGate /></MemoryRouter>);
  const signIn = await screen.findByRole<HTMLButtonElement>("button", { name: "Sign in with Microsoft" });
  await waitFor(() => expect(signIn.disabled).toBe(false));
  fireEvent.click(signIn);
  expect(await screen.findByText("user-id")).toBeTruthy();
  expect(fetchMock.mock.calls[2][0]).toBe("/api/v3/auth/tenants/workspace/membership-audit");
});

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderAt(path: string) {
  render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
}

describe("V3 navigation", () => {
  it("opens a workspace from its dropdown and updates route focus", () => {
    renderAt("/settings/application");
    const operations = screen.getByRole("button", { name: "Operations" });
    expect(operations.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(operations);
    expect(operations.getAttribute("aria-expanded")).toBe("true");
    const traffic = screen.getByRole("link", { name: "Network Traffic" });
    fireEvent.click(traffic);
    expect(screen.getByRole("heading", { name: "Network Traffic" })).toBeTruthy();
    expect(traffic.getAttribute("aria-current")).toBe("page");
    expect(document.activeElement).toBe(screen.getByRole("main"));
  });

  it("opens the correct dropdown for a direct workspace link", () => {
    renderAt("/incidents/rca");
    expect(screen.getByRole("heading", { name: "Root Cause" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Incident & RCA" }).getAttribute("aria-expanded")).toBe("true");
  });

  it("checks backend readiness and lets the user retry", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response("", { status: 503 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ status: "ready" })));
    vi.stubGlobal("fetch", fetchMock);
    renderAt("/");
    expect(await screen.findByText("Not ready")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));
    expect(await screen.findByText("Ready")).toBeTruthy();
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual(["/health/ready", "/health/ready"]);
  });

  it("reports unavailable when the response does not match the readiness contract", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("<html>Proxy</html>")));
    renderAt("/");
    expect(await screen.findByText("Unavailable")).toBeTruthy();
  });
});

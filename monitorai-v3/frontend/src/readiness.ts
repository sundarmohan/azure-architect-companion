export type Readiness = "checking" | "ready" | "notReady" | "unavailable";

export async function checkReadiness(signal: AbortSignal): Promise<Readiness> {
  try {
    const response = await fetch("/health/ready", {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal,
    });
    if (response.status === 503) return "notReady";
    if (!response.ok) return "unavailable";

    const data: unknown = await response.json();
    return typeof data === "object" && data !== null && "status" in data && data.status === "ready"
      ? "ready" : "unavailable";
  } catch {
    return "unavailable";
  }
}

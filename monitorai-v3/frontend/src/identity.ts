export interface EntraConfig {
  tenant_id: string;
  client_id: string;
  scope: string;
}

export interface Membership {
  tenant_id: string;
  tenant_slug: string;
  tenant_name: string;
  role: string;
  permissions: string[];
}

export interface Session {
  subject: string;
  memberships: Membership[];
}

const guid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

export async function loadIdentityConfig(signal: AbortSignal): Promise<{ entra: EntraConfig | null; local: boolean }> {
  const response = await fetch("/api/v3/auth/config", { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Identity configuration is unavailable");
  const data = await response.json();
  if (data?.enabled === false) return { entra: null, local: data.local_enabled === true };
  if (data?.enabled !== true || !guid.test(data.tenant_id) || !guid.test(data.client_id)
    || typeof data.scope !== "string" || !/^api:\/\/[0-9a-f-]+\/access_as_user$/i.test(data.scope)) {
    throw new Error("Identity configuration is invalid");
  }
  return {
    entra: { tenant_id: data.tenant_id, client_id: data.client_id, scope: data.scope },
    local: data.local_enabled === true,
  };
}

export async function loadSession(token: string, signal: AbortSignal): Promise<Session> {
  const response = await fetch("/api/v3/auth/session", {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
    signal,
  });
  if (!response.ok) throw new Error("Your MonitorAI access could not be verified");
  return response.json();
}

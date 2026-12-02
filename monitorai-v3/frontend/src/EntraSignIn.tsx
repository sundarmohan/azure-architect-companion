import { BrowserCacheLocation, PublicClientApplication, type AccountInfo } from "@azure/msal-browser";
import { useCallback, useEffect, useMemo, useState } from "react";
import { App } from "./App";
import { loadSession, type EntraConfig, type Session } from "./identity";
import type { TenantRequest } from "./CloudWorkspace";

export default function EntraSignIn({ config, switchToLocal }: { config: EntraConfig; switchToLocal?: () => void }) {
  const client = useMemo(() => new PublicClientApplication({
    auth: {
      authority: `https://login.microsoftonline.com/${config.tenant_id}`,
      clientId: config.client_id,
      redirectUri: new URL("/sign-in-callback.html", window.location.origin).href,
      postLogoutRedirectUri: new URL("/sign-in-callback.html", window.location.origin).href,
    },
    cache: { cacheLocation: BrowserCacheLocation.MemoryStorage },
  }), [config.client_id, config.tenant_id]);
  const [initialized, setInitialized] = useState(false);
  const [account, setAccount] = useState<AccountInfo>();
  const [session, setSession] = useState<Session>();
  const [tenantId, setTenantId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const tenantRequest = useCallback<TenantRequest>(async (path, init) => {
    if (!account || !tenantId) throw new Error("Workspace access required");
    const token = await client.acquireTokenSilent({ account, scopes: [config.scope] });
    const headers = new Headers(init?.headers);
    headers.set("Authorization", `Bearer ${token.accessToken}`);
    headers.set("X-MonitorAI-Request", "1");
    const timeout = AbortSignal.timeout(12000);
    return fetch(`/api/v3/tenants/${encodeURIComponent(tenantId)}${path}`, {
      ...init,
      headers,
      cache: "no-store",
      signal: init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout,
    });
  }, [account, client, config.scope, tenantId]);

  const readAudit = useCallback(async (signal: AbortSignal) => {
    if (!account || !tenantId) throw new Error("Workspace access required");
    const token = await client.acquireTokenSilent({ account, scopes: [config.scope] });
    const response = await fetch(`/api/v3/auth/tenants/${encodeURIComponent(tenantId)}/membership-audit`, {
      headers: { Authorization: `Bearer ${token.accessToken}` }, cache: "no-store",
      signal: AbortSignal.any([signal, AbortSignal.timeout(12000)]),
    });
    if (!response.ok) throw new Error("Audit history unavailable");
    return response.json();
  }, [account, client, config.scope, tenantId]);

  useEffect(() => {
    let active = true;
    void client.initialize().then(() => {
      if (active) setInitialized(true);
    }).catch(() => {
      if (active) setError("Microsoft sign-in could not start. Reload to try again.");
    });
    return () => { active = false; };
  }, [client]);

  async function signIn() {
    setBusy(true);
    setError("");
    try {
      const result = await client.loginPopup({ scopes: [config.scope] });
      if (!result.account) throw new Error("Missing account");
      setAccount(result.account);
      const access = await loadSession(result.accessToken, AbortSignal.timeout(8000));
      setSession(access);
      setTenantId(access.memberships[0]?.tenant_id ?? "");
    } catch {
      setError("Sign-in or access verification failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    setSession(undefined);
    setTenantId("");
    setError("");
    try {
      await client.logoutPopup({ account });
    } catch {
      setError("The MonitorAI session ended. Microsoft sign-out could not be confirmed.");
    } finally {
      setAccount(undefined);
      setBusy(false);
    }
  }

  const membership = session?.memberships.find((entry) => entry.tenant_id === tenantId);
  if (session && membership) {
    return (
      <App key={membership.tenant_id} membership={membership} readAudit={readAudit} tenantRequest={tenantRequest} accountControls={
        <>
          <label className="tenant-picker">Workspace
            <select value={tenantId} onChange={(event) => setTenantId(event.target.value)}>
              {session.memberships.map((entry) => <option key={entry.tenant_id} value={entry.tenant_id}>{entry.tenant_name}</option>)}
            </select>
          </label>
          <button className="identity-button" type="button" onClick={() => void signOut()}>Sign out</button>
        </>
      } />
    );
  }

  return (
    <main className="identity-screen">
      <section className="card" aria-labelledby="identity-heading">
        <h1 id="identity-heading">MonitorAI V3</h1>
        {session ? (
          <>
            <p>Your account has no MonitorAI workspace. Contact your workspace administrator.</p>
            <button type="button" disabled={busy} onClick={() => void signOut()}>Sign out</button>
          </>
        ) : (
          <>
            <p>Use your organization’s Microsoft account to open your workspace.</p>
            {error && <p role="alert">{error}</p>}
            <button type="button" disabled={!initialized || busy} onClick={() => void signIn()}>
              {busy ? "Signing in…" : "Sign in with Microsoft"}
            </button>
            {switchToLocal && <button type="button" disabled={busy} onClick={switchToLocal}>Use a MonitorAI account</button>}
          </>
        )}
      </section>
    </main>
  );
}

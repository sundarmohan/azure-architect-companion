import { useCallback, useEffect, useState, type FormEvent } from "react";
import { App } from "./App";
import type { TenantRequest } from "./CloudWorkspace";
import type { ReadMembershipAudit } from "./MembershipAudit";
import type { Session } from "./identity";

function localRequest(path: string, init?: RequestInit) {
  const headers = new Headers(init?.headers);
  headers.set("X-MonitorAI-Request", "1");
  return fetch(`/api/v3${path}`, {
    ...init, headers, credentials: "same-origin", cache: "no-store",
    signal: init?.signal ? AbortSignal.any([init.signal, AbortSignal.timeout(12000)]) : AbortSignal.timeout(12000),
  });
}

export function LocalIdentity({ switchToEntra }: { switchToEntra?: () => void }) {
  const [session, setSession] = useState<Session | null | undefined>(undefined);
  const [tenantId, setTenantId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    void localRequest("/auth/session", { signal: controller.signal }).then(async (response) => {
      if (response.status === 401) return null;
      if (!response.ok) throw new Error();
      return await response.json() as Session;
    }).then((current) => {
      if (controller.signal.aborted) return;
      setSession(current);
      setTenantId(current?.memberships[0]?.tenant_id ?? "");
    }).catch(() => {
      if (controller.signal.aborted) return;
      setSession(null);
      setError("Session status is unavailable. Try signing in.");
    });
    return () => controller.abort();
  }, []);

  const tenantRequest = useCallback<TenantRequest>(async (path, init) => {
    const response = await localRequest(`/tenants/${encodeURIComponent(tenantId)}${path}`, init);
    if (response.status === 401) {
      setError("Your session ended. Sign in to continue.");
      setSession(null);
    }
    return response;
  }, [tenantId]);

  const readAudit = useCallback<ReadMembershipAudit>(async (signal) => {
    const response = await localRequest(`/auth/tenants/${encodeURIComponent(tenantId)}/membership-audit`, { signal });
    if (!response.ok) throw new Error("Audit history unavailable");
    return response.json();
  }, [tenantId]);

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError("");
    try {
      const response = await localRequest("/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(Object.fromEntries(new FormData(form))),
      });
      if (response.status === 429) {
        setError("Too many attempts. Wait before trying again.");
        return;
      }
      if (!response.ok) {
        setError(response.status === 401 ? "The username or password is incorrect." : "Sign-in is unavailable. Try again.");
        return;
      }
      const current: Session = await response.json();
      form.reset();
      setSession(current);
      setTenantId(current.memberships[0]?.tenant_id ?? "");
    } catch {
      setError("Sign-in is unavailable. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function signOut() {
    setBusy(true);
    setError("");
    try {
      const response = await localRequest("/auth/logout", { method: "POST" });
      if (!response.ok && response.status !== 401) throw new Error();
      setSession(null);
      setTenantId("");
    } catch {
      setError("Sign-out failed. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const membership = session?.memberships.find((entry) => entry.tenant_id === tenantId);
  if (session && membership) {
    return <App key={tenantId} membership={membership} tenantRequest={tenantRequest} readAudit={readAudit} accountControls={
      <>
        <label className="tenant-picker">Workspace
          <select value={tenantId} onChange={(event) => setTenantId(event.target.value)}>
            {session.memberships.map((entry) => <option key={entry.tenant_id} value={entry.tenant_id}>{entry.tenant_name}</option>)}
          </select>
        </label>
        <button className="identity-button" type="button" disabled={busy} onClick={() => void signOut()}>Sign out</button>
        {error && <span role="alert">{error}</span>}
      </>
    } />;
  }

  return <main className="identity-screen">
    <section className="card" aria-labelledby="local-title">
      <h1 id="local-title">MonitorAI</h1>
      {session === undefined && <p role="status">Checking your session</p>}
      {error && <p role="alert">{error}</p>}
      {session && <><p>Your account has no workspace access.</p>
        <button type="button" disabled={busy} onClick={() => void signOut()}>Sign out</button></>}
      {session === null && (
        <form className="field-stack" onSubmit={(event) => void signIn(event)}>
          <h2>Sign in</h2>
          <label>Username <input name="username" autoComplete="username" required maxLength={120} /></label>
          <label>Password <input name="password" type="password" autoComplete="current-password" required maxLength={256} /></label>
          <button type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
          {switchToEntra && <button type="button" disabled={busy} onClick={switchToEntra}>Sign in with Microsoft</button>}
        </form>
      )}
    </section>
  </main>;
}

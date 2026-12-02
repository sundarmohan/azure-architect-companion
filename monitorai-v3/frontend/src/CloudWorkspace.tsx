import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";

export type TenantRequest = (path: string, init?: RequestInit) => Promise<Response>;

interface Connection {
  id: string;
  name: string;
  subscription_id: string;
  status: "pending" | "verified" | "error";
  last_success_at: string | null;
  last_attempt_at: string | null;
  last_error: string | null;
}

interface Resource {
  id: string;
  native_id: string;
  name: string;
  resource_type: string;
  region: string | null;
  last_seen_at: string;
}

function formatDate(value: string | null) {
  return value ? new Date(value).toLocaleString() : "Never";
}

const syncErrors: Record<string, string> = {
  credential_not_configured: "Worker credential not configured",
  provider_unavailable: "Azure is unavailable",
  provider_access_denied: "Azure denied read access",
  provider_throttled: "Azure rate limit reached",
  invalid_provider_response: "Unexpected Azure response",
  inventory_limit_exceeded: "Inventory exceeds the configured collection limit",
  sync_timeout: "Azure sync timed out",
};

function useConnections(request: TenantRequest) {
  const [connections, setConnections] = useState<Connection[]>();
  const [error, setError] = useState(false);
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setError(false);
    void request("/cloud-connections", { signal: controller.signal }).then(async (response) => {
      if (!response.ok) throw new Error("Connections unavailable");
      const page = await response.json();
      if (!controller.signal.aborted) setConnections(page.items);
    }).catch(() => {
      if (!controller.signal.aborted) setError(true);
    });
    return () => controller.abort();
  }, [request, refresh]);

  return { connections, error, reload: () => setRefresh((value) => value + 1) };
}

export function CloudConnections({ request, permissions }: { request: TenantRequest; permissions: string[] }) {
  const { connections, error, reload } = useConnections(request);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const response = await request("/cloud-connections", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!response.ok) throw new Error(response.status === 409 ? "This Azure subscription already has a connection." : "The connection could not be saved. Check the identifiers and your access.");
      form.reset();
      setNotice("Connection saved. Queue a synchronization to verify Azure read access.");
      reload();
    } catch (failure) {
      setActionError(failure instanceof Error ? failure.message : "The connection could not be saved.");
    } finally {
      setBusy(false);
    }
  }

  async function sync(id: string) {
    setBusy(true);
    setNotice("");
    setActionError("");
    try {
      const response = await request(`/cloud-connections/${encodeURIComponent(id)}/sync`, { method: "POST" });
      if (response.status !== 202) throw new Error("The synchronization could not be queued.");
      setNotice("Synchronization queued. Reload status to check the result.");
      reload();
    } catch {
      setActionError("The synchronization could not be queued.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Cloud Connections</h1>
      <p className="intro">Connect Azure subscriptions for read-only discovery.</p>
      {notice && <p role="status">{notice}</p>}
      {actionError && <p role="alert">{actionError}</p>}
      {permissions.includes("connections.manage") && (
        <form className="card cloud-form" onSubmit={(event) => void save(event)}>
          <h2>Add Azure connection</h2>
          <p>Ask your deployment administrator to provision the credential on the V3 worker.</p>
          <label>Connection name <input name="name" required maxLength={80} /></label>
          <label>Azure subscription ID <input name="subscription_id" required /></label>
          <label>Azure directory ID <input name="azure_tenant_id" required /></label>
          <label>Application client ID <input name="client_id" required /></label>
          <button type="submit" disabled={busy}>Save connection</button>
        </form>
      )}
      <div className="cloud-actions"><button type="button" onClick={reload}>Reload status</button><Link to="/operations/health">View inventory</Link></div>
      {error && <p role="alert">Connection status is unavailable.</p>}
      {!connections && !error && <p role="status">Loading cloud connections</p>}
      {connections?.length === 0 && !error && <p>No cloud connections configured.</p>}
      {!!connections?.length && (
        <div className="table-scroll">
          <table>
            <thead><tr><th scope="col">Connection</th><th scope="col">Status</th>
              <th scope="col">Last successful sync</th><th scope="col">Last attempt</th>
              {permissions.includes("inventory.sync") && <th scope="col">Action</th>}</tr></thead>
            <tbody>{connections.map((connection) => (
              <tr key={connection.id}>
                <td>{connection.name}<br /><small>{connection.subscription_id}</small></td>
                <td>{connection.status === "verified" ? "Verified" : connection.status === "error" ? "Sync failed" : "Pending"}
                  {connection.last_error && <><br /><small>{syncErrors[connection.last_error] ?? "Check worker status"}</small></>}</td>
                <td>{formatDate(connection.last_success_at)}</td><td>{formatDate(connection.last_attempt_at)}</td>
                {permissions.includes("inventory.sync") && (
                  <td><button type="button" disabled={busy} aria-label={`Sync ${connection.name}`}
                    onClick={() => void sync(connection.id)}>Sync</button></td>
                )}
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </>
  );
}

interface InventoryPage { items: Resource[]; next_offset: number | null }

function Inventory({ request, connection }: { request: TenantRequest; connection: Connection }) {
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<InventoryPage>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!connection.last_success_at) return;
    const controller = new AbortController();
    setFailed(false);
    setPage(undefined);
    const query = new URLSearchParams({ connection_id: connection.id, limit: "25", offset: String(offset) });
    void request(`/inventory/resources?${query}`, { signal: controller.signal }).then(async (response) => {
      if (!response.ok) throw new Error("Inventory unavailable");
      const result = await response.json();
      if (!controller.signal.aborted) setPage(result);
    }).catch(() => {
      if (!controller.signal.aborted) setFailed(true);
    });
    return () => controller.abort();
  }, [connection.id, connection.last_success_at, offset, request]);

  if (!connection.last_success_at) return <p>Inventory is unavailable until the first successful sync.</p>;
  return (
    <>
      <p>Last successful sync: {formatDate(connection.last_success_at)}{connection.status === "error" && " · Showing retained inventory"}</p>
      {failed && <p role="alert">Inventory could not be loaded.</p>}
      {!page && !failed && <p role="status">Loading inventory</p>}
      {page?.items.length === 0 && <p>No resources on this page.</p>}
      {!!page?.items.length && (
        <div className="table-scroll">
          <table>
            <thead><tr><th scope="col">Resource</th><th scope="col">Type</th><th scope="col">Region</th>
              <th scope="col">Health</th></tr></thead>
            <tbody>{page.items.map((resource) => (
              <tr key={resource.id}>
                <td>{resource.name}<br /><small className="native-id">{resource.native_id}</small></td>
                <td>{resource.resource_type}</td><td>{resource.region || "Unspecified"}</td><td>Unavailable</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {(offset > 0 || (page && page.next_offset != null)) && (
        <div className="cloud-actions">
          <button type="button" disabled={offset === 0 || (!page && !failed)} onClick={() => setOffset(Math.max(0, offset - 25))}>Previous</button>
          <button type="button" disabled={page?.next_offset == null} onClick={() => {
            if (page?.next_offset != null) setOffset(page.next_offset);
          }}>Next</button>
        </div>
      )}
    </>
  );
}

export function ResourceInventory({ request }: { request: TenantRequest }) {
  const { connections, error } = useConnections(request);
  const [selected, setSelected] = useState("");
  const connection = connections?.find((item) => item.id === selected) ?? connections?.[0];

  return (
    <>
      <h1>Resource Health</h1>
      <p className="intro">Browse the shared resource inventory. Health telemetry is pending.</p>
      {error && <p role="alert">Cloud connections could not be loaded.</p>}
      {!connections && !error && <p role="status">Loading cloud connections</p>}
      {connections?.length === 0 && <p>No connections. <Link to="/settings/connections">Open Cloud Connections</Link></p>}
      {connection && (
        <>
          <label className="cloud-select">Subscription
            <select value={connection.id} onChange={(event) => setSelected(event.target.value)}>
              {connections?.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
            </select>
          </label>
          <Inventory key={connection.id} request={request} connection={connection} />
        </>
      )}
    </>
  );
}

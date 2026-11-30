import { useEffect, useState } from "react";
import { getAzureConnectionStatus } from "../services/api";

const SNAPSHOT_STATUS = {
  not_configured: "Configure an Azure connection for this client.",
  not_synced: "This subscription has no snapshot yet.",
  inventory_required: "Refresh Azure Inventory for this subscription before collecting a snapshot.",
  synced: "Snapshot collected successfully.",
  authentication_failure: "Azure authentication failed.",
  permission_failure: "The Azure connection lacks permission to collect this data.",
  provider_error: "Azure did not return a complete snapshot.",
  partial_failure: "Some Azure data could not be collected.",
};

export function displayLabel(value) {
  return String(value || "Unknown").replaceAll("_", " ").replace(/^./, (letter) => letter.toUpperCase());
}

const STATUS_TONE = {
  synced: "good", partial_failure: "warn", not_synced: "warn", inventory_required: "warn",
  authentication_failure: "bad", permission_failure: "bad", provider_error: "bad", not_configured: "muted",
};

export function statusTone(status) {
  return STATUS_TONE[status] || "muted";
}

export function snapshotTime(value) {
  const date = new Date(value);
  return value && Number.isFinite(date.getTime()) ? date.toLocaleString() : "Never";
}

function SnapshotPanel({ subscription, canRefresh, loadSnapshot, refreshSnapshot, children }) {
  const [snapshot, setSnapshot] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [readCount, setReadCount] = useState(0);

  useEffect(() => {
    let active = true;
    loadSnapshot(subscription).then((data) => {
      if (active) setSnapshot(data);
    }).catch((failure) => {
      if (active && failure.name !== "AbortError") setError(failure.message);
    }).finally(() => {
      if (active) setLoading(false);
    });
    return () => { active = false; };
  }, [loadSnapshot, readCount, subscription]);

  async function refresh() {
    setRefreshing(true);
    setError("");
    try {
      setSnapshot(await refreshSnapshot(subscription));
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setRefreshing(false);
    }
  }

  return <>
    <section className="status-panel" aria-labelledby={`collection-status-${subscription}`}>
      <div className="status-panel-main">
        <h2 id={`collection-status-${subscription}`}>Collection status</h2>
        {loading && <span className="status-badge muted" role="status">Loading subscription snapshot…</span>}
        {snapshot && <span className={`status-badge ${statusTone(snapshot.status)}`} role="status">
          {SNAPSHOT_STATUS[snapshot.status] || displayLabel(snapshot.status)}
        </span>}
        {snapshot && <dl className="status-panel-meta">
          <div><dt>Last attempt</dt><dd>{snapshotTime(snapshot.last_attempt_at)}</dd></div>
          <div><dt>Last complete collection</dt><dd>{snapshotTime(snapshot.last_success_at)}</dd></div>
          {snapshot.evidence_freshness && <div><dt>Evidence freshness</dt><dd>{displayLabel(snapshot.evidence_freshness)}</dd></div>}
        </dl>}
        <div className="actions status-panel-actions">
          <button className="dismiss" disabled={loading || refreshing} onClick={() => {
            setLoading(true);
            setError("");
            setReadCount((count) => count + 1);
          }}>Reload saved snapshot</button>
          {canRefresh && <button disabled={loading || refreshing} onClick={refresh}>
            {refreshing ? "Refreshing…" : "Refresh snapshot"}
          </button>}
        </div>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
      {snapshot && snapshot.status !== "synced" && <div className="status-panel-notes">
        {snapshot.failure_reason && snapshot.failure_reason !== snapshot.status && <p>{SNAPSHOT_STATUS[snapshot.failure_reason] || displayLabel(snapshot.failure_reason)}</p>}
        {snapshot.failure_stage && <p>Failed stage: {displayLabel(snapshot.failure_stage)}.</p>}
        {snapshot.correlation_id && <p>Support reference: <code>{snapshot.correlation_id}</code></p>}
      </div>}
      {snapshot && (snapshot.showing_retained_data || (snapshot.last_success_at && snapshot.status !== "synced")) &&
        <div className="status-panel-notes"><p>Showing the last available data.</p><p>Retained evidence does not confirm the current Azure state.</p></div>}
    </section>
    {children(snapshot, subscription, setSnapshot)}
  </>;
}

export default function AzureSnapshotWorkspace({ title, description, canRefresh, loadSnapshot, refreshSnapshot, children }) {
  const [connection, setConnection] = useState(null);
  const [subscription, setSubscription] = useState("");
  const [error, setError] = useState("");
  const subscriptions = connection?.configured_subscription_ids?.length
    ? connection.configured_subscription_ids
    : (connection?.configured_subscription_id ? [connection.configured_subscription_id] : []);

  useEffect(() => {
    let active = true;
    getAzureConnectionStatus().then((status) => {
      if (!active) return;
      setConnection(status);
      setSubscription(status.configured_subscription_id || status.configured_subscription_ids?.[0] || "");
    }).catch((failure) => {
      if (active && failure.name !== "AbortError") setError(failure.message);
    });
    return () => { active = false; };
  }, []);

  return <section className="workspace-panel azure-observability">
    <div className="workspace-header"><div>
      <h1>{title}</h1>
      <p>{description}</p>
    </div>
    {subscription && <label className="inline-field subscription-picker">Subscription
      <select value={subscription} onChange={(event) => setSubscription(event.target.value)}>
        {subscriptions.map((id) => <option key={id} value={id}>{id}</option>)}
      </select></label>}
    </div>
    {error && <div className="error" role="alert">{error}</div>}
    {!connection && !error && <p role="status">Loading Azure connections…</p>}
    {connection && !subscriptions.length && <p>{SNAPSHOT_STATUS.not_configured}</p>}
    {subscription && <>
      <SnapshotPanel key={subscription} subscription={subscription} canRefresh={canRefresh} loadSnapshot={loadSnapshot} refreshSnapshot={refreshSnapshot}>
        {children}
      </SnapshotPanel>
    </>}
  </section>;
}

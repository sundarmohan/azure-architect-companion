import { useEffect, useMemo, useState } from "react";
import {
  createThresholdRule,
  deleteNotificationChannel,
  deleteThresholdRule,
  evaluateMonitoring,
  getAzureHealthIncidents,
  getAzureInventory,
  getCollectionHealth,
  getMonitoringAlert,
  getMonitoringAnomalies,
  getMonitoringCapacity,
  getMonitoringOverview,
  getMonitoringSettings,
  getNotificationChannel,
  getThresholdRules,
  getUnusedResources,
  linkCorrelatedAlerts,
  listMonitoringAlerts,
  listMonitoringCorrelations,
  refreshAzureUtilization,
  reviewUnusedResource,
  saveMonitoringSettings,
  saveNotificationChannel,
  testNotificationChannel,
  updateMonitoringAlert,
  updateThresholdRule,
} from "../services/api";
import { displayLabel, snapshotTime, statusTone } from "./AzureSnapshotWorkspace";

const NUMBER = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const SEVERITY_ORDER = ["critical", "high", "medium", "low", "informational"];
const ALERT_STATUSES = ["new", "acknowledged", "investigating", "action_required", "resolved", "closed"];
const TRANSITIONS = {
  new: ["acknowledged", "investigating", "action_required", "resolved", "closed"],
  acknowledged: ["investigating", "action_required", "resolved", "closed"],
  investigating: ["action_required", "acknowledged", "resolved", "closed"],
  action_required: ["investigating", "resolved", "closed"],
  resolved: ["new", "closed"],
  closed: [],
};

export function useLoad(loader, deps) {
  const [state, setState] = useState({ data: null, error: "", loading: true });
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let active = true;
    setState((current) => ({ ...current, loading: true, error: "" }));
    loader().then((data) => {
      if (active) setState({ data, error: "", loading: false });
    }).catch((failure) => {
      if (active && failure.name !== "AbortError") setState({ data: null, error: failure.message, loading: false });
    });
    return () => { active = false; };
    // The caller controls when the loader changes through `deps`.
  }, [...deps, version]); // eslint-disable-line react-hooks/exhaustive-deps
  return {
    ...state,
    reload: () => setVersion((value) => value + 1),
    setData: (data) => setState((current) => ({ ...current, data })),
  };
}

export function formatBytes(value) {
  if (!Number.isFinite(value)) return "—";
  const units = ["B", "KB", "MB", "GB", "TB", "PB"];
  let size = Math.abs(value);
  let index = 0;
  while (size >= 1024 && index < units.length - 1) {
    size /= 1024;
    index += 1;
  }
  return `${value < 0 ? "-" : ""}${NUMBER.format(size)} ${units[index]}`;
}

export function formatValue(value, unit) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return "—";
  if (String(unit || "").toLowerCase() === "bytes") return formatBytes(Number(value));
  return [NUMBER.format(Number(value)), unit && unit !== "Count" ? unit : ""].filter(Boolean).join(" ");
}

export function SeverityBadge({ value }) {
  if (!value) return <span className="intel-badge">None</span>;
  return <span className={`intel-badge intel-${String(value).toLowerCase()}`}>{displayLabel(value)}</span>;
}

export function Feedback({ error, message, loading }) {
  return <>
    {error && <p className="error" role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
    {loading && <p role="status">Loading…</p>}
  </>;
}

export function PortalLink({ href, children = "Open in Azure portal" }) {
  if (!href) return null;
  return <a href={href} target="_blank" rel="noreferrer noopener">{children}</a>;
}

export function Recommendation({ value }) {
  if (!value || !Object.keys(value).length) return null;
  return <div className="intel-recommendation">
    <h4>Recommended response</h4>
    {value.problem && <p><strong>Problem:</strong> {value.problem}</p>}
    {value.likely_cause && <p><strong>Likely cause:</strong> {value.likely_cause}</p>}
    {value.confidence && <p><strong>Confidence:</strong> {displayLabel(value.confidence)}</p>}
    {value.immediate_action && <p><strong>Immediate action:</strong> {value.immediate_action}</p>}
    {value.investigation?.length > 0 && <><strong>Investigation</strong><ol>
      {value.investigation.map((step) => <li key={step}>{step}</li>)}</ol></>}
    {value.remediation && <p><strong>Suggested remediation:</strong> {value.remediation}</p>}
    {value.portal_link && <p><PortalLink href={value.portal_link} />{value.portal_navigation && <> — {value.portal_navigation}</>}</p>}
    {value.verification?.length > 0 && <><strong>Verification</strong><ul>
      {value.verification.map((step) => <li key={step}>{step}</li>)}</ul></>}
    {value.rollback && <p><strong>Rollback:</strong> {value.rollback}</p>}
    <p className="intel-muted">MonitorAI does not execute changes. Any action requires manual, approved execution.</p>
  </div>;
}

function EvidenceList({ evidence }) {
  const entries = Object.entries(evidence || {}).filter(([, value]) => value !== null && value !== undefined && value !== "");
  if (!entries.length) return <p>No structured evidence was recorded.</p>;
  return <dl className="design-meta">{entries.map(([key, value]) => <div key={key}>
    <dt>{displayLabel(key)}</dt>
    <dd>{typeof value === "object" ? <pre className="intel-pre">{JSON.stringify(value, null, 2)}</pre> : String(value)}</dd>
  </div>)}</dl>;
}

function HealthBar({ totals }) {
  const parts = [
    ["Healthy", totals.available, "good"], ["Degraded", totals.degraded, "warn"],
    ["Unavailable", totals.unavailable, "bad"], ["Unknown", totals.unknown, "muted"],
  ].map(([label, count, tone]) => [label, Number(count) || 0, tone]);
  const total = parts.reduce((sum, [, count]) => sum + count, 0);
  if (!total) return null;
  return <figure className="health-bar" aria-label="Resource health distribution">
    <div className="health-bar-track">{parts.filter(([, count]) => count).map(([label, count, tone]) =>
      <span key={label} className={`health-bar-segment ${tone}`} style={{ flexGrow: count }} title={`${label}: ${count}`} />)}
    </div>
    <figcaption>{parts.map(([label, count, tone]) => <span key={label} className="health-bar-legend">
      <i className={tone} aria-hidden="true" />{label} · {count}</span>)}</figcaption>
  </figure>;
}

function Kpi({ label, value, tone }) {
  return <article className={`platform-card intel-kpi ${tone ? `intel-kpi-${tone}` : ""}`}>
    <h3>{label}</h3><div className="platform-value">{value ?? "—"}</div>
  </article>;
}

// ---------------------------------------------------------------------------
// Overview
// ---------------------------------------------------------------------------

export function MonitoringOverview({ subscription, canEdit }) {
  const [filters, setFilters] = useState({ resource_type: "", region: "", environment: "" });
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const overview = useLoad(() => getMonitoringOverview(subscription, filters),
    [subscription, filters.resource_type, filters.region, filters.environment]);
  const data = overview.data;

  async function evaluate() {
    setBusy(true);
    setMessage("");
    try {
      const result = await evaluateMonitoring(subscription);
      const created = Object.values(result || {}).reduce((total, item) => total + (item?.created || 0), 0);
      setMessage(`Evaluation complete. ${created} new alert(s).`);
      overview.reload();
    } catch (failure) {
      if (failure.name !== "AbortError") setMessage(failure.message);
    } finally {
      setBusy(false);
    }
  }

  const totals = data?.totals || {};
  return <section className="card account-form">
    <h2>Overview dashboard</h2>
    <Feedback error={overview.error} message={message} loading={overview.loading && !data} />
    {data && <>
      <div className="intel-filters">
        <label>Resource type<select value={filters.resource_type}
          onChange={(event) => setFilters({ ...filters, resource_type: event.target.value })}>
          <option value="">All types</option>
          {data.facets.types.map((type) => <option key={type} value={type}>{type}</option>)}
        </select></label>
        <label>Region<select value={filters.region} onChange={(event) => setFilters({ ...filters, region: event.target.value })}>
          <option value="">All regions</option>
          {data.facets.regions.map((region) => <option key={region} value={region}>{region}</option>)}
        </select></label>
        <label>Environment<select value={filters.environment}
          onChange={(event) => setFilters({ ...filters, environment: event.target.value })}>
          <option value="">All environments</option>
          {data.facets.environments.map((name) => <option key={name} value={name}>{name}</option>)}
        </select></label>
        {canEdit && <div className="actions"><button type="button" disabled={busy} onClick={evaluate}>
          {busy ? "Evaluating…" : "Run evaluation now"}</button></div>}
      </div>
      <div className="platform-grid kpi-grid">
        <Kpi label="Monitored resources" value={totals.monitored_resources} />
        <Kpi label="Healthy" value={totals.available} tone="good" />
        <Kpi label="Degraded" value={totals.degraded} tone={totals.degraded ? "warn" : ""} />
        <Kpi label="Unavailable" value={totals.unavailable} tone={totals.unavailable ? "bad" : ""} />
        <Kpi label="Health unknown" value={totals.unknown} />
        <Kpi label="Resources with high/critical alerts" value={totals.resources_with_critical_alerts}
          tone={totals.resources_with_critical_alerts ? "bad" : ""} />
        <Kpi label="Active alerts" value={totals.active_alerts} />
        <Kpi label="Predicted capacity risks" value={totals.predicted_risks} tone={totals.predicted_risks ? "warn" : ""} />
        <Kpi label="Unused / idle candidates" value={totals.unused_resources} />
        <Kpi label="Network anomalies & exposure" value={totals.network_anomalies} />
        <Kpi label="Active incidents" value={totals.active_incidents} />
        <Kpi label="Collection failures" value={totals.collection_failures} tone={totals.collection_failures ? "bad" : ""} />
        <Kpi label="Monitoring coverage" value={`${totals.monitoring_coverage_percent ?? 0}%`} />
      </div>
      <HealthBar totals={totals} />
      <p className="intel-muted">
        {totals.inventory_resources} inventory resources · {totals.excluded_resources} excluded from monitoring ·
        Generated {snapshotTime(data.generated_at)}. Unknown health means no confirmed evidence; it is never treated as healthy.
      </p>
      <h3>Active alerts by severity</h3>
      <div className="intel-chip-row">{SEVERITY_ORDER.map((severity) => <span key={severity}>
        <SeverityBadge value={severity} /> {data.alert_severity[severity] || 0}</span>)}</div>
      <h3>Resource health dashboard</h3>
      {data.resources.length ? <div className="design-table"><table className="table" aria-label="Resource health dashboard">
        <thead><tr><th scope="col">Resource</th><th scope="col">Type</th><th scope="col">Environment</th>
          <th scope="col">Health</th><th scope="col">Metrics</th><th scope="col">Last metric</th>
          <th scope="col">Alerts</th><th scope="col">Open incidents</th><th scope="col">Recommended action</th></tr></thead>
        <tbody>{data.resources.map((row) => <tr key={row.id}>
          <td title={row.id}>{row.name}{row.critical && <> <span className="intel-badge intel-high">Critical resource</span></>}</td>
          <td>{row.type}</td>
          <td>{row.environment || "—"}</td>
          <td><span className={`intel-health intel-health-${row.health}`}>{displayLabel(row.health)}</span></td>
          <td>{displayLabel(row.metrics_status)}</td>
          <td>{row.last_metric_at ? snapshotTime(row.last_metric_at) : "No samples"}</td>
          <td>{row.alert_count ? <>{row.alert_count} <SeverityBadge value={row.top_severity} /></> : "0"}</td>
          <td>{row.open_incidents}</td>
          <td>{row.recommended_action || "—"}</td>
        </tr>)}</tbody>
      </table></div> : <p>No monitored resources match the filters. Refresh the monitoring snapshot first.</p>}
      <h3>Collection</h3>
      <ul className="collection-list">{data.collection.map((row) => <li key={row.kind}>
        <strong>{displayLabel(row.kind)}</strong>
        <span className={`status-badge ${statusTone(row.status)}`}>{displayLabel(row.status)}</span>
        {row.last_success_at && <span className="intel-muted">Last success {snapshotTime(row.last_success_at)}</span>}
      </li>)}</ul>
    </>}
  </section>;
}

// ---------------------------------------------------------------------------
// Alerts
// ---------------------------------------------------------------------------

function AlertDetail({ subscription, alertId, canEdit, onChanged }) {
  const detail = useLoad(() => getMonitoringAlert(subscription, alertId), [subscription, alertId]);
  const [form, setForm] = useState({ status: "", assigned_to: "", note: "", suppress_minutes: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const alert = detail.data;

  useEffect(() => {
    if (alert) setForm({ status: "", assigned_to: alert.assigned_to || "", note: "", suppress_minutes: "" });
  }, [alert?.id, alert?.updated_at]); // eslint-disable-line react-hooks/exhaustive-deps

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const payload = { updated_at: alert.updated_at };
      if (form.status) payload.status = form.status;
      if ((form.assigned_to || "") !== (alert.assigned_to || "")) payload.assigned_to = form.assigned_to;
      if (form.note.trim()) payload.note = form.note.trim();
      if (form.suppress_minutes !== "") payload.suppress_minutes = Number(form.suppress_minutes);
      const saved = await updateMonitoringAlert(subscription, alert.id, payload);
      detail.setData(saved);
      setMessage("Alert updated.");
      onChanged?.();
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  if (detail.loading && !alert) return <p role="status">Loading alert…</p>;
  if (detail.error) return <p className="error" role="alert">{detail.error}</p>;
  if (!alert) return null;
  return <div className="account-form intel-detail">
    <h3>{alert.title}</h3>
    <dl className="design-meta">
      <div><dt>Severity</dt><dd><SeverityBadge value={alert.severity} /></dd></div>
      <div><dt>Status</dt><dd>{displayLabel(alert.status)}</dd></div>
      <div><dt>Category</dt><dd>{displayLabel(alert.category)}</dd></div>
      <div><dt>Detection method</dt><dd>{displayLabel(alert.detection_method)}</dd></div>
      <div><dt>Signal source</dt><dd>{displayLabel(alert.signal_source)}</dd></div>
      <div><dt>Resource</dt><dd title={alert.resource_id || ""}>{alert.resource_name || alert.resource_id || "Subscription"}</dd></div>
      <div><dt>First detected</dt><dd>{snapshotTime(alert.first_detected_at)}</dd></div>
      <div><dt>Last detected</dt><dd>{snapshotTime(alert.last_detected_at)}</dd></div>
      <div><dt>Occurrences</dt><dd>{alert.occurrence_count}</dd></div>
      <div><dt>Assigned to</dt><dd>{alert.assigned_to || "Unassigned"}</dd></div>
      {alert.suppressed_until && <div><dt>Suppressed until</dt><dd>{snapshotTime(alert.suppressed_until)}</dd></div>}
      {alert.incident_id && <div><dt>Linked incident</dt><dd>{alert.incident_id}</dd></div>}
    </dl>
    <p>{alert.summary}</p>
    <details><summary>Supporting evidence</summary><EvidenceList evidence={alert.evidence} /></details>
    <Recommendation value={alert.recommendation} />
    {canEdit && <form onSubmit={save}>
      <fieldset disabled={busy} className="intel-form-grid">
        <label>Change status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}>
          <option value="">Keep {displayLabel(alert.status)}</option>
          {(TRANSITIONS[alert.status] || []).map((status) => <option key={status} value={status}>{displayLabel(status)}</option>)}
        </select></label>
        <label>Assigned to<input value={form.assigned_to} maxLength={120}
          onChange={(event) => setForm({ ...form, assigned_to: event.target.value })} /></label>
        <label>Suppress notifications (minutes)<input type="number" min="0" max="10080" value={form.suppress_minutes}
          onChange={(event) => setForm({ ...form, suppress_minutes: event.target.value })} /></label>
        <label className="intel-wide">Note{["resolved", "closed"].includes(form.status) ? " (required)" : ""}
          <textarea value={form.note} maxLength={2000} rows={3}
            onChange={(event) => setForm({ ...form, note: event.target.value })} /></label>
        <div><button type="submit">{busy ? "Saving…" : "Save alert"}</button></div>
      </fieldset>
      {error && <p className="error" role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
    </form>}
    <h4>History</h4>
    <ul className="intel-timeline">{alert.events.map((event, index) => <li key={`${event.created_at}-${index}`}>
      <strong>{snapshotTime(event.created_at)}</strong> · {displayLabel(event.kind)}
      {event.to_status && ` → ${displayLabel(event.to_status)}`}{event.note && ` — ${event.note}`}
    </li>)}</ul>
    {alert.related.length > 0 && <>
      <h4>Related alerts on the same resource (±24 h)</h4>
      <ul>{alert.related.map((item) => <li key={item.id}><SeverityBadge value={item.severity} /> {item.title} · {displayLabel(item.status)}</li>)}</ul>
    </>}
  </div>;
}

export function MonitoringAlerts({ subscription, canEdit }) {
  const [filters, setFilters] = useState({ status: "active", severity: "", category: "" });
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState("");
  const alerts = useLoad(() => listMonitoringAlerts(subscription, { ...filters, page }),
    [subscription, filters.status, filters.severity, filters.category, page]);
  const data = alerts.data;
  const counts = data?.counts || {};

  return <section className="card account-form">
    <h2>Monitoring alerts</h2>
    <p>Alerts from thresholds, anomalies, predictions, Resource Health, network and collection checks share one lifecycle.
      Repeated detections update the same alert; a condition must clear twice before automatic resolution.</p>
    <div className="intel-chip-row">
      <span>New: {counts.new || 0}</span><span>Acknowledged: {counts.acknowledged || 0}</span>
      <span>Investigating: {counts.investigating || 0}</span><span>Action required: {counts.action_required || 0}</span>
      <span><SeverityBadge value="critical" /> {counts.active_critical || 0}</span>
      <span><SeverityBadge value="high" /> {counts.active_high || 0}</span>
      <span>Resolved (7 days): {counts.resolved || 0}</span>
    </div>
    <div className="intel-filters">
      <label>Status<select value={filters.status} onChange={(event) => { setPage(1); setFilters({ ...filters, status: event.target.value }); }}>
        <option value="active">Active</option><option value="all">All</option>
        {ALERT_STATUSES.map((status) => <option key={status} value={status}>{displayLabel(status)}</option>)}
      </select></label>
      <label>Severity<select value={filters.severity} onChange={(event) => { setPage(1); setFilters({ ...filters, severity: event.target.value }); }}>
        <option value="">All</option>
        {SEVERITY_ORDER.map((severity) => <option key={severity} value={severity}>{displayLabel(severity)}</option>)}
      </select></label>
      <label>Category<select value={filters.category} onChange={(event) => { setPage(1); setFilters({ ...filters, category: event.target.value }); }}>
        <option value="">All</option>
        {["resource_health", "cpu_risk", "memory_risk", "disk_capacity", "database_capacity", "application_performance",
          "service_availability", "network_traffic_anomaly", "network_exposure", "suspicious_ip",
          "unusual_outbound_traffic", "predictive_resource_risk", "unused_resource", "monitoring_failure",
          "identity_signal", "email_security_signal"].map((category) =>
          <option key={category} value={category}>{displayLabel(category)}</option>)}
      </select></label>
    </div>
    <Feedback error={alerts.error} loading={alerts.loading && !data} />
    {data && (data.alerts.length ? <div className="design-table"><table className="table" aria-label="Monitoring alerts">
      <thead><tr><th scope="col">Severity</th><th scope="col">Alert</th><th scope="col">Category</th>
        <th scope="col">Method</th><th scope="col">Status</th><th scope="col">Last detected</th><th scope="col">Count</th></tr></thead>
      <tbody>{data.alerts.map((alert) => <tr key={alert.id} className={selected === alert.id ? "intel-selected" : ""}>
        <td><SeverityBadge value={alert.severity} /></td>
        <td><button type="button" className="dismiss" onClick={() => setSelected(alert.id)}>{alert.title}</button>
          {alert.resource_name && <div className="intel-muted">{alert.resource_name}</div>}</td>
        <td>{displayLabel(alert.category)}</td>
        <td>{displayLabel(alert.detection_method)}</td>
        <td>{displayLabel(alert.status)}{alert.assigned_to ? ` · ${alert.assigned_to}` : ""}</td>
        <td>{snapshotTime(alert.last_detected_at)}</td>
        <td>{alert.occurrence_count}</td>
      </tr>)}</tbody>
    </table></div> : <p>No alerts match the filters.</p>)}
    {data && (page > 1 || data.has_next) && <div className="actions">
      <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
      <span>Page {page}</span>
      <button type="button" disabled={!data.has_next} onClick={() => setPage(page + 1)}>Next</button>
    </div>}
    {selected && <AlertDetail key={selected} subscription={subscription} alertId={selected} canEdit={canEdit}
      onChanged={alerts.reload} />}
  </section>;
}

// ---------------------------------------------------------------------------
// Capacity, predictive risk and anomalies
// ---------------------------------------------------------------------------

function RefreshUtilization({ subscription, onDone }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  async function refresh() {
    setBusy(true);
    setMessage("");
    try {
      const result = await refreshAzureUtilization(subscription);
      setMessage(`90-day utilization collection: ${displayLabel(result.status)}.`);
      onDone();
    } catch (failure) {
      if (failure.name !== "AbortError") setMessage(failure.message);
    } finally {
      setBusy(false);
    }
  }
  return <div className="actions">
    <button type="button" disabled={busy} onClick={refresh}>{busy ? "Collecting 90-day utilization…" : "Refresh 90-day utilization"}</button>
    {message && <span role="status">{message}</span>}
  </div>;
}

export function CapacityRisk({ subscription, canEdit }) {
  const [horizon, setHorizon] = useState("");
  const capacity = useLoad(() => getMonitoringCapacity(subscription, horizon || undefined), [subscription, horizon]);
  const anomalies = useLoad(() => getMonitoringAnomalies(subscription), [subscription]);
  const data = capacity.data;
  const predictions = data?.predictions || [];
  const atRisk = predictions.filter((item) => ["at_risk", "threshold_exceeded"].includes(item.status));

  return <>
    <section className="card account-form">
      <h2>Capacity monitoring & predictive risk</h2>
      <p>Lightweight linear trend over daily Azure Monitor values. Predictions are estimates with stated assumptions,
        are not shown when evidence is insufficient or stale, and are recalculated after each collection.</p>
      {canEdit && <RefreshUtilization subscription={subscription} onDone={capacity.reload} />}
      <Feedback error={capacity.error} loading={capacity.loading && !data} />
      {data && <>
        <div className="intel-filters">
          <label>Prediction horizon<select value={horizon || String(data.horizon_days)}
            onChange={(event) => setHorizon(event.target.value)}>
            {[1, 3, 7, 14, 30].map((days) => <option key={days} value={days}>Next {days} day{days > 1 ? "s" : ""}</option>)}
          </select></label>
        </div>
        <p className="intel-muted">Utilization collection: {displayLabel(data.status)} · last calculated {snapshotTime(data.last_success_at)} ·
          minimum history {data.min_days} days.</p>
        {data.limitations?.length > 0 && <details><summary>Collection notes</summary>
          <ul>{data.limitations.map((item) => <li key={item}>{item}</li>)}</ul></details>}
        <p><strong>{atRisk.length}</strong> metric(s) at predicted risk within {data.horizon_days} day(s).</p>
        {predictions.length ? <div className="design-table"><table className="table" aria-label="Capacity predictions">
          <thead><tr><th scope="col">Resource</th><th scope="col">Metric</th><th scope="col">Current</th>
            <th scope="col">Threshold</th><th scope="col">Growth / day</th><th scope="col">Time to threshold</th>
            <th scope="col">Risk</th><th scope="col">Confidence</th><th scope="col">Assumptions</th></tr></thead>
          <tbody>{predictions.map((item) => <tr key={`${item.resource_id}-${item.metric}-${item.aggregation}`}>
            <td title={item.resource_id}>{item.resource_name}</td>
            <td>{item.metric} ({displayLabel(item.aggregation)})</td>
            <td>{formatValue(item.current, item.unit)}</td>
            <td>{item.limit ?? "Growth only"}</td>
            <td>{item.growth_per_day !== undefined ? formatValue(item.growth_per_day, item.unit) : "—"}</td>
            <td>{item.status === "at_risk" ? `${item.days_to_threshold} days (${item.estimated_date})`
              : item.status === "threshold_exceeded" ? "Already exceeded"
                : item.reason || displayLabel(item.status)}</td>
            <td>{item.risk_level && item.risk_level !== "none" ? <SeverityBadge value={item.risk_level} /> : displayLabel(item.status)}</td>
            <td>{item.confidence ? displayLabel(item.confidence) : "—"}</td>
            <td>{item.assumptions?.length ? <details><summary>View</summary><ul>
              {item.assumptions.map((text) => <li key={text}>{text}</li>)}</ul>
              {item.recommended_action && <p><strong>Action:</strong> {item.recommended_action}</p>}</details> : "—"}</td>
          </tr>)}</tbody>
        </table></div> : <p>No capacity metrics are available yet. Refresh the 90-day utilization collection.</p>}
      </>}
    </section>
    <section className="card account-form">
      <h2>Anomaly detection</h2>
      <Feedback error={anomalies.error} loading={anomalies.loading && !anomalies.data} />
      {anomalies.data && <>
        <p>{anomalies.data.method}</p>
        <p className="intel-muted">{anomalies.data.note} Sensitivity: {anomalies.data.sensitivity}σ
          {anomalies.data.enabled ? "" : " (alerting disabled in settings)"}.</p>
        {anomalies.data.anomalies.length ? <div className="design-table"><table className="table" aria-label="Detected anomalies">
          <thead><tr><th scope="col">Resource</th><th scope="col">Pattern</th><th scope="col">Current vs baseline</th>
            <th scope="col">Change</th><th scope="col">Duration</th><th scope="col">Confidence</th></tr></thead>
          <tbody>{anomalies.data.anomalies.map((item) => <tr key={`${item.resource_id}-${item.metric}`}>
            <td title={item.resource_id}>{item.resource_name}</td>
            <td>{item.pattern}<div className="intel-muted">{item.metric}</div></td>
            <td>{formatValue(item.latest_value, item.unit)} vs {formatValue(item.baseline_mean, item.unit)}
              <div className="intel-muted">range {formatValue(item.baseline_min, item.unit)}–{formatValue(item.baseline_max, item.unit)}</div></td>
            <td>{item.change_percent !== null ? `${item.change_percent}%` : "—"} (z {item.z_score})</td>
            <td>{item.duration_hours} h</td>
            <td>{displayLabel(item.confidence)}</td>
          </tr>)}</tbody>
        </table></div> : <p>No anomalies in the latest monitoring snapshot.</p>}
        {anomalies.data.insufficient_baseline.length > 0 && <p className="intel-muted">
          {anomalies.data.insufficient_baseline.length} metric series have an insufficient baseline (fewer than 8 hourly samples).</p>}
      </>}
    </section>
  </>;
}

// ---------------------------------------------------------------------------
// Unused / idle resources
// ---------------------------------------------------------------------------

function UnusedReview({ subscription, record, canEdit }) {
  const [status, setStatus] = useState(record.review?.status || "open");
  const [note, setNote] = useState(record.review?.note || "");
  const [message, setMessage] = useState("");
  async function save() {
    setMessage("");
    try {
      await reviewUnusedResource(subscription, record.resource_key, { resource_id: record.resource_id, status, note: note || null });
      setMessage("Saved");
    } catch (failure) {
      if (failure.name !== "AbortError") setMessage(failure.message);
    }
  }
  if (!canEdit) return displayLabel(record.review?.status || "open");
  return <div className="intel-review">
    <select aria-label={`Review status for ${record.name}`} value={status} onChange={(event) => setStatus(event.target.value)}>
      {["open", "keep", "planned_action", "dismissed"].map((value) => <option key={value} value={value}>{displayLabel(value)}</option>)}
    </select>
    <input aria-label={`Review note for ${record.name}`} placeholder="Note" value={note} maxLength={2000}
      onChange={(event) => setNote(event.target.value)} />
    <button type="button" onClick={save}>Save</button>
    {message && <span role="status">{message}</span>}
  </div>;
}

export function UnusedResources({ subscription, canEdit }) {
  const [period, setPeriod] = useState("");
  const [classification, setClassification] = useState("");
  const unused = useLoad(() => getUnusedResources(subscription, period || undefined), [subscription, period]);
  const data = unused.data;
  const records = (data?.records || []).filter((item) => !classification || item.classification === classification);

  return <section className="card account-form">
    <h2>Unused / Idle Resources</h2>
    {canEdit && <RefreshUtilization subscription={subscription} onDone={unused.reload} />}
    <Feedback error={unused.error} loading={unused.loading && !data} />
    {data && <>
      <ul className="intel-safety">{data.safety.map((item) => <li key={item}>{item}</li>)}</ul>
      <div className="intel-filters">
        <label>Assessment period<select value={period || String(data.period_days)} onChange={(event) => setPeriod(event.target.value)}>
          <option value="30">30 days</option><option value="60">60 days</option><option value="90">90 days</option>
        </select></label>
        <label>Classification<select value={classification} onChange={(event) => setClassification(event.target.value)}>
          <option value="">All</option>
          {Object.keys(data.counts).map((name) => <option key={name} value={name}>{displayLabel(name)} ({data.counts[name]})</option>)}
        </select></label>
      </div>
      <p className="intel-muted">Utilization collection: {displayLabel(data.status)} · {snapshotTime(data.last_success_at)} ·
        cost data {displayLabel(data.cost_status)}
        {data.cost_currency && data.potential_monthly_savings > 0 &&
          <> · potential monthly savings ≈ <strong>{NUMBER.format(data.potential_monthly_savings)} {data.cost_currency}</strong> (estimated from actual billed cost)</>}</p>
      {data.limitations?.length > 0 && <details><summary>Collection notes</summary>
        <ul>{data.limitations.map((item) => <li key={item}>{item}</li>)}</ul></details>}
      {records.length ? <div className="design-table"><table className="table" aria-label="Unused and idle resources">
        <thead><tr><th scope="col">Resource</th><th scope="col">Type</th><th scope="col">Resource group / region</th>
          <th scope="col">Classification</th><th scope="col">Confidence</th><th scope="col">Last activity</th>
          <th scope="col">Cost (30 days, actual)</th><th scope="col">Potential savings / month</th>
          <th scope="col">Evidence & action</th><th scope="col">Review</th></tr></thead>
        <tbody>{records.map((record) => <tr key={record.resource_key}>
          <td title={record.resource_id}>{record.name}{record.environment && <div className="intel-muted">{record.environment}</div>}</td>
          <td>{record.type}</td>
          <td>{record.resource_group || "—"} / {record.location || "—"}</td>
          <td>{displayLabel(record.classification)}</td>
          <td>{displayLabel(record.confidence)}</td>
          <td>{record.last_activity || "None in period"}</td>
          <td>{record.cost_last_30_days !== null && record.cost_last_30_days !== undefined
            ? `${NUMBER.format(record.cost_last_30_days)} ${record.cost_currency || ""}` : "Unavailable"}</td>
          <td>{record.potential_monthly_savings !== null && record.potential_monthly_savings !== undefined
            ? `${NUMBER.format(record.potential_monthly_savings)} ${record.cost_currency || ""}` : (record.savings_note || "—")}</td>
          <td><details><summary>Details</summary>
            <ul>{record.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
            {Object.entries(record.utilization).map(([metric, periods]) => <p key={metric} className="intel-muted">
              {metric}: {["30", "60", "90"].map((key) => periods[key]?.days
                ? `${key}d avg ${NUMBER.format(periods[key].avg)} / max ${NUMBER.format(periods[key].max)} (${periods[key].days} days)`
                : `${key}d no data`).join(" · ")}</p>)}
            <p><strong>Recommended:</strong> {record.recommended_action}</p>
            <PortalLink href={record.portal_link} />
          </details></td>
          <td><UnusedReview subscription={subscription} record={record} canEdit={canEdit} /></td>
        </tr>)}</tbody>
      </table></div> : <p>No unused or underutilized candidates for this period. Refresh the 90-day utilization collection if it has not run.</p>}
    </>}
  </section>;
}

// ---------------------------------------------------------------------------
// Configuration and collection health
// ---------------------------------------------------------------------------

export function CollectionHealth({ subscription }) {
  const health = useLoad(() => getCollectionHealth(subscription), [subscription]);
  const data = health.data;
  return <section className="card account-form">
    <h2>Collection health</h2>
    <p>A monitoring failure is shown here and is never interpreted as a resource failure.</p>
    <Feedback error={health.error} loading={health.loading && !data} />
    {data && <>
      <dl className="design-meta">
        <div><dt>Scheduled collection</dt><dd>{data.schedule.enabled ? `Every ${data.schedule.interval_minutes} min` : "Disabled"}</dd></div>
        <div><dt>Next scheduled run</dt><dd>{data.schedule.next_run_at ? snapshotTime(data.schedule.next_run_at) : "—"}</dd></div>
        <div><dt>Worker</dt><dd>{data.worker.enabled ? (data.worker.running ? "Running a job" : "Idle") : "Disabled"}</dd></div>
        <div><dt>Worker last tick</dt><dd>{snapshotTime(data.worker.last_tick_at)}</dd></div>
        <div><dt>Jobs completed / failed</dt><dd>{data.worker.jobs_completed} / {data.worker.jobs_failed}</dd></div>
        <div><dt>Last job duration</dt><dd>{data.worker.last_job_duration_seconds ?? "—"} s</dd></div>
        <div><dt>Database size</dt><dd>{formatBytes(data.platform.database_bytes)}</dd></div>
        <div><dt>API process peak memory</dt><dd>{formatBytes(data.platform.process_max_rss_bytes)}</dd></div>
      </dl>
      {data.worker.last_failure && <p className="error">Last worker failure {snapshotTime(data.worker.last_failure.at)}: {data.worker.last_failure.error}</p>}
      <div className="design-table"><table className="table" aria-label="Collection status">
        <thead><tr><th scope="col">Collection</th><th scope="col">Result</th><th scope="col">Last success</th>
          <th scope="col">Last attempt</th><th scope="col">Duration</th><th scope="col">Failures (24 h)</th><th scope="col">Issue</th></tr></thead>
        <tbody>{data.kinds.map((row) => <tr key={row.kind}>
          <td>{displayLabel(row.kind)}</td>
          <td>{displayLabel(row.status)}{row.stale && <> <span className="intel-badge intel-medium">Stale</span></>}</td>
          <td>{snapshotTime(row.last_success_at)}</td>
          <td>{snapshotTime(row.last_attempt_at)}</td>
          <td>{row.last_duration_seconds !== null && row.last_duration_seconds !== undefined ? `${row.last_duration_seconds} s` : "—"}</td>
          <td>{row.failed_last_24h}</td>
          <td>{row.issue || "—"}</td>
        </tr>)}</tbody>
      </table></div>
      <h3>Missing or stale telemetry ({data.missing_telemetry.length})</h3>
      {data.missing_telemetry.length ? <div className="design-table"><table className="table" aria-label="Missing telemetry">
        <thead><tr><th scope="col">Resource</th><th scope="col">Metrics state</th><th scope="col">Latest sample</th>
          <th scope="col">Missing metrics</th><th scope="col">Dependency</th></tr></thead>
        <tbody>{data.missing_telemetry.map((row) => <tr key={row.resource_id}>
          <td title={row.resource_id}>{row.resource_name}</td>
          <td>{displayLabel(row.metrics_status)}{row.stale ? " (stale)" : ""}</td>
          <td>{row.latest_sample_at ? snapshotTime(row.latest_sample_at) : "None"}</td>
          <td>{row.missing_metrics.join(", ") || "—"}</td>
          <td>{row.dependency || "—"}</td>
        </tr>)}</tbody>
      </table></div> : <p>All sampled resources returned their supported metrics.</p>}
      <h3>Required read-only permissions</h3>
      <ul>{data.required_permissions.map((item) => <li key={item}>{item}</li>)}</ul>
    </>}
  </section>;
}

function ResourcePicker({ label, resources, value, onChange }) {
  const [filter, setFilter] = useState("");
  const query = filter.trim().toLowerCase();
  const selected = new Set(value.map((item) => item.toLowerCase()));
  const visible = resources.filter((item) => !query || `${item.name} ${item.type}`.toLowerCase().includes(query)).slice(0, 200);
  return <fieldset className="intel-picker">
    <legend>{label} ({value.length})</legend>
    <input placeholder="Filter resources" value={filter} onChange={(event) => setFilter(event.target.value)}
      aria-label={`Filter ${label}`} />
    <div className="intel-picker-list">{visible.map((item) => <label key={item.id} className="observability-checkbox">
      <input type="checkbox" checked={selected.has(item.id.toLowerCase())} onChange={(event) => onChange(event.target.checked
        ? [...value, item.id] : value.filter((id) => id.toLowerCase() !== item.id.toLowerCase()))} />
      {item.name} <span className="intel-muted">{item.type}</span>
    </label>)}</div>
  </fieldset>;
}

function MonitoringSettingsForm({ subscription }) {
  const settings = useLoad(() => getMonitoringSettings(subscription), [subscription]);
  const inventory = useLoad(() => getAzureInventory(subscription), [subscription]);
  const [form, setForm] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (settings.data) {
      const { defaults: _defaults, traffic_source_types: _types, subscription_id: _subscription, ...values } = settings.data;
      setForm(values);
    }
  }, [settings.data]);
  const resources = useMemo(() => (inventory.data?.resources || [])
    .map((item) => ({ id: item.id, name: item.name, type: item.type }))
    .sort((left, right) => left.name.localeCompare(right.name)), [inventory.data]);
  const sourceTypes = settings.data?.traffic_source_types || {};

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const saved = await saveMonitoringSettings(subscription, {
        ...form, anomaly_sensitivity: Number(form.anomaly_sensitivity),
        prediction_horizon_days: Number(form.prediction_horizon_days), prediction_min_days: Number(form.prediction_min_days),
        unused_period_days: Number(form.unused_period_days), alert_cooldown_minutes: Number(form.alert_cooldown_minutes),
        traffic_sources: form.traffic_sources.filter((item) => item.resource_id && item.source),
      });
      settings.setData(saved);
      setMessage("Monitoring settings saved.");
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  if (!form) return <Feedback error={settings.error} loading={settings.loading} />;
  const set = (key) => (event) => setForm({ ...form, [key]: event.target.type === "checkbox" ? event.target.checked : event.target.value });
  return <form onSubmit={save} className="account-form">
    <h3>Detection and alerting settings</h3>
    <fieldset disabled={busy} className="intel-form-grid">
      <label className="observability-checkbox"><input type="checkbox" checked={form.use_default_thresholds}
        onChange={set("use_default_thresholds")} /> Apply default thresholds (CPU 75/90 %, memory 80/90 %, database 75/90 %)</label>
      <label className="observability-checkbox"><input type="checkbox" checked={form.anomaly_enabled}
        onChange={set("anomaly_enabled")} /> Raise anomaly alerts</label>
      <label>Anomaly sensitivity (standard deviations)<input type="number" step="0.5" min="1.5" max="8"
        value={form.anomaly_sensitivity} onChange={set("anomaly_sensitivity")} /></label>
      <label>Prediction horizon<select value={form.prediction_horizon_days} onChange={set("prediction_horizon_days")}>
        {[1, 3, 7, 14, 30].map((days) => <option key={days} value={days}>{days} day(s)</option>)}</select></label>
      <label>Minimum history for predictions (days)<input type="number" min="3" max="60"
        value={form.prediction_min_days} onChange={set("prediction_min_days")} /></label>
      <label>Default unused-resource period<select value={form.unused_period_days} onChange={set("unused_period_days")}>
        {[30, 60, 90].map((days) => <option key={days} value={days}>{days} days</option>)}</select></label>
      <label>Alert cooldown / reopen window (minutes)<input type="number" min="0" max="10080"
        value={form.alert_cooldown_minutes} onChange={set("alert_cooldown_minutes")} /></label>
    </fieldset>
    {inventory.error && <p className="error">{inventory.error}</p>}
    <div className="intel-two-column">
      <ResourcePicker label="Critical resources (higher severity, missing-telemetry alerts)" resources={resources}
        value={form.critical_resource_ids} onChange={(value) => setForm({ ...form, critical_resource_ids: value })} />
      <ResourcePicker label="Excluded from monitoring" resources={resources}
        value={form.excluded_resource_ids} onChange={(value) => setForm({ ...form, excluded_resource_ids: value })} />
    </div>
    <fieldset className="intel-picker" disabled={busy}>
      <legend>Scheduled traffic sources (evaluated hourly with collection, max 5)</legend>
      {form.traffic_sources.map((item, index) => <div key={index} className="intel-inline">
        <select aria-label={`Traffic source ${index + 1} type`} value={item.source} onChange={(event) => {
          const next = [...form.traffic_sources];
          next[index] = { ...item, source: event.target.value, resource_id: "" };
          setForm({ ...form, traffic_sources: next });
        }}>
          {Object.keys(sourceTypes).map((source) => <option key={source} value={source}>{displayLabel(source)}</option>)}
        </select>
        <select aria-label={`Traffic source ${index + 1} resource`} value={item.resource_id} onChange={(event) => {
          const next = [...form.traffic_sources];
          next[index] = { ...item, resource_id: event.target.value };
          setForm({ ...form, traffic_sources: next });
        }}>
          <option value="">Select resource</option>
          {resources.filter((resource) => (sourceTypes[item.source] || []).includes(resource.type.toLowerCase()))
            .map((resource) => <option key={resource.id} value={resource.id}>{resource.name} · {resource.type}</option>)}
        </select>
        <button type="button" className="dismiss" onClick={() => setForm({
          ...form, traffic_sources: form.traffic_sources.filter((_, position) => position !== index),
        })}>Remove</button>
      </div>)}
      {form.traffic_sources.length < 5 && <button type="button" onClick={() => setForm({
        ...form, traffic_sources: [...form.traffic_sources, { source: "app_gateway", resource_id: "" }],
      })}>Add traffic source</button>}
    </fieldset>
    <div className="actions"><button type="submit" disabled={busy}>{busy ? "Saving…" : "Save settings"}</button></div>
    {error && <p className="error" role="alert">{error}</p>}
    {message && <p role="status">{message}</p>}
  </form>;
}

const EMPTY_RULE = { scope_type: "resource_type", scope_value: "", metric: "", aggregation: "average", direction: "above",
  warning: "", critical: "", consecutive_samples: 2, enabled: true };

function ThresholdRules({ subscription, canManage }) {
  const rules = useLoad(() => getThresholdRules(subscription), [subscription]);
  const [form, setForm] = useState(EMPTY_RULE);
  const [choiceKey, setChoiceKey] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const data = rules.data;
  const choices = data?.metric_choices || [];
  const choice = choices.find((item) => `${item.resource_type}|${item.metric}|${item.aggregation}` === choiceKey);

  async function run(action, success) {
    setError("");
    setMessage("");
    try {
      rules.setData(await action());
      setMessage(success);
      return true;
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
      return false;
    }
  }

  function submit(event) {
    event.preventDefault();
    if (!choice) return;
    const payload = {
      ...form, metric: choice.metric, aggregation: choice.aggregation,
      scope_value: form.scope_type === "resource_type" ? choice.resource_type : form.scope_value,
      warning: form.warning === "" ? null : Number(form.warning), critical: Number(form.critical),
      consecutive_samples: Number(form.consecutive_samples),
    };
    run(() => createThresholdRule(subscription, payload), "Threshold rule created.").then((saved) => {
      if (saved) setForm(EMPTY_RULE);
    });
  }

  return <div className="account-form">
    <h3>Threshold rules</h3>
    <p>Resource rules override resource-type rules, which override the defaults. Alerts require the configured number of
      consecutive hourly samples (sustained breach), so a single short spike does not alert.</p>
    <Feedback error={rules.error || error} message={message} loading={rules.loading && !data} />
    {data && <>
      <details><summary>Default thresholds ({data.use_default_thresholds ? "applied" : "disabled"})</summary>
        <div className="design-table"><table className="table">
          <thead><tr><th scope="col">Resource type</th><th scope="col">Metric</th><th scope="col">Warning</th><th scope="col">Critical</th></tr></thead>
          <tbody>{data.defaults.map((row) => <tr key={`${row.resource_type}-${row.metric}-${row.aggregation}`}>
            <td>{row.resource_type}</td><td>{row.metric} ({row.aggregation}, {row.direction})</td>
            <td>{row.warning}</td><td>{row.critical}</td></tr>)}</tbody>
        </table></div></details>
      {data.rules.length > 0 && <div className="design-table"><table className="table" aria-label="Custom threshold rules">
        <thead><tr><th scope="col">Scope</th><th scope="col">Metric</th><th scope="col">Warning</th><th scope="col">Critical</th>
          <th scope="col">Samples</th><th scope="col">Enabled</th>{canManage && <th scope="col">Actions</th>}</tr></thead>
        <tbody>{data.rules.map((rule) => <tr key={rule.id}>
          <td title={rule.scope_value}>{displayLabel(rule.scope_type)}: {rule.scope_value.split("/").at(-1)}</td>
          <td>{rule.metric} ({rule.aggregation}, {rule.direction})</td>
          <td>{rule.warning ?? "—"}</td><td>{rule.critical}</td><td>{rule.consecutive_samples}</td>
          <td>{rule.enabled ? "Yes" : "No (suppresses defaults)"}</td>
          {canManage && <td><div className="actions">
            <button type="button" onClick={() => {
              const { id, updated_at: _updated, ...values } = rule;
              run(() => updateThresholdRule(subscription, id, { ...values, enabled: !rule.enabled }), "Threshold rule updated.");
            }}>{rule.enabled ? "Disable" : "Enable"}</button>
            <button type="button" className="dismiss" onClick={() => run(() => deleteThresholdRule(subscription, rule.id),
              "Threshold rule deleted.")}>Delete</button>
          </div></td>}
        </tr>)}</tbody>
      </table></div>}
      {canManage && <form onSubmit={submit}>
        <fieldset className="intel-form-grid">
          <label>Metric from saved evidence<select value={choiceKey} required onChange={(event) => setChoiceKey(event.target.value)}>
            <option value="">Select a metric</option>
            {choices.map((item) => <option key={`${item.resource_type}|${item.metric}|${item.aggregation}`}
              value={`${item.resource_type}|${item.metric}|${item.aggregation}`}>
              {item.resource_type} · {item.metric} ({item.aggregation}{item.unit ? `, ${item.unit}` : ""})</option>)}
          </select></label>
          <label>Scope<select value={form.scope_type} onChange={(event) => setForm({ ...form, scope_type: event.target.value, scope_value: "" })}>
            <option value="resource_type">All resources of this type</option><option value="resource">One resource</option>
          </select></label>
          {form.scope_type === "resource" && <label>Resource<select value={form.scope_value} required
            onChange={(event) => setForm({ ...form, scope_value: event.target.value })}>
            <option value="">Select resource</option>
            {(choice?.resources || []).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></label>}
          <label>Condition<select value={form.direction} onChange={(event) => setForm({ ...form, direction: event.target.value })}>
            <option value="above">Above</option><option value="below">Below</option></select></label>
          <label>Warning level<input type="number" step="any" value={form.warning}
            onChange={(event) => setForm({ ...form, warning: event.target.value })} /></label>
          <label>Critical level<input type="number" step="any" required value={form.critical}
            onChange={(event) => setForm({ ...form, critical: event.target.value })} /></label>
          <label>Consecutive hourly samples<input type="number" min="1" max="24" required value={form.consecutive_samples}
            onChange={(event) => setForm({ ...form, consecutive_samples: event.target.value })} /></label>
          <div><button type="submit">Add threshold rule</button></div>
        </fieldset>
      </form>}
      <details><summary>Current threshold evaluations ({data.evaluations.length})</summary>
        <div className="design-table"><table className="table" aria-label="Threshold evaluations">
          <thead><tr><th scope="col">Resource</th><th scope="col">Metric</th><th scope="col">Latest</th>
            <th scope="col">Warning / critical</th><th scope="col">Result</th><th scope="col">Rule</th></tr></thead>
          <tbody>{data.evaluations.map((row) => <tr key={`${row.resource_id}-${row.metric}-${row.aggregation}`}>
            <td title={row.resource_id}>{row.resource_name}</td><td>{row.metric}</td>
            <td>{formatValue(row.latest_value, row.unit)}{row.stale ? " (stale)" : ""}</td>
            <td>{row.warning ?? "—"} / {row.critical}</td>
            <td>{row.level ? <SeverityBadge value={row.level === "critical" ? "high" : "medium"} /> : null} {displayLabel(row.status)} ({row.breach_streak}/{row.consecutive_samples})</td>
            <td>{displayLabel(row.rule_scope)}</td>
          </tr>)}</tbody>
        </table></div></details>
    </>}
  </div>;
}

export function CorrelatedAlerts({ subscription, canEdit }) {
  const groups = useLoad(() => listMonitoringCorrelations(subscription), [subscription]);
  const incidents = useLoad(() => canEdit ? getAzureHealthIncidents(subscription, 1) : Promise.resolve(null),
    [subscription, canEdit]);
  const [choice, setChoice] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const options = incidents.data?.incidents || [];

  async function link(group) {
    setMessage("");
    setError("");
    try {
      const result = await linkCorrelatedAlerts(subscription, {
        alert_ids: group.alerts.map((alert) => alert.id), incident_id: choice[group.key],
      });
      setMessage(`${result.linked} alerts linked to the incident.`);
      groups.reload();
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    }
  }

  return <section className="card account-form">
    <h2>Correlated alerts</h2>
    <p className="intel-muted">Active alerts on the same resource within 24 hours are grouped with one timeline. Grouping
      shows related indicators; it does not confirm a common cause.</p>
    <Feedback error={groups.error || error} message={message} loading={groups.loading && !groups.data} />
    {groups.data && (groups.data.length ? groups.data.map((group) => <details key={group.key} className="intel-picker">
      <summary><SeverityBadge value={group.top_severity} /> {group.resource_name || group.resource_id} ·{" "}
        {group.alert_count} alerts · {group.categories.map(displayLabel).join(", ")}</summary>
      <ul>{group.alerts.map((alert) => <li key={alert.id}><SeverityBadge value={alert.severity} /> {alert.title}
        <span className="intel-muted"> · {displayLabel(alert.status)}{alert.incident_id ? " · linked to incident" : ""}</span></li>)}</ul>
      <h4>Timeline</h4>
      <ol className="intel-timeline">{group.timeline.map((event, index) => <li key={index}>
        {snapshotTime(event.created_at)} — {event.alert_title}: {displayLabel(event.kind)}
        {event.to_status ? ` (${displayLabel(event.to_status)})` : ""}</li>)}</ol>
      {canEdit && <div className="intel-filters">
        <label>Link group to incident<select value={choice[group.key] || ""}
          onChange={(event) => setChoice({ ...choice, [group.key]: event.target.value })}>
          <option value="">Select an incident</option>
          {options.map((incident) => <option key={incident.id} value={incident.id}>
            {String(incident.resource_id || incident.id).split("/").at(-1)} · {displayLabel(incident.status)}</option>)}
        </select></label>
        <div className="actions"><button type="button" disabled={!choice[group.key]} onClick={() => link(group)}>
          Link {group.alert_count} alerts</button></div>
      </div>}
    </details>) : <p>No correlated alert groups. Related alerts appear here when two or more are active on one resource.</p>)}
  </section>;
}

const CHANNEL_HELP = {
  teams: "Microsoft Teams Workflows webhook (Adaptive Card)",
  slack: "Slack incoming webhook",
  generic: "Generic HTTPS endpoint receiving JSON",
};

export function NotificationSettings({ subscription }) {
  const channel = useLoad(() => getNotificationChannel(subscription), [subscription]);
  const [form, setForm] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const data = channel.data;
  useEffect(() => {
    if (data) setForm({ channel_format: data.channel_format || "teams", url: "", min_severity: data.min_severity,
      enabled: data.configured ? data.enabled : true });
  }, [data]);

  async function act(action, success) {
    setBusy(true);
    setMessage("");
    setError("");
    try {
      const result = await action();
      setMessage(typeof success === "function" ? success(result) : success);
      channel.reload();
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  function save(event) {
    event.preventDefault();
    const payload = { channel_format: form.channel_format, min_severity: form.min_severity, enabled: form.enabled };
    if (form.url.trim()) payload.url = form.url.trim();
    void act(() => saveNotificationChannel(subscription, payload), "Notification channel saved.");
  }

  return <div className="account-form">
    <h3>Alert notifications</h3>
    <p className="intel-muted">New alerts and severity increases at or above the minimum severity are sent once. Messages
      contain the title, severity, resource, detection time, a short explanation and the next step, never logs or
      credentials.</p>
    <Feedback error={channel.error || error} message={message} loading={channel.loading && !data} />
    {data && form && <form onSubmit={save}>
      <fieldset disabled={busy} className="intel-form-grid">
        <label>Channel<select value={form.channel_format}
          onChange={(event) => setForm({ ...form, channel_format: event.target.value })}>
          {Object.entries(CHANNEL_HELP).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>Webhook URL<input type="password" autoComplete="off" value={form.url}
          placeholder={data.configured ? `Saved for ${data.host} (leave blank to keep)` : "https://…"}
          onChange={(event) => setForm({ ...form, url: event.target.value })} required={!data.configured} /></label>
        <label>Minimum severity<select value={form.min_severity}
          onChange={(event) => setForm({ ...form, min_severity: event.target.value })}>
          {["critical", "high", "medium", "low"].map((value) => <option key={value} value={value}>{displayLabel(value)}</option>)}
        </select></label>
        <label className="observability-checkbox"><input type="checkbox" checked={form.enabled}
          onChange={(event) => setForm({ ...form, enabled: event.target.checked })} /> Send notifications</label>
        <div className="actions intel-wide">
          <button type="submit">Save channel</button>
          {data.configured && <>
            <button type="button" className="dismiss" onClick={() => act(() => testNotificationChannel(subscription),
              (result) => `Test notification: ${displayLabel(result.status)}.`)}>Send test</button>
            <button type="button" className="danger" onClick={() => act(() => deleteNotificationChannel(subscription),
              "Notification channel removed.")}>Remove</button>
          </>}
        </div>
      </fieldset>
    </form>}
    {data?.configured && <p className="intel-muted">Last delivery: {displayLabel(data.last_status || "none yet")}
      {data.last_attempt_at ? ` · ${snapshotTime(data.last_attempt_at)}` : ""}</p>}
    {data && !data.public_link_configured && <p className="intel-muted">Set MONITORAI_PUBLIC_URL on the server to include
      a link to MonitorAI in each message.</p>}
  </div>;
}

export function MonitoringConfiguration({ subscription, canManage }) {
  return <>
    <CollectionHealth subscription={subscription} />
    <section className="card account-form">
      <h2>Monitoring configuration</h2>
      {canManage ? <MonitoringSettingsForm subscription={subscription} />
        : <p>A client administrator can change detection, alerting and per-resource monitoring settings.</p>}
      <ThresholdRules subscription={subscription} canManage={canManage} />
      {canManage && <NotificationSettings subscription={subscription} />}
    </section>
  </>;
}

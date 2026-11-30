import { useMemo, useState } from "react";
import {
  checkEffectiveConnectivity,
  classifyObservedIp,
  getAzureInventory,
  getIdentitySignals,
  getNetworkExposure,
  getObservedIp,
  listObservedIps,
  queryNetworkTraffic,
} from "../services/api";
import { displayLabel, snapshotTime } from "./AzureSnapshotWorkspace";
import { Feedback, Recommendation, SeverityBadge, formatBytes, useLoad } from "./MonitoringIntelligence";

const NUMBER = new Intl.NumberFormat();
const SOURCES = {
  app_gateway: { label: "Application Gateway access logs", types: ["microsoft.network/applicationgateways"] },
  waf: { label: "WAF logs (Application Gateway / Front Door)", types: [
    "microsoft.network/applicationgateways", "microsoft.network/frontdoors", "microsoft.cdn/profiles",
    "microsoft.network/frontdoorwebapplicationfirewallpolicies"] },
  firewall: { label: "Azure Firewall logs", types: ["microsoft.network/azurefirewalls"] },
  app_service: { label: "App Service HTTP logs", types: ["microsoft.web/sites"] },
  flow_logs: { label: "VNet/NSG flow logs (Traffic Analytics)", types: [] },
};
const WORKSPACE = "microsoft.operationalinsights/workspaces";
const RANGES = [["15m", "Last 15 minutes"], ["1h", "Last hour"], ["6h", "Last 6 hours"], ["24h", "Last 24 hours"], ["7d", "Last 7 days"]];
const VISIBILITY = {
  source_ip: "Source IP visibility", destination_ip: "Destination IP visibility", port_protocol: "Port and protocol",
  firewall_allow_deny: "Allow/deny visibility", application_requests: "Application request visibility",
  insufficient_telemetry: "Insufficient telemetry",
};
const IP_CLASSES = ["normal", "unusual", "suspicious", "confirmed_malicious", "trusted", "blocked", "unknown"];

export function NetworkExposure({ subscription }) {
  const exposure = useLoad(() => getNetworkExposure(subscription), [subscription]);
  const [severity, setSeverity] = useState("");
  const data = exposure.data;
  const findings = (data?.findings || []).filter((item) => !severity || item.severity === severity);
  return <section className="card account-form">
    <h2>Network exposure and access control</h2>
    <Feedback error={exposure.error} loading={exposure.loading && !data} />
    {data && <>
      {data.note && <p><strong>Configured intent only.</strong> {data.note}</p>}
      <div className="intel-chip-row">{["high", "medium", "low", "informational"].map((name) =>
        <button key={name} type="button" className={`monitor-tab ${severity === name ? "active" : ""}`}
          onClick={() => setSeverity(severity === name ? "" : name)}>
          {displayLabel(name)}: {data.counts[name] || 0}</button>)}</div>
      {findings.length ? <div className="design-table"><table className="table" aria-label="Exposure findings">
        <thead><tr><th scope="col">Severity</th><th scope="col">Finding</th><th scope="col">Resource</th><th scope="col">Evidence & guidance</th></tr></thead>
        <tbody>{findings.map((item) => <tr key={item.id}>
          <td><SeverityBadge value={item.severity} /></td>
          <td>{item.title}<div className="intel-muted">{item.detail}</div></td>
          <td title={item.resource_id}>{item.resource_name}<div className="intel-muted">{item.type}</div></td>
          <td><details><summary>Details</summary>
            <ul>{item.evidence.map((line) => <li key={line}>{line}</li>)}</ul>
            <Recommendation value={item.recommendation} />
          </details></td>
        </tr>)}</tbody>
      </table></div> : <p>{data.status === "not_synced" ? "Refresh the network snapshot to analyze exposure."
        : "No exposure findings in the collected configuration."}</p>}
    </>}
  </section>;
}

const ROUTE_CODES = new Set([
  "default_route_internet", "route_missing_next_hop", "route_drops_traffic", "nsg_sensitive_internet_inbound",
  "nsg_broad_internet_inbound", "nsg_internet_inbound", "subnet_without_nsg", "peering_not_connected",
]);
const PATH_TYPES = new Set(["microsoft.network/networkinterfaces", "microsoft.compute/virtualmachines"]);

function EffectiveInterface({ item }) {
  return <div className="account-form intel-detail">
    <h4 title={item.interface_id}>{item.interface_id.split("/").at(-1)}</h4>
    <p className="intel-muted">Routes: {displayLabel(item.routes_status)} · Security rules: {displayLabel(item.rules_status)}</p>
    {item.findings.length > 0 && <ul>{item.findings.map((finding, index) => <li key={`${finding.code}-${index}`}>
      <SeverityBadge value={finding.severity} /> <strong>{finding.title}</strong> — {finding.detail}</li>)}</ul>}
    {item.routes.length > 0 && <div className="design-table"><table className="table" aria-label="Effective routes">
      <thead><tr><th scope="col">Source</th><th scope="col">State</th><th scope="col">Prefixes</th>
        <th scope="col">Next hop</th></tr></thead>
      <tbody>{item.routes.map((route, index) => <tr key={index}>
        <td>{route.source}</td><td>{route.state}</td><td>{route.address_prefixes.join(", ")}</td>
        <td>{route.next_hop_type}{route.next_hop_addresses.length ? ` (${route.next_hop_addresses.join(", ")})` : ""}</td>
      </tr>)}</tbody>
    </table></div>}
    {item.security_rules.map((group, index) => <details key={index}>
      <summary>Effective rules from {group.nsg || "NSG"} ({displayLabel(group.association)}, {group.rules.length})</summary>
      <div className="design-table"><table className="table" aria-label={`Effective rules ${group.nsg || index}`}>
        <thead><tr><th scope="col">Priority</th><th scope="col">Name</th><th scope="col">Direction</th>
          <th scope="col">Access</th><th scope="col">Source</th><th scope="col">Ports</th></tr></thead>
        <tbody>{group.rules.map((rule, position) => <tr key={position}>
          <td>{rule.priority}</td><td>{rule.name}</td><td>{rule.direction}</td><td>{rule.access}</td>
          <td>{rule.source}</td><td>{rule.destination_ports}</td></tr>)}</tbody>
      </table></div>
    </details>)}
  </div>;
}

export function RouteAnalysis({ subscription, canEdit }) {
  const exposure = useLoad(() => getNetworkExposure(subscription), [subscription]);
  const inventory = useLoad(() => getAzureInventory(subscription), [subscription]);
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const findings = (exposure.data?.findings || []).filter((item) => ROUTE_CODES.has(item.code));
  const targets = useMemo(() => (inventory.data?.resources || [])
    .filter((item) => PATH_TYPES.has(String(item.type || "").toLowerCase()))
    .sort((left, right) => String(left.name).localeCompare(String(right.name))), [inventory.data]);

  async function check(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await checkEffectiveConnectivity(subscription, selected));
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <>
    <section className="card account-form">
      <h2>Configured routes and access rules</h2>
      <p className="intel-muted">Configured intent from saved Azure configuration. It does not prove reachability.</p>
      <Feedback error={exposure.error} loading={exposure.loading && !exposure.data} />
      {exposure.data && (findings.length ? <div className="design-table"><table className="table" aria-label="Route and access findings">
        <thead><tr><th scope="col">Severity</th><th scope="col">Finding</th><th scope="col">Resource</th></tr></thead>
        <tbody>{findings.map((item) => <tr key={item.id}>
          <td><SeverityBadge value={item.severity} /></td>
          <td>{item.title}<div className="intel-muted">{item.detail}</div></td>
          <td title={item.resource_id}>{item.resource_name}</td>
        </tr>)}</tbody>
      </table></div> : <p>No route or access-rule issues in the collected configuration.</p>)}
    </section>
    <section className="card account-form">
      <h2>Effective routes and security rules</h2>
      <p className="intel-muted">Azure computes the routes and NSG rules it actually applies to a network interface.
        This is read-only and needs effective-route and effective-NSG read permission (for example Network Contributor).
        Results are not stored.</p>
      <Feedback error={inventory.error || error} loading={inventory.loading && !inventory.data} />
      {canEdit ? <form className="intel-filters" onSubmit={check}>
        <label>Network interface or VM<select value={selected} required onChange={(event) => setSelected(event.target.value)}>
          <option value="">Select a resource</option>
          {targets.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.type.split("/").at(-1)}</option>)}
        </select></label>
        <div className="actions"><button type="submit" disabled={busy || !selected}>
          {busy ? "Checking…" : "Check effective routes and rules"}</button></div>
      </form> : <p>Editors and administrators can run the effective connectivity check.</p>}
      {result && <>
        <p role="status"><span className={`status-badge ${result.status === "synced" ? "good" : "warn"}`}>
          {displayLabel(result.status)}</span> Verified by Azure for the selected interface. Lines and rules still do not
          prove that traffic is flowing.</p>
        {result.interfaces.map((item) => <EffectiveInterface key={item.interface_id} item={item} />)}
        {!result.interfaces.length && <p>Azure did not return effective connectivity for this resource.</p>}
        <ul className="intel-muted">{result.limitations.map((line) => <li key={line}>{line}</li>)}</ul>
      </>}
    </section>
  </>;
}

function Timeline({ rows }) {
  if (!rows?.length) return null;
  const max = Math.max(...rows.map((row) => row.requests), 1);
  const width = 100 / rows.length;
  return <figure className="intel-timeline-chart">
    <svg viewBox="0 0 100 40" preserveAspectRatio="none" role="img" aria-label="Traffic over time">
      {rows.map((row, index) => {
        const height = (row.requests / max) * 38;
        const denied = (row.denied / max) * 38;
        return <g key={row.key}>
          <rect x={index * width + width * 0.1} y={40 - height} width={width * 0.8} height={height} className="intel-bar" />
          {denied > 0 && <rect x={index * width + width * 0.1} y={40 - denied} width={width * 0.8} height={denied} className="intel-bar-denied" />}
        </g>;
      })}
    </svg>
    <figcaption>{snapshotTime(rows[0].key)} – {snapshotTime(rows.at(-1).key)} · peak {NUMBER.format(max)} per interval
      · denied shown in red</figcaption>
  </figure>;
}

function RowsTable({ title, rows, label, onSelect, showClassification }) {
  if (!rows?.length) return null;
  return <div className="account-form">
    <h3>{title}</h3>
    <div className="design-table"><table className="table" aria-label={title}>
      <thead><tr><th scope="col">{label}</th><th scope="col">Events</th><th scope="col">Bytes in / out</th>
        <th scope="col">Denied</th><th scope="col">5xx</th><th scope="col">401/403</th>
        {showClassification && <th scope="col">Classification</th>}</tr></thead>
      <tbody>{rows.map((row) => <tr key={row.key}>
        <td>{onSelect ? <button type="button" className="dismiss" onClick={() => onSelect(row.key)}>{row.key}</button> : row.key}
          {row.scope === "private" && <span className="intel-muted"> (private)</span>}</td>
        <td>{NUMBER.format(row.requests)}</td>
        <td>{formatBytes(row.bytes_in)} / {formatBytes(row.bytes_out)}</td>
        <td>{NUMBER.format(row.denied)}</td><td>{NUMBER.format(row.errors)}</td><td>{NUMBER.format(row.auth_failures)}</td>
        {showClassification && <td>{row.classification ? `${displayLabel(row.classification)} (reviewed)` : displayLabel(row.auto_classification)}
          {row.indicators?.length > 0 && <div className="intel-muted">{row.indicators.map(displayLabel).join(", ")}</div>}</td>}
      </tr>)}</tbody>
    </table></div>
  </div>;
}

export function TrafficResult({ result, onSelectIp }) {
  const current = result.current || {};
  const previous = result.previous || {};
  const unit = result.source === "flow_logs" ? "Flow records" : "Requests";
  return <div className="account-form">
    <p role="status">Query result: {displayLabel(result.status)}{result.ip ? ` · filtered to ${result.ip}` : ""}</p>
    <div className="intel-chip-row">{result.visibility.map((item) => <span key={item} className="intel-badge">{VISIBILITY[item] || displayLabel(item)}</span>)}</div>
    {result.current && <div className="platform-grid">
      <article className="platform-card"><h3>{unit} (current)</h3><div className="platform-value">{NUMBER.format(current.requests)}</div>
        <p>Previous window {NUMBER.format(previous.requests || 0)}</p></article>
      <article className="platform-card"><h3>Inbound bytes</h3><div className="platform-value">{formatBytes(current.bytes_in)}</div></article>
      <article className="platform-card"><h3>Outbound bytes</h3><div className="platform-value">{formatBytes(current.bytes_out)}</div></article>
      <article className="platform-card"><h3>Denied</h3><div className="platform-value">{NUMBER.format(current.denied)}</div>
        <p>Allowed {NUMBER.format(Math.max(0, current.requests - current.denied))}</p></article>
      <article className="platform-card"><h3>Server errors</h3><div className="platform-value">{NUMBER.format(current.errors)}</div></article>
    </div>}
    <Timeline rows={result.timeline} />
    {result.anomalies.length > 0 && <div className="intel-recommendation">
      <h3>Traffic anomalies</h3>
      <ul>{result.anomalies.map((item) => <li key={item.kind}><strong>{item.title}</strong> — {displayLabel(item.classification)},
        {" "}{displayLabel(item.confidence)} confidence. {item.detail}</li>)}</ul>
      <p className="intel-muted">An unusual spike is not automatically classified as a DDoS attack. Correlate with WAF, firewall,
        application errors and Dedicated Core security evidence before containment.</p>
    </div>}
    {result.alerts && Object.keys(result.alerts).length > 0 &&
      <p className="intel-muted">Alerts: {result.alerts.created || 0} created, {result.alerts.updated || 0} updated, {result.alerts.resolved || 0} resolved.</p>}
    <RowsTable title="Top source IPs" rows={result.sources} label="Source IP" onSelect={onSelectIp} showClassification />
    <RowsTable title="Top destinations" rows={result.destinations} label="Destination" />
    <RowsTable title="Ports and protocols" rows={result.ports} label="Protocol / port" />
    <RowsTable title="Top request paths (query strings removed)" rows={result.paths} label="Path" />
    <RowsTable title="Error status codes" rows={result.statuses} label="HTTP status" />
    {result.limitations?.length > 0 && <details><summary>Telemetry requirements and limits</summary>
      <ul>{result.limitations.map((item) => <li key={item}>{item}</li>)}</ul></details>}
  </div>;
}

function useTrafficResources(subscription) {
  const inventory = useLoad(() => getAzureInventory(subscription), [subscription]);
  const resources = useMemo(() => (inventory.data?.resources || []).filter((item) => {
    const type = String(item.type || "").toLowerCase();
    return type === WORKSPACE || Object.values(SOURCES).some((source) => source.types.includes(type));
  }).sort((left, right) => left.name.localeCompare(right.name)), [inventory.data]);
  return { inventory, resources };
}

export function TrafficAnalysis({ subscription, canQuery, onSelectIp }) {
  const { inventory, resources } = useTrafficResources(subscription);
  const [form, setForm] = useState({ source: "app_gateway", resource_id: "", range: "1h", ip: "" });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const eligible = resources.filter((item) => {
    const type = String(item.type || "").toLowerCase();
    return type === WORKSPACE || SOURCES[form.source].types.includes(type);
  });

  async function run(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      setResult(await queryNetworkTraffic(subscription, { ...form, ip: form.ip.trim() || null }));
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="card account-form">
    <h2>Traffic analysis</h2>
    <p>Summaries are aggregated inside Log Analytics; raw network logs are not copied into MonitorAI. Azure Monitor aggregate
      network metrics do not identify source IPs, so IP-level analysis requires one of these log sources.</p>
    {inventory.error && <p className="error">{inventory.error}</p>}
    {canQuery ? <form onSubmit={run}>
      <fieldset disabled={busy} className="intel-form-grid">
        <label>Log source<select value={form.source} onChange={(event) => setForm({ ...form, source: event.target.value, resource_id: "" })}>
          {Object.entries(SOURCES).map(([key, value]) => <option key={key} value={key}>{value.label}</option>)}
        </select></label>
        <label>Resource or Log Analytics workspace<select value={form.resource_id} required
          onChange={(event) => setForm({ ...form, resource_id: event.target.value })}>
          <option value="">Select</option>
          {eligible.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.type}</option>)}
        </select></label>
        <label>Time range<select value={form.range} onChange={(event) => setForm({ ...form, range: event.target.value })}>
          {RANGES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>
        <label>Filter by IP (optional)<input value={form.ip} maxLength={45} placeholder="203.0.113.10"
          onChange={(event) => setForm({ ...form, ip: event.target.value })} /></label>
        <div><button type="submit">{busy ? "Querying Log Analytics…" : "Analyze traffic"}</button></div>
      </fieldset>
    </form> : <p>Editors can run traffic queries. Viewers can review IP intelligence and alerts.</p>}
    {!eligible.length && !inventory.loading && <p className="intel-muted">No inventory resource supports this log source.
      Select a Log Analytics workspace that receives the logs, or refresh Azure Inventory.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {result && <TrafficResult result={result} onSelectIp={onSelectIp} />}
  </section>;
}

function IpDetail({ subscription, ip, canEdit }) {
  const detail = useLoad(() => getObservedIp(subscription, ip), [subscription, ip]);
  const [classification, setClassification] = useState("");
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("");
  const [activity, setActivity] = useState(null);
  const [busy, setBusy] = useState(false);
  const record = detail.data;

  async function classify(event) {
    event.preventDefault();
    setMessage("");
    try {
      const saved = await classifyObservedIp(subscription, ip, { classification, note });
      detail.setData({ ...record, ...saved });
      setMessage("Classification saved with its evidence note.");
    } catch (failure) {
      if (failure.name !== "AbortError") setMessage(failure.message);
    }
  }

  async function loadActivity() {
    setBusy(true);
    setMessage("");
    try {
      setActivity(await queryNetworkTraffic(subscription, {
        resource_id: record.last_resource_id, source: record.last_source, range: "24h", ip,
      }));
    } catch (failure) {
      if (failure.name !== "AbortError") setMessage(failure.message);
    } finally {
      setBusy(false);
    }
  }

  if (detail.loading && !record) return <p role="status">Loading IP details…</p>;
  if (detail.error) return <p className="error" role="alert">{detail.error}</p>;
  if (!record) return null;
  return <div className="account-form intel-detail">
    <h3>IP investigation: {record.ip}</h3>
    <dl className="design-meta">
      <div><dt>Scope</dt><dd>{displayLabel(record.scope)}</dd></div>
      <div><dt>First observed</dt><dd>{snapshotTime(record.first_seen_at)}</dd></div>
      <div><dt>Last observed</dt><dd>{snapshotTime(record.last_seen_at)}</dd></div>
      <div><dt>Events (last window)</dt><dd>{NUMBER.format(record.requests)}</dd></div>
      <div><dt>Traffic volume</dt><dd>{formatBytes(record.bytes_total)}</dd></div>
      <div><dt>Denied</dt><dd>{NUMBER.format(record.denied)}</dd></div>
      <div><dt>Authentication failures</dt><dd>{NUMBER.format(record.auth_failures)}</dd></div>
      <div><dt>Distinct paths</dt><dd>{record.distinct_paths}</dd></div>
      <div><dt>Associated resource</dt><dd title={record.last_resource_id || ""}>{record.last_resource_id?.split("/").at(-1) || "—"}</dd></div>
      <div><dt>Log source</dt><dd>{displayLabel(record.last_source)}</dd></div>
      <div><dt>Automatic classification</dt><dd>{displayLabel(record.auto_classification)}</dd></div>
      <div><dt>Reviewed classification</dt><dd>{record.classification ? displayLabel(record.classification) : "Not reviewed"}</dd></div>
    </dl>
    {record.indicators?.length > 0 && <p><strong>Indicators:</strong> {record.indicators.map(displayLabel).join(", ")}</p>}
    {record.classification_note && <p><strong>Review evidence:</strong> {record.classification_note} ({snapshotTime(record.classified_at)})</p>}
    <h4>Recommended response</h4>
    <ol>{record.recommended_response.map((step) => <li key={step}>{step}</li>)}</ol>
    <p className="intel-muted">IPs are never blocked automatically. Related identity evidence is available in the Identity & email signals tab.</p>
    {record.alerts.length > 0 && <><h4>Related alerts</h4>
      <ul>{record.alerts.map((alert) => <li key={alert.id}><SeverityBadge value={alert.severity} /> {alert.title} · {displayLabel(alert.status)}</li>)}</ul></>}
    {canEdit && record.last_resource_id && <div className="actions">
      <button type="button" disabled={busy} onClick={loadActivity}>{busy ? "Querying…" : "Load 24-hour activity for this IP"}</button>
    </div>}
    {activity && <TrafficResult result={activity} />}
    {canEdit && <form onSubmit={classify}>
      <fieldset className="intel-form-grid">
        <label>Classification<select value={classification} required onChange={(event) => setClassification(event.target.value)}>
          <option value="">Select</option>
          {IP_CLASSES.map((value) => <option key={value} value={value}>{displayLabel(value)}</option>)}
        </select></label>
        <label className="intel-wide">Evidence and source of this classification<textarea required minLength={3} maxLength={2000}
          rows={2} value={note} onChange={(event) => setNote(event.target.value)} /></label>
        <div><button type="submit">Save classification</button></div>
      </fieldset>
      {classification === "confirmed_malicious" && <p className="intel-muted">Confirm malice only with corroborating evidence
        (for example provider threat intelligence or a confirmed incident), not on volume or geography alone.</p>}
    </form>}
    {message && <p role="status">{message}</p>}
  </div>;
}

export function IpIntelligence({ subscription, canEdit, selectedIp, onSelectIp }) {
  const [filter, setFilter] = useState({ classification: "", search: "" });
  const ips = useLoad(() => listObservedIps(subscription, filter), [subscription, filter.classification, filter.search]);
  return <section className="card account-form">
    <h2>IP intelligence</h2>
    <p>IPs are recorded from traffic analysis queries. Unreviewed records expire after 7 days of inactivity; reviewed
      classifications are retained with their evidence. Records are visible only within this client.</p>
    <div className="intel-filters">
      <label>Classification<select value={filter.classification} onChange={(event) => setFilter({ ...filter, classification: event.target.value })}>
        <option value="">All</option>
        {IP_CLASSES.filter((value) => value !== "unknown").map((value) => <option key={value} value={value}>{displayLabel(value)}</option>)}
      </select></label>
      <label>IP starts with<input value={filter.search} maxLength={45} onChange={(event) => setFilter({ ...filter, search: event.target.value })} /></label>
    </div>
    <Feedback error={ips.error} loading={ips.loading && !ips.data} />
    {ips.data && (ips.data.ips.length ? <div className="design-table"><table className="table" aria-label="Observed IPs">
      <thead><tr><th scope="col">IP</th><th scope="col">Classification</th><th scope="col">Events</th><th scope="col">Denied</th>
        <th scope="col">Auth failures</th><th scope="col">Last seen</th><th scope="col">Source</th></tr></thead>
      <tbody>{ips.data.ips.map((row) => <tr key={row.ip} className={selectedIp === row.ip ? "intel-selected" : ""}>
        <td><button type="button" className="dismiss" onClick={() => onSelectIp(row.ip)}>{row.ip}</button></td>
        <td>{row.classification ? `${displayLabel(row.classification)} (reviewed)` : displayLabel(row.auto_classification)}</td>
        <td>{NUMBER.format(row.requests)}</td><td>{NUMBER.format(row.denied)}</td><td>{NUMBER.format(row.auth_failures)}</td>
        <td>{snapshotTime(row.last_seen_at)}</td><td>{displayLabel(row.last_source)}</td>
      </tr>)}</tbody>
    </table></div> : <p>No IPs recorded yet. Run a traffic analysis query or configure scheduled traffic sources.</p>)}
    {selectedIp && <IpDetail key={selectedIp} subscription={subscription} ip={selectedIp} canEdit={canEdit} />}
  </section>;
}

export function IdentitySignals({ subscription }) {
  const [days, setDays] = useState("7");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    setBusy(true);
    setError("");
    try {
      setData(await getIdentitySignals(subscription, days));
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="card account-form">
    <h2>Identity & email security signals</h2>
    <p>Read-only Microsoft Entra ID Protection and Microsoft 365 Defender signals, correlated with observed network IPs.
      Microsoft-reported detections are labeled as provider evidence. MonitorAI never declares an account compromised
      on its own; identity threat handling stays with Dedicated Core.</p>
    <div className="intel-filters">
      <label>Look back<select value={days} onChange={(event) => setDays(event.target.value)}>
        <option value="1">1 day</option><option value="7">7 days</option><option value="30">30 days</option>
      </select></label>
      <div className="actions"><button type="button" disabled={busy} onClick={load}>{busy ? "Loading from Microsoft Graph…" : "Load signals"}</button></div>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {data && <>
      <p role="status">Status: {displayLabel(data.status)} · retrieved {snapshotTime(data.retrieved_at)}</p>
      <ul>{Object.entries(data.feeds).map(([feed, status]) => <li key={feed}>{displayLabel(feed)}: {displayLabel(status)}</li>)}</ul>
      {data.missing_permissions.length > 0 && <p className="error">Missing Graph permissions: {data.missing_permissions.join(", ")}</p>}
      <h3>MonitorAI correlation indicators ({data.indicators.length})</h3>
      {data.indicators.length ? <ul>{data.indicators.map((item, index) => <li key={`${item.kind}-${index}`}>
        <strong>{displayLabel(item.kind)}</strong>: {item.detail}</li>)}</ul> : <p>No correlated indicators.</p>}
      <h3>Risky users ({data.risky_users.length})</h3>
      {data.risky_users.length > 0 && <div className="design-table"><table className="table" aria-label="Risky users">
        <thead><tr><th scope="col">User</th><th scope="col">Risk</th><th scope="col">State</th><th scope="col">Assessment</th>
          <th scope="col">Correlation</th><th scope="col">Source</th></tr></thead>
        <tbody>{data.risky_users.map((user) => <tr key={user.user}>
          <td>{user.user}</td><td>{displayLabel(user.risk_level)}</td><td>{displayLabel(user.risk_state)}</td>
          <td>{user.assessment}</td><td>{user.correlation.join("; ") || "—"}</td><td>{user.source}</td>
        </tr>)}</tbody>
      </table></div>}
      <h3>Risky sign-ins ({data.risk_detections.length})</h3>
      {data.risk_detections.length > 0 && <div className="design-table"><table className="table" aria-label="Risk detections">
        <thead><tr><th scope="col">Detected</th><th scope="col">User</th><th scope="col">Type</th><th scope="col">Risk</th>
          <th scope="col">IP / location</th><th scope="col">Seen in traffic</th></tr></thead>
        <tbody>{data.risk_detections.map((item, index) => <tr key={`${item.user}-${item.detected_at}-${index}`}>
          <td>{snapshotTime(item.detected_at)}</td><td>{item.user}</td><td>{displayLabel(item.risk_event_type)}</td>
          <td>{displayLabel(item.risk_level)}</td><td>{item.ip || "—"}{item.location ? ` · ${item.location}` : ""}</td>
          <td>{item.observed_in_traffic ? displayLabel(item.observed_in_traffic) : "No"}</td>
        </tr>)}</tbody>
      </table></div>}
      <h3>Microsoft security alerts ({data.security_alerts.length})</h3>
      {data.security_alerts.length > 0 && <div className="design-table"><table className="table" aria-label="Microsoft security alerts">
        <thead><tr><th scope="col">Created</th><th scope="col">Alert</th><th scope="col">Type</th><th scope="col">Severity</th>
          <th scope="col">Users / mailboxes</th><th scope="col">Source</th></tr></thead>
        <tbody>{data.security_alerts.map((item) => <tr key={item.id}>
          <td>{snapshotTime(item.created_at)}</td><td>{item.title}<div className="intel-muted">{displayLabel(item.status)}</div></td>
          <td>{displayLabel(item.signal_type)}</td><td><SeverityBadge value={item.severity} /></td>
          <td>{[...item.users, ...item.mailboxes].join(", ") || "—"}{item.ips.length ? ` · IPs ${item.ips.join(", ")}` : ""}</td>
          <td>{item.service_source}</td>
        </tr>)}</tbody>
      </table></div>}
      <h3>Response recommendations</h3>
      <ol>{data.response_steps.map((step) => <li key={step}>{step}</li>)}</ol>
      <details><summary>Limitations</summary><ul>{data.limitations.map((item) => <li key={item}>{item}</li>)}</ul></details>
    </>}
  </section>;
}

import { useEffect, useMemo, useRef, useState } from "react";
import {
  acknowledgeAzureHealthAlert,
  createAzureHealthIncident,
  getAzureMonitoring,
  getAzureMonitoringSchedule,
  refreshAzureMonitoring,
  updateAzureMonitoringSchedule,
} from "../services/api";
import AzureSnapshotWorkspace, { displayLabel, snapshotTime } from "./AzureSnapshotWorkspace";
import AzureDiagnostics from "./AzureDiagnostics";
import AzureHealthIncidents from "./AzureHealthIncidents";
import AzureMetricThreshold from "./AzureMetricThreshold";
import {
  CapacityRisk, CorrelatedAlerts, MonitoringAlerts, MonitoringConfiguration, MonitoringOverview, UnusedResources,
} from "./MonitoringIntelligence";
import WorkspaceTabs from "./WorkspaceTabs";

const MONITORING_TABS = [
  ["health", "Resource health & performance"],
  ["overview", "Overview"],
  ["alerts", "Monitoring alerts"],
  ["risk", "Capacity & predictive risk"],
  ["unused", "Unused / Idle Resources"],
  ["config", "Configuration & collection health"],
];

const NUMBER_FORMAT = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 });

function formatMetric(value, unit) {
  return [NUMBER_FORMAT.format(value), unit].filter(Boolean).join(" ");
}

function MetricSeries({ metric }) {
  const points = (metric.points || [])
    .filter((point) => Number.isFinite(point.value) && point.timestamp && Number.isFinite(Date.parse(point.timestamp)))
    .map((point) => ({ ...point, time: Date.parse(point.timestamp) }))
    .sort((left, right) => left.time - right.time);
  const first = points[0];
  const latest = points.at(-1);
  const values = points.map(({ value }) => value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const line = points.map(({ time, value }) => [
    2 + ((time - first.time) / (latest.time - first.time || 1)) * 96,
    max === min ? 25 : 47 - ((value - min) / (max - min)) * 44,
  ].join(",")).join(" ");

  return <details className="metric-series">
    <summary><strong>{metric.name}</strong><span>{latest ? formatMetric(latest.value, metric.unit) : "No data"}</span></summary>
    {metric.aggregation && <p>Aggregation {displayLabel(metric.aggregation)}</p>}
    {metric.analysis && <dl className="design-meta">
      <div><dt>Trend</dt><dd>{displayLabel(metric.analysis.direction)}</dd></div>
      <div><dt>Evidence freshness</dt><dd>{displayLabel(metric.analysis.freshness)}</dd></div>
      <div><dt>Samples</dt><dd>{metric.analysis.sample_count}</dd></div>
      <div><dt>Minimum</dt><dd>{formatMetric(metric.analysis.minimum, metric.unit)}</dd></div>
      <div><dt>Average</dt><dd>{formatMetric(metric.analysis.average, metric.unit)}</dd></div>
      <div><dt>Maximum</dt><dd>{formatMetric(metric.analysis.maximum, metric.unit)}</dd></div>
    </dl>}
    {metric.analysis?.anomaly && <p className="error">Anomaly detected from the preceding saved samples.</p>}
    {metric.recommendation && <p><strong>Recommended review:</strong> {metric.recommendation}</p>}
    {latest && <>
      <p>Latest sample {snapshotTime(latest.timestamp)}</p>
      {points.length > 1 && <svg className="monitoring-trend" viewBox="0 0 100 50" preserveAspectRatio="none" aria-hidden="true">
        <polyline points={line} />
      </svg>}
      <div className="design-table">
        <table className="table">
          <thead><tr><th scope="col">Sample time</th><th scope="col">Value</th></tr></thead>
          <tbody>{points.slice(-12).reverse().map((point, index) => <tr key={`${point.timestamp}-${index}`}>
            <td>{snapshotTime(point.timestamp)}</td>
            <td>{formatMetric(point.value, metric.unit)}</td>
          </tr>)}</tbody>
        </table>
      </div>
      {points.length > 12 && <p>Showing the 12 most recent samples in the table.</p>}
    </>}
  </details>;
}

function HealthTriage({ snapshot, resources, subscription, canAcknowledge, onSelect, onAcknowledge, onOpenIncident }) {
  const [pending, setPending] = useState(null);
  const [error, setError] = useState("");

  async function saveEvidence(evidenceId, save, onSave) {
    setPending(evidenceId);
    setError("");
    try {
      const saved = await save(subscription, evidenceId);
      onSave(saved);
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setPending(null);
    }
  }
  const confirmed = resources.filter((resource) => resource.health_status === "synced" &&
    ["available", "degraded", "unavailable"].includes(resource.health));
  const findings = confirmed.filter((resource) => resource.health !== "available");
  const retained = snapshot.status !== "synced" && Boolean(snapshot.last_success_at);

  return <section className="card account-form">
    <h2>Resource health triage</h2>
    {retained
      ? <p>Retained evidence from {snapshotTime(snapshot.last_success_at)}. The latest collection did not complete.</p>
      : snapshot.status === "partial_failure"
        ? <p>Incomplete evidence from the collection attempted at {snapshotTime(snapshot.last_attempt_at)}.</p>
        : snapshot.status === "synced" && <p>Snapshot collected {snapshotTime(snapshot.last_success_at)}.</p>}
    {resources.length > 0 && <p>Azure Resource Health confirmed the state of {confirmed.length} of {resources.length} sampled resources.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {findings.length > 0 && !snapshot.last_success_at &&
      <p>A complete saved collection is required to acknowledge these findings.</p>}
    {findings.length > 0 ? <div className="design-table">
      <table className="table" aria-label="Confirmed Azure resource health issues">
        <thead><tr><th scope="col">Resource</th><th scope="col">Reported health</th><th scope="col">Location</th><th scope="col">Acknowledgement</th></tr></thead>
        <tbody>{findings.map((resource) => <tr key={resource.id}>
          <td><button type="button" className="dismiss" onClick={() => onSelect(resource.id)}>
            Review {resource.name || resource.id}
          </button></td>
          <td>{displayLabel(resource.health)}</td>
          <td>{resource.location || "Unknown"}</td>
          <td>{resource.health_alert?.acknowledged_at
            ? <>
              <span>Acknowledged {snapshotTime(resource.health_alert.acknowledged_at)}</span>
              {canAcknowledge && <div><button type="button" disabled={pending !== null}
                aria-label={`Create or open incident for ${resource.name || resource.id}`}
                onClick={() => saveEvidence(resource.health_alert.evidence_id, createAzureHealthIncident, onOpenIncident)}>
                {pending === resource.health_alert.evidence_id ? "Saving..." : "Create or open incident"}
              </button></div>}
            </>
            : resource.health_alert && canAcknowledge
              ? <button type="button" disabled={pending !== null}
                  aria-label={`Acknowledge ${resource.name || resource.id}`}
                  onClick={() => saveEvidence(resource.health_alert.evidence_id, acknowledgeAzureHealthAlert, onAcknowledge)}>
                  {pending === resource.health_alert.evidence_id ? "Saving…" : "Acknowledge"}
                </button>
              : resource.health_alert ? "Pending acknowledgement" : "Unavailable"}</td>
        </tr>)}</tbody>
      </table>
    </div> : <p>{confirmed.length ? "No degraded or unavailable resources in the confirmed evidence."
      : "No confirmed resource health evidence is available."}</p>}
  </section>;
}

function MonitoringResources({ snapshot, subscription, canAcknowledge, onAcknowledge }) {
  const [filter, setFilter] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [showIncidents, setShowIncidents] = useState(false);
  const [openedIncident, setOpenedIncident] = useState(null);
  const [incidentRevision, setIncidentRevision] = useState(0);
  const detailsHeading = useRef(null);
  const resources = snapshot.resources || [];
  const query = filter.trim().toLowerCase();
  const matching = useMemo(() => resources.filter((resource) => !query ||
    [resource.name, resource.type, resource.location, resource.health].some((value) =>
      value?.toLowerCase().includes(query))), [query, resources]);
  const selected = matching.find(({ id }) => id === selectedId) || matching[0];

  return <>
    <HealthTriage snapshot={snapshot} resources={resources} subscription={subscription}
      canAcknowledge={canAcknowledge} onAcknowledge={onAcknowledge} onOpenIncident={(incident) => {
      setOpenedIncident(incident);
      setShowIncidents(true);
      setIncidentRevision((version) => version + 1);
    }} onSelect={(id) => {
      setFilter("");
      setSelectedId(id);
      detailsHeading.current?.focus();
    }} />
    <section className="card account-form">
      <h2>Health incidents</h2>
      <div><button type="button" aria-expanded={showIncidents} onClick={() => setShowIncidents((visible) => !visible)}>
        {showIncidents ? "Hide health incidents" : "Show health incidents"}
      </button></div>
      {incidentRevision > 0 && <p key={incidentRevision} role="status">Incident recorded for the acknowledged evidence.</p>}
      {showIncidents && <AzureHealthIncidents key={incidentRevision} subscription={subscription}
        canEdit={canAcknowledge} initialIncident={openedIncident} />}
    </section>
    <section className="card account-form">
      <h2 ref={detailsHeading} tabIndex={-1}>Resource health and metrics ({resources.length})</h2>
      {snapshot.limitations?.length > 0 && <ul>{snapshot.limitations.map((item) => <li key={item}>{item}</li>)}</ul>}
      {resources.length > 0 && <label>Filter monitored resources<input value={filter}
        onChange={(event) => setFilter(event.target.value)} placeholder="Name, resource type, location, or health" /></label>}
      {matching.length > 0 && <label>Resource<select value={selected.id} onChange={(event) => setSelectedId(event.target.value)}>
        {matching.map((resource) => <option key={resource.id} value={resource.id}>{resource.name} · {displayLabel(resource.health)}</option>)}
      </select></label>}
      {selected ? <div className="account-form">
        <h3>{selected.name}</h3>
        <dl className="design-meta">
          <div><dt>Resource type</dt><dd>{selected.type || "Unknown"}</dd></div>
          <div><dt>Location</dt><dd>{selected.location || "Unknown"}</dd></div>
          <div><dt>Azure Resource Health</dt><dd>{displayLabel(selected.health)}</dd></div>
          {selected.health_status && <div><dt>Health collection</dt><dd>{displayLabel(selected.health_status)}</dd></div>}
          {selected.metrics_status && <div><dt>Metrics collection</dt><dd>{displayLabel(selected.metrics_status)}</dd></div>}
        </dl>
        {selected.missing_metrics?.length > 0 && <>
          <h4>Metrics without samples in the saved collection</h4>
          <ul>{selected.missing_metrics.map(({ name, aggregation }) =>
            <li key={`${name}-${aggregation}`}>{name} ({displayLabel(aggregation)})</li>
          )}</ul>
        </>}
        {selected.metrics?.length ? <div className="account-form" key={selected.id}>{selected.metrics.map((metric) =>
          <MetricSeries key={`${metric.name}-${metric.aggregation || ""}`} metric={metric} />)}</div>
          : <p>No confirmed metrics were returned for this resource. Metrics collection state: {displayLabel(selected.metrics_status)}.</p>}
      </div> : <p>{resources.length ? "No resources match the filter." : "No monitoring data has been collected."}</p>}
    </section>
  </>;
}

function MonitoringSchedule({ subscription }) {
  const [schedule, setSchedule] = useState(null);
  const [enabled, setEnabled] = useState(false);
  const [includeSecurity, setIncludeSecurity] = useState(false);
  const [interval, setInterval] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [feedback, setFeedback] = useState("");

  useEffect(() => {
    let active = true;
    getAzureMonitoringSchedule(subscription).then((data) => {
      if (!active) return;
      setSchedule(data);
      setEnabled(data.enabled);
      setIncludeSecurity(data.include_security ?? false);
      setInterval(String(data.interval_minutes));
    }).catch((failure) => {
      if (active && failure.name !== "AbortError") setError(failure.message);
    });
    return () => { active = false; };
  }, [subscription]);

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setFeedback("");
    try {
      const data = await updateAzureMonitoringSchedule(subscription, {
        enabled, interval_minutes: Number(interval), include_security: includeSecurity,
      });
      setSchedule(data);
      setEnabled(data.enabled);
      setIncludeSecurity(data.include_security ?? false);
      setInterval(String(data.interval_minutes));
      setFeedback("Schedule saved.");
    } catch (failure) {
      if (failure.name !== "AbortError") setError(failure.message);
    } finally {
      setBusy(false);
    }
  }

  return <section className="card account-form">
    <h2>Collection schedule</h2>
    <p>Collect monitoring and network snapshots for this subscription from the latest complete Azure inventory.</p>
    {error && <div className="error" role="alert">{error}</div>}
    {feedback && <p role="status">{feedback}</p>}
    {!schedule && !error && <p role="status">Loading schedule…</p>}
    {schedule && <form onSubmit={save}>
      <fieldset disabled={busy}>
        <label className="observability-checkbox"><input type="checkbox" checked={enabled}
          onChange={(event) => setEnabled(event.target.checked)} /> Enable scheduled collection</label>
        <label className="observability-checkbox"><input type="checkbox" checked={includeSecurity}
          onChange={(event) => setIncludeSecurity(event.target.checked)} /> Include security posture and threats</label>
        <label>Interval (minutes)<input type="number" min={5} max={1440} step={1} value={interval} required
          onChange={(event) => setInterval(event.target.value)} /></label>
        {schedule.enabled && <p>Next scheduled collection {snapshotTime(schedule.next_run_at)}</p>}
        <div><button type="submit">{busy ? "Saving…" : "Save schedule"}</button></div>
      </fieldset>
    </form>}
  </section>;
}

export default function AzureMonitoringWorkspace({ canRefresh, canManageSchedule }) {
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [tab, setTab] = useState("health");

  return <AzureSnapshotWorkspace title="Infrastructure Monitoring"
    description="Proactive monitoring of Azure health, performance, capacity, alerts and idle resources for the selected subscription."
    canRefresh={canRefresh} loadSnapshot={getAzureMonitoring} refreshSnapshot={refreshAzureMonitoring}>
    {(snapshot, subscription, setSnapshot) => <>
      <WorkspaceTabs tabs={MONITORING_TABS} active={tab} onChange={setTab} label="Infrastructure Monitoring sections" />
      {tab === "overview" && <MonitoringOverview key={subscription} subscription={subscription} canEdit={canRefresh} />}
      {tab === "alerts" && <>
        <MonitoringAlerts key={subscription} subscription={subscription} canEdit={canRefresh} />
        <CorrelatedAlerts key={`correlations-${subscription}`} subscription={subscription} canEdit={canRefresh} />
      </>}
      {tab === "risk" && <CapacityRisk key={subscription} subscription={subscription} canEdit={canRefresh} />}
      {tab === "unused" && <UnusedResources key={subscription} subscription={subscription} canEdit={canRefresh} />}
      {tab === "config" && <MonitoringConfiguration key={subscription} subscription={subscription} canManage={canManageSchedule} />}
      {tab === "health" && <>
      <div className="panel-grid">
        {canManageSchedule && <MonitoringSchedule subscription={subscription} />}
        <AzureMetricThreshold subscription={subscription} canManage={canManageSchedule} />
      </div>
      {snapshot && <MonitoringResources snapshot={snapshot} subscription={subscription} canAcknowledge={canRefresh}
        onAcknowledge={(saved) => setSnapshot((current) => current && ({
          ...current,
          resources: current.resources.map((resource) => resource.health_alert?.evidence_id === saved.evidence_id
            ? { ...resource, health_alert: saved } : resource),
        }))} />}
      {canRefresh && <>
        <div className="actions">
          <button type="button" aria-expanded={showDiagnostics}
            onClick={() => setShowDiagnostics((visible) => !visible)}>
            {showDiagnostics ? "Hide advanced diagnostics" : "Open advanced diagnostics"}
          </button>
        </div>
        {showDiagnostics && <AzureDiagnostics subscription={subscription} />}
      </>}
      </>}
    </>}
  </AzureSnapshotWorkspace>;
}

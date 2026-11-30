import { useMemo, useState } from "react";
import { Background, Controls, MarkerType, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { getAzureMonitoring, getAzureNetwork, getNetworkExposure, refreshAzureNetwork } from "../services/api";
import AzureSnapshotWorkspace, { displayLabel } from "./AzureSnapshotWorkspace";
import WorkspaceTabs from "./WorkspaceTabs";
import { useLoad } from "./MonitoringIntelligence";
import { IdentitySignals, IpIntelligence, NetworkExposure, RouteAnalysis, TrafficAnalysis } from "./NetworkIntelligence";

const NETWORK_TABS = [
  ["inventory", "Inventory & topology"],
  ["exposure", "Exposure"],
  ["routes", "Routes & connectivity"],
  ["traffic", "Traffic analysis"],
  ["ips", "IP intelligence"],
  ["identity", "Identity & email signals"],
];

const MAX_TOPOLOGY_NEIGHBORS = 16;
const PAGE_SIZE = 20;

function resourceName(id, resourcesById) {
  return resourcesById.get(id)?.name || String(id).split("/").filter(Boolean).at(-1) || "Unknown resource";
}

function RelatedTopology({ selected, links, resourcesById }) {
  const { nodes, edges, omitted } = useMemo(() => {
    const neighborIds = [...new Set(links.map((link) => link.source === selected.id ? link.target : link.source))]
      .filter((id) => id !== selected.id);
    const visible = neighborIds.slice(0, MAX_TOPOLOGY_NEIGHBORS);
    const nodeIds = new Set([selected.id, ...visible]);
    const nodes = [
      { id: selected.id, position: { x: 270, y: Math.max(0, (Math.ceil(visible.length / 2) - 1) * 50) },
        data: { label: selected.name }, className: "observability-selected-node" },
      ...visible.map((id, index) => ({
        id, position: { x: index % 2 === 0 ? 0 : 540, y: Math.floor(index / 2) * 100 },
        data: { label: resourceName(id, resourcesById) },
      })),
    ];
    const edges = links.filter(({ source, target }) => nodeIds.has(source) && nodeIds.has(target))
      .map(({ source, target, kind }, index) => ({
        id: `${source}-${target}-${kind}-${index}`, source, target,
        markerEnd: { type: MarkerType.ArrowClosed },
      }));
    return { nodes, edges, omitted: neighborIds.length - visible.length };
  }, [links, resourcesById, selected]);

  if (!links.length) return <p>No configuration links were returned for this resource.</p>;
  return <>
    <div className="observability-topology" aria-label={`Configuration topology for ${selected.name}`}>
      <ReactFlow key={selected.id} nodes={nodes} edges={edges} fitView
        nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} deleteKeyCode={null}>
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
    {omitted > 0 && <p>{omitted} additional related resources are listed in the relationship table.</p>}
  </>;
}

function NetworkLinks({ links, resourcesById }) {
  const [page, setPage] = useState(0);
  if (!links.length) return null;
  const pages = Math.ceil(links.length / PAGE_SIZE);
  const current = Math.min(page, pages - 1);
  return <div className="account-form">
    <h3>Configuration relationships ({links.length})</h3>
    <div className="design-table"><table className="table">
      <thead><tr><th scope="col">Source</th><th scope="col">Relationship</th><th scope="col">Target</th></tr></thead>
      <tbody>{links.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE).map((link, index) => (
        <tr key={`${link.source}-${link.target}-${link.kind}-${index}`}>
          <td title={link.source}>{resourceName(link.source, resourcesById)}</td>
          <td>{displayLabel(link.kind)}</td>
          <td title={link.target}>{resourceName(link.target, resourcesById)}</td>
        </tr>
      ))}</tbody>
    </table></div>
    {pages > 1 && <div className="actions">
      <button disabled={current === 0} onClick={() => setPage(current - 1)}>Previous</button>
      <span aria-live="polite">Page {current + 1} of {pages}</span>
      <button disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>Next</button>
    </div>}
  </div>;
}

function configurationValue(value) {
  if (value === null || value === undefined) return "Unknown";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function NetworkPosture({ resources, links }) {
  const detailed = resources.filter((resource) => !resource.properties?.topology_context);
  const protectedIds = new Set(links.filter(({ kind }) => kind === "protected_by").map(({ source }) => source));
  const subnets = detailed.filter(({ type }) => type?.toLowerCase() === "microsoft.network/virtualnetworks/subnets");
  const publicAddresses = detailed.filter(({ type, properties }) =>
    type?.toLowerCase() === "microsoft.network/publicipaddresses" && properties?.assigned_addresses?.length).length;
  const internetRules = detailed.reduce((total, resource) =>
    total + Number(resource.properties?.internet_inbound_allow_rules || 0), 0);
  const routes = detailed.reduce((total, resource) => total + (resource.properties?.routes?.length || 0), 0);
  const cards = [
    ["Detailed resources", detailed.length],
    ["Assigned public IPs", publicAddresses],
    ["Internet inbound allow rules", internetRules],
    ["Subnets without observed NSG link", subnets.filter(({ id }) => !protectedIds.has(id)).length],
    ["Private Link targets", links.filter(({ kind }) => kind === "private_link_to").length],
    ["Configured routes", routes],
    ["Private DNS VNet links", links.filter(({ kind }) => kind === "dns_zone_link").length],
  ];
  return <section className="card account-form">
    <h2>Network posture from collected configuration</h2>
    <p><strong>Connectivity is not validated.</strong> These counts describe saved Azure configuration, not effective reachability or traffic flow.</p>
    <div className="platform-grid">{cards.map(([label, value]) => <article className="platform-card" key={label}>
      <h3>{label}</h3><div className="platform-value">{value}</div>
    </article>)}</div>
  </section>;
}

const MAX_SUBSCRIPTION_NODES = 150;
const PUBLIC_IP_TYPE = "microsoft.network/publicipaddresses";
const UNHEALTHY_STATES = new Set(["degraded", "unavailable"]);
// Column order for the layered layout: VNet → subnet → NIC → VM tiers first, then edge services.
const TIER_ORDER = [
  "microsoft.network/virtualnetworks",
  "microsoft.network/virtualnetworks/subnets",
  "microsoft.network/networksecuritygroups",
  "microsoft.network/routetables",
  "microsoft.network/networkinterfaces",
  "microsoft.compute/virtualmachines",
  "microsoft.network/loadbalancers",
  "microsoft.network/applicationgateways",
  PUBLIC_IP_TYPE,
];
const COLUMN_WIDTH = 240;
const ROW_HEIGHT = 72;
const HIGHLIGHTS = [
  ["public", "Public-facing"],
  ["unhealthy", "Unhealthy (degraded or unavailable)"],
  ["finding", "Security or exposure finding"],
];

const lower = (value) => String(value || "").toLowerCase();

function optional(loader) {
  // Highlights are best effort: a missing or failing response only disables that highlight.
  return () => Promise.resolve().then(loader).then((data) => data || null);
}

function publicFacingIds(resources, links) {
  const ids = new Set();
  const isPublicIp = (id, resourcesById) => lower(resourcesById.get(id)?.type) === PUBLIC_IP_TYPE;
  const resourcesById = new Map(resources.map((resource) => [resource.id, resource]));
  resources.forEach(({ id, type, properties }) => {
    if (lower(type) === PUBLIC_IP_TYPE && properties?.assigned_addresses?.length) ids.add(lower(id));
  });
  links.forEach(({ source, target, kind }) => {
    if (kind === "uses_public_ip") {
      if (!isPublicIp(source, resourcesById)) ids.add(lower(source));
    } else if (kind === "attached_to" && isPublicIp(source, resourcesById)) {
      if (!isPublicIp(target, resourcesById)) ids.add(lower(target));
    }
  });
  return ids;
}

function tierIndex(type) {
  const index = TIER_ORDER.indexOf(lower(type));
  return index === -1 ? TIER_ORDER.length : index;
}

function layeredLayout(resources) {
  const columns = new Map();
  [...resources].sort((a, b) => tierIndex(a.type) - tierIndex(b.type) ||
    lower(a.type).localeCompare(lower(b.type)) || lower(a.name).localeCompare(lower(b.name)))
    .forEach((resource) => {
      const key = lower(resource.type) || "unknown";
      if (!columns.has(key)) columns.set(key, []);
      columns.get(key).push(resource);
    });
  const positions = new Map();
  [...columns.values()].forEach((column, columnIndex) => column.forEach((resource, rowIndex) =>
    positions.set(resource.id, { x: columnIndex * COLUMN_WIDTH, y: rowIndex * ROW_HEIGHT })));
  return positions;
}

function SubscriptionTopology({ snapshot, subscription, selectedId, onSelect }) {
  const resources = snapshot.resources;
  const links = snapshot.links || [];
  const monitoring = useLoad(optional(() => getAzureMonitoring(subscription)), [subscription]);
  const exposure = useLoad(optional(() => getNetworkExposure(subscription)), [subscription]);
  const [search, setSearch] = useState("");
  const [type, setType] = useState("");
  const [environment, setEnvironment] = useState("");
  const [highlightedOnly, setHighlightedOnly] = useState(false);
  const [hoveredEdge, setHoveredEdge] = useState("");

  const types = useMemo(() => [...new Set(resources.map((resource) => resource.type).filter(Boolean))]
    .sort((a, b) => a.localeCompare(b)), [resources]);
  const environments = useMemo(() => [...new Set(resources
    .map((resource) => resource.properties?.tags?.environment).filter(Boolean).map(String))]
    .sort((a, b) => a.localeCompare(b)), [resources]);

  const highlights = useMemo(() => {
    const unhealthy = new Set((monitoring.data?.resources || [])
      .filter((resource) => UNHEALTHY_STATES.has(lower(resource.health))).map((resource) => lower(resource.id)));
    const finding = new Set((exposure.data?.findings || []).map((item) => lower(item.resource_id)).filter(Boolean));
    return { public: publicFacingIds(resources, links), unhealthy, finding };
  }, [exposure.data, links, monitoring.data, resources]);

  const classesFor = (id) => HIGHLIGHTS.map(([key]) => key).filter((key) => highlights[key].has(lower(id)));
  const counts = HIGHLIGHTS.map(([key]) => resources.filter(({ id }) => highlights[key].has(lower(id))).length);

  const query = search.trim().toLowerCase();
  const candidates = resources.filter((resource) =>
    (!query || lower(resource.name).includes(query)) &&
    (!type || resource.type === type) &&
    (!environment || String(resource.properties?.tags?.environment ?? "") === environment) &&
    (!highlightedOnly || classesFor(resource.id).length > 0));
  const ranked = candidates
    .map((resource, index) => ({ resource, index, highlighted: classesFor(resource.id).length > 0 }))
    .sort((a, b) => Number(b.highlighted) - Number(a.highlighted) || a.index - b.index);
  const visible = ranked.slice(0, MAX_SUBSCRIPTION_NODES).map(({ resource }) => resource);
  const omitted = candidates.length - visible.length;
  const positions = layeredLayout(visible);
  const visibleIds = new Set(visible.map(({ id }) => id));

  const nodes = visible.map((resource) => ({
    id: resource.id,
    position: positions.get(resource.id),
    data: { label: resourceName(resource.id, new Map([[resource.id, resource]])) },
    ariaLabel: `${resource.name} · ${resource.type || "Unknown type"}`,
    className: ["topology-node", ...classesFor(resource.id), resource.id === selectedId ? "selected-node" : ""]
      .filter(Boolean).join(" "),
  }));
  const edges = links.filter(({ source, target }) => visibleIds.has(source) && visibleIds.has(target))
    .map(({ source, target, kind }, index) => {
      const id = `${source}-${target}-${kind}-${index}`;
      return {
        id, source, target, ariaLabel: displayLabel(kind),
        label: hoveredEdge === id ? displayLabel(kind) : undefined,
        markerEnd: { type: MarkerType.ArrowClosed },
      };
    });

  return <section className="card account-form">
    <h2>Subscription network topology</h2>
    <p className="intel-muted">Lines show configured relationships, not observed traffic.</p>
    <div className="intel-filters toolbar-row">
      <label>Search topology<input value={search} onChange={(event) => setSearch(event.target.value)}
        placeholder="Resource name" /></label>
      <label>Resource type<select value={type} onChange={(event) => setType(event.target.value)}>
        <option value="">All types</option>
        {types.map((value) => <option key={value} value={value}>{value}</option>)}
      </select></label>
      {environments.length > 0 && <label>Environment<select value={environment}
        onChange={(event) => setEnvironment(event.target.value)}>
        <option value="">All environments</option>
        {environments.map((value) => <option key={value} value={value}>{value}</option>)}
      </select></label>}
      <label className="topology-toggle"><input type="checkbox" checked={highlightedOnly}
        onChange={(event) => setHighlightedOnly(event.target.checked)} />Show only highlighted</label>
    </div>
    <ul className="topology-legend" aria-label="Topology highlights">
      {HIGHLIGHTS.map(([key, label], index) => <li key={key}>
        <i className={`topology-swatch ${key}`} aria-hidden="true" />{label}: <strong>{counts[index]}</strong>
      </li>)}
    </ul>
    {monitoring.error && <p className="notice">Health highlight unavailable: monitoring data could not be loaded.</p>}
    {exposure.error && <p className="notice">Finding highlight unavailable: exposure findings could not be loaded.</p>}
    <p aria-live="polite">Showing {visible.length} of {candidates.length} matching resources
      {omitted > 0 ? ` (${omitted} omitted; refine the filters to see them)` : ""}.</p>
    {visible.length > 0 ? <div className="topology-canvas" aria-label="Subscription network topology graph">
      <ReactFlow id="subscription-topology" nodes={nodes} edges={edges} fitView minZoom={0.1}
        nodesDraggable={false} nodesConnectable={false} elementsSelectable deleteKeyCode={null}
        onNodeClick={(_event, node) => onSelect(node.id)}
        onEdgeMouseEnter={(_event, edge) => setHoveredEdge(edge.id)}
        onEdgeMouseLeave={() => setHoveredEdge("")}>
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div> : <p>No resources match the topology filters.</p>}
  </section>;
}

function NetworkInventory({ snapshot, subscription }) {
  const [filter, setFilter] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const selectFromTopology = (id) => {
    const resource = snapshot.resources.find((item) => item.id === id);
    const query = filter.trim().toLowerCase();
    if (query && resource && ![resource.name, resource.type, resource.location]
      .some((value) => value?.toLowerCase().includes(query))) setFilter("");
    setSelectedId(id);
  };
  return <>
    <SubscriptionTopology snapshot={snapshot} subscription={subscription} selectedId={selectedId}
      onSelect={selectFromTopology} />
    <NetworkResources snapshot={snapshot} filter={filter} setFilter={setFilter}
      selectedId={selectedId} setSelectedId={setSelectedId} />
  </>;
}

function NetworkResources({ snapshot, filter, setFilter, selectedId, setSelectedId }) {
  const resources = snapshot.resources;
  const query = filter.trim().toLowerCase();
  const resourcesById = useMemo(() => new Map(resources.map((resource) => [resource.id, resource])), [resources]);
  const matching = useMemo(() => resources.filter((resource) => !query ||
    [resource.name, resource.type, resource.location].some((value) => value?.toLowerCase().includes(query))), [query, resources]);
  const selected = matching.find(({ id }) => id === selectedId) || matching[0];
  const links = useMemo(() => selected
    ? snapshot.links.filter(({ source, target }) => source === selected.id || target === selected.id)
    : [], [snapshot.links, selected]);
  const properties = Object.entries(selected?.properties || {});

  return <section className="card account-form">
    <h2>Network resources ({resources.length})</h2>
    {snapshot.limitations?.length > 0 && <>
      <h3>Collection limits</h3>
      <ul>{snapshot.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
    </>}
    {resources.length > 0 && <label>Filter network resources<input value={filter}
      onChange={(event) => setFilter(event.target.value)} placeholder="Name, resource type, or location" /></label>}
    {matching.length > 0 && <label>Resource<select value={selected.id} onChange={(event) => setSelectedId(event.target.value)}>
      {matching.map((resource) => <option key={resource.id} value={resource.id}>{resource.name} · {resource.type}{resource.properties?.topology_context ? " · inventory context" : ""}</option>)}
    </select></label>}
    {selected ? <div className="account-form">
      <h3>{selected.name}</h3>
      <dl className="design-meta">
        <div><dt>Resource type</dt><dd>{selected.type || "Unknown"}</dd></div>
        <div><dt>Location</dt><dd>{selected.location || "Unknown"}</dd></div>
        <div><dt>Evidence</dt><dd>{selected.properties?.topology_context ? "Saved inventory reference" : "Azure configuration detail"}</dd></div>
      </dl>
      <details className="network-properties">
        <summary>Azure configuration</summary>
        {properties.length ? <dl>
          {properties.map(([name, value]) => <div key={name}>
            <dt>{displayLabel(name.replace(/([a-z])([A-Z])/g, "$1 $2"))}</dt>
            <dd>{value && typeof value === "object" ? <pre>{JSON.stringify(value, null, 2)}</pre> : configurationValue(value)}</dd>
          </div>)}
        </dl> : <p>No configuration details were returned.</p>}
      </details>
      <RelatedTopology selected={selected} links={links} resourcesById={resourcesById} />
      <NetworkLinks key={selected.id} links={links} resourcesById={resourcesById} />
    </div> : <p>{resources.length ? "No resources match the filter." : "No network resources have been collected."}</p>}
  </section>;
}

export default function AzureNetworkWorkspace({ canRefresh }) {
  const [tab, setTab] = useState("inventory");
  const [selectedIp, setSelectedIp] = useState("");
  const openIp = (ip) => {
    setSelectedIp(ip);
    setTab("ips");
  };
  return <AzureSnapshotWorkspace title="Network Intelligence"
    description="Network inventory, topology, exposure, traffic, IP intelligence and identity signals for the selected subscription."
    canRefresh={canRefresh} loadSnapshot={getAzureNetwork} refreshSnapshot={refreshAzureNetwork}>
    {(snapshot, subscription) => <>
      <WorkspaceTabs tabs={NETWORK_TABS} active={tab} onChange={setTab} label="Network Intelligence sections" />
      {tab === "inventory" && snapshot && <>
        <NetworkPosture resources={snapshot.resources || []} links={snapshot.links || []} />
        <NetworkInventory key={subscription} snapshot={snapshot} subscription={subscription} />
      </>}
      {tab === "exposure" && <NetworkExposure key={subscription} subscription={subscription} />}
      {tab === "routes" && <RouteAnalysis key={subscription} subscription={subscription} canEdit={canRefresh} />}
      {tab === "traffic" && <TrafficAnalysis key={subscription} subscription={subscription} canQuery={canRefresh}
        onSelectIp={openIp} />}
      {tab === "ips" && <IpIntelligence key={subscription} subscription={subscription} canEdit={canRefresh}
        selectedIp={selectedIp} onSelectIp={setSelectedIp} />}
      {tab === "identity" && <IdentitySignals key={subscription} subscription={subscription} />}
    </>}
  </AzureSnapshotWorkspace>;
}

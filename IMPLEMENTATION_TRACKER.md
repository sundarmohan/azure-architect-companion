# MonitorAI V2.2 Implementation Tracker

Updated: 2026-11-30

This tracker reconciles `PROJECT_REQUIREMENTS.md` and the engine specifications with the consolidated MonitorAI V2.2 implementation. Deployment and EC2 configuration remain unchanged.

| Requirement | Classification | Status | Existing / implementation evidence | Test status | Outstanding work |
|---|---|---|---|---|---|
| Authentication, RBAC, client isolation and audit | REUSE / ADAPT | Partially Implemented | `backend/app/domains/access/`; `backend/app/api/router.py` | Existing backend coverage; not run locally | Add bounded login/request rate limiting and project-level permissions. |
| Azure connection and shared inventory | REUSE | Existing | `backend/app/domains/access/azure.py`; `backend/app/domains/access/inventory.py` | Existing backend coverage; not run locally | Continue permission/freshness validation. Do not activate the legacy unscoped settings router. |
| AD-012 Azure discovery | ADAPT | In Progress | `backend/app/domains/architecture/routes.py`; migration `0037_arch_discovery` | Focused tests updated; not run locally | Move collection to bounded background execution. |
| AD-013 asynchronous discovery | MISSING / foundation added | In Progress | Durable job status and history are now persisted | Schema/source checks only | Add queued worker execution, progress, cancellation and retry scheduling. |
| AD-014 discovery snapshots | MISSING | In Progress | `AzureDiscoverySnapshot` and discovered resource records added | Focused tests updated; not run locally | Add retention/archive handling and snapshot comparison. |
| AD-016 selective resource import | MISSING | In Progress | Preview and explicit selective import APIs and Designer controls added | Focused backend tests updated; frontend test pending | Add frontend automated coverage and relationship-selection details. |
| AD-023–025 revisions | REUSE / ADAPT | Partially Implemented | `backend/app/domains/architecture/lifecycle.py` | Existing coverage | Add formal approval records, review comments and rejection/request-changes. |
| AD-028–029 comparison/drift | ADAPT | Partially Implemented | `frontend/src/workspaces/DesignInventoryComparison.jsx` | Existing frontend coverage | Persist comparisons, accepted differences and selected snapshot history. |
| Infrastructure monitoring Phases A–B (MONITORNETWORK.md) | REUSE / ADAPT | Implemented – CI-tested; not yet deployed, not verified against live Azure or in a browser | See "Infrastructure Monitoring & Network Intelligence" below | CI: `test_monitoring_intelligence.py`, `test_monitoring_alert_lifecycle.py`, API block in `test_azure_observations.py`, `MonitoringIntelligence.test.jsx` | Notifications channel, central archival service, Phase E. |
| Network intelligence Phases C–D (MONITORNETWORK.md) | MISSING / ADAPT | Implemented – unit-tested in CI; API endpoints for traffic, IPs and identity have no automated test; not deployed | See "Infrastructure Monitoring & Network Intelligence" below | CI: `test_monitoring_intelligence.py`; `NetworkIntelligence.test.jsx` | Effective routes/NSG (Network Watcher) and mailbox-rule evidence. |
| Cybersecurity assessment/evidence | REUSE / ADAPT | Partially Implemented | Azure security posture, incidents and assessment domains | Existing coverage | Threat correlation, retention, notification controls and evidence redaction. |
| Ethical Hacker authorization | ADAPT | Partially Implemented | `backend/app/domains/assessments/` | Existing coverage | Structured approval lifecycle, scope/targets/exclusions, production approval and audit history. No active testing without explicit scope approval. |
| Cost Management | DO NOT DUPLICATE | Existing | `backend/app/domains/cost/` | Existing coverage | Reuse from other engines. |
| AWS and GCP | DEFER | Not Started | Provider-independent seams only | Not applicable | Begin only after Azure acceptance and manual validation. |

## Current development slice

Discovery results are now separated from architecture definitions. A discovery request creates durable evidence and a preview; it does not alter the design. Users must explicitly select and import resources. This closes the immediate conflict with the Architecture Designer requirements while retaining the current Azure inventory and connection services.

Tests are not run locally. They run in GitHub Actions (`.github/workflows/docker-deploy.yml`) against PostgreSQL 16, which runs the full backend suite, the frontend suite and build, and the Alembic chain check. Latest green run: `46429186104` on `08c1b36`. It passed the backend suite (including the new DB-backed alert lifecycle and concurrency tests), the frontend tests and build, the Alembic round trip 0036 → 0039 → 0036 → 0039, and the deploy script syntax and shellcheck. Alembic has a single head, `0039_monitoring_intel`. Production remains at `0036_azure_collection_state` on release `dc3d1cc`. See `deploy/PRODUCTION_DATABASE_MIGRATION.md`.

## Infrastructure Monitoring & Network Intelligence (MONITORNETWORK.md)

All collection is read-only. Detection runs after every manual or scheduled collection
(`intelligence_routes.evaluate_subscription`) in an isolated DB session, and publishes to one shared
alert lifecycle (`monitoring_intel_alerts` + `monitoring_alert_events`, migration `0039_monitoring_intel`).

| Capability | Classification | Status | Implementation | Verification |
|---|---|---|---|---|
| Azure resource discovery and inventory | REUSE | Existing | `access/inventory.py` (now keeps bounded resource tags for environment, criticality and DR detection) | Existing coverage (CI) |
| Resource Health and platform metrics | REUSE / ADAPT | Implemented (not live-verified) | `telemetry.py`: per-type profiles extended for VM disk/availability, App Service 4xx/latency, SQL DTU/log IO/connections, PostgreSQL/MySQL flexible servers, Container Apps, Load Balancer; 429 handled with one bounded `Retry-After` retry and a `throttled` state | Unit (CI); 429/throttled path has no automated test; not verified live |
| Per-resource monitoring enable/disable and criticality | MISSING | Implemented (not live-verified) | `monitoring_settings` (excluded and critical resource IDs); exclusions applied to metric and utilization collection | Severity uplift unit-tested; settings API has no automated test |
| Threshold rules (warning/critical, per type or resource, consecutive samples) | ADAPT | Implemented (not live-verified) | `monitoring_threshold_rules`, `engine.evaluate_rules`; defaults from the spec are configurable and can be disabled; the legacy single threshold is still honoured | Unit + API (CI) |
| Sustained breach, dedup, hysteresis, cooldown/reopen, suppression, escalation | MISSING | Implemented (not live-verified) | `alerts.publish_signals` (2 clear evaluations before auto-resolve; reopen within cooldown; partial evidence never auto-resolves), `escalate_unattended` | DB lifecycle test (CI): dedup, hysteresis, reopen, partial evidence, escalation |
| Shared alert lifecycle and history | MISSING | Implemented (not live-verified) | New → Acknowledged → Investigating → Action Required → Resolved → Closed; assignment, notes, suppression, incident link to existing `azure_health_incidents`; full event history | API (CI): create, dedup, detail, cross-client 404, acknowledge, resolve-needs-note |
| Missing telemetry / collection health | ADAPT | Implemented (not live-verified) | `engine.telemetry_coverage`, `collection_signals`; `/azure/monitoring/collection-health` (status, duration, failures 24 h, stale data, throttling, worker stats, DB size, process memory, required permissions) | Unit + API 200 (CI); not verified live |
| Anomaly detection with baseline and confidence | ADAPT | Implemented (not live-verified) | `engine.detect_anomalies` (resource-specific baseline from earlier hourly samples; ≥8 samples; explanation; correlated-metric signal) | Unit (CI) |
| Predictive capacity risk | MISSING | Implemented (not live-verified) | `utilization.py` (90-day daily aggregates, compact 30/60/90 summaries + last 30 daily values) and `engine.forecast` (linear trend, R² confidence, min-history and staleness refusal, assumptions) | Unit + API 200 (CI); needs 7+ days of live data to show predictions |
| Unused / idle resources (30/60/90 days) | ADAPT | Implemented (not live-verified) | `engine.classify_unused` (resource-specific: disks, public IPs, NICs, LB/NAT/App GW, VMs incl. power state, App Service sites/plans, SQL/PG/MySQL, Container Apps, Storage); review status table; actual cost via `AzureCostManagementAdapter.resource_costs` | Unit + API (CI); `resource_costs` (Cost Management) not tested against Azure |
| Network exposure findings | MISSING | Implemented (not live-verified) | `engine.exposure_findings` (sensitive Internet-inbound NSG ports, subnets without NSG, default outbound, unattached/attached public IPs, WAF off/detection, firewall threat intel, HTTP allowed, Internet default route, peering not connected) | Unit + API 200 (CI) |
| Traffic analysis and traffic anomalies | MISSING | Implemented (not live-verified) | `traffic.py`: KQL aggregation in Log Analytics for App Gateway, WAF, Azure Firewall, App Service, VNet/NSG flow logs; visibility level per source; spike/outbound/error/denied detection; never auto-labelled DDoS; scheduled sources (max 5) | Unit (CI: KQL shape, analysis); query endpoint and Log Analytics call untested; needs diagnostic settings in Azure |
| IP intelligence | MISSING | Implemented (not live-verified) | `monitoring_ip_records`; automatic Normal/Unusual/Suspicious only; manual classification requires an evidence note; unreviewed IPs expire after 7 days | Unit classification (CI); `/network/ips*` endpoints untested |
| Identity and email signals | MISSING | Implemented, read-only (not live-verified) | `identity_signals.py`: Graph riskyUsers, riskDetections, security alerts_v2; correlation with observed IPs; provider evidence labelled; not stored | Unit correlation (CI); Graph endpoint untested; needs Graph app permissions |
| Recommendations with Azure Portal guidance | ADAPT | Implemented (not live-verified) | `engine.recommendation` per category, attached to every alert and finding | Unit (CI) |
| Notifications (email/webhook) | MISSING | Not started | No existing MonitorAI notification infrastructure to reuse; suppression windows are stored for when a channel exists | Not applicable |
| Central retention and archival engine | MISSING (platform) | Not started | No shared archival service exists; alerts and history are therefore not deleted (spec forbids deletion without archive) | Not applicable |
| Effective routes / effective NSG / connectivity checks | DEFER | Not started | Requires Network Watcher actions (POST); kept out to stay read-only | Not applicable |
| Controlled response actions (Phase E) | DEFER | Not started | Spec: separate, approved capability after the detection foundation is verified | Not applicable |
| AWS / GCP adapters | DEFER | Not started | Engine is provider-independent; adapters not yet written | Not applicable |

### Required Azure permissions
- Reader and Monitoring Reader on each subscription.
- Log Analytics Reader on workspaces receiving App Gateway, WAF, Firewall, App Service or flow logs.
- Cost Management Reader for unused-resource cost and savings.
- Microsoft Graph application permissions (admin consent): IdentityRiskyUser.Read.All, IdentityRiskEvent.Read.All, SecurityAlert.Read.All.

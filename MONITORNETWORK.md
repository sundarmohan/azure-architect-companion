# Infrastructure Monitoring & Network Intelligence Engine
## Dedicated MonitorAI Module – Proactive Monitoring, Predictive Analytics and Network Intelligence

## Module Overview

The Infrastructure Monitoring & Network Intelligence Engine is a dedicated module within MonitorAI responsible for continuously monitoring cloud infrastructure, identifying operational risks, analyzing network activity, detecting abnormal resource behaviour, predicting potential failures, and providing actionable recommendations before services are affected.

This module must extend the existing Infrastructure Monitoring and Network workspaces. It must not be developed as an entirely separate monitoring product or duplicate existing Azure integrations.

The module should evolve MonitorAI from a basic infrastructure monitoring dashboard into a proactive infrastructure intelligence platform.

The system must not simply collect and display metrics. It must understand resource behaviour, maintain historical utilization summaries, establish normal operating baselines, detect unusual activity, identify resources approaching failure, and notify administrators before the situation becomes critical.

The module must provide the following capabilities:

- Infrastructure monitoring.
- Resource health and availability monitoring.
- Performance and capacity monitoring.
- Proactive threshold-based alerting.
- Anomaly detection.
- Predictive resource risk analysis.
- Unused and underutilized resource identification.
- Azure network inventory and topology.
- Network traffic intelligence.
- Source IP and destination analysis.
- Suspicious network activity detection.
- Network exposure and access-control analysis.
- Integration with identity and email security signals.
- Actionable recommendations.
- Controlled infrastructure response actions.
- Integration with the Dedicated Core security and incident management capabilities.

The initial implementation must prioritize Azure. The architecture must support AWS and GCP through provider-specific adapters without requiring a redesign.

---

# Architecture and Module Boundaries

## Module Architecture

The module must have a user-facing workspace and a set of lightweight backend engines.

### User-facing workspace

The Infrastructure Monitoring workspace must contain:

- Overview Dashboard.
- Resource Health.
- Performance Monitoring.
- Capacity Monitoring.
- Predictive Risk.
- Unused Resources.
- Network Intelligence.
- Network Topology.
- Traffic Analysis.
- IP Intelligence.
- Monitoring Alerts.
- Recommendations.
- Monitoring History.
- Collection Health and Configuration.

The interface must provide a unified view across subscriptions and environments, subject to the user's permissions.

### Backend engines

The backend should consist of the following logical services:

- Infrastructure Inventory Engine.
- Resource Health Engine.
- Metrics Collection Engine.
- Performance Analysis Engine.
- Capacity Analysis Engine.
- Threshold Evaluation Engine.
- Anomaly Detection Engine.
- Predictive Risk Engine.
- Unused Resource Detection Engine.
- Network Intelligence Engine.
- Network Traffic Analysis Engine.
- IP Intelligence Engine.
- Alert Evaluation and Dispatch Integration.
- Recommendation Engine.
- Monitoring Data Retention Integration.

These should be logical services within the existing backend architecture, not necessarily separate microservices or containers.

Do not introduce additional independently deployed services unless there is a demonstrated scaling or isolation requirement.

## Integration with Existing MonitorAI Modules

The following responsibilities must remain separate.

### Architecture Designer

Architecture Designer is responsible for:

- Infrastructure architecture design.
- Resource relationships and dependencies.
- Architecture validation.
- Terraform generation.
- Ansible configuration export.
- Architecture cost estimation.
- Architecture revision and approval.

Infrastructure Monitoring may display the health of resources that are linked to an architecture design, but it must not duplicate the architecture design workspace.

### Dedicated Core

Dedicated Core is responsible for:

- Cloud security posture management.
- Security configuration assessment.
- Threat detection.
- Security risk correlation.
- Security incident investigation.
- Security response guidance.
- Security remediation tracking.

Infrastructure Monitoring must provide operational and network signals to Dedicated Core.

Examples:

- Sudden network traffic increase.
- Unusual inbound connections.
- Resource health degradation.
- Suspicious source IP activity.
- Abnormal outbound traffic.
- Repeated application errors.

Dedicated Core should correlate these signals with security alerts, identity activity and other security evidence when investigating a potential attack.

### Ethical Hacking Engine

Ethical Hacking Engine is responsible for:

- Authorized security assessment records.
- Authorization and scope.
- Approved targets and exclusions.
- Sanitized findings imports.
- Assessment reports.
- Remediation tracking.
- Human-led retesting.

Infrastructure Monitoring must not initiate penetration tests or vulnerability scans.

Where useful, monitoring findings may be referenced in an assessment, but the two modules must retain separate responsibilities.

### Shared Alert and Incident Management

MonitorAI must have a shared alert and incident management capability.

Infrastructure Monitoring is responsible for detecting and producing operational alerts.

Dedicated Core is responsible for security threat assessment, security risk correlation and incident response guidance.

The shared alert and incident functionality should provide:

- Alert lifecycle.
- Assignment.
- Acknowledgement.
- Escalation.
- Incident correlation.
- Evidence timeline.
- Notifications.
- Resolution and closure.
- Audit history.

Do not create separate competing alert and incident databases for each module.

---

# Infrastructure Monitoring Engine

## Infrastructure Resource Discovery

The system must discover and maintain an inventory of resources in connected cloud environments.

### Azure resource discovery

Support discovery of:

- Virtual Machines.
- Virtual Machine Scale Sets.
- Managed Disks.
- Storage Accounts.
- App Services.
- App Service Plans.
- Azure Container Apps.
- Container Registries.
- Azure SQL Databases.
- SQL Servers.
- Azure Database services supported by the existing connector.
- Virtual Networks.
- Subnets.
- Network Security Groups.
- Route Tables.
- Public IP Addresses.
- Private Endpoints.
- Azure Firewall.
- Application Gateway.
- Load Balancers.
- NAT Gateways.
- VPN Gateways.
- Key Vault.
- Log Analytics Workspaces.
- Azure Monitor resources.
- Other supported resource types.

### Resource inventory requirements

Each resource record should contain:

- Resource ID.
- Resource name.
- Resource type.
- Cloud provider.
- Subscription or account.
- Resource group or equivalent.
- Region.
- Environment.
- Resource tags.
- Resource creation time, where available.
- Resource state.
- Resource health.
- Monitoring support status.
- Metric collection status.
- Last successful collection time.
- Last inventory synchronization time.

### Dynamic resource discovery

The resource inventory must not be hardcoded.

- Discover resources through provider APIs and SDKs.
- Use existing cloud connection configurations.
- Support multiple subscriptions.
- Support manual refresh.
- Support scheduled refresh.
- Support incremental inventory updates.
- Handle pagination and API throttling.
- Handle partial discovery failures.
- Record discovery status.
- Identify resources that have been deleted or moved.
- Avoid duplicate resource records.

Cloud discovery must be read-only.

A resource discovered in Azure must not automatically be created, modified or deleted by MonitorAI.

### Existing implementation preservation

Before extending discovery, inspect the existing cloud connector, resource inventory and monitoring services.

Reuse working implementations.

Do not create duplicate Azure resource discovery services or a second resource inventory database.

---

# Resource Health Monitoring

## Resource Health

MonitorAI must continuously evaluate the health status of supported cloud resources using available provider health signals.

The engine should identify:

- Available resources.
- Unavailable resources.
- Degraded resources.
- Resources undergoing maintenance.
- Resources experiencing provider-side health issues.
- Resources with provisioning failures.
- Resources with unexpected state changes.
- Resources with missing or stale monitoring evidence.

### Resource health dashboard

Each resource should display:

- Resource name.
- Resource type.
- Subscription.
- Environment.
- Current health.
- Resource state.
- Last health observation.
- Last metric collection.
- Current alert count.
- Open incidents.
- Recommended action.

### Resource health alerts

Generate alerts when:

- A resource becomes unavailable.
- A resource enters a degraded state.
- A provider reports service health problems.
- A resource experiences repeated failures.
- An important resource stops reporting telemetry.
- A resource changes to an unexpected state.
- A resource remains unhealthy beyond a configured period.

The system must distinguish provider-reported health problems from MonitorAI-detected operational anomalies.

Missing telemetry must not be interpreted as healthy resource status.

---

# Performance Monitoring

## Resource Metrics

The system must monitor available performance metrics for supported resource types.

### Virtual Machine metrics

- CPU utilization.
- Network ingress.
- Network egress.
- Disk read operations.
- Disk write operations.
- Disk read bytes.
- Disk write bytes.
- Disk latency where available.
- Memory utilization where guest telemetry is configured.
- Disk capacity where guest telemetry is configured.
- Availability.
- Heartbeat or agent health where supported.

### App Service metrics

- CPU utilization.
- Memory utilization.
- HTTP requests.
- HTTP response time.
- HTTP 4xx responses.
- HTTP 5xx responses.
- Network bytes in.
- Network bytes out.
- Instance count.
- Availability.
- Restart activity where available.

### Database metrics

- CPU utilization.
- DTU or vCore consumption.
- Data IO.
- Log IO.
- Storage utilization.
- Active connections.
- Failed connections.
- Query performance indicators where available.
- Database availability.
- Connection failures.

### Container metrics

- CPU consumption.
- Memory consumption.
- Replica count.
- Restart count.
- Container health.
- Request count.
- Network traffic.
- Resource limit utilization.
- Application errors.

### Storage metrics

- Used capacity.
- Capacity growth.
- Transactions.
- Ingress.
- Egress.
- Availability.
- Latency where available.
- Error responses.

### Metric collection requirements

- Collect only metrics supported by the resource provider.
- Use the correct provider metric definitions.
- Store metric units and aggregation information.
- Support configurable collection intervals.
- Support per-resource monitoring profiles.
- Avoid repeatedly requesting identical metrics.
- Use incremental collection where supported.
- Handle missing metrics.
- Handle provider API failures.
- Respect provider throttling.
- Record the last successful collection timestamp.

Memory metrics must not be assumed to exist for every Azure resource. Where guest-level telemetry is required, display the required monitoring agent or configuration dependency.

---

# Proactive Alert Engine

The module must move beyond basic threshold monitoring.

It must identify conditions that require attention before the resource fails or the application becomes unavailable.

### Alert detection methods

Support:

- Static threshold detection.
- Dynamic threshold detection.
- Historical baseline comparison.
- Rate-of-change detection.
- Sustained degradation detection.
- Capacity trend detection.
- Resource health event detection.
- Missing telemetry detection.
- Correlated metric detection.
- Predictive risk detection.

Each alert must identify which detection method generated it.

### Configurable thresholds

Users must be able to configure thresholds by:

- Client.
- Subscription.
- Environment.
- Resource type.
- Individual resource.
- Metric.
- Warning level.
- Critical level.
- Evaluation duration.
- Number of consecutive violations.
- Alert suppression period.

Example:

| Metric | Warning | Critical |
|---|---:|---:|
| CPU | 75% | 90% |
| Memory | 80% | 90% |
| Disk capacity | 80% | 90% |
| Database utilization | 75% | 90% |
| Application HTTP 5xx | Configurable | Configurable |

These are initial examples only. Actual defaults must be configurable and appropriate to the resource type and workload.

### Alert evaluation

The system must not generate an alert every time a metric crosses a threshold.

It must support:

- Consecutive evaluation periods.
- Sustained breach detection.
- Hysteresis to avoid repeated alert opening and closing.
- Alert deduplication.
- Cooldown periods.
- Alert suppression.
- Alert acknowledgement.
- Reopening when a condition returns.
- Escalation when an issue remains unresolved.

### Example

If CPU utilization increases to 95% for one short interval and immediately returns to normal, the system should not necessarily generate a Critical alert.

If CPU remains above the critical threshold for the configured evaluation period, generate an alert with the supporting evidence.

---

# Anomaly Detection Engine

The Anomaly Detection Engine must identify behaviour that differs significantly from a resource's normal operating pattern.

It should not rely exclusively on fixed thresholds.

### Supported anomaly patterns

- Sudden CPU increase.
- Sudden memory increase.
- Unexpected network ingress increase.
- Unexpected network egress increase.
- Sudden application request increase.
- Unexpected application error increase.
- Unusual database connection growth.
- Unusual storage transaction growth.
- Unexpected resource restart activity.
- Sudden service availability degradation.
- Unusual resource utilization outside normal operating hours.
- Sudden change in network traffic distribution.

### Baseline creation

The system must create a baseline using available historical evidence.

Baseline considerations:

- Normal average.
- Minimum and maximum values.
- Peak utilization.
- Daily patterns.
- Weekly patterns where sufficient data exists.
- Recent utilization trends.
- Expected operating hours.
- Known maintenance periods.
- Recent deployments or planned changes, if available.

The baseline must be resource-specific where sufficient evidence exists.

New resources without sufficient historical evidence must be marked as having an insufficient baseline.

### Anomaly confidence

Each anomaly must have a confidence classification:

- Low.
- Medium.
- High.

The engine must explain:

- What changed.
- What the normal baseline was.
- How much the current value differs.
- How long the change has continued.
- What evidence supports the detection.

Do not label every unusual metric as a cyberattack.

Operational anomalies must be correlated with security evidence before they are classified as potential security threats.

---

# Predictive Resource Risk Engine

The Predictive Risk Engine must identify resources that may experience operational problems in the near future.

The initial implementation should use lightweight statistical forecasting and trend analysis rather than heavy machine learning models.

### Predictive scenarios

- CPU expected to exceed configured capacity.
- Memory utilization continuously increasing.
- Disk expected to reach capacity.
- Storage Account expected to reach configured limits.
- Database storage expected to reach capacity.
- Database compute utilization approaching its limit.
- Application response time continuously increasing.
- Network throughput approaching available capacity.
- Container memory approaching its limit.
- Resource availability degrading over time.
- Increasing application error rates.

### Prediction horizon

Support configurable prediction windows such as:

- Next 24 hours.
- Next 3 days.
- Next 7 days.
- Next 14 days.
- Next 30 days.

The system must not display predictions for a period where the available historical evidence is insufficient.

### Prediction calculation

Use:

- Recent historical observations.
- Resource-specific baseline.
- Rate of change.
- Historical peaks.
- Capacity limits.
- Known configured thresholds.
- Available seasonal patterns.
- Data quality and freshness.

For simple capacity predictions, use a transparent calculation based on observed growth and remaining capacity.

For example:

If storage utilization is 80%, and the observed growth is 2% per day, the estimated time to 90% utilization is approximately five days, assuming the growth rate remains constant.

The system must display the assumptions behind this estimate.

### Prediction output

Each prediction must contain:

- Resource.
- Metric.
- Current utilization.
- Configured capacity or threshold.
- Historical growth rate.
- Estimated time to threshold.
- Prediction horizon.
- Confidence.
- Data freshness.
- Recommended action.
- Last calculation time.

### Prediction restrictions

- Do not present predictions as guaranteed outcomes.
- Do not predict from missing or stale data.
- Do not use one unusual data point as a reliable long-term trend.
- Recalculate predictions as new observations arrive.
- Display confidence and assumptions.
- Allow administrators to configure minimum historical data requirements.

---

# Unused and Underutilized Resource Intelligence

Create a separate sub-tab named:

**Unused / Idle Resources**

This workspace must identify resources that may be consuming money without meaningful utilization.

### Assessment period

The default unused-resource evaluation period must be 90 days.

The user should be able to view:

- 30-day utilization.
- 60-day utilization.
- 90-day utilization.
- Custom assessment period where supported.

The 90-day view must be the default for identifying long-term unused resources.

### Resource categories

Identify potential unused or underutilized resources such as:

- Virtual Machines with consistently negligible CPU and network activity.
- Unattached Managed Disks.
- Unassociated Public IP Addresses.
- Unused Network Interfaces.
- Idle App Services.
- Underutilized App Service Plans.
- Underutilized databases.
- Idle Container Apps.
- Unused Load Balancers.
- Unused NAT Gateways.
- Unused or inactive network resources.
- Storage resources with low activity, subject to business requirements.
- Other supported resources with meaningful utilization indicators.

### Detection logic

Use appropriate resource-specific evidence.

Examples:

- VM: CPU, network and availability evidence.
- Disk: attachment state and resource relationships.
- Public IP: association state.
- App Service: request count, CPU and network activity.
- Database: compute and connection activity.
- Container App: replica activity, requests and resource consumption.

Do not use one generic metric for all resource types.

### Unused resource record

Display:

- Resource name.
- Resource type.
- Subscription.
- Resource group.
- Region.
- Environment.
- Last observed activity.
- 90-day utilization summary.
- Resource state.
- Cost estimate, if available.
- Potential monthly savings.
- Confidence.
- Detection reason.
- Recommended action.
- Azure Portal link.

### Detection classifications

Support:

- Potentially Unused.
- Underutilized.
- Low Activity.
- Inactive Association.
- Insufficient Data.
- Requires Manual Review.

### Safety requirements

- Do not automatically delete resources.
- Do not automatically stop resources.
- Do not treat missing metrics as zero utilization.
- Do not classify a resource as unused solely because it is not receiving traffic.
- Consider business-critical, disaster recovery, standby and scheduled workloads.
- Require manual validation before any cost-saving action.

### Cost integration

Where Azure Cost Management data is available, display:

- Actual historical cost.
- Estimated monthly cost.
- Potential savings.
- Cost currency.
- Cost observation period.

Cost estimation must use the existing MonitorAI Cost module or its shared cost service.

Do not create a separate cost calculation engine in Infrastructure Monitoring.

Clearly distinguish estimated cost from actual billed cost.

---

# Network Intelligence Engine

## Overview

Network Intelligence must provide a detailed operational and security view of connected cloud network infrastructure.

The objective is to understand:

- What resources are connected.
- How traffic moves between resources.
- Which services are exposed publicly.
- Which IP addresses communicate with the environment.
- Where traffic is increasing.
- Which network paths or security controls may be causing problems.
- Whether network activity differs from normal behaviour.

This module should provide Datadog-like network visibility using available cloud telemetry, without attempting to reproduce a full packet inspection platform inside MonitorAI.

## Network Inventory

Discover and maintain supported network resources.

### Azure network resources

- Virtual Networks.
- Subnets.
- Network Security Groups.
- NSG rules.
- Route Tables.
- User Defined Routes.
- Public IP Addresses.
- Private IP Addresses.
- Network Interfaces.
- Azure Firewall.
- Application Gateway.
- Web Application Firewall.
- Load Balancers.
- NAT Gateways.
- Private Endpoints.
- VPN Gateways.
- ExpressRoute resources.
- Network Watcher.
- DNS resources.
- Other supported network resources.

### Network inventory details

For each resource capture:

- Resource ID.
- Resource name.
- Resource type.
- Subscription.
- Resource group.
- Region.
- Associated network.
- Related resources.
- Configuration summary.
- Resource state.
- Public or private exposure.
- Last synchronization time.

---

# Network Topology and Connectivity Analysis

Provide a visual network topology showing relationships between resources.

### Topology relationships

Display:

- Virtual Network to Subnet.
- Subnet to Network Interface.
- Network Interface to Virtual Machine.
- Subnet to NSG.
- Subnet to Route Table.
- Public IP to associated resource.
- Application Gateway to backend pool.
- Load Balancer to backend resources.
- Firewall to connected network resources.
- Private Endpoint to target service.
- VPN Gateway to connected networks.

### Topology visualization

The interface should allow:

- Zooming.
- Panning.
- Filtering by resource type.
- Filtering by subscription.
- Filtering by environment.
- Searching for resources.
- Selecting a resource to view details.
- Viewing related resources.
- Highlighting public-facing resources.
- Highlighting unhealthy resources.
- Highlighting resources with security findings.

### Network path analysis

Where provider APIs support it, provide effective connectivity and route analysis.

Identify:

- Unexpected public exposure.
- Missing or incorrect routes.
- Potentially overly permissive NSG rules.
- Unexpected inbound access.
- Unusual outbound paths.
- Connectivity failures.
- Network dependencies.

The system must distinguish actual verified connectivity from inferred relationships.

A topology line must not imply that traffic is currently flowing unless supported by traffic evidence.

---

# Network Traffic Intelligence

This capability is a major priority.

The system must provide traffic analysis based on available Azure network, firewall, WAF and application telemetry.

### Traffic metrics

Display:

- Inbound bytes.
- Outbound bytes.
- Inbound requests.
- Outbound requests where available.
- Requests per minute.
- Requests per hour.
- Network throughput.
- Source IP distribution.
- Destination IP distribution.
- Destination port distribution.
- Protocol distribution.
- Allow and deny events.
- Firewall traffic.
- WAF events.
- Application request activity.
- Network error trends.

### Traffic data sources

Use supported data sources such as:

- Azure Network Watcher flow telemetry, including supported flow log capabilities.
- Azure Firewall logs.
- Application Gateway logs.
- WAF logs.
- Azure Front Door logs where configured.
- Azure Monitor metrics.
- Log Analytics.
- Application access logs.
- API gateway or reverse proxy logs.
- Other approved network telemetry integrations.

The implementation must verify the supported telemetry source and configuration for each connected environment.

Do not assume that Azure Monitor aggregate network metrics contain source IP or destination-level attribution.

### Traffic visibility levels

Show the available level of visibility for each resource:

- Aggregate resource metrics only.
- Source and destination IP visibility.
- Port and protocol visibility.
- Firewall allow/deny visibility.
- Application request visibility.
- User or identity attribution.
- Insufficient telemetry.

This prevents the system from claiming that it can identify an IP or user when the connected data source does not provide that information.

### Traffic analysis dashboard

Provide:

- Traffic overview.
- Inbound and outbound traffic charts.
- Top source IPs.
- Top destination IPs.
- Top destinations and ports.
- Traffic by application.
- Traffic by resource.
- Traffic by region, where supported.
- Allowed versus denied traffic.
- Traffic anomaly timeline.
- Related alerts.

Use time-range filters:

- Last 15 minutes.
- Last hour.
- Last 6 hours.
- Last 24 hours.
- Last 7 days.
- Custom range where historical data is available.

Use lightweight aggregation and query-based retrieval. Do not download or store all raw network logs in MonitorAI.

---

# Network Anomaly Detection

The Network Intelligence Engine must identify unusual traffic behaviour.

### Supported scenarios

- Sudden inbound traffic spike.
- Sudden outbound traffic spike.
- Unusual traffic from one source IP.
- Unexpected traffic to a destination IP.
- Repeated access attempts.
- Repeated denied connections.
- Unexpected port activity.
- Unusual outbound connections.
- Traffic increases outside normal operating hours.
- Traffic directed at a sensitive application.
- Unusual distribution of source IPs.
- Unexpected changes in firewall traffic.
- Sudden increase in application request volume.
- Traffic anomalies combined with application errors.

### Baseline comparison

Compare current activity with:

- Previous time intervals.
- Historical average.
- Recent peak.
- Normal operating pattern.
- Configured traffic thresholds.

Anomaly detection must be resource-specific and should account for legitimate business traffic patterns.

### Example: Sudden traffic spike

Normal traffic:

- Approximately 5,000 requests per hour.

Current traffic:

- Approximately 80,000 requests per hour.

MonitorAI must:

- Detect the increase.
- Compare with the historical baseline.
- Identify the affected application.
- Identify source IPs where telemetry supports attribution.
- Identify destination endpoints where available.
- Identify whether traffic is allowed or denied.
- Check WAF and firewall events.
- Check application error rates.
- Check resource CPU and memory.
- Correlate relevant security alerts.
- Generate a risk classification.
- Provide investigation and containment recommendations.

The system must not automatically conclude that this is a DDoS attack.

It must classify the event as an unusual traffic spike or potential attack depending on the available evidence.

### Traffic spike alert details

Each alert should include:

- Affected application.
- Resource.
- Source IP information.
- Destination IP or endpoint.
- Current traffic volume.
- Normal baseline.
- Percentage or multiplier increase.
- Detection time.
- Duration.
- Related firewall events.
- Related WAF events.
- Related application errors.
- Confidence.
- Recommended action.

---

# IP Intelligence

The system must provide visibility into IP addresses associated with monitored network traffic.

### IP information

Where available, capture:

- Source IP.
- Destination IP.
- Associated resource.
- Associated application.
- Port.
- Protocol.
- Traffic volume.
- Request count.
- Allow/deny result.
- First observed time.
- Last observed time.
- Related alerts.
- Related security findings.
- Related identity evidence.

### Suspicious IP indicators

Detect:

- High request volume.
- Repeated failed requests.
- Repeated denied connections.
- Repeated authentication failures.
- Access to multiple sensitive endpoints.
- Unexpected outbound connections.
- Unusual traffic patterns.
- IPs associated with provider security alerts.
- IPs associated with other suspicious events.

### IP classification

Support:

- Normal.
- Unusual.
- Suspicious.
- Confirmed Malicious.
- Trusted.
- Blocked.
- Unknown.

Do not mark an IP as Confirmed Malicious solely based on request volume or geographical location.

Store the source and evidence supporting the classification.

### IP investigation view

Provide a dedicated IP details view with:

- IP address.
- First and last observed.
- Associated applications.
- Associated resources.
- Request volume.
- Traffic trends.
- Firewall events.
- WAF events.
- Related users where available.
- Related alerts.
- Historical activity.
- Recommended response.

The system must respect client boundaries and must not expose another client's IP intelligence records.

---

# User and Identity Activity Correlation

Network traffic and identity activity should be correlated where supported.

Examples:

- One source IP attempting to access multiple user accounts.
- One user signing in from unusual IP addresses.
- Repeated authentication failures followed by a successful sign-in.
- A suspicious IP accessing an application after an unusual sign-in.
- Unusual API activity associated with a known authenticated identity.
- A user accessing applications outside their normal pattern.

The module must use identity information from authorized integrations rather than infer user identity from an IP address alone.

### Integration with Dedicated Core

Identity-related threat detection should remain part of Dedicated Core.

Infrastructure Monitoring should provide:

- Network source and destination evidence.
- Request and traffic anomalies.
- Application performance changes.
- Relevant network events.

Dedicated Core should correlate those signals with:

- Entra sign-in activity.
- Risky users.
- Risky sign-ins.
- Identity changes.
- Privileged access changes.
- Defender security alerts.
- Other supported identity threat evidence.

The same security incident should not be independently created in multiple modules.

---

# Email Security and Compromised Account Monitoring

Email compromise is related to identity and security monitoring, not purely network performance.

MonitorAI must integrate with the Dedicated Core Identity and Threat Detection capabilities to provide a unified operational view.

### Microsoft 365 and Entra signals

Where connected and licensed, support monitoring of:

- Risky user events.
- Risky sign-ins.
- Unusual sign-in properties.
- Repeated failed sign-ins.
- Password spray indicators.
- Unusual authentication activity.
- Suspicious MFA events.
- Unauthorized mailbox forwarding rules.
- Suspicious mailbox access.
- Unexpected mailbox delegation.
- Suspicious OAuth application consent.
- Phishing alerts.
- Malicious email detections.
- Unusual outbound email activity.
- Defender for Office 365 alerts.

### Compromised account indicators

Correlate multiple indicators such as:

- Unusual sign-in location.
- Unusual IP address.
- Repeated failed sign-ins.
- Successful authentication after repeated failures.
- New authentication methods.
- Unexpected MFA changes.
- Suspicious mailbox forwarding.
- Suspicious application consent.
- Abnormal outbound email.

### Email security alert

Each alert must display:

- Affected user.
- Alert source.
- Detection time.
- Sign-in IP where available.
- Sign-in location where available.
- Relevant authentication evidence.
- Mailbox activity evidence.
- Risk level.
- Related incidents.
- Recommended actions.

The system must distinguish a Microsoft security alert from a MonitorAI-generated anomaly.

Do not claim that an account is compromised without adequate evidence.

### Response recommendations

Where suspicious account activity is identified, provide:

- Review Entra sign-in logs.
- Verify user activity.
- Inspect authentication methods.
- Inspect mailbox forwarding and delegation.
- Review application consent.
- Review suspicious outbound email.
- Revoke active sessions where appropriate.
- Reset credentials where compromise is confirmed.
- Require appropriate MFA or authentication remediation.
- Escalate to Dedicated Core incident management.

Actual account blocking, session revocation or other identity actions must require explicit authorized approval.

---

# Central Alert and Incident Integration

The Infrastructure Monitoring module must produce operational alerts and forward relevant security signals to the shared alert and incident system.

### Alert categories

- Resource Health.
- CPU Risk.
- Memory Risk.
- Disk Capacity.
- Database Capacity.
- Application Performance.
- Service Availability.
- Network Traffic Anomaly.
- Network Exposure.
- Suspicious IP.
- Unusual Outbound Traffic.
- Predictive Resource Risk.
- Unused Resource.
- Monitoring Failure.
- Identity-related Signal.
- Email Security Signal.

### Alert severity

Support:

- Critical.
- High.
- Medium.
- Low.
- Informational.

Severity must be based on:

- Resource criticality.
- Environment.
- Impact.
- Duration.
- Current metric.
- Historical baseline.
- Potential service disruption.
- Confidence.
- Correlated evidence.

### Alert lifecycle

Use the shared alert lifecycle:

- New.
- Acknowledged.
- Investigating.
- Action Required.
- Resolved.
- Closed.

The system must retain the complete history of alert status changes.

### Alert deduplication

Do not generate repeated alerts for the same ongoing condition.

Use:

- Resource ID.
- Metric or detection rule.
- Alert category.
- Detection window.
- Related incident.
- Existing alert status.

A sustained condition should update an existing alert where appropriate.

### Incident correlation

Correlate related alerts into a shared incident.

Example:

- Sudden traffic spike.
- High CPU.
- Application HTTP 5xx increase.
- WAF events.
- Unusual source IP activity.

These may be related indicators of one incident.

The incident should provide a common timeline and evidence references rather than creating unrelated alerts that overwhelm the operator.

### Notifications

Support configurable notification channels using existing MonitorAI notification infrastructure.

Notifications should include:

- Alert title.
- Severity.
- Affected resource.
- Detection time.
- Short explanation.
- Recommended immediate action.
- Link to MonitorAI alert or incident.

Do not include unnecessary sensitive logs, credentials, tokens, patient data or other confidential content in email notifications.

---

# Recommendation and Guided Response Engine

The system must not stop after detecting an issue.

It must explain what the administrator should do next.

### Recommendation details

Each recommendation must include:

- Alert or incident reference.
- Problem description.
- Supporting evidence.
- Likely cause, where known.
- Confidence.
- Potential impact.
- Recommended immediate action.
- Recommended investigation.
- Suggested remediation.
- Azure Portal navigation.
- Direct resource link where available.
- Verification steps.
- Rollback guidance for approved changes.

### Azure Portal guidance

Where an action requires a manual change in Azure, provide:

- Exact Azure resource.
- Azure Portal link.
- Relevant configuration area.
- Navigation instructions.
- What to inspect.
- What to change, if approved.
- Expected result.
- How to verify the result.

The guidance must be specific to the resource and alert.

Avoid generic recommendations such as "check Azure settings."

### Recommendation examples

For high CPU:

- Review process and application utilization.
- Check recent deployment activity.
- Review incoming traffic.
- Inspect application response times.
- Evaluate scaling or right-sizing.

For high memory:

- Review guest OS memory metrics.
- Inspect process memory usage.
- Check container or application memory limits.
- Review recent restarts.
- Evaluate memory leak indicators.

For high outbound traffic:

- Identify destination IPs.
- Review firewall logs.
- Check application and service activity.
- Check whether the traffic is expected.
- Escalate suspicious activity to Dedicated Core.

For storage capacity:

- Review growth trends.
- Identify high-volume storage paths or services where telemetry permits.
- Check retention and lifecycle settings.
- Evaluate scaling options.

For suspicious IP:

- Validate source IP ownership.
- Review WAF and firewall events.
- Check affected endpoints.
- Check trusted integrations and NAT gateways.
- Recommend the appropriate blocking layer only after investigation.

---

# Controlled Response Actions

MonitorAI may support approved response actions in future phases.

Response actions must be separate from detection and recommendation.

### Supported potential response actions

- Add an Azure WAF blocking rule.
- Add an Azure Front Door WAF rule.
- Add an Azure Firewall deny rule.
- Add an NSG deny rule.
- Block or restrict a user through approved Entra integration.
- Revoke user sessions through an approved identity integration.
- Other explicitly approved actions.

### Response action requirements

- Use least-privilege cloud permissions.
- Show the proposed change before execution.
- Identify affected resources.
- Explain potential service impact.
- Require explicit authorized approval.
- Record the requesting user.
- Record the approving user.
- Record the action timestamp.
- Record the before-and-after configuration.
- Verify whether the action succeeded.
- Provide an audit trail.
- Provide a rollback procedure.
- Handle API failures safely.

### IP blocking safety

Do not block IP addresses automatically based only on a traffic anomaly.

Before recommending a block, check where possible:

- Whether the IP belongs to a known trusted integration.
- Whether the IP is a corporate NAT or VPN address.
- Whether it is used by a monitoring service.
- Whether it is associated with legitimate customer traffic.
- Whether the IP is already blocked.
- Whether blocking it could affect multiple applications.

The user must see the proposed enforcement layer.

Examples:

- Azure WAF for application-layer HTTP traffic.
- Azure Firewall for network-level traffic.
- NSG for network interface or subnet-level controls.
- Entra ID for identity-level response.

Do not automatically select a blocking layer without considering the actual traffic path and resource configuration.

### Phase boundaries

Phase 1 must be detection and recommendations only.

Approved response execution should be a separately controlled capability introduced after the monitoring and alerting foundation is verified.

---

# Monitoring Configuration and Collection Management

The system must provide an administrative configuration workspace.

### Monitoring configuration

Support:

- Subscription selection.
- Environment selection.
- Resource selection.
- Resource type selection.
- Metric selection.
- Collection interval.
- Threshold configuration.
- Anomaly detection settings.
- Prediction settings.
- Alert evaluation settings.
- Notification configuration.
- Monitoring enable/disable per resource.

### Collection intervals

Support configurable intervals appropriate to resource criticality and provider API limitations.

Initial suggested profiles:

- Critical resources: 5 minutes where supported and justified.
- Standard resources: 15 minutes.
- Low-priority resources: 30–60 minutes.
- Inventory discovery: scheduled separately from metric collection.

These are configurable defaults, not mandatory intervals for every metric.

Do not poll every Azure resource every minute.

Use provider-native alerts and event-driven signals where appropriate to reduce polling and API consumption.

### Collection status

Display:

- Last successful collection.
- Next scheduled collection.
- Last collection duration.
- Collection result.
- Failed collection count.
- API throttling.
- Missing metrics.
- Stale telemetry.
- Collection worker status.

### Collection failure alerts

Generate operational alerts when:

- A resource repeatedly fails collection.
- A provider API is unavailable.
- Credentials expire.
- Permissions are insufficient.
- Required telemetry is not configured.
- Data becomes stale.
- Background collection jobs fail.

A monitoring failure must not be mistaken for a resource failure.

---

# Cloud Provider Architecture

The module must support multiple cloud providers through separate adapters.

### Initial provider

Azure is the primary implementation target.

Use existing Azure integrations and connector patterns wherever possible.

### Future providers

Design the provider interface to support:

- AWS.
- GCP.

### Provider adapter responsibilities

Each adapter must provide supported operations for:

- Resource discovery.
- Resource metadata.
- Resource health.
- Metrics retrieval.
- Network inventory.
- Network configuration.
- Traffic telemetry references.
- Provider alerts.
- Cost data references where applicable.

Business logic such as alert evaluation, anomaly detection, prediction, finding normalization and recommendation management should remain provider-independent wherever possible.

Do not implement separate copies of the same alert and prediction engine for each cloud provider.

---

# Database Design and Retention Requirements

This section is mandatory because MonitorAI is deployed on a small VM and uses a database with limited storage capacity.

The module must not become a large time-series database or centralized raw-log storage platform.

### Core principle

**PostgreSQL stores operational state, compact summaries, alert information, configuration and relationships. It must not store unlimited raw metric history or network logs.**

Historical telemetry should remain in the appropriate provider-native monitoring service or configured object storage.

### Database retention policy

The centralized MonitorAI Data Retention and Archival Engine must be used.

The seven-day database retention requirement applies across all MonitorAI modules to eligible transient and historical operational records.

Do not introduce a separate retention policy that contradicts the shared retention engine.

### Records that may remain in PostgreSQL

- Current resource inventory.
- Current resource health state.
- Monitoring configuration.
- Metric definitions.
- Current compact utilization summaries.
- Current baseline summaries.
- Latest prediction results.
- Active alerts.
- Unresolved incidents.
- Resource relationships.
- Monitoring collection status.
- User and role configuration.
- Alert assignments.
- Active recommendations.
- Required audit references.
- Archive manifests and metadata.

### Historical data handling

Do not continuously store every five-minute metric observation in PostgreSQL.

Instead:

- Retrieve recent telemetry from Azure Monitor or the configured provider.
- Calculate lightweight aggregates.
- Maintain compact baseline summaries.
- Maintain current predictions.
- Archive eligible historical operational records through the shared archival service.
- Retrieve detailed history from the original provider or archive when required.

### Network log handling

Raw network logs must not be copied continuously into PostgreSQL.

Use Log Analytics and supported provider-native log storage for detailed queries.

MonitorAI should retrieve filtered and aggregated results.

Where long-term evidence must be retained, archive the required sanitized or approved data to Blob Storage through the shared retention service.

### Archive requirements

- Archive eligible records before deleting database data.
- Verify successful archival.
- Maintain manifests and integrity information.
- Preserve client, resource and alert references.
- Retain timestamps and source information.
- Support historical retrieval.
- Maintain archive access controls.
- Record archive and retrieval operations.
- Retry failed archival.
- Never delete records when archival has failed.

### Unresolved and active records

Do not automatically delete:

- Active alerts.
- Unresolved incidents.
- Current resource state.
- Active monitoring configurations.
- Active predictions that are still relevant.
- Open recommendations.
- Required audit records.
- Records needed to maintain relationships with other modules.

Seven-day retention must not be used to delete an unresolved operational or security issue.

### Historical prediction requirements

The 90-day unused-resource analysis must continue to work even when the active database retention is seven days.

Use:

- Provider-native historical metrics where available.
- Compact daily utilization summaries.
- Archived historical evidence in Blob Storage where necessary.

The system must not require 90 days of raw metric records in PostgreSQL.

### Database efficiency

- Add appropriate indexes.
- Use pagination.
- Avoid full-table scans.
- Avoid unbounded queries.
- Use batch processing.
- Use retention jobs with controlled batch sizes.
- Avoid excessive database writes.
- Avoid duplicate metric observations.
- Avoid storing unnecessary JSON payloads.
- Keep large data outside PostgreSQL.

---

# Small VM and Resource Optimization Requirements

This module must be designed for the existing small MonitorAI VM.

The VM must host the MonitorAI application and its existing services. It must not become a local monitoring data warehouse, SIEM, packet analyzer or machine-learning server.

### Compute requirements

- Reuse the existing FastAPI backend.
- Reuse the existing React frontend.
- Reuse the existing PostgreSQL database.
- Reuse existing background job infrastructure.
- Avoid additional always-running worker containers.
- Avoid heavy local analytics processes.
- Avoid large local AI models.
- Avoid continuous full-network analysis.
- Avoid uncontrolled concurrency.
- Avoid memory-heavy in-memory metric processing.

### Worker requirements

All background workers must have:

- Bounded concurrency.
- Configurable batch sizes.
- Controlled execution intervals.
- Job timeouts.
- Retry limits.
- Failure handling.
- Resource usage visibility.
- Duplicate job prevention.

Do not start one background worker for every resource.

Use a shared scheduling and worker mechanism.

### Query optimization

- Request only the required metric fields.
- Request only the necessary time range.
- Use provider-side aggregation.
- Use filtered Log Analytics queries.
- Use pagination.
- Limit response sizes.
- Avoid repeated retrieval of identical historical data.
- Cache small, frequently accessed metadata where useful.
- Set appropriate timeouts.

### AI and predictive analytics

The initial prediction engine must use lightweight statistical methods.

Do not run large machine-learning models locally.

AI can be used to explain detected conditions and prepare recommendations through an approved external AI service, but the system must not send raw logs, credentials, tokens, personal data or unnecessary sensitive infrastructure information.

All recommendations must be grounded in available evidence.

### Resource protection

The module should monitor its own:

- CPU usage.
- Memory usage.
- Database growth.
- Worker queue size.
- Job failures.
- API response time.
- Cloud API request volume.

Monitoring must not destabilize the application it is intended to monitor.

---

# Security and Access Control

The module must follow MonitorAI's existing authentication, RBAC and client isolation architecture.

### Access controls

Support permissions for:

- Viewing resource monitoring.
- Managing monitoring configuration.
- Viewing network intelligence.
- Managing alert rules.
- Acknowledging alerts.
- Assigning alerts.
- Viewing recommendations.
- Approving response actions.
- Executing approved response actions.
- Viewing historical evidence.

### Cloud permissions

Use least-privilege read-only permissions for:

- Resource discovery.
- Metric retrieval.
- Resource health.
- Network inventory.
- Traffic analysis.
- Security alert retrieval.

Write permissions must not be granted to the monitoring connection simply because it needs to collect telemetry.

If response actions are introduced, use a separate permission model and preferably a separate approved action identity.

### Client isolation

- Every resource must be associated with the correct client and cloud connection.
- Every alert must preserve client context.
- Every recommendation must be associated with its resource and client.
- Every historical query must enforce client boundaries.
- Users must not be able to access another client's monitoring evidence.
- All APIs must validate tenant and subscription ownership.

### Audit

Record:

- Monitoring configuration changes.
- Threshold changes.
- Alert acknowledgement.
- Alert assignment.
- Alert resolution.
- Recommendation changes.
- Response action requests.
- Response approvals.
- Response execution.
- Rollback actions.
- Historical data access where required.

---

# Frontend Workspace Structure

The module must extend the existing Monitoring and Network workspaces.

## Overview Dashboard

Display:

- Total monitored resources.
- Healthy resources.
- Degraded resources.
- Unavailable resources.
- Resources with critical alerts.
- Resources at predicted risk.
- Unused resources.
- Network anomalies.
- Active incidents.
- Collection failures.
- Monitoring coverage.

Provide filters for:

- Client.
- Cloud provider.
- Subscription.
- Environment.
- Region.
- Resource type.

## Resource Health

Display:

- Resource inventory.
- Resource health.
- Resource state.
- Current metrics.
- Active alerts.
- Last observation.
- Collection status.
- Resource details.

## Performance Monitoring

Display:

- CPU trends.
- Memory trends.
- Network ingress and egress.
- Disk activity.
- Application performance.
- Database utilization.
- Container utilization.
- Metric history.

## Capacity Monitoring

Display:

- Current utilization.
- Available capacity.
- Historical growth.
- Estimated time to threshold.
- Prediction confidence.
- Recommended action.

## Predictive Risk

Display:

- Predicted resource risks.
- Prediction horizon.
- Risk level.
- Supporting metrics.
- Trend information.
- Recommended action.
- Last calculation time.

## Unused Resources

Display:

- Potentially unused resources.
- Underutilized resources.
- 30/60/90-day utilization.
- Last activity.
- Estimated cost.
- Potential savings.
- Detection confidence.
- Recommended action.

## Network Intelligence

Display:

- Network inventory.
- Network topology.
- Public exposure.
- NSGs and route tables.
- Firewall and WAF configuration.
- Network relationships.
- Network health.

## Traffic Analysis

Display:

- Inbound traffic.
- Outbound traffic.
- Requests per hour.
- Source IP distribution.
- Destination distribution.
- Port and protocol information.
- Allow/deny events.
- Traffic anomalies.

## IP Intelligence

Display:

- Source IPs.
- Destination IPs.
- Traffic volume.
- Related applications.
- Related alerts.
- Suspicious activity.
- IP classification.
- Recommended actions.

## Monitoring Alerts

Display:

- New alerts.
- Critical alerts.
- High alerts.
- Acknowledged alerts.
- Alerts under investigation.
- Resolved alerts.
- Alert history.

This must use the shared alert and incident system.

## Collection Health

Display:

- Collection worker status.
- Last successful collection.
- Failed jobs.
- Missing telemetry.
- API throttling.
- Credentials or permissions errors.
- Stale data.
- Collection duration.

---

# Backend API Requirements

Reuse the existing API conventions and authentication middleware.

Suggested API groups:

### Resource APIs

- List monitored resources.
- Get resource details.
- Refresh resource inventory.
- Get resource health.
- Get resource monitoring coverage.

### Metrics APIs

- Get latest resource metrics.
- Get historical metrics.
- Get performance summaries.
- Get capacity summaries.
- Get metric collection status.

### Threshold APIs

- List thresholds.
- Create threshold.
- Update threshold.
- Delete threshold.
- Evaluate threshold.
- Retrieve threshold history.

### Prediction APIs

- Get resource predictions.
- Get capacity forecasts.
- Get prediction history.
- Recalculate prediction where authorized.

### Unused resource APIs

- List potentially unused resources.
- Get utilization evidence.
- Get 90-day summary.
- Get estimated cost.
- Update review status.

### Network APIs

- Get network inventory.
- Get network topology.
- Get NSG details.
- Get route information.
- Get firewall information.
- Get exposure findings.
- Get traffic summaries.

### IP intelligence APIs

- List observed IPs.
- Get IP details.
- Get IP activity.
- Get IP-related alerts.
- Get IP investigation summary.

### Alert integration APIs

- Publish monitoring alert.
- Retrieve alert references.
- Update shared alert status through authorized workflows.
- Retrieve related incident information.
- Retrieve recommendation details.

### Configuration APIs

- Configure monitoring intervals.
- Configure resource monitoring.
- Configure thresholds.
- Configure anomaly detection.
- Configure prediction windows.
- Configure alert rules.
- Configure monitoring notifications.

All APIs must enforce RBAC, client isolation, input validation and pagination.

---

# Implementation Phases

The implementation must be incremental and must preserve existing working functionality.

## Phase A – Existing Monitoring Consolidation and Proactive Alerts

Priority: Highest.

- Review existing monitoring implementation.
- Preserve existing resource discovery.
- Preserve existing Azure Monitor integration.
- Preserve existing Resource Health integration.
- Preserve existing observation collection.
- Preserve existing metric threshold functionality.
- Consolidate threshold evaluation.
- Introduce a shared alert publishing mechanism.
- Improve alert deduplication.
- Add sustained threshold evaluation.
- Add alert history and acknowledgement integration.
- Add monitoring collection health.
- Add missing telemetry detection.
- Improve resource health dashboard.
- Add resource-level monitoring configuration.

Deliverable: A reliable infrastructure monitoring and proactive alert foundation.

## Phase B – Unused Resource and Capacity Intelligence

- Upgrade unused-resource analysis to support a 90-day evaluation.
- Add resource-specific utilization logic.
- Add insufficient-data classification.
- Integrate cost information from the existing Cost module.
- Add capacity trend analysis.
- Add lightweight forecasting.
- Add prediction confidence.
- Add capacity risk alerts.
- Add the separate Unused Resources workspace.

Deliverable: Early identification of underutilized resources and potential capacity failures.

## Phase C – Network Intelligence and Traffic Analysis

- Improve network inventory.
- Improve topology relationships.
- Add supported effective connectivity information.
- Integrate supported Azure network telemetry.
- Integrate firewall and WAF logs where configured.
- Add traffic aggregation.
- Add source and destination IP analysis.
- Add traffic baselines.
- Add traffic anomaly detection.
- Add network-related alerts.
- Add IP investigation workspace.

Deliverable: Network visibility and suspicious traffic detection.

## Phase D – Identity and Email Threat Integration

- Integrate authorized Entra identity signals.
- Integrate supported risky-user and risky-sign-in alerts.
- Integrate Microsoft 365 and Defender for Office 365 security alerts where licensed.
- Detect unusual authentication patterns.
- Identify suspicious mailbox activity from available provider signals.
- Correlate identity and network evidence.
- Forward relevant signals to Dedicated Core.
- Avoid duplicating identity threat detection logic.

Deliverable: Unified visibility of suspicious network and identity activity.

## Phase E – Controlled Response Actions

- Introduce response action definitions.
- Integrate approved Azure response APIs.
- Add action preview.
- Add impact assessment.
- Add approval workflow.
- Add execution audit.
- Add post-action verification.
- Add rollback support.
- Add Entra response actions where authorized.

Deliverable: Human-approved operational response capabilities.

No automated blocking or infrastructure modification should be included in Phase A.

---

# Explicit Non-Goals

The module must not:

- Replace Azure Monitor.
- Replace Log Analytics.
- Replace Defender for Cloud.
- Replace Microsoft Entra Identity Protection.
- Replace Microsoft Defender for Office 365.
- Become a centralized raw-log data warehouse.
- Store unlimited time-series metrics in PostgreSQL.
- Run packet capture analysis on the MonitorAI VM.
- Run large-scale network scanning.
- Run penetration testing.
- Execute vulnerability scanners.
- Run heavy local machine-learning models.
- Automatically stop or delete unused resources.
- Automatically resize production infrastructure.
- Automatically block network IPs in Phase A.
- Automatically disable user accounts.
- Automatically modify firewall or NSG configurations.
- Duplicate the Architecture Designer.
- Duplicate Dedicated Core security incident management.
- Duplicate the Ethical Hacking Engine.
- Duplicate the Cost calculation engine.

---

# Implementation Rules for Codex

Before implementation, inspect the current project and prepare a feature-by-feature implementation assessment.

The inspection must cover:

- Existing Azure resource discovery.
- Existing Azure Monitor adapter.
- Existing Resource Health adapter.
- Existing metric observation model.
- Existing scheduled observation worker.
- Existing metric threshold implementation.
- Existing health alert implementation.
- Existing unused-resource detector.
- Existing network inventory service.
- Existing network topology UI.
- Existing network metric support.
- Existing Dedicated Core alert and incident functionality.
- Existing cost calculation service.
- Existing centralized retention and archival implementation.

For every capability, classify it as:

- REUSE – Existing implementation is correct and complete.
- ADAPT – Existing implementation exists but requires enhancement.
- MISSING – No implementation exists.
- DEFER – Future phase.
- DO NOT DUPLICATE – Capability already belongs to another module.

### Mandatory development rules

- Do not recreate existing working services.
- Do not create duplicate resource inventory tables.
- Do not create duplicate cloud connection systems.
- Do not create a second alert database.
- Do not create a separate incident management engine.
- Do not create a separate cost calculation service.
- Do not introduce additional infrastructure without justification.
- Do not add heavy background workers.
- Do not store unlimited metrics in PostgreSQL.
- Do not change the existing database retention policy.
- Do not remove working monitoring features.
- Do not modify live Azure resources during implementation.
- Do not execute remediation actions during testing.
- Use migrations for database changes.
- Maintain backward compatibility with existing APIs where possible.
- Preserve client isolation and RBAC.
- Add tests for detection rules, threshold evaluation, deduplication, prediction and retention.
- Add integration tests using mocked cloud provider responses.
- Document required Azure permissions and telemetry dependencies.

### Development sequence

- First, inspect and document the current implementation.
- Second, identify reusable services and missing capabilities.
- Third, prepare the database and backend changes.
- Fourth, implement and test detection logic.
- Fifth, implement alert integration.
- Sixth, implement the frontend workspace.
- Seventh, test performance and resource consumption.
- Finally, validate the seven-day retention and archival behaviour.

Do not mark a feature complete merely because its frontend screen exists. The backend collection, evaluation, persistence, alerting and failure handling must also work.

---

# Acceptance Criteria

The module is considered successfully implemented when:

### Infrastructure monitoring

- Azure resources can be discovered through existing connections.
- Supported metrics can be collected.
- Resource health can be displayed.
- Collection failures are visible.
- Missing telemetry is identified.
- Configurable thresholds are evaluated.
- Sustained threshold violations generate alerts.
- Duplicate alerts are controlled.

### Proactive monitoring

- Sudden CPU increases are detected.
- Sustained memory increases are detected where telemetry is available.
- Disk and database capacity risks are identified.
- Network ingress and egress anomalies are detected.
- Application error and performance degradation are identified.
- Predictive risks are displayed with confidence and assumptions.
- Alerts contain evidence and recommendations.

### Unused resource detection

- Resources can be evaluated using 90-day historical evidence.
- Resource-specific detection logic is applied.
- Insufficient telemetry is clearly identified.
- Potential savings can be displayed where cost data exists.
- Unused resources are shown in a separate sub-tab.
- No resource is automatically deleted or stopped.

### Network intelligence

- Network inventory is available.
- Network topology displays supported relationships.
- Public exposure can be identified.
- Traffic summaries can be retrieved.
- Source IP information is displayed when telemetry supports it.
- Traffic spikes can be detected.
- Suspicious IP activity can generate alerts.
- Firewall and WAF signals can be correlated where available.
- Network anomalies can be forwarded to Dedicated Core.

### Identity and email integration

- Supported Entra identity signals can be retrieved.
- Supported Microsoft 365 security alerts can be retrieved.
- Suspicious sign-in and mailbox indicators can be displayed.
- Identity and network evidence can be correlated.
- Relevant security incidents are handled through Dedicated Core.
- No unsupported claim of confirmed compromise is generated.

### Response recommendations

- Alerts explain what happened.
- Alerts identify affected resources.
- Alerts show supporting evidence.
- Alerts provide practical next steps.
- Azure Portal navigation is provided where applicable.
- Response actions require approval.
- Action history and rollback information are retained.

### Performance and retention

- Existing monitoring functionality is preserved.
- No duplicate cloud discovery or alert engines are introduced.
- Background processing is bounded.
- Database writes remain controlled.
- Raw metric history is not stored indefinitely in PostgreSQL.
- Eligible historical records follow the centralized seven-day retention policy.
- Historical analysis remains possible using provider-native data and archived summaries.
- Unresolved alerts and incidents remain available.
- The module does not destabilize the existing MonitorAI VM.

---

# Expected Final Outcome

The Infrastructure Monitoring & Network Intelligence Engine should provide a proactive view of the entire connected cloud environment.

MonitorAI should be able to identify:

- Which resources are unhealthy.
- Which resources are approaching capacity.
- Which resources are underutilized.
- Which services are experiencing performance degradation.
- Which network traffic patterns are unusual.
- Which IP addresses require investigation.
- Which applications may be affected.
- Which identity or email signals require security investigation.

More importantly, the system must explain what is happening, why it matters, what evidence supports the alert, and what the administrator should do next.

The system should guide administrators through investigation and approved response actions without independently making risky production changes.

**The central design principle is: MonitorAI should detect early, predict carefully, explain clearly, recommend practically and execute only with authorization.**

It must deliver these capabilities without turning the existing small VM into a heavy monitoring server or allowing historical monitoring data to exhaust the PostgreSQL database.
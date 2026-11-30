# MonitorAI V2.2 — Master Product Architecture & Development Requirements

## Product Vision

Build MonitorAI as a lightweight, multi-client cloud infrastructure management, monitoring and cybersecurity platform.

The ultimate objective is to make MonitorAI proactive: it should continuously understand connected infrastructure, identify operational and security risks, detect unusual activity, predict potential problems, recommend practical actions and help the IT team act before issues become incidents.

The platform must be evidence-driven, explainable, secure, resource-efficient and suitable for managing multiple clients.

The initial implementation will focus on Microsoft Azure. AWS and GCP will be considered after the Azure implementation is stable and validated.

## Primary Product Areas

MonitorAI will be organized around five principal product areas.

### Cloud Architecture Design

Purpose:
- Design and document cloud infrastructure.
- Discover and understand existing cloud architecture.
- Validate architecture configurations and relationships.
- Generate Terraform and supported Ansible configuration exports.
- Connect proposed designs with actual deployed resources.
- Provide architecture-level cost estimates through the existing Cost Management capability.

Detailed requirements: Refer to the dedicated Architecture Designer `.md` file.

Important boundaries:
- Architecture Design is responsible for planning, design, validation and infrastructure definitions.
- It must not become a duplicate monitoring or cost management workspace.
- Approval of a design must not automatically deploy infrastructure.
- Existing infrastructure discovery must remain read-only.

### Infrastructure Monitoring and Networking

Purpose:
- Discover connected infrastructure.
- Monitor availability, health, performance and capacity.
- Understand network topology, connectivity, traffic and exposure.
- Identify anomalies and potential operational problems.
- Predict capacity and availability risks.
- Recommend preventive actions.

The monitoring and networking area should include the following associated engines:

- Cloud resource inventory and discovery.
- Infrastructure health monitoring.
- Performance and metrics collection.
- Capacity and utilization analysis.
- Threshold and anomaly detection.
- Predictive risk analysis.
- Unused and underutilized resource identification.
- Network topology and relationship analysis.
- Network traffic intelligence.
- IP and connection intelligence.
- Monitoring collection health.

These are logical engines within the Infrastructure Monitoring and Networking area. They do not need separate applications, databases or independent module navigation.

Detailed requirements: Refer to the dedicated Infrastructure Monitoring and Network Intelligence `.md` file.

### Cybersecurity

Purpose:
- Continuously assess the security posture of connected infrastructure.
- Identify misconfigurations, exposure, vulnerabilities and suspicious activity.
- Correlate security evidence.
- Prioritize risks based on business impact.
- Provide investigation guidance and practical remediation recommendations.
- Support security and compliance reporting.

Associated capabilities:

- Cloud Security Posture Management (CSPM).
- Identity and access security.
- Network security assessment.
- Data and storage security.
- Key Vault and secrets security.
- Vulnerability and patch posture.
- Threat detection and security event correlation.
- Security risk scoring.
- Compliance control assessment and evidence.
- Remediation tracking.
- Security investigation and recommendations.

The Cybersecurity area should consume evidence from Azure-native security services and approved integrations. It should not duplicate the Infrastructure Monitoring collection engine or the shared Alerts & Incidents system.

Detailed requirements: Refer to the dedicated Cybersecurity Engine `.md` file.

### Ethical Hacker

Purpose:
- Manage authorized security assessments.
- Maintain assessment authorization, scope, exclusions and testing windows.
- Support passive reconnaissance and approved assessment workflows.
- Import findings from approved security tools.
- Track vulnerabilities, remediation and retesting.
- Produce technical and executive assessment reports.

The Ethical Hacker application module is separate from any Codex Ethical Hacker development agent.

Tool execution and active security testing must follow the authorization and safety requirements in its dedicated specification.

Detailed requirements: Refer to the dedicated Ethical Hacker Engine `.md` file.

### Cost Management

Purpose:
- Estimate infrastructure costs during architecture design.
- Retrieve actual costs for connected, deployed resources.
- Compare estimated and actual costs.
- Identify cost anomalies and optimization opportunities.
- Support budgets and cost reporting.

Cost Management has already been covered in its dedicated requirements. Reuse that specification and its existing implementation decisions. Do not create a second cost engine or duplicate cost calculations in other modules.

It should integrate with Architecture Design and live resource inventory through supported provider APIs and SDKs.

Detailed requirements: Refer to the existing Cost Management `.md` file.

---

## Shared Platform Services

These services support all product areas. They should be reused rather than independently recreated in each engine.

### Client and Cloud Connection Management

- Multi-client organization management.
- Client-level user membership and RBAC.
- Client-scoped Azure connections and subscriptions.
- Secure cloud credential storage.
- Connection validation and permission verification.
- Subscription and environment selection.
- Connection status and last successful verification.
- Read-only access for discovery, monitoring and assessment wherever possible.
- Audit logging for sensitive operations.

A saved credential must not be treated as proof of a successful cloud connection.

### Resource Inventory and Relationship Services

Maintain one authoritative client-scoped resource inventory.

- Discover resources using provider APIs and SDKs.
- Store resource identifiers, types, relationships and essential metadata.
- Maintain collection timestamps and resource status.
- Support pagination, throttling, retries and partial failures.
- Preserve the last successful complete inventory when a refresh fails.
- Allow other engines to consume inventory data.
- Avoid repeated full resource discovery by individual modules.

Each engine should request the inventory information it needs through shared services.

### Alerts & Incidents — Existing System

The existing Alerts & Incidents system must be reused.

It is a shared platform capability, not a separate alert database for every engine.

Responsibilities:
- Receive alerts and findings from all engines.
- Deduplicate related alerts.
- Assign severity and priority.
- Acknowledge and assign ownership.
- Manage investigation and escalation.
- Maintain timelines, evidence and RCA.
- Track corrective and preventive actions.
- Manage resolution and closure.
- Send notifications through configured email providers.

The engines remain responsible for detecting and generating events. The shared alert system manages the operational lifecycle.

Use the existing SMTP integration or configurable providers:
- SMTP2GO.
- AWS SES.
- Azure-supported SMTP relay or email service.

Provider configuration must be centralized and replaceable. Do not hard-code an email provider into individual engines.

Notification delivery failures must be recorded and retried safely. Notifications must not expose credentials, tokens, PHI or sensitive raw logs.

### Shared Evidence and Reporting

All engines should produce structured, traceable evidence.

Common evidence fields should include:
- Client and subscription.
- Environment and resource reference.
- Source service or integration.
- Finding or observation type.
- Severity and confidence, where applicable.
- Observation timestamp.
- Collection timestamp.
- Evidence freshness.
- Assessment or rule version.
- Relevant reference to supporting evidence.
- Recommended next action.

Reports should consume information from the engines and shared services rather than maintain duplicate datasets.

Support:
- Infrastructure reports.
- Network reports.
- Security reports.
- Vulnerability and assessment reports.
- Compliance reports.
- Cost reports.
- Incident and RCA reports.
- Executive summaries.

### Administration and Audit

Centralized administration should manage:
- Clients and users.
- RBAC and permissions.
- Cloud integrations.
- Security tool integrations.
- Monitoring schedules.
- Notification providers.
- Policies and thresholds.
- Retention settings.
- Audit history.

Every sensitive configuration change and approved operational action must be auditable.

---

## End-to-End Proactive Workflow

MonitorAI must connect its engines into a coherent workflow.

### Infrastructure discovery

- Administrator connects an Azure subscription.
- MonitorAI validates authentication and permissions.
- Shared inventory services discover resources.
- Resource relationships and network components are collected.
- Collection status and limitations are recorded.

### Architecture understanding

- Architecture Designer consumes the inventory.
- Existing architecture can be viewed and documented.
- Proposed designs can be created independently.
- Architecture validation identifies design weaknesses.
- Cost estimates can use the existing Cost Management integration.

### Continuous monitoring

- Infrastructure Monitoring collects supported health and performance metrics.
- Network Intelligence evaluates available topology and traffic evidence.
- Configured thresholds and historical baselines identify anomalies.
- Capacity and availability trends identify potential future problems.
- Missing or stale telemetry is reported explicitly.

### Security assessment

- Cybersecurity consumes infrastructure, identity, network and provider security evidence.
- Security policies and controls are evaluated.
- Vulnerabilities and exposure are prioritized.
- Threat signals are correlated when sufficient evidence exists.
- Recommendations and remediation tracking are created.

### Authorized security assessment

- Ethical Hacker maintains assessment authorization and scope.
- Approved tools perform assessments outside MonitorAI where required.
- Sanitized findings are imported.
- Findings are correlated with existing security records where appropriate.
- Remediation and human retesting are tracked.

### Alert and incident management

- Engines generate structured alert events.
- The shared Alerts & Incidents system receives and deduplicates them.
- The system assigns priority, ownership and investigation status.
- Email notifications are sent through the configured provider.
- RCA and corrective actions are recorded.
- Resolved records remain available according to retention requirements.

### Proactive dashboard and recommendations

The Overview Dashboard should consolidate:
- Unavailable or degraded services.
- Failed or stale collections.
- Critical infrastructure and network risks.
- Security findings and vulnerabilities.
- Unusual traffic and operational anomalies.
- Capacity and predictive risks.
- Open incidents and overdue actions.
- Compliance gaps.
- Backup and recovery gaps.
- Cost risks and optimization opportunities.

Every priority should have an evidence source, freshness, impact, owner and direct navigation to the underlying record.

MonitorAI must not fabricate health, metrics, risk, topology, recommendations or provider responses.

---

## Integration Strategy — Open Source, Docker and Cloud-Native Services

Prefer existing, open-source and cloud-native services where they reduce development effort and operational overhead.

Do not build a replacement for a mature security or monitoring tool when a supported integration is sufficient.

### Preferred integrations

| Capability | Preferred integration | Intended use |
|---|---|---|
| Web application security testing | OWASP ZAP | Authorized web and API security assessment |
| Dependency and source security | Suitable open-source scanners | Dependency and code vulnerability findings |
| Container security | Trivy | Image, package and configuration scanning |
| Infrastructure-as-code security | Suitable open-source IaC scanners | Terraform and configuration checks |
| Metrics and monitoring | Prometheus | MonitorAI application and infrastructure metrics |
| Dashboards and visualization | Grafana | Operational dashboards and observability |
| Vulnerability management | Approved scanner integrations, including Qualys where available | Import and track findings |
| Commercial security scanning | Veracode, if an existing license or approved entitlement is available | Integrate scan results; do not assume it is free |
| Cloud telemetry | Azure Monitor and supported Azure services | Azure-native monitoring and diagnostic evidence |

OWASP ZAP and other scanners must be integrated according to the Ethical Hacker and Cybersecurity requirements. Do not run uncontrolled scans against client environments.

Veracode is a commercial service. Use it only where the organization has an appropriate license or entitlement. Do not make it a mandatory dependency for the platform.

### Docker integration principles

- Prefer maintained official or trusted Docker images.
- Pin image versions and avoid uncontrolled `latest` tags in production.
- Use minimal images and non-root containers where supported.
- Keep secrets outside container images.
- Use health checks, resource limits and bounded concurrency.
- Scan container images before deployment.
- Maintain a record of image versions and scan results.
- Do not run every scanner continuously.
- Trigger scans according to configuration, assessment scope or CI/CD events.
- Keep scanner execution separate from the main application where possible.

### Prometheus and Grafana

Use Prometheus and Grafana primarily for MonitorAI's own application and infrastructure observability.

Monitor:
- Backend CPU and memory.
- API response times and error rates.
- Database connections and query performance.
- Background job execution and failures.
- Collection delays and provider API errors.
- Queue depth and worker utilization.
- Container health and restarts.

Client cloud monitoring should continue to use the appropriate provider APIs and telemetry services. Do not assume that installing Prometheus automatically provides complete monitoring of every client resource.

### AI integration — freeware or no-additional-cost only

AI should be optional and must not be a mandatory dependency.

Evaluate available Azure and AWS native AI capabilities only when:
- A usable free tier or no-additional-cost entitlement is available.
- The actual service, region, quota and usage conditions are verified.
- The organization has explicitly enabled the integration.
- Sensitive client information can be protected.
- Usage limits and cost controls are in place.

Do not assume that Azure or AWS AI services are permanently free.

Initial AI use cases may include:
- Explaining existing findings in simpler language.
- Summarizing infrastructure health.
- Explaining security recommendations.
- Summarizing incident timelines.
- Drafting RCA and management reports.
- Helping users understand configuration errors.

The deterministic monitoring, security, risk scoring and alerting logic must work without AI.

AI must not independently:
- Mark a resource healthy.
- Confirm a breach or compromise without evidence.
- Change infrastructure.
- Disable accounts.
- Block IP addresses.
- Execute security tests.
- Close incidents.
- Override established policies.

AI-generated output must be clearly identified and linked to its supporting evidence. Sensitive data must be minimized before being sent to an AI service.

---

## Application and Database Simplicity

MonitorAI is deployed on a resource-constrained environment. The design must remain lightweight.

### Application architecture

- Reuse the existing React/Vite frontend.
- Reuse the existing FastAPI backend.
- Reuse the existing PostgreSQL database.
- Reuse existing authentication, RBAC, client isolation and cloud connection services.
- Keep engines as logical modules within the existing application initially.
- Avoid introducing microservices unless there is a clear technical requirement.
- Use existing background job infrastructure where practical.
- Use bounded worker concurrency and controlled scheduling.
- Avoid unnecessary polling and duplicate collection jobs.
- Prefer provider-side aggregation and event-driven signals where available.
- Use asynchronous collection for longer-running provider operations.
- Add clear timeouts, retries and failure handling.

### Database design

PostgreSQL should primarily store:
- Client and user configuration.
- Cloud connection references and encrypted credentials.
- Current resource inventory and relationships.
- Monitoring configuration and thresholds.
- Compact metric summaries.
- Active alerts and incidents.
- Security findings and assessment records.
- Current recommendations and corrective actions.
- Audit records and archive references.

Do not use PostgreSQL as an unlimited raw telemetry or log warehouse.

### Retention and archival

Apply the established seven-day retention policy to eligible transient and historical database records across modules.

- Archive eligible records to Blob Storage before deletion.
- Verify successful archive creation and integrity.
- Never delete records when archival fails or cannot be verified.
- Preserve current resource state, configuration, active incidents, unresolved findings and required audit records.
- Preserve evidence references and archive manifests.
- Use provider-native services for detailed historical metrics and logs where appropriate.
- Keep archive retention configurable independently of the PostgreSQL retention period.

The system must not lose historical traceability merely because records have been archived.

### Performance protection

Avoid:
- Large local machine-learning models.
- Heavy local SIEM deployments.
- Unbounded workers.
- Continuous full-subscription scans.
- Unnecessary raw log ingestion.
- Uncontrolled packet capture.
- Duplicate telemetry storage.
- Excessive database writes.
- Running multiple heavyweight scanners simultaneously.

MonitorAI should remain operational even when optional integrations such as AI, scanners or external monitoring tools are unavailable.

---

## Security and Operating Boundaries

- Azure is the first fully supported cloud provider.
- AWS and GCP must use the same provider-independent service boundaries when introduced.
- Use least-privilege cloud permissions.
- Prefer read-only access for discovery, monitoring and security assessment.
- Enforce client isolation at the backend API and database layers.
- Validate authorization on every protected API.
- Encrypt credentials and sensitive data.
- Keep secrets out of source control, logs and container images.
- Record sensitive actions in the audit trail.
- Do not expose PHI or sensitive client information in notifications or AI prompts.
- Do not automatically deploy, modify or delete infrastructure.
- Do not automatically remediate security findings.
- Any future write or response action must require explicit authorization, impact preview, audit logging and verification.

---

## Development and Documentation Structure

Each major engine must have its own detailed `.md` specification in the project documentation folder.

Suggested structure:

```text
docs/
  MASTER_PRODUCT_REQUIREMENTS.md

  engines/
    architecture-designer.md
    infrastructure-monitoring-network-intelligence.md
    cybersecurity-engine.md
    ethical-hacker-engine.md
    cost-management.md

  shared-services/
    resource-inventory.md
    cloud-connection-management.md
    alerts-incidents.md
    evidence-reporting.md
    authentication-rbac-audit.md
    retention-archival.md

  integrations/
    open-source-security-tools.md
    monitoring-observability.md
    ai-integration.md

  workflows/
    end-to-end-platform-workflow.md
    development-and-release-workflow.md
```

The master document defines what the product is and how its parts work together.

The individual engine documents define the detailed implementation requirements for their respective areas.

Shared-service documents define reusable platform capabilities. They must not create duplicate implementations inside individual engines.

If an existing document or implementation already covers a capability, reference and reuse it instead of creating another specification or service.

---

## Codex Development Rules

Before implementing or modifying any capability:

- Inspect the existing repository and current V2.2 implementation.
- Read the master requirements and relevant engine `.md` files.
- Identify existing working code and dependencies.
- Classify proposed work as REUSE, ADAPT, MISSING, DEFER or DO NOT DUPLICATE.
- Check whether the capability already exists in another engine or shared service.
- Preserve working functionality.
- Do not create UI-only placeholders and mark them complete.
- Do not introduce unnecessary databases, workers, containers or services.
- Do not delete reference folders without dependency verification and approval.
- Implement database migrations and automated tests where required.
- Verify client isolation, RBAC, auditability and retention.
- Do not make live infrastructure changes without explicit approval.

Keep development aligned with the existing repository and approved branch/release process.

---

## Implementation Priority

Prioritize a stable, integrated platform over adding more independent modules.

Recommended sequence:

- Stabilize the application foundation, authentication, RBAC and client isolation.
- Stabilize Azure connections and shared resource inventory.
- Complete Architecture Designer integration with live inventory.
- Complete Infrastructure Monitoring and Network Intelligence.
- Complete Cybersecurity assessment and evidence workflows.
- Complete Ethical Hacker assessment records and approved scanner integrations.
- Integrate all engines with the existing Alerts & Incidents system.
- Reuse the existing Cost Management implementation.
- Complete shared reporting, audit and archival workflows.
- Add optional open-source tools and AI integrations without making them mandatory.
- Validate the full end-to-end workflow before expanding to AWS or GCP.

Do not start AWS or GCP implementation until the applicable Azure capabilities have been completed and manually validated.

---

## Definition of a Proactive MonitorAI Platform

MonitorAI is successful when an IT Manager can:

- See the health and status of all connected client environments.
- Understand which resources are unavailable, degraded or at risk.
- Identify network exposure and unusual traffic.
- Identify security weaknesses and vulnerabilities.
- Understand why a finding or alert was generated.
- See whether the underlying evidence is current and complete.
- Receive practical, prioritized recommendations.
- Track ownership, remediation and verification.
- Understand potential future capacity or availability problems.
- Review cost information using the existing Cost Management capability.
- Produce reliable technical and management reports.

The platform must be proactive without becoming unnecessarily complex.

**Final engineering principle: Reuse existing engines and services, collect only necessary evidence, detect issues early, explain risks clearly, recommend practical actions and retain human control over production changes.**
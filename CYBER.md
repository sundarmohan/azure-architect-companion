# Dedicated Core – Proactive Cloud Security, Threat Detection and Incident Response Engine

## Module Overview

Dedicated Core is MonitorAI's centralized cloud security management, continuous security assessment, proactive threat detection, and incident guidance capability.

It must function as more than a security dashboard. It must contain multiple lightweight backend engines that continuously evaluate connected cloud environments, identify suspicious activity, correlate security events, assess risks, and guide administrators through immediate actions.

The module must help administrators answer the following questions:

- Is my cloud environment secure?
- What security risks currently exist?
- Is something unusual happening in my production environment?
- Is the unusual activity a normal traffic spike, misconfiguration, suspicious activity, or a possible cyberattack?
- Which resources, applications, identities, and services are affected?
- How serious is the situation?
- What should I do immediately?
- What should I investigate next?
- Who should take responsibility?
- Has the issue been resolved?
- Can I prove what happened and what actions were taken?

The module must support Azure first, followed by AWS and GCP.

The implementation must be optimized for a small virtual machine. MonitorAI must not become a heavy security analytics platform that continuously downloads and processes large volumes of cloud logs locally.

The architecture must use native cloud security services, cloud APIs, lightweight rule-based detection, background jobs, event correlation, and external integrations wherever appropriate.

The module must have the following major capabilities:

- Cloud Security Posture Management (CSPM).
- Attack Surface Management.
- Network Security Assessment.
- Identity Security Assessment.
- Data Security Assessment.
- Secrets Security Assessment.
- Vulnerability Management.
- Patch Security Assessment.
- Threat Monitoring.
- Proactive Threat Detection.
- Security Event Correlation.
- Incident Detection and Triage.
- Incident Response Guidance.
- Security Risk Scoring.
- Security Findings Management.
- Remediation Tracking.
- Security Dashboards.
- Security Reporting.
- Security Assessment History.

## Module and Engine Architecture

Dedicated Core must be implemented as a user-facing module supported by independent backend engines.

The user interface must not perform security assessment or log processing directly.

### Dedicated Core – User Interface

- Provide a centralized security dashboard.
- Display security posture, scores, alerts, incidents, and findings.
- Display immediate security concerns prominently.
- Show what requires attention and what action is recommended.
- Allow administrators to investigate incidents.
- Provide access to assessment history and evidence.
- Provide remediation tracking.
- Provide security reports.
- Provide configuration for cloud connections, assessment profiles, detection rules, and notification settings.

### Security Assessment Engine

- Run scheduled and manual security configuration assessments.
- Evaluate connected cloud resources against defined security checks.
- Identify configuration weaknesses and security gaps.
- Retrieve relevant security recommendations from cloud providers.
- Produce findings with evidence and remediation guidance.
- Maintain assessment history and posture trends.
- Run checks asynchronously with limited resource consumption.

### Threat Detection Engine

- Process incoming security alerts and selected telemetry.
- Evaluate events against configurable detection rules.
- Identify abnormal traffic patterns and suspicious activity.
- Detect security events that require immediate investigation.
- Correlate related events where sufficient evidence exists.
- Generate actionable alerts.
- Prioritize critical events.

### Security Correlation Engine

- Correlate related security findings, alerts, resources, identities, and events.
- Identify when multiple individually low-risk events may indicate a larger security problem.
- Group related alerts into a common incident.
- Identify affected resources and possible attack paths from available evidence.
- Prevent duplicate incident creation for the same underlying activity.

### Incident Guidance Engine

- Evaluate the severity and context of a detected incident.
- Explain why the incident requires attention.
- Provide prioritized investigation and containment recommendations.
- Identify relevant cloud services and logs to inspect.
- Provide safe, provider-specific remediation guidance.
- Track investigation and response progress.
- Preserve evidence and decisions.
- Support human approval for any future response automation.

### Risk Scoring Engine

- Calculate explainable security posture and incident risk scores.
- Consider severity, exposure, exploitability, affected resources, and supporting evidence.
- Maintain score history.
- Explain score changes.
- Distinguish MonitorAI-generated scores from provider-generated scores.

### Data Retention and Archival Engine

- Provide centralized data lifecycle management for all MonitorAI modules.
- Archive eligible historical data to Azure Blob Storage.
- Maintain the seven-day database retention policy for transient and historical records.
- Clean up eligible database records after successful archival.
- Support historical retrieval from storage.
- Prevent unnecessary database growth.

## Provider Support

### Azure – Initial Implementation

Azure must be the first fully implemented provider.

- Support connecting multiple Azure tenants and subscriptions.
- Support subscription-level and resource-group-level assessments.
- Support Development, QA, UAT, Staging, and Production environments.
- Discover Azure resources dynamically using Azure Resource Manager APIs and Azure Resource Graph.
- Use Microsoft Defender for Cloud for supported security recommendations, alerts, and vulnerability information.
- Use Azure Policy APIs for supported policy compliance information.
- Use Microsoft Entra ID APIs for identity security assessment.
- Use Azure Monitor and Log Analytics for selected monitoring and security telemetry.
- Use Application Gateway WAF logs and configuration APIs where available.
- Use Azure Firewall logs and configuration APIs where available.
- Use Azure network security group and route configuration APIs.
- Use Azure Storage APIs for storage security assessment.
- Use Azure SQL APIs for supported database security assessment.
- Use Azure Key Vault APIs for vault configuration assessment.
- Use Azure Update Manager or supported patch assessment sources.
- Support approved integrations such as Qualys for vulnerability findings.
- Use native Azure security services wherever they reduce local processing requirements.

### AWS – Future Implementation

- Support multiple AWS accounts and regions.
- Use secure, read-only role-based connections.
- Discover resources using AWS APIs.
- Integrate with supported services such as Security Hub, GuardDuty, AWS Config, IAM Access Analyzer, Inspector, and Systems Manager.
- Support equivalent CSPM, identity, network, data, vulnerability, patch, and threat assessment capabilities.
- Normalize provider-specific findings into the common MonitorAI data model.

### GCP – Future Implementation

- Support multiple GCP organizations and projects.
- Use secure, read-only service account or federated authentication.
- Discover resources using Cloud Asset Inventory and supported GCP APIs.
- Integrate with Security Command Center, IAM, Cloud Logging, and VM Manager where available.
- Support equivalent CSPM, identity, network, data, vulnerability, patch, and threat assessment capabilities.
- Normalize provider-specific findings into the common MonitorAI data model.

### Common Provider Architecture

- Implement a provider abstraction layer.
- Keep provider-specific API operations inside provider adapters.
- Maintain a common assessment, findings, incident, scoring, and reporting model.
- Maintain provider-specific rule definitions.
- Maintain provider-specific permissions and API requirements.
- Allow additional providers and cloud services to be introduced without rewriting the common engines.
- Clearly identify unsupported checks and unavailable provider data.
- Never interpret unavailable data as a successful security assessment.

## Cloud Connection and Resource Discovery

- Integrate with the existing MonitorAI cloud connection functionality.
- Support multiple connections and subscriptions.
- Use secure authentication through managed identity, workload identity federation, service principals, or other supported provider mechanisms.
- Prefer least-privilege read-only access.
- Validate the connection before enabling assessment.
- Display connection status and permission coverage.
- Identify which security categories can be assessed using the granted permissions.
- Identify missing permissions for individual assessment categories.
- Allow users to select which subscriptions and environments should be assessed.
- Discover resources dynamically instead of relying on a fixed resource list.
- Retrieve newly created resources during subsequent synchronization.
- Support manual refresh and scheduled resource discovery.
- Maintain resource inventory snapshots.
- Associate findings with the corresponding cloud resource identifier.
- Support filtering by provider, tenant, subscription, resource group, project, region, environment, resource type, and tags.
- Support pagination and API throttling.
- Run discovery as background jobs.
- Display discovery progress, completion status, and failures.
- Retain previous successful inventory information when a new discovery job fails.
- Clearly display the last successful synchronization timestamp.
- Identify stale resource inventory.
- Do not require a cloud connection to use manually configured assessment definitions or review historical information.

## CSPM – Cloud Security Posture Management

- Continuously evaluate supported cloud resource configurations.
- Identify insecure configurations and deviations from approved security baselines.
- Assess subscription-level, resource-group-level, and resource-level configurations.
- Integrate with Microsoft Defender for Cloud recommendations where available.
- Integrate with Azure Policy compliance information.
- Assess supported Azure security controls.
- Identify resources with missing security configurations.
- Identify missing diagnostic settings.
- Identify missing monitoring and security logging.
- Assess encryption configuration.
- Assess network restrictions.
- Assess identity and access configuration.
- Identify unsupported or outdated configurations where reliable lifecycle information exists.
- Map checks to applicable security frameworks.
- Support configurable assessment profiles.
- Support different security requirements for Development, QA, UAT, and Production.
- Detect configuration changes between assessment runs.
- Identify newly introduced risks.
- Identify resolved findings.
- Identify recurring issues.
- Provide evidence for every finding.
- Display check status as Passed, Failed, Warning, Not Applicable, Not Assessed, or Assessment Error.
- Provide actionable remediation guidance.

### Security Framework Mapping

Support mappings to:

- Microsoft Cloud Security Benchmark.
- CIS Microsoft Azure Foundations Benchmark.
- NIST Cybersecurity Framework.
- NIST SP 800-53.
- ISO 27001.
- SOC 2.
- HIPAA Security Rule.

Framework mappings must be versioned and evidence-based.

MonitorAI must not claim that a technical configuration assessment independently establishes formal certification or regulatory compliance.

## Attack Surface Management

- Discover public IP addresses and public-facing resources.
- Identify resources with public network access enabled.
- Identify externally exposed application endpoints where configuration data is available.
- Identify internet-facing virtual machines and network interfaces.
- Identify exposed load balancers and Application Gateways.
- Identify publicly accessible App Services.
- Identify storage accounts with public access enabled.
- Identify databases with public network access.
- Identify Key Vaults with public network access.
- Identify management ports exposed through network security rules.
- Identify broad inbound and outbound network permissions.
- Identify potentially unnecessary public endpoints.
- Identify missing network restrictions.
- Associate public endpoints with their relevant cloud resources.
- Show the exposure path where resource relationship information is available.
- Display the exposure source, affected resource, severity, and recommendation.
- Distinguish public addressability from verified external reachability.
- Support approved external exposure verification integrations as a separately authorized capability.
- Do not perform unauthorized internet-wide scanning.
- Do not claim that a service is exploitable merely because it has a public IP.

## Network Security Assessment

- Discover virtual networks, subnets, NSGs, route tables, network interfaces, load balancers, and supported network appliances.
- Assess inbound and outbound NSG rules.
- Identify unrestricted access from the internet.
- Identify broad source and destination address ranges.
- Identify unnecessarily exposed SSH, RDP, database, and management ports.
- Identify missing NSG associations.
- Identify subnets without expected network controls.
- Assess route table configuration.
- Identify potentially risky default routes.
- Assess Azure Firewall configuration where supported.
- Assess Application Gateway configuration.
- Assess WAF policy configuration.
- Identify disabled or detection-only WAF protection where the selected baseline requires prevention.
- Assess WAF managed rule configuration.
- Identify potentially unsafe WAF exclusions.
- Assess private endpoint and private DNS configurations where applicable.
- Identify network flow logging gaps.
- Identify potentially weak network segmentation.
- Provide actionable recommendations with relevant resource details.
- Consider application dependencies before recommending restrictive network changes.

## Identity Security Assessment

- Integrate with Microsoft Entra ID using approved read-only permissions.
- Discover users, groups, service principals, managed identities, and role assignments.
- Identify highly privileged identities.
- Identify excessive permissions.
- Identify broad subscription and resource-group assignments.
- Identify permanent privileged assignments where the selected baseline requires review.
- Assess privileged identity configuration.
- Assess Conditional Access and MFA coverage where authorized.
- Identify stale role assignments when sufficient activity information exists.
- Identify inactive service principals where reliable activity evidence exists.
- Identify credentials approaching expiry.
- Identify expired application credentials.
- Identify risky external guest accounts and broad guest access.
- Identify excessive application permissions.
- Identify suspicious privilege changes where supported telemetry exists.
- Provide identity, assigned role, scope, activity evidence, and remediation guidance.
- Never retrieve passwords, access tokens, private keys, or authentication secrets.
- Do not classify an identity as inactive simply because sign-in logs are unavailable.

## Data Security Assessment

- Assess Azure Storage Accounts, Azure SQL, and other supported data services.
- Identify public storage access.
- Identify anonymous blob access where supported.
- Assess storage network restrictions.
- Assess secure transfer configuration.
- Assess encryption at rest.
- Assess customer-managed key configuration where applicable.
- Assess database public network access.
- Identify overly permissive database firewall rules.
- Assess supported database encryption and auditing settings.
- Assess backup configuration where available.
- Identify missing diagnostic logging.
- Assess supported retention and data protection configuration.
- Use configuration metadata and security service findings.
- Do not retrieve customer data, database rows, patient records, or ePHI.
- Do not retrieve storage account keys, database passwords, or encryption key contents.

## Secrets Security Assessment

- Assess Key Vault configuration.
- Identify public network access where inappropriate.
- Assess network ACLs.
- Assess private endpoint configuration.
- Assess soft-delete and purge-protection settings.
- Assess diagnostic logging.
- Assess RBAC and access policy configuration.
- Identify excessive Key Vault permissions.
- Identify expired or expiring secrets, keys, and certificates using metadata only.
- Identify missing rotation policies where supported.
- Integrate with approved source-code and secrets-scanning services.
- Never retrieve secret values.
- Never store secret values in findings, logs, evidence, reports, or database tables.

## Vulnerability Management

- Retrieve vulnerability findings from Microsoft Defender for Cloud and approved external scanners.
- Support Qualys integration where authorized API access and licensing are available.
- Provide an extensible integration framework for additional scanners.
- Retrieve vulnerability findings asynchronously.
- Normalize scanner findings into the MonitorAI vulnerability model.
- Capture CVE identifier, severity, CVSS score, affected resource, scanner source, first detection, last detection, and remediation guidance where available.
- Identify critical and high-severity vulnerabilities.
- Identify vulnerabilities with known exploitation indicators when reliable source data exists.
- Track vulnerability age.
- Track remediation SLAs.
- Group vulnerabilities by resource, subscription, environment, and application.
- Deduplicate findings from multiple scanner sources without losing source references.
- Track scanner synchronization status.
- Display scanner coverage.
- Distinguish between no vulnerability findings and no scan coverage.
- Do not run resource-intensive vulnerability scanning locally on the MonitorAI VM.

## Patch Security Assessment

- Retrieve patch assessment information from Azure Update Manager or supported sources.
- Identify missing security updates.
- Identify critical and overdue patches.
- Identify machines that have not reported patch status recently.
- Identify unsupported operating systems where lifecycle information is available.
- Display patch status by operating system, subscription, and environment.
- Support configurable patch-age thresholds.
- Track patch assessment timestamps.
- Distinguish compliant, non-compliant, reboot required, pending, unsupported, and unavailable states.
- Provide patch recommendations.
- Do not install patches or restart machines.
- Keep patch installation outside the Dedicated Core assessment engine.

# Proactive Threat Detection and Incident Response

## Purpose

This capability is one of the most important parts of Dedicated Core.

It must help administrators identify potentially malicious activity and understand what to do immediately.

The system must not wait for the next scheduled CSPM assessment to recognize a security alert from an integrated cloud security service.

It must use available event-driven notifications, provider alerts, selected telemetry, and configurable thresholds.

The module must support detection and guidance for:

- Unusual network traffic.
- Sudden increases in API requests.
- Repeated requests from a single source IP.
- Suspicious access patterns.
- Unusual authentication failures.
- Brute-force indicators.
- Suspicious administrative activity.
- Unexpected privilege escalation.
- Unexpected changes to network security rules.
- Public exposure changes.
- Suspicious storage access.
- Unusual database connection activity.
- Malware or suspicious workload alerts from supported security services.
- Vulnerability exploitation alerts where available.
- WAF security events.
- Firewall deny and allow patterns where relevant.
- Repeated access to sensitive application endpoints.
- Unexpected service or resource configuration changes.
- Security alerts from connected cloud providers.

### Detection Sources

Azure initial implementation should support selected data from:

- Microsoft Defender for Cloud.
- Azure Monitor.
- Log Analytics.
- Application Gateway WAF.
- Azure Firewall.
- Network security group flow logs or supported successor telemetry.
- Azure Activity Logs.
- Microsoft Entra sign-in logs.
- Microsoft Entra audit logs.
- App Service diagnostic logs.
- Azure SQL auditing and security alerts.
- Approved vulnerability scanner integrations.
- Other supported Azure security data sources.

The system must not assume that all data sources are configured.

For every detection category, it must display:

- Required source.
- Connection status.
- Permission requirements.
- Data availability.
- Last successful ingestion time.
- Detection capability status.
- Known coverage limitations.

If the required telemetry is not available, the interface must clearly state that the detection capability is not active or has limited coverage.

### Event-Driven and Threshold-Based Detection

- Support event-driven processing when the cloud provider offers event notifications or supported streaming integrations.
- Support scheduled polling when event-driven integration is unavailable.
- Support configurable thresholds for selected metrics.
- Allow thresholds to differ between Development, QA, UAT, and Production.
- Support baseline comparisons using recent historical activity where sufficient data exists.
- Detect sudden deviations from expected traffic or activity.
- Detect repeated authentication failures.
- Detect unusual request volume.
- Detect sudden increases in rejected or denied traffic.
- Detect suspicious access to sensitive endpoints when application telemetry provides the required evidence.
- Detect unusual administrative changes.
- Detect sudden changes in the number of public-facing resources.
- Support configurable time windows.
- Support threshold persistence to reduce false positives.
- Support alert suppression and deduplication.
- Support maintenance windows and approved exception rules.
- Support different thresholds for business-critical and non-production resources.

### Example Detection Scenario – Heavy Network Traffic

If an API normally receives 5,000 requests per hour and suddenly receives 80,000 requests per hour:

- Detect the unusual increase if the required telemetry is connected.
- Identify the affected application and endpoint.
- Identify top source IP addresses where logs provide that information.
- Identify request distribution and time range.
- Identify whether WAF rules are blocking or allowing the requests.
- Identify HTTP status code patterns where available.
- Identify whether backend CPU, memory, application response time, or database connections are also increasing.
- Check for related security alerts.
- Compare the event against the normal baseline.
- Determine whether the available evidence supports a traffic anomaly, suspicious activity, or possible attack.
- Assign a confidence level.
- Create an incident when the configured detection criteria are met.
- Provide immediate investigation and containment recommendations.

The system must not automatically label every traffic spike as a DDoS attack.

### Example Detection Scenario – Suspicious API Access

- Detect unusual request volume to selected API endpoints.
- Identify the affected endpoint.
- Identify source IPs and request patterns where available.
- Identify affected application resources.
- Check for related authentication and authorization failures.
- Correlate with WAF and application security alerts.
- Identify whether sensitive data endpoints are involved based on configured endpoint metadata.
- Generate a potential security incident when the detection criteria are met.
- Provide instructions to preserve relevant logs and investigate application-level access.
- Avoid retrieving patient information or other sensitive response payloads.

### Example Detection Scenario – Privileged Identity Change

- Detect changes to privileged role assignments when the relevant identity audit source is connected.
- Identify the affected identity.
- Identify the role and scope.
- Identify the actor responsible for the change where available.
- Identify the change timestamp.
- Check whether the activity matches an approved change record if that integration is available.
- Raise an alert if the change is unexpected or violates the configured policy.
- Recommend immediate verification of the change.
- Recommend reviewing recent sign-ins and related administrative activity.
- Do not automatically remove the role or disable the account.

## Security Event Correlation

- Correlate alerts from different security sources.
- Correlate related events by resource, identity, source IP, endpoint, subscription, and time window.
- Group multiple related alerts into a common incident.
- Identify related CSPM findings.
- Identify related attack surface findings.
- Identify related vulnerability findings.
- Identify relevant identity and network security issues.
- Identify possible sequences of suspicious activity.
- Provide a timeline of related events.
- Preserve original source identifiers and evidence.
- Assign a confidence level to correlations.
- Explain why events were grouped.
- Avoid treating unrelated events as one incident.
- Avoid creating duplicate incidents for the same ongoing event.
- Allow authorized users to manually link or unlink related events.

## Incident Management

Every detected security incident must be stored and managed independently from ordinary security findings.

Each incident must include:

- Incident identifier.
- Incident title.
- Incident description.
- Incident category.
- Severity.
- Confidence level.
- Detection source.
- First detected timestamp.
- Last activity timestamp.
- Affected client.
- Provider.
- Tenant and subscription.
- Affected resources.
- Affected identities.
- Related public IPs and endpoints where available.
- Related security findings.
- Related security alerts.
- Evidence references.
- Event timeline.
- Initial risk assessment.
- Recommended immediate actions.
- Assigned owner.
- Investigation status.
- Response status.
- Resolution summary.
- Closure timestamp.
- Post-incident review details.

Support incident categories such as:

- Suspicious network activity.
- Possible DDoS activity.
- Brute-force activity.
- Unauthorized access indicators.
- Privilege escalation.
- Suspicious API access.
- Public exposure.
- Malware or malicious activity.
- Data security alert.
- Vulnerability exploitation.
- Configuration tampering.
- Other security event.

Support incident severity:

- Critical.
- High.
- Medium.
- Low.
- Informational.

Support incident lifecycle:

- Detected.
- Triage Required.
- Investigating.
- Containment Recommended.
- Containment In Progress.
- Monitoring.
- Resolved.
- Closed.
- False Positive.

The incident status must be separate from the status of the source cloud provider's original alert.

## Incident Triage Engine

When an incident is detected, the system must prepare a concise triage summary.

The summary must answer:

- What happened?
- When did it start?
- Which resources are affected?
- Which identities or endpoints are involved?
- What evidence is available?
- How serious is the issue?
- Is the activity ongoing?
- What information is missing?
- What should the administrator check first?
- What immediate action is recommended?
- What should not be changed before further investigation?

The engine must calculate incident priority using:

- Source alert severity.
- Resource criticality.
- Production versus non-production environment.
- External exposure.
- Affected identity privilege level.
- Known vulnerability information.
- Event volume and duration.
- Available threat intelligence or exploitation indicators.
- Related findings.
- Confidence in the detection.

The system must explain the factors contributing to its priority.

## Incident Response Guidance

This capability must be designed around an administrator who may need immediate help during a stressful security event.

The incident screen must prioritize clear and actionable instructions rather than displaying a large amount of technical information without guidance.

### Immediate Response Panel

For every critical or high-severity incident, display:

- Incident summary.
- Current severity.
- Detection time.
- Whether activity is still being observed.
- Affected production resources.
- Immediate risk.
- Recommended first action.
- Investigation steps.
- Containment recommendations.
- Evidence preservation requirements.
- Escalation recommendation.

### Response Workflow

- Identify and validate the incident.
- Determine the affected resources and scope.
- Preserve relevant evidence and timestamps.
- Review source alerts and supporting telemetry.
- Assess whether the activity is ongoing.
- Recommend appropriate containment options.
- Require human approval before production changes.
- Record the approved action and responsible person.
- Verify whether the suspicious activity has stopped.
- Reassess affected resources.
- Document the outcome.
- Complete the post-incident review.

### Response Playbooks

Create reusable incident playbooks for:

- Heavy network traffic.
- Suspected DDoS attack.
- Suspicious API access.
- Repeated authentication failures.
- Suspected account compromise.
- Privileged role escalation.
- Public storage exposure.
- Public database exposure.
- Key Vault access anomaly.
- Vulnerability exploitation alert.
- Malware or suspicious workload alert.
- Unexpected firewall or NSG change.
- Suspicious administrative activity.

Each playbook must include:

- Incident description.
- Required evidence.
- Initial validation steps.
- Immediate investigation steps.
- Recommended containment options.
- Potential impact of each recommended action.
- Required approvals.
- Verification steps.
- Recovery guidance.
- Evidence retention requirements.
- Closure checklist.

Playbooks must provide provider-specific guidance.

### Production Safety

- Do not automatically block IP addresses.
- Do not automatically disable user accounts.
- Do not automatically modify NSG or firewall rules.
- Do not automatically disable public access.
- Do not automatically isolate virtual machines.
- Do not automatically stop applications.
- Do not automatically modify databases.
- Do not automatically rotate credentials.
- Do not automatically execute scripts.
- Do not automatically deploy Terraform.
- Require explicit authorization for any future active response integration.
- Record all approved actions and their outcomes.

The initial implementation is a detection, investigation, recommendation, and tracking engine, not an autonomous incident response system.

## Security Score and Risk Scoring

- Calculate an overall security posture score.
- Calculate individual category scores.
- Calculate incident risk scores separately from posture scores.
- Support tenant, subscription, account, project, environment, and resource-level views where sufficient evidence exists.
- Consider severity, exposure, exploitability, resource criticality, and assessment coverage.
- Use documented and versioned scoring formulas.
- Allow authorized administrators to configure scoring weights.
- Show the factors that changed a score.
- Maintain historical score snapshots.
- Distinguish MonitorAI scores from external provider scores.
- Never interpret unavailable evidence as a passing result.
- Display assessment coverage and data freshness alongside the score.
- Display a provisional or unavailable score if assessment coverage is insufficient.

## Security Findings Management

- Maintain a centralized findings repository.
- Avoid creating duplicate findings during repeated assessments.
- Associate each finding with the relevant resource, assessment, rule, and evidence.
- Record the first detected and last observed timestamps.
- Record severity and risk score.
- Record remediation guidance.
- Support owner assignment.
- Support due dates and remediation SLAs.
- Support comments and notes.
- Support evidence attachments.
- Support status updates.
- Support validation after remediation.
- Reopen findings when the issue is detected again.
- Support risk acceptance with justification, approver, expiry date, and compensating controls.
- Preserve finding history through the central archival service.

Finding lifecycle:

- New.
- Open.
- Acknowledged.
- In Progress.
- Pending Validation.
- Resolved.
- Risk Accepted.
- False Positive.
- Reopened.
- Closed.

## Remediation Tracking

- Convert findings into remediation tasks.
- Assign tasks to users or teams.
- Configure severity-based due dates.
- Display overdue remediation.
- Display approaching SLA deadlines.
- Provide remediation instructions.
- Provide relevant provider documentation.
- Provide reviewed configuration examples where appropriate.
- Require the user to review commands before execution.
- Allow supporting evidence to be attached.
- Allow the owner to request validation.
- Re-run the applicable security check to verify resolution.
- Distinguish manual closure from technically verified resolution.
- Maintain the complete remediation history.

## Security Dashboard

Provide a centralized dashboard with the following sections.

### Security Overview

- Overall security posture score.
- Security category scores.
- Total open findings.
- Critical and high-severity findings.
- New findings.
- Resolved findings.
- Accepted risks.
- Overdue remediation tasks.
- Last successful assessment.
- Assessment coverage.
- Cloud connection status.

### Threat and Incident Overview

- Active incidents.
- Critical incidents.
- High-severity incidents.
- Newly detected threats.
- Ongoing suspicious activity.
- Incidents requiring immediate attention.
- Incidents assigned to the current user.
- Incidents awaiting investigation.
- Incident response progress.

### Attack Surface Overview

- Total public-facing resources.
- Newly exposed resources.
- Public IP addresses.
- Exposed management ports.
- Publicly accessible storage and database resources.
- WAF configuration risks.
- Network security findings.

### Identity and Data Security

- Privileged identities.
- Excessive role assignments.
- Stale assignments with sufficient evidence.
- Identity configuration risks.
- Data exposure findings.
- Encryption configuration findings.
- Key Vault security findings.

### Vulnerability and Patch Overview

- Critical vulnerabilities.
- High vulnerabilities.
- Overdue vulnerabilities.
- Vulnerability scanner coverage.
- Patch compliance.
- Systems requiring security updates.
- Unsupported operating systems.

### Assessment and Data Health

- Last successful inventory synchronization.
- Last successful assessment.
- Last successful threat data ingestion.
- Failed assessment jobs.
- Missing permissions.
- Stale data sources.
- Unavailable security integrations.

Every dashboard metric must allow drill-down to its underlying resources, findings, incidents, or evidence.

## Notifications and Escalations

- Notify administrators about critical and high-severity incidents.
- Notify finding owners about new findings.
- Notify owners about overdue remediation.
- Notify administrators about new public exposure.
- Notify designated security personnel about suspicious privileged activity.
- Notify users about assessment failures.
- Notify users about cloud connection and permission failures.
- Notify users when a critical finding reopens.
- Support configurable notification rules.
- Support existing MonitorAI notification channels.
- Avoid repeated notifications for unchanged events.
- Maintain notification delivery history.
- Never include secrets or unnecessary sensitive data in notifications.

## Continuous Assessment and Background Processing

- Run periodic posture assessments.
- Run manual assessments when requested.
- Support event-driven assessment of selected security checks when relevant configuration changes are detected.
- Process incoming security events independently from scheduled CSPM assessments.
- Use background jobs for cloud discovery, assessment, event processing, correlation, and report generation.
- Support bounded concurrency.
- Support retry policies.
- Support partial results.
- Support job cancellation where safe.
- Prevent duplicate overlapping jobs where appropriate.
- Store job execution status and timestamps.
- Display the last successful execution separately from the last attempted execution.
- Preserve previous successful assessment data when a new assessment fails.
- Use incremental assessment where supported.
- Avoid downloading complete historical cloud logs on every execution.

## Small VM Resource Optimization

### Design Objective

MonitorAI must operate efficiently on a small virtual machine.

Dedicated Core must be designed as a lightweight control plane. It should consume cloud security information and perform targeted assessment and correlation rather than attempting to reproduce the processing capabilities of a full cloud SIEM or SOC platform.

### Processing Strategy

- Use cloud-native services for log collection and native threat detection wherever possible.
- Use Microsoft Defender for Cloud and other provider security services as primary sources for supported security alerts.
- Retrieve selected security telemetry rather than entire raw log datasets.
- Use API filters, time ranges, resource scopes, and incremental retrieval.
- Process events in small batches.
- Apply bounded worker concurrency.
- Use configurable polling intervals.
- Prioritize critical event processing over routine assessment jobs.
- Schedule full CSPM assessments during low-usage periods.
- Allow incremental checks between full assessments.
- Avoid unnecessary repeated API requests.
- Cache provider metadata where appropriate.
- Use database indexes and pagination.
- Avoid large in-memory datasets.
- Stream large data exports to storage.
- Generate reports asynchronously.
- Avoid executing large vulnerability scans locally.
- Avoid embedding large language models or local AI inference engines.
- Use external AI APIs only as an optional explanation service, with sensitive information minimized and appropriate approval.
- Ensure the system continues operating if an optional AI service is unavailable.

### Background Worker Controls

- Separate high-priority security event processing from normal scheduled assessments.
- Set configurable maximum worker concurrency.
- Limit memory consumption per job where practical.
- Process large scopes in smaller batches.
- Retry transient errors with backoff.
- Prevent one failed provider integration from blocking other jobs.
- Monitor queue length and processing delay.
- Provide controls to pause or reduce non-critical assessment workloads.
- Ensure critical alert processing is prioritized.
- Provide job failure and retry visibility.

### Resource Monitoring

MonitorAI must monitor its own operational resource usage.

Track:

- Application CPU utilization.
- Application memory utilization.
- Background worker memory utilization.
- Database CPU and storage consumption.
- Database connection count.
- Background job queue length.
- Job execution duration.
- Cloud API request volume.
- Archive job duration.
- Archive failures.
- Temporary disk usage.
- Storage account usage.

Provide warnings when MonitorAI's own infrastructure approaches configured resource limits.

### Deployment Flexibility

- Allow API, frontend, worker, and database components to be deployed separately where required.
- Allow background workers to run with low concurrency.
- Support a single-VM deployment for small environments.
- Allow workers to be moved to a separate compute environment in the future.
- Do not require a dedicated large VM for the initial implementation.
- Do not introduce additional infrastructure dependencies unless justified.
- Use the existing MonitorAI Docker and deployment architecture.
- Make worker concurrency and scheduling configurable through environment configuration or application settings.

## Centralized Data Retention and Archival Engine

### Objective

All MonitorAI modules must use one shared retention and archival mechanism.

This requirement applies to:

- Architecture Designer.
- Dedicated Core.
- Monitor.
- Compliance.
- Vulnerability integrations.
- Incident management.
- Reporting.
- Any future module.

No module should implement its own independent database cleanup logic.

The central retention service must ensure that the operational database does not become a permanent storage location for logs, historical snapshots, temporary job records, or large assessment evidence.

### Default Retention Policy

- The default database retention period for transient and historical operational records must be seven days.
- Records eligible for archival must be transferred to Azure Blob Storage before their database copies are deleted.
- Seven days refers to the maximum database retention period for eligible historical records, not the total retention period for archived evidence.
- Archived data retention must be configurable independently.
- Active application state and unresolved operational records must not be deleted simply because they are older than seven days.
- All modules must use the central retention policy configuration.

### Data Classification

Every module must classify data before storing it.

**Transient operational data**

Examples:

- Application logs.
- Background job execution logs.
- Temporary processing records.
- Integration synchronization logs.
- Temporary API response metadata.
- Debug and operational diagnostics.

Handling:

- Keep in the database for no more than seven days.
- Archive when required for audit or troubleshooting.
- Delete the database copy after successful archival or when its retention policy permits deletion.

**Historical assessment and monitoring data**

Examples:

- Resource inventory snapshots.
- Security assessment results.
- Monitoring metric history.
- Security score snapshots.
- Vulnerability scan history.
- Historical configuration comparisons.
- Historical compliance assessment details.

Handling:

- Archive to Blob Storage.
- Retain only the current operational view and necessary recent records in the database.
- Delete eligible historical database copies within seven days.
- Retrieve archived history when users request older data.

**Active operational records**

Examples:

- Unresolved security findings.
- Active incidents.
- Current architecture designs.
- Current cloud resource inventory.
- Active remediation tasks.
- Current user and role configuration.
- Current monitoring configuration.
- Active compliance policy configuration.

Handling:

- Retain in the database while needed for application functionality.
- Maintain only necessary current-state data.
- Archive older event and status history.
- Do not delete unresolved incidents or findings solely due to age.
- Do not delete current architecture designs or active application configuration.

**Audit and compliance evidence**

Examples:

- Incident investigation history.
- Approval records.
- Risk acceptance records.
- Remediation evidence.
- Compliance evidence.
- Security assessment reports.
- Administrative audit events.

Handling:

- Archive historical evidence to Blob Storage.
- Preserve the required searchable metadata and references in the database.
- Apply configurable archival retention according to organizational, contractual, and regulatory requirements.
- Never silently discard evidence required for an active incident or investigation.

### Blob Storage Architecture

Use Azure Blob Storage as the central archive destination initially.

Create a logical container and prefix structure for each module and data category.

Example:

```text
monitorai-archive/
    architecture-designer/
        designs/
        revisions/
        exports/

    dedicated-core/
        security-assessments/
        security-findings/
        incidents/
        threat-events/
        vulnerability-history/
        security-reports/

    monitor/
        metrics/
        alerts/
        monitoring-history/
        resource-snapshots/

    compliance/
        assessment-history/
        audit-evidence/
        reports/

    platform/
        application-logs/
        job-logs/
        integration-logs/
        archive-manifests/
```

The archive structure must support:

- Client or organization isolation.
- Provider and environment identification.
- Resource and subscription identification.
- Date-based partitioning.
- Module-specific retrieval.
- Data category identification.
- Archive versioning where required.
- Lifecycle management policies.

### Archive File Format

- Use JSON or JSON Lines for structured event and assessment records.
- Use CSV for suitable tabular exports.
- Use compressed JSONL or equivalent formats for large collections of records.
- Use original report formats for generated reports.
- Use ZIP packages for grouped export artifacts where appropriate.
- Include schema version and module version where relevant.
- Include archive timestamps and record ranges.
- Include a manifest for each archive batch.
- Include integrity verification metadata such as checksums.
- Avoid storing sensitive information that is not required for the archived record.

### Archival Workflow

- Identify records approaching their configured database retention limit.
- Group records by module, data category, tenant, and date.
- Export records in controlled batches.
- Write archive files to the appropriate Blob Storage location.
- Verify that the files were written successfully.
- Validate file size and checksum.
- Confirm the archive manifest was stored.
- Mark records as archived.
- Delete eligible database records only after successful archival verification.
- Update archival status.
- Record the result in the central retention audit history.
- Retry failed archival jobs safely.
- Alert administrators if records cannot be archived before the database retention deadline.

### Archival Failure Handling

- Never delete original records when archival fails.
- Retry transient storage failures.
- Avoid creating duplicate archive files during retries.
- Maintain archive job status.
- Identify records approaching retention expiry.
- Raise an operational warning when archival is delayed.
- Provide an administrative recovery mechanism.
- Preserve data until archival succeeds or an authorized retention decision is made.
- Do not allow an archival failure to silently cause permanent data loss.

### Historical Data Retrieval

- Provide a common historical data retrieval service.
- Allow each module to retrieve historical records from Blob Storage.
- Use metadata and archive manifests to identify the relevant archive files.
- Retrieve only the required date range and data category.
- Avoid loading complete archive datasets into application memory.
- Support pagination and streaming for large historical datasets.
- Display archived data separately from current operational data.
- Display original event timestamps and archive timestamps.
- Ensure historical access respects client and role-based permissions.
- Do not automatically restore all archived records into PostgreSQL.
- Support temporary export or viewing of historical information.
- Ensure temporary retrieval data is also subject to cleanup.

### Retention Administration

Provide a centralized Data Retention and Archival configuration area.

- Display the default seven-day database retention policy.
- Display module-specific retention eligibility.
- Display archival destination.
- Display last successful archival run.
- Display records archived.
- Display records deleted.
- Display pending archival records.
- Display archival failures.
- Display database storage usage.
- Display Blob Storage usage.
- Display cleanup job status.
- Allow authorized administrators to configure archival schedules.
- Allow authorized administrators to configure archive retention separately from database retention.
- Allow authorized administrators to configure data categories that require special handling.
- Maintain audit history for retention configuration changes.
- Prevent individual modules from bypassing the central retention service.

### Retention Job Scheduling

- Run archival jobs periodically.
- Run database cleanup after archival verification.
- Prefer low-usage windows for large cleanup operations.
- Use batch deletion.
- Use indexed date and archival status fields.
- Avoid long-running database transactions.
- Support retry and recovery.
- Provide job-level reporting.
- Support manual archival execution by authorized administrators.
- Support safe dry-run mode to preview eligible records.
- Provide a retention health check.

## Module Data Model

Use normalized models and reuse existing MonitorAI entities where appropriate.

### Cloud and Provider Models

- CloudProvider.
- CloudConnection.
- CloudScope.
- CloudResource.
- CloudResourceRelationship.
- ProviderCapability.
- ProviderPermission.
- IntegrationConnection.

### Security Assessment Models

- SecurityCheck.
- SecurityCheckVersion.
- AssessmentProfile.
- AssessmentRun.
- AssessmentJob.
- AssessmentResult.
- AssessmentEvidence.
- SecurityFinding.
- SecurityScoreSnapshot.
- FrameworkControl.
- FrameworkMapping.

### Threat Detection Models

- DetectionRule.
- DetectionRuleVersion.
- DetectionSource.
- DetectionBaseline.
- SecurityEvent.
- SecurityAlert.
- EventCorrelation.
- ThreatDetectionResult.

### Incident Models

- SecurityIncident.
- IncidentEvent.
- IncidentEvidence.
- IncidentResource.
- IncidentIdentity.
- IncidentTimeline.
- IncidentPlaybook.
- IncidentAction.
- IncidentAssignment.
- IncidentComment.
- IncidentResolution.
- IncidentReview.

### Remediation Models

- RemediationTask.
- RemediationHistory.
- RiskAcceptance.
- RiskApproval.
- FindingComment.
- FindingEvidence.

### Platform Retention Models

- DataRetentionPolicy.
- DataCategory.
- ArchiveJob.
- ArchiveManifest.
- ArchiveRecordReference.
- ArchiveIntegrityCheck.
- CleanupJob.
- RetentionAuditLog.
- HistoricalDataRetrievalJob.

All models must include the appropriate client or organization scope and enforce tenant isolation.

Use the existing database conventions and migrations. Do not duplicate existing MonitorAI entities unnecessarily.

## Backend Architecture and APIs

Follow the existing MonitorAI backend architecture.

Create reusable service layers for:

- Provider connections.
- Resource discovery.
- Security assessment.
- Detection rules.
- Event ingestion.
- Event correlation.
- Incident triage.
- Incident guidance.
- Risk scoring.
- Remediation tracking.
- Notification management.
- Archive management.
- Historical data retrieval.

Create APIs for:

- Cloud provider connection management.
- Cloud connection validation.
- Scope and resource discovery.
- Security assessment profiles.
- Security check catalog.
- Assessment initiation.
- Assessment job status.
- Assessment history.
- Security dashboard.
- Security score history.
- Security findings.
- Remediation tasks.
- Threat event ingestion.
- Threat alert retrieval.
- Detection rule management.
- Detection source health.
- Incident creation and management.
- Incident timeline.
- Incident triage.
- Incident playbooks.
- Incident response guidance.
- Incident assignment and status.
- Incident evidence.
- Risk acceptance and approval.
- Security reports.
- Scanner integrations.
- Framework mappings.
- Data retention policies.
- Archive job status.
- Archive manifests.
- Historical data retrieval.
- Database cleanup status.
- Retention audit history.

Backend requirements:

- Enforce authorization at every API.
- Enforce client and subscription isolation.
- Use pagination.
- Use asynchronous jobs for long-running operations.
- Use idempotency for repeated job requests where practical.
- Apply rate limiting.
- Apply retry policies.
- Avoid returning sensitive credentials or secret values.
- Validate all incoming data.
- Record correlation IDs for jobs and events.
- Maintain consistent error handling.
- Keep provider integrations separate from business logic.
- Use versioned API contracts where required.

## Frontend Requirements

Follow the existing MonitorAI UI design system.

Provide the following screens:

- Security Overview.
- Security Posture.
- Attack Surface.
- Network Security.
- Identity Security.
- Data Security.
- Secrets Security.
- Vulnerability Management.
- Patch Security.
- Threat Monitoring.
- Incident Management.
- Incident Details.
- Incident Timeline.
- Incident Response Guidance.
- Security Findings.
- Remediation Tracking.
- Assessment History.
- Security Reports.
- Cloud Connections.
- Scanner Integrations.
- Assessment Profiles.
- Detection Rules.
- Retention and Archival Health.

### Immediate Attention Experience

This screen is particularly important.

When an administrator opens MonitorAI during a possible attack, the application must not force them to navigate through multiple dashboards to understand the problem.

Display:

- Active critical incidents.
- Current high-risk alerts.
- Affected production resources.
- Whether activity is ongoing.
- The highest-priority recommended action.
- A short explanation of the evidence.
- A link to the incident timeline.
- A clear investigation checklist.
- Relevant supporting findings.

Use clear, concise language.

Separate confirmed provider alerts from MonitorAI detections and possible security incidents.

Show confidence and evidence limitations.

Do not overload the incident screen with every available log entry.

## Notifications and Incident Escalation

- Support immediate notification for critical incidents.
- Support high-priority notifications for serious suspicious activity.
- Support configurable notification recipients.
- Support notifications based on client, provider, environment, and incident severity.
- Support escalation if a critical incident remains unacknowledged.
- Support reminders for unresolved incidents.
- Support overdue remediation notifications.
- Support assessment and integration failure notifications.
- Avoid repeated notifications for unchanged events.
- Maintain notification history.
- Protect sensitive incident information in notifications.

## Role-Based Access Control

Integrate with the existing MonitorAI authentication and RBAC model.

Support permissions for:

- View security dashboard.
- View findings.
- View security evidence.
- View incidents.
- Manage cloud connections.
- Run assessments.
- Manage assessment profiles.
- Manage detection rules.
- Manage integrations.
- Assign findings.
- Assign incidents.
- Update incident status.
- View incident evidence.
- Add investigation notes.
- Approve risk acceptance.
- Generate reports.
- Export evidence.
- Manage retention configuration.
- View archival health.
- Retrieve historical records.

Restrict sensitive actions to authorized administrators.

Require explicit approval for any future active response capability.

## Security and Privacy Requirements

- Use least-privilege read-only cloud access for initial assessment and detection.
- Store credentials in a secure secrets management service.
- Encrypt sensitive information at rest and in transit.
- Never log tokens, passwords, secret values, or private keys.
- Never retrieve secret values as part of security assessment.
- Do not retrieve customer database rows or patient records.
- Do not store ePHI as security evidence.
- Store only the minimum information necessary to investigate an alert.
- Enforce tenant isolation.
- Protect archived evidence with appropriate access controls.
- Audit administrative operations.
- Protect incident evidence from unauthorized modification.
- Apply configurable evidence retention.
- Use secure API authentication and authorization.
- Require approval for future active response actions.

## Monitoring of MonitorAI Itself

Dedicated Core must also help administrators identify when MonitorAI is unable to perform its own security monitoring functions.

Track:

- Cloud connection failures.
- Missing cloud permissions.
- Failed security assessments.
- Delayed background jobs.
- Failed threat ingestion.
- Stale security data.
- Failed scanner integrations.
- Database storage consumption.
- Blob Storage archival failures.
- Cleanup job failures.
- Worker CPU and memory consumption.
- API response time.
- Queue processing delay.

Display a Monitoring Health status.

Possible states:

- Healthy.
- Degraded.
- Critical.
- Unavailable.

The system must never imply that security monitoring is healthy when critical data sources are unavailable or stale.

# Platform-Wide Database Retention Requirements

## Mandatory Requirement for All Modules

The seven-day database retention policy must be implemented as a shared platform capability.

This is not an optional feature of Dedicated Core.

Every current and future MonitorAI module must integrate with the same Data Retention and Archival Engine.

### Architecture Designer

- Keep current architecture designs and active configuration in the database.
- Archive historical revisions and older export history according to retention policy.
- Archive generated diagrams and historical artifacts to Blob Storage where appropriate.
- Preserve current designs.
- Never delete an active design merely because it is older than seven days.

### Dedicated Core

- Keep unresolved findings and active incidents in the database.
- Archive historical assessment details, event history, resolved finding history, and eligible incident evidence.
- Archive security reports and large evidence packages.
- Retain compact references and searchable metadata.
- Never delete unresolved incidents merely because they are older than seven days.

### Monitor

- Keep current monitoring configuration and resource state in the database.
- Archive historical metrics, raw monitoring logs, and old alert history.
- Retrieve historical metrics from Blob Storage when requested.
- Avoid storing high-volume raw telemetry permanently in PostgreSQL.

### Compliance

- Keep current policy configuration, control mappings, and active compliance state in the database.
- Archive historical assessment evidence, old training records where retention rules permit, and previous report versions.
- Retain searchable audit metadata and references.
- Apply separate evidence retention policies based on organizational requirements.

### Future Modules

- All future modules must declare their data categories.
- All historical and transient data must use the common retention service.
- Every new module must provide archive and retrieval integration.
- No module may create an independent database cleanup implementation.
- Database retention eligibility must be defined at the data category level.

## Database Retention Safety Rules

- Seven days is the maximum database retention for eligible historical and transient records.
- Current application state must be retained as long as it is needed.
- Unresolved incidents and findings must remain available.
- Active configuration must remain available.
- Archive verification must happen before database deletion.
- Failed archival must prevent deletion.
- Database cleanup must be auditable.
- Historical data must remain retrievable through the application.
- Archive retention must be configurable.
- Legal holds and active incident preservation must override routine archival deletion when applicable.
- No data may be deleted without a valid retention policy and eligibility check.

# Implementation Phases

## Phase – Platform Foundation

- Review the existing MonitorAI architecture and reusable cloud connection functionality.
- Review existing database models and identify reusable entities.
- Implement provider abstraction.
- Implement centralized background job processing.
- Implement the Data Retention and Archival Engine.
- Implement Azure Blob Storage integration.
- Implement archive manifests and integrity verification.
- Implement safe database cleanup.
- Apply the seven-day retention policy to eligible historical and transient data.
- Implement retention monitoring and administrative visibility.
- Validate that existing modules can use the shared retention service.

## Phase – Azure Security Assessment

- Implement Azure cloud connection integration.
- Implement resource discovery.
- Implement security check registry.
- Implement CSPM assessment.
- Implement attack surface assessment.
- Implement network security assessment.
- Implement identity security assessment.
- Implement data security assessment.
- Implement Key Vault assessment.
- Implement assessment profiles.
- Implement security findings.
- Implement security scoring.
- Implement security dashboard.
- Implement assessment history.

## Phase – Threat Detection

- Integrate Microsoft Defender for Cloud alerts.
- Integrate selected Azure Monitor and Log Analytics data sources.
- Integrate Application Gateway WAF telemetry.
- Integrate Azure Firewall telemetry where available.
- Integrate relevant Azure Activity and Entra audit data.
- Implement event ingestion.
- Implement configurable detection rules.
- Implement threshold-based anomaly detection.
- Implement event deduplication.
- Implement event correlation.
- Implement incident creation.
- Implement immediate attention dashboard.

## Phase – Incident Response Guidance

- Implement incident triage.
- Implement incident severity and confidence scoring.
- Implement incident timelines.
- Implement investigation checklists.
- Implement response playbooks.
- Implement containment recommendations.
- Implement human approval and response tracking.
- Implement evidence management.
- Implement incident reporting.
- Implement notifications and escalations.

## Phase – Vulnerability and Patch Integrations

- Integrate Microsoft Defender for Cloud vulnerability information.
- Integrate Azure Update Manager or supported patch data.
- Implement the common vulnerability integration framework.
- Integrate Qualys where API access and licensing permit.
- Implement vulnerability prioritization.
- Implement patch posture dashboards.
- Implement vulnerability and patch reports.

## Phase – Compliance and Reporting

- Implement framework mappings.
- Implement security assessment reports.
- Implement incident reports.
- Implement historical security score reports.
- Implement evidence export.
- Implement audit history.
- Implement archival retrieval for historical reports and evidence.

## Phase – Optimization and Expansion

- Validate operation on the existing small VM.
- Optimize background worker concurrency.
- Optimize database queries.
- Validate database retention and archival behavior.
- Validate Blob Storage retrieval.
- Validate monitoring health and failure handling.
- Add AWS provider integration.
- Add GCP provider integration.
- Expand provider-specific detection and response playbooks.

# Acceptance Criteria

## Security Assessment

- Users can connect Azure environments using secure read-only access.
- The application can discover subscriptions and resources dynamically.
- Users can initiate scheduled and manual assessments.
- Assessment jobs run asynchronously.
- Each assessment produces explainable results and evidence.
- Missing assessment information is not treated as a passing result.
- Security scores include assessment coverage and freshness.
- Users can identify newly introduced and resolved risks.
- Users can assign and track remediation tasks.

## Threat Detection

- The system can ingest alerts from supported Azure security sources.
- The system can process selected telemetry without requiring complete raw log ingestion.
- The system can detect configured traffic and activity anomalies when the required telemetry is available.
- The system can correlate related events.
- The system can create incidents from configured detection criteria.
- The system can identify affected resources and related evidence.
- The system can distinguish a suspicious event from a confirmed attack.
- The system can identify missing or stale detection sources.
- Critical incidents can be prioritized for immediate attention.

## Incident Response

- Every incident has a summary, severity, evidence, affected resources, and timeline.
- The incident screen provides clear immediate investigation steps.
- The incident guidance engine provides prioritized recommendations.
- Response playbooks cover the initial supported incident categories.
- Actions and decisions are recorded.
- Incident ownership and status can be tracked.
- Resolution can be verified and documented.
- The system does not automatically modify production resources.
- Human approval is required for any future active response integration.

## Small VM Optimization

- The system can perform routine assessments without blocking the application.
- Background processing uses configurable concurrency.
- Critical event processing receives higher priority than routine jobs.
- Large datasets are processed in batches.
- The system does not require local large-scale log analytics.
- The system does not require local AI model inference.
- Vulnerability scanning is delegated to approved cloud or external services.
- Application CPU, memory, job queue, and database consumption can be monitored.
- Failure of an optional integration does not stop other assessment capabilities.

## Retention and Archival

- All modules use the centralized retention service.
- Eligible transient and historical records are archived within the configured seven-day database retention policy.
- Archive files are verified before database copies are deleted.
- Failed archival prevents deletion.
- Active configuration remains available.
- Unresolved incidents and findings remain available.
- Historical records can be retrieved from Blob Storage.
- Database cleanup runs in controlled batches.
- Archive jobs and cleanup jobs are auditable.
- Administrators can monitor retention health.
- New modules cannot bypass the central retention mechanism.

# Explicit Non-Goals

- Dedicated Core is not intended to replace Microsoft Defender for Cloud.
- Dedicated Core is not a full SIEM replacement.
- Dedicated Core is not a full SOC platform.
- Dedicated Core is not an endpoint detection and response platform.
- Dedicated Core is not an autonomous penetration testing platform.
- Dedicated Core must not automatically execute production remediation.
- Dedicated Core must not automatically block network traffic.
- Dedicated Core must not automatically disable identities.
- Dedicated Core must not automatically modify firewall or NSG configurations.
- Dedicated Core must not automatically stop applications or workloads.
- Dedicated Core must not retrieve secret values.
- Dedicated Core must not collect customer database contents or ePHI.
- Dedicated Core must not run large-scale vulnerability scans locally.
- Dedicated Core must not depend on a locally hosted large language model.
- The initial implementation must not require a large dedicated VM.
- The Data Retention and Archival Engine must not delete active operational records merely to enforce a seven-day historical retention limit.

# Expected Final Outcome

Dedicated Core must become MonitorAI's proactive cloud security and incident guidance capability.

An administrator should be able to open MonitorAI and quickly understand:

- The overall security posture of connected environments.
- Whether any critical security issue requires immediate attention.
- Whether suspicious activity is currently being observed.
- Which production resources are affected.
- What evidence supports the detection.
- What the administrator should do first.
- What further investigation is required.
- Which team or person owns the issue.
- Whether the issue has been resolved.

The platform must provide continuous security assessment, event-driven threat detection where supported, incident correlation, practical response guidance, remediation tracking, and historical reporting.

The system must remain lightweight enough for the existing small VM by relying on native cloud security services, filtered telemetry, background processing, and external integrations.

The centralized Data Retention and Archival Engine must ensure that all MonitorAI modules maintain the seven-day database retention policy for eligible historical and transient records while preserving current application state and securely archiving historical information in Azure Blob Storage.

The final architecture must be extensible, provider-independent at the common engine level, secure by default, auditable, and suitable for future expansion into AWS and GCP.
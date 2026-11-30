# Ethical Hacking Engine – Dedicated Core Module

## Module Overview

The Ethical Hacking Engine is a dedicated security assessment module within MonitorAI. It provides a centralized application feature for managing authorized ethical hacking and security assessment activities across clients, applications, environments, APIs, endpoints, and approved IP ranges.

This module is separate from the Codex Ethical Hacker agent.

The Ethical Hacking Engine is primarily an **assessment management, authorization, findings management, evidence tracking, remediation, and reporting platform**. It must maintain a clear record of what was authorized, what was assessed, which tools were used externally, what findings were identified, and how those findings were remediated and retested.

The module must support security assessments performed by internal security teams, authorized penetration testers, and approved external security vendors.

**Important Phase 5 implementation boundary:** MonitorAI must not initiate or execute active security testing, run scanners, perform exploitation, or collect raw sensitive evidence. Testing and tool execution take place outside MonitorAI. MonitorAI manages authorization and scope, imports sanitized findings from approved tools, tracks remediation, and generates assessment reports.

---

## Module Objectives

- Establish a centralized location for managing authorized security assessments.
- Maintain documented authorization before security testing begins.
- Define and enforce assessment scope, exclusions, environments, targets, and testing windows.
- Maintain a record of applications, APIs, endpoints, IP ranges, and infrastructure included in an assessment.
- Record the attack surface identified by human-led or externally executed assessment activities.
- Support passive reconnaissance records and configuration review results.
- Import sanitized vulnerability findings from approved security tools.
- Provide consistent severity and risk classification.
- Track findings from identification through remediation and retesting.
- Maintain assessment history and audit records.
- Generate technical reports for security teams and executive reports for management and clients.
- Maintain strict client and environment isolation.
- Avoid unnecessary infrastructure consumption by keeping collection and scanning outside MonitorAI.

---

## Module Architecture

The Ethical Hacking Engine must consist of a user-facing application module and supporting backend services.

### User-facing application module

The frontend must provide:

- Assessment dashboard.
- Assessment creation and management.
- Authorization and scope management.
- Target and exclusion management.
- Assessment window management.
- Attack surface inventory.
- Imported findings dashboard.
- Finding details and evidence metadata.
- Remediation tracking.
- Retesting management.
- Assessment reports.
- Audit history and activity logs.
- Configuration for approved security tool integrations and import formats.

### Backend services

The backend must provide:

- Assessment Management Service.
- Authorization and Scope Validation Service.
- Target and Environment Management Service.
- Finding Import Service.
- Finding Deduplication Service.
- Risk and Severity Classification Service.
- Remediation Tracking Service.
- Retest Management Service.
- Report Generation Service.
- Audit Logging Service.
- Client Isolation and RBAC Enforcement.
- Data Retention and Archival Integration.

The backend must validate all imported data, authorization references, assessment ownership, client boundaries, and finding lifecycle transitions.

---

## Assessment Management

Users must be able to create and manage security assessments.

### Create an assessment

The assessment creation workflow must capture:

- Assessment name.
- Assessment reference ID.
- Client.
- Project or application group.
- Environment.
- Assessment type.
- Assessment objective.
- Assessment description.
- Assessment owner.
- Assigned security team or external assessor.
- Assessment start date.
- Assessment end date.
- Testing window.
- Authorization reference.
- Assessment status.
- Scope approval status.

### Assessment types

Support the following assessment categories:

- External network security assessment.
- Internal network security assessment.
- Web application security assessment.
- API security assessment.
- Cloud security assessment.
- Infrastructure security assessment.
- Configuration security review.
- Vulnerability assessment.
- Combined security assessment.

The assessment type must help organize the work and reports. It must not automatically authorize any testing activity.

### Assessment lifecycle

Support the following assessment statuses:

- Draft.
- Awaiting Authorization.
- Authorized.
- Scheduled.
- In Progress.
- Findings Review.
- Remediation.
- Retesting.
- Completed.
- Cancelled.
- Expired.

Only authorized assessments may be marked as approved for the relevant testing activities. An assessment marked Authorized does not permit testing outside its explicitly approved scope or window.

---

## Authorization and Scope Management

Authorization is a mandatory control for the Ethical Hacking Engine.

MonitorAI must maintain a documented authorization record before an assessment can be approved for testing.

### Authorization details

Capture:

- Client authorization reference.
- Authorization document name or reference.
- Authorizing organization.
- Authorized representative.
- Authorization date.
- Authorization validity period.
- Approved testing activities.
- Approved environments.
- Approved applications and targets.
- Approved IP ranges.
- Approved domains and subdomains, where applicable.
- Approved API endpoints or endpoint groups.
- Approved testing window and timezone.
- Emergency contact details or reference.
- Special restrictions.
- Approval status.
- Reviewer and approval timestamp.

MonitorAI should store authorization references and metadata. It must not require the storage of confidential authorization documents if a secure external document repository is used.

### Authorization approval

- Assessment owners may prepare authorization details.
- An authorized reviewer must approve the scope.
- Approval must be recorded with the reviewer, timestamp, and decision.
- Any scope modification after approval must create a new revision.
- Material changes to targets, testing activities, exclusions, or testing windows must require reapproval.
- Expired authorization must automatically change the assessment's authorization status to Expired.
- Cancelled or expired authorization must prevent the assessment from being treated as currently approved for testing.
- MonitorAI must never assume that an old authorization applies to a new assessment.

### Scope definition

The scope must support:

- Client.
- Subscription or cloud account reference, if applicable.
- Environment.
- Application.
- Application URL or approved domain.
- API base URL.
- Individual API endpoints or endpoint groups.
- Approved IP addresses.
- Approved IP ranges in CIDR format.
- Network segments.
- Approved ports and services.
- Approved infrastructure targets.
- Assessment-specific notes.

### Exclusions

Users must be able to explicitly record excluded targets and activities.

Examples:

- Third-party services.
- Shared infrastructure.
- Payment gateway systems.
- Production databases.
- Customer-owned systems outside the authorization.
- Specific IP addresses or network ranges.
- Destructive testing.
- Denial-of-service testing.
- Social engineering.
- Credential attacks.
- Data extraction.
- Any activity not explicitly approved.

Exclusions must be displayed prominently in the assessment details and included in exported reports.

### Scope validation

MonitorAI must validate the assessment configuration before approval.

Validation should check:

- At least one authorized target is defined.
- Authorization is available and valid.
- Assessment dates fall within the authorization period.
- Testing windows are defined.
- Exclusions are recorded.
- The assessment is associated with the correct client.
- Production environments have separate explicit authorization.
- No target is simultaneously included and excluded without a documented resolution.
- Required approval is completed.

Scope validation in MonitorAI is a management control. It does not establish that an external scanner or testing tool has technically enforced the scope.

---

## Environment and Target Management

The module must support multiple environments and target types.

### Supported environments

- Development.
- QA.
- UAT.
- Staging.
- Production.
- Disaster Recovery.
- Other client-defined environments.

### Target categories

- Web applications.
- APIs.
- Public IP addresses.
- Private IP addresses.
- Domains and subdomains.
- Network ranges.
- Cloud resources.
- Servers and infrastructure.
- Databases.
- Network devices.
- Other explicitly authorized assets.

### Target records

Each target should contain:

- Target ID.
- Client ID.
- Assessment ID.
- Environment.
- Target type.
- Target name.
- Target address or identifier.
- Description.
- Scope status.
- Authorization reference.
- Inclusion or exclusion status.
- Notes.
- Created date.
- Last updated date.

Targets must be associated with an assessment and client. A target belonging to one client must never become visible to another client unless an explicitly authorized cross-client relationship exists.

### Production environment protection

Production testing must require separate explicit authorization.

The system must:

- Display a clear Production indicator.
- Record production-specific approval.
- Record the approved testing window.
- Record production-specific exclusions and restrictions.
- Require additional reviewer approval according to configured policy.
- Prevent an assessment from inheriting production approval from a development, QA, UAT, or staging assessment.

MonitorAI must not permit a production assessment to be represented as authorized solely because the same application has been approved in another environment.

---

## Attack Surface Management

The Ethical Hacking Engine must provide a structured view of the attack surface associated with an assessment.

The module is not required to discover targets by running scans. It records attack surface information obtained through approved external activities or human-led assessment.

### Attack surface categories

- Public-facing applications.
- Application URLs.
- API endpoints.
- Approved public IP addresses.
- Approved network ranges.
- Exposed ports and services.
- DNS records and subdomains.
- Cloud resources.
- Network entry points.
- Authentication entry points.
- External integrations.
- Other approved assets.

### Attack surface records

For each discovered or reported asset, capture:

- Asset name.
- Asset type.
- Address or identifier.
- Associated application.
- Environment.
- Discovery source.
- Discovery date and time.
- Assessment reference.
- Assessor or tool reference.
- Scope status.
- Verification status.
- Notes.
- Related findings.

### Attack surface classification

Each asset should be classified as:

- In Scope.
- Excluded.
- Pending Validation.
- Out of Scope.
- Not Verified.

The system must not automatically treat an asset as authorized simply because it was discovered during reconnaissance.

Any newly identified target must be checked against the approved scope before it is included in an assessment.

---

## Passive Reconnaissance and Configuration Review

The module must support recording passive reconnaissance and configuration review activities.

Examples of assessment activities include:

- Reviewing publicly available DNS information.
- Reviewing domain and subdomain inventories.
- Reviewing TLS certificate configuration.
- Reviewing HTTP security headers.
- Reviewing exposed service information obtained through approved sources.
- Reviewing cloud resource configurations.
- Reviewing security group and network access rules.
- Reviewing application authentication configuration.
- Reviewing API documentation and access-control configuration.
- Reviewing security-related configuration evidence.

For each activity, record:

- Activity name.
- Activity type.
- Assessment reference.
- Target.
- Assessor.
- Activity date and time.
- Methodology.
- Tool or source, if applicable.
- Result summary.
- Related findings.
- Notes.

The module must distinguish between:

- Passive information collection.
- Configuration review.
- Active testing.
- Vulnerability scanning.
- Manual verification.

The Phase 5 application must only manage records of these activities. It must not execute reconnaissance or testing commands.

---

## Exposed Ports and Services Assessment

The module must support recording exposed ports and services identified by authorized external assessment activities.

### Port and service details

Capture:

- Target IP or hostname.
- Port number.
- Protocol.
- Service name.
- Service version, if known.
- Exposure type.
- Public or private accessibility.
- Discovery timestamp.
- Discovery source.
- Assessment reference.
- Scope verification status.
- Associated finding.
- Assessor notes.

### Exposure classification

Support classifications such as:

- Expected Exposure.
- Unexpected Exposure.
- Restricted Exposure.
- Potentially Vulnerable Service.
- Unverified Exposure.

The module must not automatically classify every open port as a vulnerability. The assessment result must consider the intended architecture, approved exposure, service purpose, and supporting evidence.

---

## Vulnerability Assessment and Security Tool Integrations

The Ethical Hacking Engine must support importing findings from approved external security tools.

### Supported integration approach

For Phase 5:

- Collection and tool execution happen outside MonitorAI.
- MonitorAI receives sanitized findings through a controlled import process.
- Imports must use a documented JSON schema.
- Tool-specific results must be normalized into a common finding model.
- Raw scanner output and unrestricted sensitive evidence must not be uploaded.
- Importing data must not trigger a scan or execute any external command.
- The import service must validate all fields before saving records.

### Security assessment tool categories

The data model and import architecture should be extensible for findings from:

- Network vulnerability scanners.
- Web application security scanners.
- API security testing tools.
- Cloud security assessment tools.
- Container and image security scanners.
- Infrastructure configuration assessment tools.
- Source code security tools.
- Dependency and software composition analysis tools.
- Manual penetration testing reports.

The Phase 5 implementation must not require direct execution integrations with these tools.

### Import metadata

Every imported finding must retain:

- Source tool name.
- Source tool version.
- External finding ID, if available.
- Assessment reference.
- Target reference.
- Finding title.
- Finding description.
- Severity.
- Observation timestamp, if supplied.
- Import timestamp.
- Methodology.
- Sanitized evidence summary.
- Affected component or endpoint.
- External reference or vulnerability identifier, if supplied.

### Import security controls

- Accept only the documented import schema.
- Validate JSON structure, field types, lengths, and allowed values.
- Enforce client and assessment ownership.
- Reject findings associated with an unauthorized assessment.
- Reject or quarantine out-of-scope targets for manual review.
- Reject unsupported or unexpected fields where they could introduce unsafe content.
- Apply file size and record count limits.
- Prevent executable content, scripts, or commands from being processed.
- Prevent imported content from changing authorization or assessment approval.
- Record the importing user and timestamp.
- Record import success, failure, and rejected records.
- Provide an import summary after processing.

### Import result

After an import, show:

- Total records received.
- Successfully imported findings.
- Duplicate findings.
- Rejected findings.
- Findings requiring scope review.
- Validation errors.
- Import timestamp.
- Source tool and version.

A failed import must not leave partially processed data in an inconsistent state. Use transaction handling or an equivalent safe import strategy.

---

## Standardized Finding Management

All findings must be normalized into a common MonitorAI finding structure regardless of their original source.

### Finding details

Each finding must contain:

- Finding ID.
- Assessment ID.
- Client ID.
- Environment.
- Target ID.
- Application or service.
- Finding title.
- Finding description.
- Finding category.
- Technical impact.
- Business impact.
- Severity.
- Risk score, where available.
- Confidence level.
- Source tool.
- Source tool version.
- External finding ID.
- Methodology.
- Observation timestamp.
- Import timestamp.
- Sanitized evidence summary.
- Affected endpoint, asset, or component.
- Recommended remediation.
- Assigned owner.
- Remediation due date.
- Lifecycle status.
- Retest notes.
- Closure reason.

### Finding categories

Support the following categories:

- Network Security.
- Web Application Security.
- API Security.
- Authentication and Authorization.
- Access Control.
- Cloud Configuration.
- Infrastructure Vulnerability.
- Operating System Vulnerability.
- Database Security.
- Encryption and Data Protection.
- TLS and Certificate Security.
- Exposed Services.
- Information Disclosure.
- Security Misconfiguration.
- Dependency and Software Vulnerability.
- Other.

### Severity classification

Support the following severity levels:

- Critical.
- High.
- Medium.
- Low.
- Informational.

Where an external tool provides a severity or CVSS score, preserve the original value and source.

MonitorAI may provide a normalized severity based on configurable rules, but it must retain the original severity and explain any normalization.

Do not silently change an imported severity.

### Risk classification

Risk assessment should consider:

- Technical severity.
- Asset criticality.
- Internet exposure.
- Environment.
- Exploitability information, if provided.
- Potential business impact.
- Data sensitivity classification, if supplied.
- Existing compensating controls.
- Confidence in the finding.

The risk score must be explainable. Users must be able to understand why a finding has been classified as Critical, High, Medium, Low, or Informational.

Risk classification must not claim that a vulnerability has been exploited unless verified evidence supports that conclusion.

---

## Finding Deduplication

The system must avoid creating duplicate findings when the same tool results are imported multiple times.

### Deduplication logic

Use the following combination where available:

- Assessment ID.
- Source tool.
- External finding ID.

If an external finding ID is unavailable, use a carefully defined fallback based on:

- Assessment.
- Target.
- Finding category.
- Normalized finding title or identifier.
- Affected endpoint or component.

The fallback must not merge unrelated findings merely because they have similar titles.

### Duplicate handling

When a duplicate is detected:

- Do not create a second finding.
- Record the new import occurrence.
- Update permitted observation metadata.
- Preserve previous finding history.
- Do not overwrite remediation notes or human verification results.
- Show the duplicate count in the import summary.

The system must preserve the original source details and maintain an audit trail of updates.

---

## Finding Lifecycle and Remediation Tracking

Every finding must follow a controlled lifecycle.

<escape>1. Open
2. Confirmed
3. In Remediation
4. Ready for Retest
5. Closed</escape>

### Open

- Finding has been imported or recorded.
- Finding is awaiting review and verification.
- Assigned owner may be pending.
- The finding must not be treated as confirmed solely because it was imported.

### Confirmed

- An authorized reviewer has reviewed the finding.
- The finding is accepted as valid.
- Severity and business impact have been reviewed.
- An owner and remediation due date should be assigned.

### In Remediation

- Finding has been assigned for corrective action.
- Remediation activity is in progress.
- Owner must provide progress updates.
- Remediation notes must be recorded.

### Ready for Retest

- The remediation owner indicates that corrective action is complete.
- The finding is waiting for validation by an authorized assessor.
- The system must retain the original finding and evidence metadata.

### Closed

- An authorized reviewer or assessor has recorded a successful retest or approved closure decision.
- Closure reason must be recorded.
- Retest date and reviewer must be captured.
- Closure must not occur solely because the remediation owner marked the work complete.

### Additional lifecycle controls

- Every status change must be audited.
- Record previous status and new status.
- Record who made the change.
- Record the change timestamp.
- Require a reason or note for significant lifecycle transitions.
- Prevent invalid status transitions.
- Preserve all historical remediation and retest notes.
- Reopened findings must retain their previous closure history.

### Remediation assignment

Each finding must support:

- Assigned owner.
- Responsible team.
- Priority.
- Due date.
- Remediation plan.
- Remediation notes.
- Target remediation date.
- Current remediation status.
- Last updated timestamp.
- Escalation status.

### Overdue findings

The dashboard must identify:

- Overdue Critical findings.
- Overdue High findings.
- Findings without an owner.
- Findings without a remediation due date.
- Findings in remediation beyond the expected period.
- Findings awaiting retest.
- Findings reopened after closure.

Configurable reminders and escalation policies may be used, subject to notification permissions.

---

## Retesting Management

The module must maintain a record of retesting performed outside MonitorAI.

### Retest details

Capture:

- Finding ID.
- Assessment ID.
- Retest date.
- Retest performed by.
- Retest methodology.
- Retest result.
- Tool name and version, if applicable.
- Sanitized retest evidence summary.
- Retest notes.
- Final decision.

### Retest outcomes

Support:

- Passed.
- Failed.
- Partially Remediated.
- Unable to Verify.
- Not Applicable.

### Retest rules

- A finding must not be closed without an authorized closure decision.
- Failed retests must return the finding to In Remediation.
- Partially remediated findings must remain open for additional work.
- Unable to Verify must require an explanation.
- A new observation must be retained in the finding history.
- The original finding must not be deleted when a retest fails.

MonitorAI records retest results; it does not perform the retesting itself.

---

## Evidence and Assessment Audit Trail

The module must maintain a traceable record of assessment activities and imported finding metadata.

### Evidence metadata

For Phase 5, MonitorAI must capture sanitized evidence summaries and references rather than raw sensitive evidence.

Capture:

- Evidence reference ID.
- Related assessment.
- Related finding.
- Evidence description.
- Evidence type.
- Source tool.
- Tool version.
- Observation timestamp.
- Import timestamp.
- Methodology.
- Assessor.
- Evidence classification.
- Sanitization status.
- External evidence reference, where approved.

### Evidence restrictions

- Do not upload raw scanner output.
- Do not store unrestricted packet captures.
- Do not store raw database dumps.
- Do not store credentials, tokens, private keys, or secrets.
- Do not store patient data or other unnecessary sensitive information.
- Do not store exploit payloads or extracted data.
- Do not store raw screenshots containing sensitive information.
- Do not store unrestricted log files.

If a finding requires supporting evidence, the assessor must provide a sanitized summary or an approved external evidence reference.

### Audit trail

Record:

- Assessment creation and modification.
- Authorization changes.
- Scope changes.
- Exclusion changes.
- Approval and rejection decisions.
- Import activity.
- Finding creation and modification.
- Severity changes.
- Ownership changes.
- Remediation updates.
- Retest decisions.
- Closure and reopening.
- Report generation.
- Export activity.

Audit records must be append-only from the application perspective. Normal users must not be able to modify or delete historical audit events.

---

## Assessment Dashboard

Provide a dedicated dashboard for monitoring security assessment progress.

### Dashboard summary

Display:

- Total assessments.
- Draft assessments.
- Awaiting authorization.
- Authorized assessments.
- In-progress assessments.
- Completed assessments.
- Expired assessments.
- Total findings.
- Critical findings.
- High findings.
- Medium findings.
- Low findings.
- Open findings.
- Findings in remediation.
- Findings awaiting retest.
- Closed findings.
- Overdue findings.

### Assessment-level dashboard

For each assessment, display:

- Assessment name.
- Client.
- Environment.
- Assessment type.
- Authorization status.
- Testing window.
- Scope summary.
- Assessment owner.
- Assessment status.
- Finding counts by severity.
- Remediation progress.
- Retesting progress.
- Last activity.

### Finding dashboard

Provide filters for:

- Client.
- Project.
- Assessment.
- Environment.
- Application.
- Target.
- Finding category.
- Severity.
- Lifecycle status.
- Assigned owner.
- Source tool.
- Observation date.
- Due date.
- Overdue status.

Provide search by finding ID, title, external finding ID, application, or target.

---

## Reporting and Export

The module must generate technical and executive security assessment reports.

### Technical assessment report

Include:

- Assessment summary.
- Client and environment.
- Assessment objective.
- Authorization reference.
- Scope.
- Exclusions.
- Assessment window.
- Assessment methodology.
- Assessment limitations.
- Targets reviewed.
- Attack surface summary.
- Tools and versions recorded.
- Findings by category.
- Findings by severity.
- Detailed finding descriptions.
- Technical impact.
- Business impact.
- Sanitized evidence summaries.
- Remediation recommendations.
- Finding lifecycle history.
- Retest results.
- Outstanding findings.
- Assessment conclusion.

### Executive security report

Include:

- Executive summary.
- Assessment purpose.
- Overall security posture summary.
- Assessment scope.
- Number of assets assessed.
- Total findings.
- Critical and High findings.
- Key business risks.
- Significant exposure areas.
- Remediation progress.
- Outstanding risks.
- Management recommendations.
- Assessment limitations.
- Final assessment status.

### Report formats

Support:

- PDF.
- CSV for finding exports.
- JSON for structured assessment and finding exports.

### Report controls

- Reports must be isolated by client.
- Reports must identify the assessment and reporting period.
- Reports must include generated date and report version.
- Reports must clearly identify unverified findings.
- Reports must distinguish imported findings from manually verified findings.
- Reports must include exclusions and assessment limitations.
- Reports must not imply that a full penetration test was performed when only a configuration review or imported vulnerability assessment was completed.
- Report generation and download activity must be audited.

---

## Security Tool Import Format

Phase 5 must implement a documented and versioned JSON import format.

The import structure should support the following logical sections:

- Schema version.
- Assessment reference.
- Client reference.
- Source tool.
- Source tool version.
- Methodology.
- Import metadata.
- Finding collection.
- Target references.
- Sanitized evidence summaries.
- Observation timestamps.

Each finding should support:

- External finding ID.
- Title.
- Description.
- Category.
- Severity.
- Optional CVSS score.
- Optional vulnerability identifier.
- Target.
- Affected endpoint or component.
- Observation timestamp.
- Sanitized evidence summary.
- Recommended remediation.
- Methodology reference.

### Import processing requirements

- Validate the schema version.
- Validate the assessment reference.
- Confirm the assessment belongs to the selected client.
- Validate all target references against the assessment.
- Validate severity and category values.
- Validate timestamps and string lengths.
- Enforce import size and record count limits.
- Deduplicate findings.
- Store import metadata.
- Record rejected records and validation errors.
- Return an import summary.
- Support safe retry without creating duplicate findings.

The import schema must be versioned so that future tool integrations can extend the format without breaking existing imports.

---

## User Roles and Permissions

The module must integrate with MonitorAI RBAC.

Suggested roles:

### Security Administrator

- Configure module settings.
- Manage approved tool sources.
- Manage assessment permissions.
- View assessments across authorized clients.
- Manage import policies.

### Assessment Manager

- Create assessments.
- Manage authorization references.
- Define scope and exclusions.
- Submit assessments for approval.
- Assign assessors and remediation owners.
- Generate reports.

### Authorization Approver

- Review authorization.
- Approve or reject assessment scope.
- Approve production assessment requests.
- Review material scope changes.

### Security Assessor

- View assigned assessments.
- Record assessment activities.
- Import sanitized findings.
- Review and classify findings.
- Record retest results.

### Remediation Owner

- View assigned findings.
- Update remediation status.
- Add remediation notes.
- Submit findings for retesting.

### Auditor / Read Only

- View authorized assessment records.
- View findings and lifecycle history.
- View reports and audit records.
- Cannot modify assessments or findings.

All permissions must be enforced in the backend, not only hidden in the frontend.

---

## Client Isolation and Data Security

The Ethical Hacking Engine must enforce strict multi-client isolation.

- Every assessment must belong to a client.
- Every target must belong to the correct client and assessment.
- Every finding must belong to the correct client and assessment.
- Every import must be validated against the selected client and assessment.
- Every report must be generated within the authorized client context.
- Users must not be able to access another client's findings by changing request IDs.
- Backend APIs must enforce client-level authorization.
- Audit logs must retain client context.
- External finding IDs must not be treated as globally trusted identifiers.
- Sensitive assessment information must be protected using the existing MonitorAI authentication, authorization, encryption, and secret-management standards.

The module must never store passwords, scanner credentials, SSH keys, API tokens, or other secrets required to execute external security tools.

---

## Database Design

Create a structured and extensible database model.

Suggested entities:

- `ethical_assessments`
- `ethical_assessment_authorizations`
- `ethical_assessment_scope`
- `ethical_assessment_exclusions`
- `ethical_assessment_targets`
- `ethical_assessment_activities`
- `ethical_assessment_imports`
- `ethical_assessment_import_errors`
- `ethical_findings`
- `ethical_finding_observations`
- `ethical_finding_assignments`
- `ethical_finding_remediation`
- `ethical_finding_retests`
- `ethical_finding_evidence_metadata`
- `ethical_assessment_approvals`
- `ethical_assessment_reports`
- `ethical_assessment_audit_logs`

Use the existing MonitorAI database conventions and migration framework.

### Database requirements

- Include client isolation fields.
- Use foreign keys for assessment and finding relationships.
- Add indexes for client, assessment, environment, status, severity, target, owner, and due date.
- Add indexes for external finding IDs and import references.
- Use transactions for import operations.
- Maintain historical status and remediation records.
- Avoid storing large raw evidence objects in PostgreSQL.
- Store only sanitized metadata and approved references.
- Use pagination for large finding lists.
- Avoid loading all assessment findings into memory at once.

Do not introduce a separate database for this module unless there is a demonstrated technical requirement.

---

## API Requirements

Provide backend APIs for the following operations:

### Assessment APIs

- Create assessment.
- List assessments.
- Get assessment details.
- Update assessment.
- Archive assessment.
- Cancel assessment.
- Update assessment status.

### Authorization and scope APIs

- Add authorization reference.
- Update authorization metadata.
- Submit authorization for approval.
- Approve or reject authorization.
- Add targets.
- Update targets.
- Add exclusions.
- Update exclusions.
- Validate assessment scope.
- Retrieve scope history.

### Finding APIs

- Import findings.
- List findings.
- Get finding details.
- Update finding classification.
- Assign finding owner.
- Update remediation status.
- Add remediation notes.
- Submit finding for retest.
- Record retest outcome.
- Close finding.
- Reopen finding.
- Retrieve finding history.

### Reporting APIs

- Generate technical report.
- Generate executive report.
- Export findings.
- Export assessment history.
- Retrieve report metadata.

### API security requirements

- Authenticate every request.
- Enforce RBAC.
- Enforce client isolation.
- Validate all input.
- Apply pagination.
- Apply request size limits.
- Rate-limit import operations.
- Audit security-sensitive actions.
- Avoid returning raw sensitive data.
- Prevent unauthorized status transitions.

---

## Frontend Screens

Implement the following screens.

### Ethical Hacking Overview

- Assessment summary cards.
- Findings by severity.
- Findings by lifecycle status.
- Overdue remediation.
- Assessments awaiting authorization.
- Active assessment list.
- Recent assessment activity.

### Assessment List

- Search and filter assessments.
- Create assessment.
- View assessment status.
- View authorization status.
- View finding summary.
- Open assessment details.

### Assessment Creation and Details

- Assessment information.
- Client and environment selection.
- Assessment type.
- Authorization details.
- Scope definition.
- Exclusions.
- Testing window.
- Assessment owner.
- Approval history.
- Assessment activity history.

### Attack Surface

- Target inventory.
- Target categories.
- In-scope and excluded targets.
- Discovery source.
- Discovery timestamp.
- Related findings.
- Target validation status.

### Findings

- Findings table.
- Severity indicators.
- Category.
- Target.
- Source tool.
- Owner.
- Due date.
- Lifecycle status.
- Search and filters.

### Finding Details

- Finding description.
- Technical and business impact.
- Severity and risk explanation.
- Source tool metadata.
- Sanitized evidence summary.
- Recommended remediation.
- Assigned owner.
- Remediation history.
- Retest history.
- Audit history.

### Import Findings

- Select assessment.
- Select approved source format.
- Upload sanitized JSON.
- Validate import.
- Display validation results.
- Display duplicate records.
- Display rejected records.
- Confirm import.
- Display final import summary.

### Reports

- Technical assessment report.
- Executive report.
- Finding export.
- Assessment history export.
- Report generation history.

---

## Notifications and Escalations

Support configurable notifications for:

- Authorization awaiting approval.
- Authorization approved or rejected.
- Authorization nearing expiry.
- Assessment window approaching.
- Assessment scope changed.
- Critical finding imported.
- High finding imported.
- Finding assigned.
- Remediation due date approaching.
- Remediation overdue.
- Finding ready for retest.
- Retest failed.
- Finding closed.
- Assessment completed.

Notifications must respect client boundaries, user permissions, and notification preferences.

Do not send sensitive evidence or confidential assessment details through ordinary email notifications. Notifications should direct authorized users to MonitorAI.

---

## Centralized Data Retention and Archival

The Ethical Hacking Engine must use the shared MonitorAI Data Retention and Archival Engine.

The retention policy must be consistent across all MonitorAI modules.

### Database retention

- Eligible transient and historical operational records should be retained in the active database for a maximum of seven days.
- Older eligible records must be archived to the configured storage account.
- Archive verification must succeed before the corresponding database records are deleted.
- If archival fails, records must remain in the database and the archival process must retry.
- The system must maintain archive metadata and references in the database.
- Historical assessment and finding information must remain retrievable through the application according to the configured archive retention policy.

### Records requiring continued availability

Do not automatically delete active operational records merely because they are older than seven days.

Examples include:

- Active assessments.
- Current authorization and scope records.
- Unresolved findings.
- Findings in remediation.
- Findings awaiting retest.
- Current remediation assignments.
- Open approval records.
- Required audit and compliance records.

Closed assessment history, completed import history, and older operational events may be archived according to the centralized retention policy.

### Archival requirements

- Archive sanitized finding and assessment history.
- Preserve timestamps and relationships.
- Preserve client and assessment references.
- Preserve finding lifecycle history.
- Maintain archive manifests and integrity checks.
- Support historical retrieval.
- Prevent cross-client access to archived records.
- Record archival and retrieval activity.

Long-term archive retention must be configurable independently of the seven-day active database retention limit. The configured retention period must follow applicable contractual, legal, and security requirements.

---

## Performance and Resource Optimization

The Ethical Hacking Engine must be lightweight and suitable for deployment on the existing small MonitorAI VM.

### Phase 5 performance requirements

- Do not run vulnerability scanners on the MonitorAI VM.
- Do not run penetration testing tools inside MonitorAI.
- Do not perform network-wide scanning from the application backend.
- Do not execute external commands or scripts from imported finding data.
- Do not process large raw scanner files.
- Use bounded JSON imports.
- Apply import size and record count limits.
- Process imports in controlled batches.
- Use database pagination.
- Avoid loading large finding collections into application memory.
- Use asynchronous processing only where it materially improves responsiveness.
- Limit background worker concurrency.
- Use indexed database queries.
- Avoid unnecessary polling.
- Reuse the existing database and background job infrastructure.

### Resource boundary

MonitorAI is responsible for managing assessment records and findings. The external security tools are responsible for resource-intensive scanning and testing.

The module must not increase VM CPU or memory consumption substantially when importing normal assessment datasets.

---

## Safety, Authorization and Operational Restrictions

These controls are mandatory.

### Default operating mode

- Default to passive, non-destructive assessment management.
- Require explicit authorization before any active testing is performed outside MonitorAI.
- Require approved targets and testing windows.
- Require separate explicit authorization for production testing.
- Require scope validation before an assessment is approved.
- Treat newly discovered targets as unapproved until validated.
- Maintain exclusions throughout the assessment lifecycle.

### Prohibited activities

The Ethical Hacking Engine must not:

- Perform denial-of-service testing.
- Perform destructive testing.
- Execute unauthorized exploitation.
- Perform automatic exploitation.
- Extract data from target systems.
- Exfiltrate data.
- Attempt unauthorized credential attacks.
- Execute payloads against targets.
- Run scanners or penetration testing tools in Phase 5.
- Automatically remediate vulnerabilities.
- Automatically modify firewall, NSG, WAF, application, server, or database configurations.
- Initiate security testing based only on an imported finding.
- Treat a discovered target as authorized without scope approval.

### Human approval

All assessment authorization, scope changes, finding confirmation, remediation decisions, and closure decisions must be attributable to authorized users.

MonitorAI must remain an assessment management and reporting platform. It must not independently initiate or execute security testing.

---

## Phase 5 – Delivered Implementation Scope

Phase 5 must deliver the following capabilities.

### Assessment management

- Create and manage authorized security assessment records.
- Store client-isolated authorization references.
- Store environment information.
- Store approved scope and exclusions.
- Store testing windows.
- Record assessment ownership and approval history.
- Support human-led assessment workflows.
- Enforce client isolation and RBAC.

### Sanitized findings import

- Import sanitized findings from approved external security tools.
- Accept bounded JSON using a documented, versioned schema.
- Retain finding severity.
- Retain sanitized evidence summaries.
- Retain optional observation timestamps.
- Retain source tool name and version.
- Retain methodology.
- Validate assessment and target references.
- Deduplicate using assessment, source, and external finding ID.
- Provide import validation and error summaries.

### Finding management

- Track finding owners.
- Track remediation due dates.
- Support the defined finding lifecycle.
- Maintain finding history.
- Record remediation notes.
- Record human retest notes.
- Support finding closure and reopening.
- Maintain an audit trail for all important changes.

### Reporting

- Export assessment records.
- Export finding details.
- Export finding history.
- Generate technical assessment reports.
- Generate executive assessment reports.
- Include authorization, scope, exclusions, limitations, and assessment status in reports.

### Explicit Phase 5 exclusions

The following capabilities are not part of Phase 5:

- Running network scanners from MonitorAI.
- Running web application scanners from MonitorAI.
- Running API security scanners from MonitorAI.
- Performing active reconnaissance.
- Performing automated penetration testing.
- Executing exploits.
- Performing automated vulnerability verification.
- Collecting raw scanner output.
- Uploading raw sensitive evidence.
- Executing remediation actions.
- Automatically changing production infrastructure.

All collection and tool execution must happen outside MonitorAI. The product manages the authorization, assessment records, sanitized findings, remediation lifecycle, retest records, and reports.

---

## Future Extensibility

The architecture should allow future integration with approved security tools without requiring a redesign of the assessment and finding data model.

Possible future capabilities, subject to separate authorization and implementation approval, include:

- Read-only integrations with vulnerability management platforms.
- Automated import through approved tool APIs.
- Scheduled synchronization of sanitized findings.
- Integration with external penetration testing platforms.
- Integration with cloud security posture assessment tools.
- Integration with ticketing and remediation systems.
- Integration with the MonitorAI Dedicated Core security module.
- Cross-module security risk dashboards.

Any future active testing capability must be treated as a separate scope of work, with explicit authorization, strict target enforcement, testing-window enforcement, safety controls, and human approval.

The Ethical Hacking Engine must remain separate from the Codex Ethical Hacker agent. The agent must not be treated as an execution mechanism for this application module.

---

## Implementation Acceptance Criteria

The Phase 5 implementation is considered complete when:

- An authorized user can create a security assessment.
- An assessment can be associated with the correct client, project, and environment.
- Authorization references can be recorded.
- Scope, exclusions, and testing windows can be managed.
- Production assessments require separate explicit authorization.
- Assessment approval and scope changes are auditable.
- Targets can be recorded and classified as in scope, excluded, or pending validation.
- Sanitized findings can be imported using the documented JSON schema.
- Invalid imports are rejected safely with clear validation errors.
- Duplicate findings are identified without creating duplicate records.
- Imported findings retain severity, evidence summary, observation time when supplied, tool version, and methodology.
- Findings can be assigned to owners with due dates.
- Finding lifecycle transitions are controlled and audited.
- Remediation notes and human retest notes can be recorded.
- Findings can be closed only through an authorized closure decision.
- Technical and executive reports can be generated.
- Assessment and finding history can be exported.
- Client isolation is enforced in backend APIs.
- RBAC is enforced for all assessment and finding operations.
- The module does not execute scanners, active tests, exploits, or remediation actions.
- Raw sensitive evidence is not stored.
- The implementation uses the existing MonitorAI database and infrastructure.
- Import processing is bounded and does not cause uncontrolled memory or CPU consumption.
- The module integrates with the centralized seven-day database retention and archival policy without deleting active or unresolved records.

---

## Expected Final Outcome

The Ethical Hacking Engine will provide MonitorAI with a centralized and auditable application for managing authorized ethical hacking and security assessment activities.

Security teams will be able to document authorization, define assessment scope, record approved targets, import sanitized findings from external tools, classify security risks, assign remediation owners, track remediation progress, record retest outcomes, and generate professional security assessment reports.

The module will provide clear visibility into security assessment status and outstanding vulnerabilities while maintaining strict authorization, client isolation, evidence-handling, and operational safety controls.

**The key Phase 5 principle is that MonitorAI manages the security assessment lifecycle; external approved tools and human assessors perform the actual testing.**
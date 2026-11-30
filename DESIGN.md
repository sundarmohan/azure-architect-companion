# Architecture Designer – Complete Functional and Technical Requirements

**Product:** CloudArk / MonitorAI  
**Module:** Architecture Designer  
**Initial Cloud Provider:** Microsoft Azure  
**Future Cloud Providers:** AWS and Google Cloud Platform  
**Document Type:** Detailed Product Requirements, Functional Specification and Development Instructions  
**Priority:** High

---

# Module Overview

The Architecture Designer must be developed as a complete Cloud Infrastructure Architecture Management Module, not merely as a visual diagram or drawing tool.

The module must allow users to design, discover, import, configure, manage, validate, document, review, approve, version, estimate costs and export cloud infrastructure architectures.

The module must support both:

- **Live infrastructure architecture:** Discover existing cloud resources from connected Azure, AWS or GCP accounts and use the actual infrastructure inventory as the basis for architecture designs.
- **Proposed infrastructure architecture:** Create new architecture designs manually without requiring an active cloud connection or existing deployed resources.

The module must support a guided architecture wizard for each cloud provider. Azure must be implemented first, followed by AWS and GCP.

Infrastructure resource definitions must not be hard-coded into frontend components or limited to a fixed list of manually created resources. The resource catalog must be dynamic and extensible. Where a cloud connection is available, the application must retrieve actual resource information from the cloud provider using supported APIs and SDKs.

The module must support asynchronous resource discovery and refresh operations. Users must not be required to maintain a continuously active connection to Azure, AWS or GCP while designing an architecture.

The architecture must be stored as structured data in the database. The visual canvas must be a representation of the structured architecture and must not be the primary or only storage mechanism.

All features must operate on the same architecture model so that resource configurations, relationships, dependencies, validation results, cost estimates, Terraform exports, Ansible exports and diagrams remain consistent.

## Primary Objectives

- Create, edit, duplicate, archive and delete architecture designs.
- Organize designs by organization, client, project, cloud provider and environment.
- Provide guided architecture wizards for Azure, AWS and GCP.
- Discover actual infrastructure resources from connected cloud accounts.
- Import existing cloud resources into an architecture design.
- Refresh discovered resources asynchronously.
- Support manual architecture design without requiring a live cloud connection.
- Maintain a dynamic cloud resource catalog.
- Support provider-specific resource properties and configuration schemas.
- Support drag-and-drop resource placement on an architecture canvas.
- Configure resources through structured configuration panels.
- Create and maintain resource relationships and dependencies.
- Identify missing infrastructure prerequisites.
- Save, reopen and continue editing architecture designs.
- Maintain complete revision history and revision descriptions.
- Compare revisions and restore earlier revisions.
- Validate architecture configurations, dependencies and relationships.
- Display actionable architecture findings and remediation recommendations.
- Identify differences between the designed architecture and actual cloud infrastructure.
- Estimate infrastructure costs using official cloud pricing APIs.
- Generate Terraform files for supported infrastructure resources.
- Generate Ansible playbooks for supported host configuration requirements.
- Export architecture diagrams in PNG, JPG, SVG and PDF formats.
- Export structured architecture definitions in JSON format.
- Maintain design review, approval and audit history.
- Maintain archived designs, diagrams, revisions and export packages.

## Operational Restrictions

The Architecture Designer is a design, discovery, validation, documentation and export module.

The module must never:

- Automatically deploy infrastructure.
- Execute Terraform apply or destroy.
- Execute Ansible playbooks.
- Automatically create, update or delete cloud resources.
- Modify existing Azure, AWS or GCP resources.
- Change live infrastructure configurations.
- Automatically remediate cloud resources.
- Store SSH passwords, private keys or operating system credentials for Ansible.
- Store Terraform state files.
- Trigger infrastructure deployment when an architecture is submitted, reviewed, approved or exported.
- Treat an architecture approval as authorization to modify live infrastructure.

Cloud discovery must use read-only permissions wherever possible.

All live infrastructure changes must remain outside the Architecture Designer.

---

# Architecture Designer Navigation and User Interface

The module must provide a dedicated Architecture Designer navigation section.

## Main Navigation

- Architecture Dashboard.
- Clients and Projects.
- Architecture Designs.
- Cloud Connections.
- Resource Discovery.
- Resource Catalog.
- Architecture Canvas.
- Validation Findings.
- Infrastructure Comparison.
- Cost Calculator.
- Revision History.
- Approval Management.
- Export Center.
- Archived Designs.

## Architecture Dashboard

The dashboard must display:

- Total architecture designs.
- Draft designs.
- Designs under review.
- Approved designs.
- Archived designs.
- Designs with validation errors.
- Designs with unresolved high-severity findings.
- Designs connected to live cloud infrastructure.
- Designs created manually.
- Cloud discovery status.
- Last successful synchronization time.
- Resources discovered by cloud provider.
- Resources imported into architecture designs.
- Resources with configuration differences.
- Resources with missing or incomplete information.
- Pending resource discovery jobs.
- Recently modified designs.
- Recently approved designs.
- Pending approvals.
- Recent Terraform exports.
- Recent Ansible exports.
- Recent diagram exports.
- Designs grouped by cloud provider.
- Designs grouped by environment.
- Estimated cost across selected projects and environments.

Dashboard filtering must support:

- Organization.
- Client.
- Project.
- Cloud provider.
- Cloud account or subscription.
- Environment.
- Design status.
- Discovery status.
- Owner.
- Creation date.
- Last modified date.
- Last synchronization date.

All dashboard information must respect organization, client, project and role permissions.

## Architecture Design Listing

The design listing must support:

- Search by architecture name.
- Search by resource name.
- Search by cloud resource ID.
- Filter by client, project and environment.
- Filter by cloud provider.
- Filter by cloud subscription, account or project.
- Filter by lifecycle status.
- Filter by live or manually created design.
- Filter by synchronization status.
- Sort by name, creation date and modification date.
- Pagination.
- Duplicate design.
- Open design.
- Edit design.
- Archive design.
- Delete design, subject to permissions and retention rules.
- View revision history.
- View approval history.
- View discovery history.
- View infrastructure comparison.
- Download approved exports.

Each design record must display:

- Architecture name.
- Description.
- Client.
- Project.
- Cloud provider.
- Cloud account, subscription or project reference.
- Environment.
- Current revision.
- Lifecycle status.
- Architecture source type.
- Owner.
- Created date.
- Last modified date.
- Last validation status.
- Last successful discovery time, where applicable.
- Discovery status, where applicable.
- Last approval date, if applicable.

---

# Client, Project and Environment Management

Architecture designs must be organized using the following hierarchy:

```text
Organization
    |
    +-- Client
          |
          +-- Project
                |
                +-- Cloud Provider
                      |
                      +-- Cloud Account / Subscription / Project
                            |
                            +-- Environment
                                  |
                                  +-- Architecture Design
                                        |
                                        +-- Resources
                                        +-- Relationships
                                        +-- Dependencies
                                        +-- Configurations
                                        +-- Discovery Snapshots
                                        +-- Validation Findings
                                        +-- Infrastructure Comparisons
                                        +-- Cost Estimates
                                        +-- Revisions
                                        +-- Approvals
                                        +-- Export Packages
                                        +-- Audit Records
```

## Client Management

Each architecture must be associated with a client.

Client information must include:

- Client name.
- Client identifier.
- Description.
- Status.
- Created date.
- Updated date.

The system must prevent users from accessing architecture designs or cloud connection information belonging to unauthorized clients.

## Project Management

A client may contain multiple projects.

Project information must include:

- Project name.
- Project identifier.
- Client association.
- Description.
- Project owner.
- Start date, where applicable.
- Status.
- Tags.

## Environment Management

Each project must support multiple environments.

Initial supported environments:

- Development.
- QA.
- UAT.
- Staging.
- Production.
- Disaster Recovery.
- Sandbox.
- Custom environment.

Users must be able to create custom environment names.

Each environment must have its own architecture design and configuration values.

The user must be able to duplicate an existing architecture to create another environment.

Example:

```text
Project: DrCare247

    Azure Development
    Azure QA
    Azure UAT
    Azure Production
    Azure Disaster Recovery
```

Duplicating an architecture must create an independent design with a new revision history. It must not modify the source architecture.

---

# Cloud Provider Connections and Account Management

The Architecture Designer must integrate with the existing Cloud Connection module wherever possible.

It must not create a separate authentication or credential-management system if the application already has a secure cloud connection implementation.

## Supported Cloud Providers

- Microsoft Azure.
- Amazon Web Services.
- Google Cloud Platform.

Azure must be implemented first.

## Cloud Connection Selection

When creating or editing an architecture, users must be able to select an existing cloud connection.

For Azure, the connection must identify:

- Tenant ID.
- Subscription ID.
- Subscription name.
- Connection name.
- Authentication method.
- Connection status.
- Permission status, where available.

For AWS, the connection must identify:

- AWS account ID.
- Account name or alias, where available.
- Role or connection reference.
- Authentication method.
- Region access.
- Connection status.
- Permission status, where available.

For GCP, the connection must identify:

- Organization, where available.
- Project ID.
- Project name.
- Connection reference.
- Authentication method.
- Available regions and zones, where available.
- Connection status.
- Permission status, where available.

The UI must display connected accounts and allow the user to select the account or subscription to discover.

## Connection Requirements

- Reuse existing secure connection references.
- Do not expose client secrets, access tokens, private keys or service account credentials in the frontend.
- Do not store credentials in architecture definitions.
- Use managed identity, workload identity federation or other supported secure authentication mechanisms where available.
- Use read-only cloud permissions for resource discovery.
- Clearly identify which permissions are required for each discovery capability.
- Display permission limitations when some resources cannot be discovered.
- Do not request write permissions merely to discover infrastructure.
- Keep cloud credentials outside architecture revision records and export files.

## Disconnected Architecture Design

A live cloud connection must not be mandatory for creating an architecture.

Users must be able to:

- Create a design without connecting to a cloud provider.
- Select a provider and manually define its subscription, account or project context.
- Add proposed resources from the resource catalog.
- Configure resources manually.
- Create relationships and dependencies.
- Run local validation.
- Save the architecture.
- Generate diagrams.
- Generate supported Terraform and Ansible exports.
- Submit a design for review, subject to policy.

The application must clearly distinguish manually defined resources from resources discovered from a live cloud account.

---

# Dynamic Cloud Resource Discovery

This is a core requirement of the Architecture Designer.

Infrastructure resource definitions and live resource inventory must not be hard-coded into the application.

When a cloud connection is available, the application must retrieve actual infrastructure resources from the selected cloud account using official provider APIs and SDKs.

The system must support Azure first, followed by AWS and GCP.

## Resource Discovery Principles

- Retrieve actual cloud resource information from the connected provider.
- Use provider APIs and SDKs as the source of truth for live resource information.
- Discover resources from the selected account, subscription or project.
- Support resource discovery by region.
- Support discovery by resource category.
- Support discovery by resource group, folder, account or project scope where applicable.
- Support discovery of resource configuration properties exposed by provider APIs.
- Support discovery of resource identifiers and provider resource types.
- Support discovery of supported relationships and dependencies.
- Support discovery of tags, labels and metadata.
- Support discovery of networking associations.
- Support discovery of identity associations where the provider exposes them.
- Support discovery of monitoring and backup configuration where accessible.
- Support discovery of supported resource SKU and configuration information.
- Maintain a record of the discovery source and timestamp.
- Allow users to select which discovered resources should be imported into a design.
- Never automatically import every discovered resource into an existing architecture without user confirmation.
- Never modify live resources during discovery.
- Never treat an incomplete discovery as a complete infrastructure inventory.

## Azure Resource Discovery

For Azure, use supported Azure management APIs and SDKs to discover resources.

The discovery service must support, where available and permitted:

- Management groups.
- Subscriptions.
- Resource groups.
- Virtual Networks.
- Subnets.
- Network Security Groups.
- NSG rules.
- Route Tables.
- Public IP addresses.
- NAT Gateways.
- Load Balancers.
- Application Gateways.
- Azure Firewall.
- VPN Gateways.
- Private Endpoints.
- Private DNS Zones.
- Virtual Machines.
- Virtual Machine Scale Sets.
- App Services.
- App Service Plans.
- Azure Container Apps.
- Container Apps Environments.
- Azure Kubernetes Service.
- Azure Functions.
- Azure Container Registry.
- Managed Identities.
- Role Assignments.
- Key Vault.
- Azure SQL Servers.
- Azure SQL Databases.
- Azure Database for PostgreSQL.
- Cosmos DB.
- Storage Accounts.
- Blob Containers, where accessible.
- File Shares, where accessible.
- Log Analytics Workspaces.
- Application Insights.
- Azure Monitor configuration.
- Metric Alerts.
- Activity Log Alerts.
- Action Groups.
- Diagnostic Settings.
- Data Collection Rules.
- Recovery Services Vaults.
- Backup policies.
- Other supported Azure resource provider types.

The discovery implementation must use appropriate Azure APIs for each resource category. It must not assume that one generic resource listing API provides every configuration property or relationship.

Use Azure Resource Manager resource enumeration for general resource discovery and resource-specific APIs for detailed properties where required.

## AWS Resource Discovery

AWS discovery must be implemented through provider-specific AWS APIs and SDKs.

Future discovery must support, where available and permitted:

- Organizations and accounts.
- Regions.
- VPCs.
- Subnets.
- Route Tables.
- Security Groups.
- Network ACLs.
- Internet Gateways.
- NAT Gateways.
- Load Balancers.
- EC2 instances.
- Auto Scaling Groups.
- ECS clusters and services.
- EKS clusters.
- Lambda functions.
- RDS instances and databases.
- S3 buckets.
- IAM roles and policies.
- KMS keys and configuration metadata.
- CloudWatch resources.
- Backup resources.
- Other supported AWS services.

The system must support account and region-specific discovery.

## GCP Resource Discovery

GCP discovery must be implemented through provider-specific Google Cloud APIs and SDKs.

Future discovery must support, where available and permitted:

- Organizations.
- Folders.
- Projects.
- Regions and zones.
- VPC Networks.
- Subnets.
- Firewall Rules.
- Cloud NAT.
- Load Balancers.
- Compute Engine instances.
- Instance groups.
- GKE clusters.
- Cloud Run services.
- Cloud Functions.
- Cloud SQL instances.
- Cloud Storage buckets.
- IAM roles and policy metadata.
- Cloud KMS configuration metadata.
- Cloud Monitoring resources.
- Backup resources.
- Other supported Google Cloud services.

The system must support project and region-specific discovery.

## Dynamic Resource Catalog

The resource catalog must not be a fixed hard-coded list of resources.

The application must maintain provider-specific resource definitions using metadata-driven schemas.

The catalog must support:

- Provider.
- Resource type.
- Provider namespace or service.
- Resource category.
- Resource subcategory.
- Display name.
- Icon.
- Description.
- Documentation URL.
- API version or provider version.
- Supported regions.
- Supported SKUs.
- Required properties.
- Optional properties.
- Default values.
- Allowed values.
- Conditional properties.
- Configuration schema.
- Validation rules.
- Relationship types.
- Prerequisites.
- Terraform support status.
- Cost estimation support status.
- Discovery support status.
- Detailed configuration support status.
- Last catalog update.
- Catalog source.
- Catalog version.

The application must distinguish between:

- Resources available in the provider catalog.
- Resources currently deployed in a connected cloud account.
- Resources manually added to an architecture.
- Resources proposed for future deployment.
- Resources imported from a discovery snapshot.

The resource catalog must be extensible so new provider resource types can be added without rewriting the entire frontend or architecture engine.

## Resource Discovery and Catalog Are Different

The resource catalog represents what can be designed.

Resource discovery represents what currently exists in a connected cloud environment.

These must be managed separately.

Example:

- Azure App Service may exist in the resource catalog even if the connected subscription has no App Service.
- An existing App Service discovered from Azure must be importable into an architecture.
- A proposed App Service must be addable manually even when no live Azure connection exists.
- An unsupported discovered resource must still be represented in the inventory with its provider resource type and available metadata.

The application must not hide actual discovered resources merely because the resource type is not yet supported by the visual designer or Terraform generator.

---

# Asynchronous Cloud Discovery and Refresh

Cloud resource discovery must support asynchronous execution.

The user must not be required to wait on a single browser request while thousands of cloud resources are being retrieved.

The application must support background discovery jobs.

## Discovery Operations

Users must be able to:

- Discover all supported resources in an account or subscription.
- Discover resources in selected regions.
- Discover selected resource categories.
- Discover a selected resource group, folder or project scope.
- Refresh all previously discovered resources.
- Refresh selected resources.
- Retrieve detailed configuration for selected resources.
- Rebuild resource relationships where supported.
- View discovery history.
- View discovery errors.
- Retry failed discovery operations.

## Discovery Job Workflow

```text
User selects cloud connection
          |
          v
Select account / subscription / project
          |
          v
Select discovery scope
          |
          v
Submit discovery job
          |
          v
Background discovery worker
          |
          v
Cloud provider API / SDK
          |
          v
Retrieve resource inventory
          |
          v
Retrieve resource-specific details
          |
          v
Build supported relationships
          |
          v
Normalize provider data
          |
          v
Save discovery snapshot
          |
          v
Update discovery status
          |
          v
Notify user and display results
```

## Discovery Job Status

Supported statuses:

- Pending.
- Queued.
- Running.
- Partially Completed.
- Completed.
- Failed.
- Cancelled.

Each discovery job must record:

- Job ID.
- Organization.
- Client.
- Project.
- Cloud provider.
- Cloud connection reference.
- Account, subscription or project scope.
- Discovery filters.
- Requested resource categories.
- Requested regions.
- Started time.
- Completed time.
- Execution duration.
- Total resources discovered.
- Total resources processed.
- Total resources updated.
- Total resources added.
- Total resources removed or no longer visible.
- Total resources skipped.
- Total errors.
- Warning count.
- Job status.
- Error summary.
- Detailed execution logs.

## Discovery Performance

- Use pagination for large resource inventories.
- Handle API throttling and rate limits.
- Use appropriate retry policies.
- Use exponential backoff where appropriate.
- Use provider-specific concurrency limits.
- Avoid duplicate discovery jobs for the same scope when an equivalent job is already running.
- Support cancellation where safe.
- Support partial completion.
- Store progress information.
- Allow users to leave the page while discovery continues.
- Allow users to return and view job progress.
- Avoid blocking the main application API during long-running discovery.
- Use background workers or the existing application job infrastructure.
- Ensure discovery jobs are tenant-isolated.

## Refresh Behaviour

Users must be able to refresh cloud inventory manually.

The system must also support configurable scheduled refresh in a future implementation.

Refresh options should include:

- Refresh now.
- Refresh selected resource categories.
- Refresh selected regions.
- Refresh selected resources.
- Refresh entire account or subscription.
- Configure periodic refresh, if scheduling is enabled.

The application must display:

- Last successful refresh.
- Last attempted refresh.
- Next scheduled refresh, if configured.
- Current refresh status.
- Number of resources discovered.
- Number of resources changed.
- Number of errors.
- Whether the snapshot is stale.

The application must not continuously call cloud APIs simply because a user has opened the Architecture Designer.

## Discovery Snapshots

Every completed discovery must produce a timestamped snapshot.

A snapshot must contain:

- Cloud provider.
- Account, subscription or project.
- Discovery scope.
- Resource identifiers.
- Resource types.
- Resource properties retrieved.
- Resource metadata.
- Supported relationships.
- Discovery timestamp.
- API or SDK source information.
- Discovery completeness.
- Errors and warnings.
- Permission limitations.

The system must preserve historical discovery snapshots according to configurable retention rules.

A discovery snapshot must not overwrite the architecture definition.

The system must keep live infrastructure inventory and architecture design as separate data concepts.

---

# Resource Import into Architecture

Users must be able to import discovered resources into an architecture design.

## Import Workflow

- User selects a cloud connection.
- User selects a discovery snapshot or initiates discovery.
- User reviews discovered resources.
- User filters by region, resource group, resource type or category.
- User selects the resources to import.
- System identifies parent resources and available dependencies.
- System identifies related resources.
- System previews the architecture that will be created.
- User confirms import.
- System creates architecture resource records.
- System creates supported relationships.
- System stores source resource identifiers.
- System records the import operation in audit history.

## Import Requirements

- Allow importing all supported resources or selected resources.
- Allow importing resources from multiple resource groups within the selected scope.
- Preserve provider resource IDs.
- Preserve provider resource names.
- Preserve available configuration properties.
- Preserve tags and metadata.
- Preserve region information.
- Preserve parent and child relationships where supported.
- Preserve resource group, VNet and subnet relationships.
- Identify missing dependencies.
- Identify resources that cannot be fully represented.
- Display partial import warnings.
- Do not silently discard unsupported properties.
- Do not change the source cloud infrastructure.
- Do not automatically import resources from another client or unauthorized account.

## Existing and Proposed Resources

Every architecture resource must have a source classification.

Supported classifications:

- Discovered Existing Resource.
- Imported Existing Resource.
- Manually Defined Existing Resource.
- Proposed Resource.
- Placeholder Resource.
- Unsupported Discovered Resource.

Each resource must retain its source information.

Example:

```text
Resource: drcare247-api-prod

Provider: Azure
Resource Type: Microsoft.Web/sites
Source: Imported Existing Resource
Subscription: Production Subscription
Resource Group: rg-drcare247-prod
Region: Central India
Discovery Snapshot: Snapshot ID
Last Discovered: Timestamp
Configuration Status: Retrieved
```

Users must be able to combine discovered existing resources with proposed new resources in the same architecture.

Example:

- Existing Azure Virtual Network.
- Existing Azure SQL Database.
- Existing Azure App Service.
- Proposed Application Gateway.
- Proposed Private Endpoint.
- Proposed Log Analytics Workspace.
- Proposed Azure Monitor alerts.

The canvas must clearly distinguish existing resources from proposed resources.

---

# Live Infrastructure Comparison and Drift Detection

The module must compare an architecture design against discovered live cloud infrastructure.

This feature is required to make the architecture useful for both new designs and existing production environments.

## Comparison Capabilities

Compare the selected architecture revision with the latest available discovery snapshot.

Identify:

- Resources present in the design but missing from live infrastructure.
- Resources present in live infrastructure but missing from the design.
- Resources with matching provider resource IDs.
- Resources with matching names and types but different identifiers.
- Changed resource properties.
- Changed resource SKUs.
- Changed regions.
- Changed networking configuration.
- Changed subnet associations.
- Changed security configuration.
- Changed identity associations.
- Changed tags.
- Changed monitoring configuration.
- Changed backup configuration.
- Missing relationships.
- Additional live relationships.
- Resources that cannot be compared because of insufficient discovery permissions.

## Comparison Results

Each comparison result must have one of the following statuses:

- Match.
- Configuration Difference.
- Missing in Live Environment.
- Not in Architecture.
- New Live Resource.
- Unavailable for Comparison.
- Unsupported Resource.
- Discovery Data Stale.

Each difference must include:

- Resource ID.
- Resource name.
- Resource type.
- Expected architecture value.
- Discovered live value.
- Difference description.
- Severity.
- Comparison timestamp.
- Source discovery snapshot.
- Recommended action.

## Drift Detection

Drift detection must identify differences between the approved or selected architecture revision and live infrastructure.

The system must not automatically correct drift.

Users may:

- Review differences.
- Add newly discovered resources to the architecture.
- Update the architecture definition to reflect live infrastructure.
- Keep the architecture unchanged.
- Record an accepted difference.
- Create a new architecture revision.

Updating an architecture from live infrastructure must create a new revision or an explicitly recorded update operation.

The application must never change the live cloud resource to match the architecture.

## Stale Inventory Handling

The application must display when a discovery snapshot is old.

Comparison must clearly identify the age of the inventory data.

The system must not claim that a design matches live infrastructure if the last successful discovery is stale, incomplete or affected by permission errors.

---

# Cloud Provider Selection and Architecture Wizard

When creating a new architecture, the user must select a cloud provider.

Initial provider options:

- Microsoft Azure.
- Amazon Web Services.
- Google Cloud Platform.

Azure must be fully implemented first.

AWS and GCP must use the same common architecture framework but have provider-specific resource catalogs, schemas, discovery services, relationships, validation rules, pricing integrations and Terraform generators.

## Azure Wizard

The Azure wizard must provide a structured step-by-step workflow.

The wizard must allow users to save progress, move between steps, edit previous steps and resume an incomplete design.

The wizard must support both:

- Designing a new Azure infrastructure.
- Designing an existing Azure infrastructure using discovered resources.

The user must be able to switch between manual design and live resource import without losing existing work.

### Design Information

Fields:

- Architecture name.
- Description.
- Client.
- Project.
- Environment.
- Business purpose.
- Application or workload name.
- Application type.
- Architecture owner.
- Technical owner.
- Business owner, where applicable.
- Tags.
- Design notes.
- Architecture source type.

Application type options:

- Web application.
- API application.
- Microservices.
- SaaS application.
- Data platform.
- Internal application.
- Hybrid application.
- Virtual machine-based application.
- Other.

### Azure Account and Subscription

Allow users to:

- Select an existing Azure connection.
- Select a tenant.
- Select a subscription.
- Discover live resources.
- Import selected resources.
- Create a design without a live connection.
- Define a target subscription manually for a proposed design.
- Use a previous discovery snapshot.
- Refresh inventory asynchronously.

Display:

- Azure tenant.
- Subscription ID.
- Subscription name.
- Subscription status, when available.
- Available regions, where available.
- Connection verification status.
- Permission status.
- Last discovery time.
- Discovery status.

A subscription must not be treated as a resource that always needs to be created as part of every architecture.

### Azure Resource Organization

Configure or discover:

- Management group context.
- Subscription.
- Resource group names.
- Resource group regions.
- Resource group purpose.
- Naming convention.
- Required tags.
- Environment classification.
- Cost center.
- Owner.
- Data classification.

Support multiple resource groups in a single architecture.

### Azure Region and Availability

Configure or discover:

- Primary region.
- Secondary region.
- Availability zone usage.
- High availability requirements.
- Disaster recovery requirements.
- Data residency requirements.
- Recovery Time Objective.
- Recovery Point Objective.

Region selection must be validated against resource-specific regional availability.

### Azure Networking

Support design and discovery of:

- Virtual Networks.
- Address spaces.
- Subnets.
- Network Security Groups.
- NSG rules.
- Route Tables.
- User Defined Routes.
- Public IP addresses.
- NAT Gateway.
- Load Balancer.
- Application Gateway.
- Web Application Firewall.
- Azure Firewall.
- VPN Gateway.
- ExpressRoute references.
- Private Endpoints.
- Private DNS Zones.
- DNS records.
- VNet Peering.
- Network Watcher configuration references.

For each VNet, configure or retrieve:

- Name.
- Region.
- Address space.
- DNS servers.
- Resource group.
- Tags.
- Subnets.

For each subnet, configure or retrieve:

- Name.
- Address prefix.
- Delegation.
- Service endpoints.
- NSG association.
- Route table association.
- Private endpoint network policy settings, where applicable.
- Subnet-specific service requirements.

Networking validation must identify:

- Invalid CIDR ranges.
- Overlapping subnet ranges.
- Subnets outside VNet address space.
- Missing subnet associations.
- Incompatible service delegations.
- Invalid private endpoint subnet configurations.
- Missing private DNS configuration where required.
- Unintended public network exposure.
- Missing or conflicting network security configurations.

The designer must provide a logical network diagram showing VNets, subnets, gateways, firewalls, private endpoints and connected resources.

### Azure Identity and Security

Support design and discovery of:

- Microsoft Entra ID references.
- System-assigned managed identities.
- User-assigned managed identities.
- Azure RBAC role assignments.
- Key Vault.
- Key Vault access configuration.
- Encryption settings.
- TLS requirements.
- Public network access restrictions.
- Firewall rules.
- Private connectivity.
- Defender for Cloud configuration references.
- DDoS Protection configuration.
- Security policy references.

For each identity relationship, configure or retrieve:

- Identity type.
- Source resource.
- Target resource.
- Required role.
- Scope.
- Permission purpose.

Validation must identify:

- Missing managed identities.
- Unresolved role assignments.
- Excessive permissions.
- Public access where prohibited by policy.
- Missing encryption configuration.
- Missing secret-management architecture.
- Insecure communication settings.

Actual passwords, access tokens and secret values must never be stored as architecture properties.

### Azure Compute and Application Resources

Support design and discovery of:

- Azure Virtual Machines.
- Virtual Machine Scale Sets.
- Azure App Service.
- App Service Plan.
- Azure Container Apps.
- Container Apps Environment.
- Azure Kubernetes Service.
- Azure Functions.
- Azure Container Registry.
- Application Gateway.
- Load Balancer.

For each resource, retrieve actual configuration from Azure where available and permitted.

Users must be able to edit the architecture representation without changing the live cloud resource.

For Azure Virtual Machines, support:

- Name.
- Region.
- Resource group.
- Operating system.
- Image reference.
- VM size.
- CPU and memory information where available.
- OS disk.
- Data disks.
- Availability zone.
- Virtual network.
- Subnet.
- Network interface.
- Public IP requirement.
- Managed identity.
- Boot diagnostics.
- Backup requirements.
- Monitoring requirements.

For Azure App Service, support:

- App Service Plan.
- Operating system.
- Runtime stack.
- SKU.
- Instance count.
- Region.
- VNet integration.
- Public network access.
- Managed identity.
- Deployment slot requirements.
- Application Insights integration.
- Diagnostic settings.

For Azure Container Apps, support:

- Environment.
- Workload profile.
- CPU and memory.
- Minimum and maximum replicas.
- Ingress type.
- Internal or external ingress.
- VNet integration.
- Managed identity.
- Container registry reference.
- Secret references.
- Scaling configuration.
- Monitoring configuration.

For AKS, support:

- Kubernetes version.
- Node pools.
- VM size.
- Node count.
- Network plugin.
- Network policy.
- Managed identity.
- Availability zones.
- Ingress configuration.
- Monitoring configuration.
- Security configuration.

### Azure Database and Storage

Support design and discovery of:

- Azure SQL Server.
- Azure SQL Database.
- Azure Database for PostgreSQL Flexible Server.
- Azure Cosmos DB.
- Storage Accounts.
- Blob Containers.
- Azure Files.
- Managed Disks.

For Azure SQL, support:

- Logical server.
- Database.
- Region.
- Compute tier.
- Service objective or compute configuration.
- Storage capacity.
- Backup retention.
- High availability.
- Authentication mode.
- Microsoft Entra authentication.
- SQL authentication configuration reference.
- Private Endpoint.
- Firewall configuration.
- Public network access.
- Encryption.
- Diagnostic settings.

For PostgreSQL, support:

- Server name.
- Region.
- Version.
- Compute SKU.
- Storage.
- High availability.
- Backup retention.
- Authentication.
- Networking.
- Private access.
- Monitoring.

For Storage Accounts, support:

- Account kind.
- Performance tier.
- Replication type.
- Access tier.
- Public network access.
- Private Endpoint.
- Encryption.
- Soft delete.
- Versioning.
- Lifecycle management.
- Diagnostic settings.

### Azure Monitoring and Operations

Support design and discovery of:

- Azure Monitor.
- Log Analytics Workspace.
- Application Insights.
- Metric Alerts.
- Activity Log Alerts.
- Action Groups.
- Diagnostic Settings.
- Data Collection Rules.
- Backup monitoring.
- Availability monitoring.

For each monitored resource, define or retrieve:

- Monitoring destination.
- Metrics.
- Log categories.
- Retention.
- Diagnostic settings.
- Alert conditions.
- Thresholds.
- Evaluation frequency.
- Severity.
- Action group association.

### Azure Backup and Disaster Recovery

Support design and discovery of:

- Recovery Services Vault.
- Backup policies.
- VM backup.
- Azure SQL backup configuration.
- Storage recovery configuration.
- Site Recovery configuration references.
- Retention policies.
- Secondary region.

Configure or retrieve:

- Backup frequency.
- Retention.
- Recovery objectives.
- Replication requirements.
- Backup vault region.
- Protected resource associations.

---

# Resource Configuration Panels

Selecting a resource on the architecture canvas must open a structured configuration panel.

The panel must dynamically display fields based on the selected resource type and its provider-specific schema.

## Standard Configuration Tabs

- General.
- Configuration.
- Networking.
- Identity.
- Security.
- Monitoring.
- Backup.
- Tags.
- Dependencies.
- Discovery Information.
- Live Configuration.
- Terraform Export.
- Documentation.

Tabs that are not applicable to a resource must be hidden or clearly marked as not applicable.

## Configuration Requirements

- Required and optional properties.
- Dropdowns.
- Multi-select fields.
- Numeric fields with minimum and maximum limits.
- Boolean properties.
- Structured nested objects.
- Conditional properties.
- Default values.
- Allowed values.
- Inline validation.
- Field-level descriptions.
- Documentation links.
- Read-only calculated properties.
- Resource-specific configuration schemas.

The configuration panel must distinguish between:

- Live configuration retrieved from the cloud provider.
- Architecture configuration maintained by the user.
- Proposed configuration.
- Unsupported or unavailable properties.

Editing a property in the Architecture Designer must update the architecture model only.

It must never update the live cloud resource.

The system must preserve unknown or unsupported properties when importing a compatible architecture definition rather than silently discarding them.

---

# Architecture Canvas

The architecture canvas must provide a professional cloud architecture design experience.

## Canvas Features

- Drag and drop resources from the resource catalog.
- Add discovered resources from inventory.
- Move resources.
- Resize resources.
- Group resources.
- Align resources.
- Create relationships.
- Edit relationships.
- Delete relationships.
- Duplicate resources.
- Copy and paste.
- Multi-select.
- Zoom in and out.
- Pan.
- Fit architecture to screen.
- Undo and redo.
- Search resources.
- Filter resources.
- Group by resource group.
- Group by VNet.
- Group by subnet.
- Group by region.
- Group by application layer.
- Show and hide resource details.
- Show and hide relationship labels.
- Show validation indicators.
- Lock selected approved components against accidental changes.
- Support large architecture diagrams.

## Resource Source Indicators

The canvas must visually distinguish:

- Discovered Existing Resource.
- Imported Existing Resource.
- Manually Defined Existing Resource.
- Proposed Resource.
- Placeholder Resource.
- Unsupported Discovered Resource.

Each resource must show its source and last discovery information where applicable.

## Architecture Boundaries

The canvas must visually distinguish:

- Subscription boundaries.
- Resource group boundaries.
- Region boundaries.
- VNet boundaries.
- Subnet boundaries.
- Availability zones.
- Application layers.
- Security boundaries.

## Resource Status Indicators

Every resource must visually identify its current design state:

- Configured.
- Incomplete.
- Invalid.
- Unsupported for Terraform.
- Partially supported for Terraform.
- Existing cloud resource.
- Proposed cloud resource.
- Discovered.
- Not recently discovered.
- Configuration difference detected.
- Approved.
- Modified after approval.

The canvas must display validation and drift indicators and allow users to open the related finding directly.

The canvas must preserve resource positions, groups and relationships when saving and reopening a design.

---

# Resource Relationships and Dependency Engine

The system must implement a typed relationship and dependency engine.

A relationship must not be represented as only a visual connector.

Each relationship must contain:

- Source resource ID.
- Destination resource ID.
- Relationship type.
- Relationship description.
- Required or optional classification.
- Relationship-specific properties.
- Validation status.
- Source of relationship information.
- Discovery timestamp, where applicable.
- Terraform dependency implications.
- Creation and modification metadata.

## Supported Relationship Types

- Contains.
- Connected To.
- Attached To.
- Hosted In.
- Uses.
- Secured By.
- Routes Through.
- Depends On.
- Monitored By.
- Sends Diagnostics To.
- Backed Up By.
- Authenticates Using.
- Associated With.
- Peered With.
- Exposes Through.
- Protected By.

## Azure Relationship Examples

- Subscription contains Resource Group.
- Resource Group contains Virtual Network.
- Virtual Network contains Subnet.
- Subnet associated with Network Security Group.
- Subnet associated with Route Table.
- Virtual Machine uses Network Interface.
- Network Interface attached to Subnet.
- Application uses Managed Identity.
- Application accesses Key Vault.
- Application connects to Azure SQL.
- Private Endpoint connects to Azure SQL.
- Private Endpoint uses Private DNS Zone configuration.
- Resource sends diagnostics to Log Analytics.
- Metric Alert monitors Azure resource.
- Action Group receives alert notifications.
- Virtual Machine protected by Recovery Services Vault.

## Automatic Dependency Detection

When a resource is added, the system must check its prerequisites.

Example: When the user adds an Azure Virtual Machine, the system must identify whether the following are available or required:

- Target subscription.
- Resource group.
- Region.
- Virtual network.
- Subnet.
- Network interface.
- Network security configuration.
- VM size.
- Operating system image.
- Managed identity, if required.
- Monitoring configuration, if required by policy.
- Backup configuration, if required by policy.

The system must offer the user the following choices:

- Select an existing resource from the current architecture.
- Select a discovered resource.
- Add a new prerequisite resource.
- Configure the missing prerequisite.
- Mark the requirement as not applicable, where allowed.
- Record a justified exception, where permitted.

The system must not silently create prerequisite resources or change user configurations.

## Dependency Graph

Maintain a dependency graph for all architecture resources.

The graph must:

- Identify required dependencies.
- Identify optional dependencies.
- Detect circular dependencies.
- Identify missing relationships.
- Identify orphaned resources.
- Identify invalid relationships.
- Determine a valid deployment dependency order where applicable.
- Distinguish visual relationships from actual infrastructure deployment dependencies.
- Distinguish discovered relationships from manually configured relationships.

Terraform dependencies should be generated using resource references wherever possible.

Explicit `depends_on` must only be used when required.

The system must not assume that every visual relationship requires a Terraform deployment dependency.

---

# Architecture Validation Engine

The validation engine must validate resource configurations, relationships, dependencies, security and operational requirements.

Validation must be rule-based and versioned.

## Validation Categories

### Resource Validation

- Required properties.
- Invalid property values.
- Invalid resource combinations.
- Invalid region and SKU combinations.
- Unsupported configurations.
- Missing parent resources.
- Invalid resource hierarchy.
- Differences between architecture and discovered configuration.

### Networking Validation

- Invalid address ranges.
- Overlapping CIDR ranges.
- Invalid subnet ranges.
- Missing NSG associations.
- Missing route table associations.
- Invalid subnet delegations.
- Invalid private endpoint configurations.
- Missing private DNS configurations where required.
- Unexpected public network exposure.
- Missing connectivity requirements.

### Identity and Security Validation

- Missing managed identities.
- Missing role assignments.
- Excessive permissions.
- Unresolved identity relationships.
- Public network access risks.
- Missing encryption configuration.
- Missing secret management.
- Weak TLS configuration.
- Missing security controls.

### Reliability Validation

- Single points of failure.
- Missing availability configuration.
- Missing disaster recovery strategy.
- Missing backup strategy.
- Unspecified RTO and RPO where required.
- Unsupported regional combinations.

### Monitoring Validation

- Missing diagnostic settings.
- Missing Log Analytics destination.
- Missing application monitoring.
- Missing critical metric alerts.
- Missing action groups.
- Missing activity log monitoring.

### Backup Validation

- Resources without required backup configuration.
- Invalid retention settings.
- Missing backup destination.
- Missing recovery configuration.
- Missing disaster recovery references.

### Cost Validation

- Missing SKU information.
- Unsupported pricing information.
- High estimated costs.
- Resources without consumption assumptions.
- Budget threshold exceeded.
- Missing cost estimate coverage.

### Terraform Validation

- Missing Terraform mapping.
- Unsupported properties.
- Invalid resource references.
- Dependency cycles.
- Missing required variables.
- Unsupported resource configuration.
- Export coverage limitations.

### Ansible Validation

- Unsupported package configuration.
- Unsupported service configuration.
- Missing operating system information.
- Missing inventory group.
- Incomplete host configuration requirements.

### Live Infrastructure Validation

- Resource missing from live infrastructure.
- Resource missing from architecture.
- Configuration difference.
- Unavailable resource details.
- Incomplete discovery.
- Stale discovery snapshot.
- Missing cloud permissions.
- Unsupported resource comparison.

## Finding Severity

Every finding must have one of the following severities:

- Critical.
- High.
- Medium.
- Low.
- Informational.

Each finding must contain:

- Finding ID.
- Rule ID.
- Rule version.
- Title.
- Description.
- Severity.
- Category.
- Affected resource.
- Affected relationship, where applicable.
- Business or technical impact.
- Expected value.
- Actual value, where applicable.
- Recommended remediation.
- Reference documentation.
- Approval blocking status.
- Export blocking status.
- Resolution status.
- Exception status.
- Resolution comments.
- Created and updated timestamps.

## Finding Status

Supported statuses:

- Open.
- In Progress.
- Resolved.
- Accepted Exception.
- Not Applicable.

Users must be able to navigate from a finding directly to the affected resource and configuration field.

A validation exception must not automatically make an invalid resource configuration valid for Terraform export.

## Architecture Quality Assessment

Validation should align with the five Azure Well-Architected Framework pillars:

- Reliability.
- Security.
- Cost Optimization.
- Operational Excellence.
- Performance Efficiency.

The system should provide an overall architecture assessment, individual pillar findings and a summary of unresolved issues.

The system must not claim that an architecture is certified or compliant merely because it passes internal validation rules.

---

# Azure Cost Calculator

The cost calculator must use the same architecture model and resource configurations as the Architecture Designer.

Users must not need to enter resource information again.

## Pricing Integration

Use the official Azure Retail Prices API for supported public retail price estimates.

Pricing integration must support:

- Service name.
- Product name.
- SKU.
- Meter.
- Region.
- Currency.
- Pricing unit.
- Retail price.
- Effective pricing date, where available.

The pricing engine must use resource configuration and user-defined usage assumptions.

## Cost Calculation Inputs

Depending on resource type, support:

- Region.
- SKU.
- Operating system.
- Instance count.
- Operating hours.
- Monthly usage hours.
- CPU and memory tier.
- Storage capacity.
- Transaction volume.
- Data transfer.
- Database compute tier.
- Database storage.
- Backup retention.
- Monitoring ingestion.
- Log retention.
- Network bandwidth.
- Availability and redundancy configuration.

The system must distinguish between resources with fixed estimates and resources requiring consumption assumptions.

## Cost Dashboard

Display:

- Total estimated monthly cost.
- Total estimated annual cost.
- Resource-level cost.
- Resource group cost.
- Category-level cost.
- Environment-level cost.
- Project-level cost.
- Cost by region.
- Cost by service.

Initial cost categories:

- Compute.
- Networking.
- Database.
- Storage.
- Monitoring.
- Backup.
- Security.
- Other.

## Cost Scenarios

Allow users to create:

- Low usage scenario.
- Expected usage scenario.
- High usage scenario.
- Custom scenario.

Allow users to compare:

- Different VM sizes.
- Different App Service SKUs.
- Different database tiers.
- Different regions.
- Different storage options.
- Different availability configurations.

Changing a cost scenario must not change saved architecture configuration unless the user explicitly chooses to apply the alternative configuration.

## Cost Data Sources

The system must distinguish between:

- **Estimated Cost:** Calculated using the Azure Retail Prices API and user-defined consumption assumptions.
- **Actual Cost:** Retrieved using Azure Cost Management Query API for an authorized connected subscription or billing scope.
- **Forecast Cost:** Retrieved using Azure Cost Management Forecast API for supported scopes.

Actual cost and forecast cost must not be presented as the estimated cost of a proposed architecture.

The cost calculator must support both discovered existing resources and manually proposed resources.

For discovered resources, use retrieved configuration where sufficient pricing information is available.

For proposed resources, use the user-defined architecture configuration.

## Cost Reporting

Support:

- Currency selection.
- Monthly and annual views.
- Cost assumptions.
- Pricing source.
- Pricing retrieval date.
- Unsupported resource costs.
- Excluded cost components.
- Export to CSV.
- Export to Excel.
- Export to PDF.

The system must label retail pricing as retail pricing and must not claim it represents negotiated enterprise pricing or the final customer invoice.

---

# Terraform Export Engine

Terraform must represent the infrastructure architecture.

The Terraform generator must convert the structured architecture definition into provider-specific Terraform files.

For Azure, use the official Terraform AzureRM provider documentation as the source of truth for resource mappings, resource arguments and supported provider versions.

The generator must support both proposed resources and imported existing resources.

## Terraform Export Structure

A generated project may use the following structure:

```text
terraform/
    main.tf
    providers.tf
    versions.tf
    variables.tf
    outputs.tf
    locals.tf
    terraform.tfvars.example
    README.md

    modules/
        networking/
        compute/
        database/
        storage/
        security/
        monitoring/
        backup/

    environments/
        dev/
        qa/
        uat/
        prod/
```

The structure must be generated according to architecture size and resource relationships.

## Terraform Generation Requirements

- Generate supported cloud resources.
- Generate resource references.
- Generate valid dependencies.
- Generate variables for configurable properties.
- Generate outputs for important resource IDs and endpoints.
- Generate resource names and tags.
- Generate region and resource group references.
- Generate reusable modules where appropriate.
- Generate environment-specific variable files.
- Generate provider configuration.
- Pin provider version constraints.
- Include comments for important assumptions.
- Avoid hard-coded credentials.
- Avoid hard-coded secret values.
- Avoid embedding tokens.
- Avoid generating Terraform state files.
- Avoid including actual `.tfvars` secret values.
- Preserve the relationship between the architecture model and generated resource blocks.

## Existing Resource Handling

For imported existing infrastructure, the Terraform generator must distinguish between:

- Resources intended to be newly created.
- Resources that already exist and should be referenced.
- Resources that should be imported into Terraform state by an external process.
- Resources that are not supported for export.

The generator must not assume that every discovered resource should be recreated.

The export must document the handling of existing resources.

Where appropriate, generate Terraform data sources or resource import instructions rather than duplicate resource creation blocks.

The module must not import resources into Terraform state or execute Terraform commands that change infrastructure.

## Terraform Export Coverage

Every resource must have one of these export statuses:

- Fully Supported.
- Partially Supported.
- Not Supported.

For partially supported resources, list properties that cannot be exported.

For unsupported resources, provide a clear reason.

The system must not silently omit unsupported resources or properties.

## Terraform Export Validation

Before generating the final export:

- Validate resource mappings.
- Validate required properties.
- Validate resource references.
- Validate dependency graph.
- Detect circular dependencies.
- Generate Terraform files.
- Run Terraform formatting if the required tooling is available.
- Run Terraform validation if the required tooling and provider initialization are available.
- Produce a validation report.
- Produce an export coverage report.

The export must identify which validation checks were actually executed and which were not executed.

The system must not claim Terraform validation succeeded if Terraform was not run.

## Terraform Execution Restriction

The module must only generate downloadable Terraform artifacts.

It must not execute:

- `terraform apply`.
- `terraform destroy`.
- Infrastructure deployment.
- Resource modification.
- Infrastructure deletion.
- Automatic import into Terraform state.

Terraform execution must remain outside MonitorAI.

---

# Ansible Export Engine

Ansible must be used for reusable OS and application baseline configuration on IT-managed hosts.

Terraform describes cloud infrastructure.

Ansible describes host configuration.

The two exports must be independent and clearly separated.

## Initial Ansible Scope

The initial release must support:

- Declared OS packages.
- Package installation or removal.
- Package versions where supported.
- Service state.
- Service enabled or disabled state.
- Reusable playbooks.
- Reusable roles.
- Inventory group definitions.
- Environment-specific variables.
- Configuration documentation.

The initial release must not attempt to support arbitrary configuration management or remote execution.

## Package Configuration

Allow users to define:

- Package name.
- Package manager or OS family.
- Desired state.
- Version, where supported.
- Description.

Supported initial states:

- Present.
- Absent.
- Latest, where supported and explicitly selected.

## Service Configuration

Allow users to define:

- Service name.
- Desired state.
- Enabled status.
- Description.

Supported states:

- Started.
- Stopped.

## Ansible Export Structure

```text
ansible/
    ansible.cfg

    inventory/
        hosts.example.yml

    playbooks/
        baseline.yml

    roles/
        server_baseline/
            tasks/
                main.yml
            defaults/
                main.yml

    group_vars/
        all.yml.example

    README.md
```

## Inventory Requirements

The generated inventory must contain example inventory groups only.

Example:

```yaml
all:
  children:
    approved_linux_hosts:
      hosts: {}
```

The IT administrator must map the generated inventory group to approved hosts outside MonitorAI.

The module must not automatically discover, add or connect to host systems.

## Ansible Security Restrictions

The system must never:

- Store SSH passwords.
- Store SSH private keys.
- Store Windows administrator passwords.
- Store host login credentials.
- Connect to managed hosts.
- Execute playbooks.
- Maintain an Ansible execution agent.
- Automatically discover hosts.
- Automatically apply host configuration.

Each export must include:

- Required operating system information.
- Required permissions.
- Required Ansible version, where applicable.
- Supported package managers.
- Inventory assumptions.
- Configuration coverage.
- Unsupported settings.
- Manual execution instructions.

---

# Architecture Diagram and Definition Export

The module must support exporting the architecture independently of Terraform and Ansible.

## Supported Export Formats

- PNG.
- JPG/JPEG.
- SVG.
- PDF.
- JSON.
- Terraform ZIP.
- Ansible ZIP.

## Diagram Export Requirements

The exported architecture diagram must include:

- Architecture name.
- Client and project.
- Environment.
- Cloud provider.
- Cloud account, subscription or project reference.
- Region boundaries.
- Subscription boundaries.
- Resource group boundaries.
- VNet and subnet boundaries.
- Resource names.
- Resource types.
- Resource icons.
- Relationship lines.
- Relationship labels.
- Existing versus proposed resource indicators.
- Legend.
- Revision number.
- Export date.

The exported image must maintain readable labels and relationships.

The user must be able to select diagram orientation and layout where supported.

The module must preserve diagram layout when saving and reopening a design.

## Structured JSON Export

The architecture JSON must include:

- Schema version.
- Architecture metadata.
- Client and project references.
- Cloud provider.
- Environment.
- Cloud account, subscription or project context.
- Resource definitions.
- Resource properties.
- Resource identifiers.
- Resource source classification.
- Relationships.
- Dependencies.
- Discovery references.
- Validation metadata.
- Revision information.
- Export support information.

The JSON definition must be suitable for re-import into the Architecture Designer.

The import process must validate schema compatibility and must not silently discard unsupported data.

Discovery snapshots and cloud connection credentials must not be embedded in the architecture JSON export.

---

# Architecture Versioning and Revision History

Every architecture design must maintain revision history.

## Revision Creation

A new revision must be created when a saved architecture is changed.

A revision must contain:

- Revision ID.
- Revision number.
- Revision description.
- Architecture ID.
- Created by.
- Created date.
- Changed resources.
- Changed properties.
- Changed relationships.
- Added resources.
- Removed resources.
- Validation result.
- Approval state.
- Export references.
- Discovery snapshot reference, where applicable.
- Source of the revision.

Example:

```text
Revision 1.0
Initial Azure architecture.

Revision 1.1
Imported existing production resources from Azure discovery.

Revision 1.2
Added proposed private endpoint and private DNS configuration.

Revision 1.3
Added Log Analytics and Azure Monitor alerts.

Revision 1.4
Updated database tier and backup retention.

Revision 1.5
Updated architecture based on latest live infrastructure discovery.
```

## Revision Comparison

The comparison feature must identify:

- Resources added.
- Resources removed.
- Resources modified.
- Property changes.
- Relationship changes.
- Networking changes.
- Security changes.
- Monitoring changes.
- Backup changes.
- Cost estimate changes.
- Validation finding changes.
- Discovery source changes.
- Terraform export changes.

The user must be able to compare any two revisions.

## Restore Earlier Revision

The user must be able to restore an earlier revision.

Restoring must create a new revision using the selected historical architecture definition.

The system must not delete or overwrite intervening revisions.

The new revision must include a description indicating which revision was restored.

If an approved design is restored, the restored version must go through the required review and approval process again.

---

# Design Lifecycle and Approval Management

The architecture lifecycle must support:

- Draft.
- In Review.
- Approved.
- Archived.

Export is an operation available according to lifecycle and export policy; it is not a deployment lifecycle state.

## Draft

In Draft:

- Users can create designs.
- Users can edit designs.
- Users can add and remove resources.
- Users can configure relationships.
- Users can run validation.
- Users can estimate costs.
- Users can save revisions.
- Users can duplicate designs.
- Users can preview diagrams.
- Users can discover cloud resources.
- Users can import selected resources.
- Users can compare against live infrastructure.
- Authorized users can delete designs subject to retention rules.

## In Review

A user can submit a saved revision for review.

The review submission must record:

- Submitted revision.
- Submitted by.
- Submission date.
- Reviewer.
- Review comments.
- Validation summary.
- Outstanding findings.
- Discovery snapshot used, where applicable.
- Infrastructure comparison result, where applicable.

The submitted revision must not be silently modified.

If changes are required, the reviewer must request changes and the design must return to Draft or create a new editable revision.

## Approved

Approval must be associated with an exact revision.

Approval record must include:

- Approval ID.
- Architecture ID.
- Revision ID.
- Approver.
- Approval decision.
- Approval date.
- Comments.
- Validation result.
- Accepted exceptions.
- Audit reference.

An approved design must be protected against accidental modification.

Any subsequent change must create a new revision and require review again.

Approval must not imply that the architecture has been deployed or that live infrastructure has been changed.

## Archived

Archiving must preserve:

- Architecture definition.
- All revisions.
- Diagrams.
- Approval history.
- Validation results.
- Cost estimates.
- Discovery references.
- Export packages.
- Audit records.

Archived designs must be read-only by default.

Restoring an archived design must be permission-controlled and audited.

## Delete Rules

Deletion must be controlled by role and retention policy.

Designs with approval history, discovery history or export history must not be silently hard-deleted.

Where retention is required, archival or controlled deletion must be used.

All deletion actions must be recorded in audit history.

---

# Access Control and Security

The Architecture Designer must enforce tenant, client and project isolation.

## Suggested Roles

**Administrator**

- Manage architecture module settings.
- Manage access.
- View designs within authorized scope.
- Manage retention and archival.
- Manage discovery settings and permissions.

**Architecture Designer**

- Create designs.
- Edit drafts.
- Configure resources.
- Run validation.
- Generate cost estimates.
- Submit designs for review.
- Import discovered resources where authorized.

**Reviewer**

- View submitted designs.
- Review configurations.
- Review findings.
- Review live infrastructure comparison.
- Add comments.
- Request changes.
- Recommend approval.

**Approver**

- Approve or reject submitted revisions.
- Record approval comments.
- Accept permitted exceptions.

**Auditor**

- Read-only access to architecture designs.
- Read-only access to revisions.
- Read-only access to discovery history.
- Read-only access to approval records.
- Read-only access to export history.

## Security Requirements

- Enforce organization-level isolation.
- Enforce client-level isolation.
- Enforce project-level access.
- Enforce role-based permissions.
- Separate edit and approval permissions.
- Audit all important operations.
- Protect generated artifacts.
- Encrypt stored architecture data.
- Never expose cloud connection secrets in architecture definitions.
- Never include credentials in Terraform or Ansible exports.
- Record export downloads.
- Prevent unauthorized cross-client access.
- Use least-privilege cloud discovery permissions.
- Use read-only cloud APIs for discovery.
- Protect discovery job logs from credential leakage.
- Do not log access tokens, secrets or private keys.
- Restrict access to discovery snapshots according to client and project permissions.

---

# Common Multi-Cloud Architecture Framework

The application must use a provider-independent architecture model with provider-specific adapters.

The common architecture model must support:

- Architecture metadata.
- Client and project.
- Environment.
- Cloud provider.
- Cloud account, subscription or project context.
- Resource nodes.
- Resource properties.
- Resource relationships.
- Dependency graph.
- Regions.
- Resource groups or provider-specific equivalents.
- Resource source classification.
- Discovery references.
- Validation findings.
- Infrastructure comparison results.
- Revisions.
- Approval records.
- Cost estimates.
- Export packages.

Provider-specific adapters must handle:

- Resource catalog.
- Resource schemas.
- Configuration panels.
- Live discovery.
- Resource details.
- Region and SKU data.
- Resource relationships.
- Dependency rules.
- Validation rules.
- Cost pricing integration.
- Terraform generation.
- Documentation references.

## Provider Architecture

```text
                 Architecture Designer
                          |
                          v
                Common Architecture Model
                          |
          +---------------+---------------+
          |               |               |
          v               v               v
        Azure            AWS             GCP
        Adapter          Adapter         Adapter
          |               |               |
          v               v               v
      Resource         Resource        Resource
      Catalog          Catalog         Catalog
          |               |               |
      Discovery        Discovery       Discovery
      Service          Service         Service
          |               |               |
      Configuration    Configuration   Configuration
      Schema           Schema          Schema
          |               |               |
      Validation       Validation      Validation
      Engine           Engine          Engine
          |               |               |
      Cost Engine      Cost Engine     Cost Engine
          |               |               |
      Terraform        Terraform       Terraform
      Generator        Generator       Generator
```

## Future AWS Support

AWS must eventually support:

- Organizations and accounts.
- Regions.
- VPC.
- Subnets.
- Route Tables.
- Security Groups.
- Network ACLs.
- Internet Gateway.
- NAT Gateway.
- Load Balancers.
- EC2.
- ECS.
- EKS.
- Lambda.
- RDS.
- S3.
- IAM.
- KMS.
- CloudWatch.
- Backup.
- Live resource discovery.
- Resource import.
- Infrastructure comparison.
- Terraform export.
- Cost estimation.

## Future GCP Support

GCP must eventually support:

- Organization.
- Folders.
- Projects.
- Regions and zones.
- VPC Networks.
- Subnets.
- Firewall Rules.
- Cloud NAT.
- Load Balancing.
- Compute Engine.
- GKE.
- Cloud Run.
- Cloud Functions.
- Cloud SQL.
- Cloud Storage.
- IAM.
- Cloud KMS.
- Cloud Monitoring.
- Backup.
- Live resource discovery.
- Resource import.
- Infrastructure comparison.
- Terraform export.
- Cost estimation.

AWS and GCP must not be shown as fully supported until their resource configuration, discovery, validation, pricing and export capabilities are implemented and tested.

---

# Backend Functional Requirements

The backend must provide separate logical services for:

- Architecture Management.
- Design Wizard.
- Cloud Connection Integration.
- Resource Catalog.
- Resource Discovery.
- Discovery Job Management.
- Discovery Snapshot Management.
- Resource Import.
- Resource Configuration.
- Relationship Management.
- Dependency Graph.
- Architecture Validation.
- Infrastructure Comparison.
- Drift Detection.
- Cost Estimation.
- Terraform Generation.
- Ansible Generation.
- Diagram Generation.
- Revision Management.
- Approval Management.
- Archive Management.
- Export Management.
- Audit Management.

Each service must have a clear responsibility and must not duplicate architecture state.

The services must use the common architecture model as the source of truth.

## Suggested Data Model

Implement database models for the following entities, adapting names to existing project conventions:

- ArchitectureDesign.
- ArchitectureEnvironment.
- ArchitectureCloudAccountReference.
- ArchitectureResource.
- ArchitectureRelationship.
- ArchitectureDependency.
- ResourceCatalogDefinition.
- ResourceConfigurationSchema.
- CloudDiscoveryJob.
- CloudDiscoverySnapshot.
- CloudDiscoveredResource.
- CloudDiscoveredRelationship.
- ResourceImportRecord.
- InfrastructureComparison.
- InfrastructureDifference.
- ArchitectureRevision.
- ArchitectureValidationRun.
- ArchitectureFinding.
- ArchitectureCostEstimate.
- ArchitectureCostItem.
- ArchitectureApproval.
- ArchitectureReviewComment.
- ArchitectureExport.
- ArchitectureArchiveRecord.
- ArchitectureAuditEvent.

Each entity must have appropriate:

- Primary keys.
- Foreign keys.
- Organization and client ownership.
- Created and updated timestamps.
- Created by and updated by references.
- Status fields.
- Required indexes.
- Uniqueness constraints.
- Data isolation controls.

The exact database structure must be reviewed against the existing application's architecture before migrations are written.

## API Requirements

The backend must expose API operations for:

**Architecture Management**

- Create architecture.
- List architectures.
- Retrieve architecture.
- Update architecture.
- Duplicate architecture.
- Archive architecture.
- Restore archived architecture.
- Delete architecture.
- Save architecture.
- Reopen architecture.

**Cloud Connections and Discovery**

- List available cloud connections.
- Retrieve connection details without exposing credentials.
- List available subscriptions, accounts or projects.
- Start resource discovery.
- Retrieve discovery job status.
- Cancel discovery job where supported.
- Retrieve discovery history.
- Retrieve discovery snapshots.
- Refresh discovery.
- Retry failed discovery.
- Retrieve discovered resource details.

**Resource Catalog and Import**

- Retrieve resource catalog.
- Search resource catalog.
- Retrieve resource configuration schema.
- Import discovered resources.
- Preview resource import.
- Retrieve imported resource information.
- Refresh imported resource information.

**Architecture Modelling**

- Add resource.
- Update resource.
- Delete resource.
- Add relationship.
- Update relationship.
- Delete relationship.
- Retrieve dependency graph.

**Validation and Comparison**

- Validate architecture.
- Retrieve findings.
- Resolve findings.
- Compare architecture with live infrastructure.
- Retrieve comparison results.
- Record accepted differences.
- Create architecture revision from selected live resources.

**Cost and Exports**

- Create cost estimate.
- Retrieve cost estimate.
- Compare cost scenarios.
- Generate Terraform.
- Generate Ansible.
- Export diagram.
- Export JSON.
- Retrieve export history.

**Revision and Approval**

- Compare revisions.
- Restore revision.
- Submit for review.
- Approve.
- Reject.
- Request changes.
- Retrieve approval history.

All endpoints must enforce authentication, authorization and organization/client isolation.

---

# Frontend Functional Requirements

The frontend must provide:

- Architecture dashboard.
- Design listing.
- Design creation wizard.
- Cloud connection selector.
- Resource discovery interface.
- Discovery job progress.
- Discovered resource inventory.
- Resource import preview.
- Azure resource catalog.
- Architecture canvas.
- Resource configuration panels.
- Relationship editor.
- Dependency suggestions.
- Validation findings panel.
- Infrastructure comparison view.
- Cost estimation dashboard.
- Revision history.
- Revision comparison.
- Approval workflow.
- Export center.
- Archive management.

The frontend must not maintain a separate architecture state that can become inconsistent with the backend.

The frontend must support:

- Loading states.
- Empty states.
- Error states.
- Save confirmation.
- Unsaved changes warning.
- Validation status.
- Permission-denied messages.
- Discovery progress.
- Discovery partial completion.
- Discovery failure and retry.
- Stale inventory warnings.
- Import preview.
- Export progress.
- Export failure messages.
- Responsive layouts.
- Large architecture diagrams.

Long-running discovery, validation and export jobs must not require the user to keep the browser page open.

---

# Audit and History Requirements

The following actions must be audited:

- Architecture created.
- Architecture updated.
- Architecture duplicated.
- Architecture deleted.
- Architecture archived.
- Architecture restored.
- Resource added.
- Resource modified.
- Resource deleted.
- Relationship added.
- Relationship modified.
- Relationship deleted.
- Cloud connection selected.
- Discovery initiated.
- Discovery completed.
- Discovery partially completed.
- Discovery failed.
- Discovery cancelled.
- Resource imported.
- Resource refreshed.
- Infrastructure comparison executed.
- Difference accepted.
- Finding resolved.
- Exception recorded.
- Revision created.
- Revision restored.
- Revision submitted.
- Revision approved.
- Revision rejected.
- Review comments added.
- Terraform generated.
- Ansible generated.
- Diagram exported.
- JSON exported.
- Export downloaded.

Audit records must include:

- Event ID.
- Organization.
- Client.
- Project.
- Architecture ID.
- Revision ID, where applicable.
- Cloud provider.
- Cloud account, subscription or project reference, where applicable.
- Discovery job or snapshot reference, where applicable.
- User.
- Action.
- Timestamp.
- Relevant object reference.
- Change summary.
- Outcome.

Audit records must not contain cloud secrets, tokens or private credentials.

Approval records and historical revisions must not be silently overwritten.

---

# Non-Functional Requirements

## Performance

- The design listing must support pagination.
- Resource catalogs must support filtering and search.
- Large architecture diagrams must remain usable.
- Discovery must run asynchronously.
- Validation should support asynchronous execution for large designs where necessary.
- Cost calculations should support caching of pricing data with freshness metadata.
- Diagram and export generation should not block unrelated user requests.
- Long-running operations must provide meaningful status and error information.
- Cloud API calls must respect provider throttling and rate limits.
- Discovery must support pagination and partial completion.

## Reliability

- Saved architectures must persist across sessions.
- Failed discovery must not corrupt architecture definitions.
- Failed exports must not corrupt architecture definitions.
- Failed validation must not change the design.
- Revision restoration must be transactional.
- Approval state changes must be atomic.
- Database migrations must preserve existing data.
- Discovery snapshots must be preserved independently of architecture revisions.
- A failed refresh must not delete the last successful discovery snapshot.

## Maintainability

- Use provider-specific resource schemas.
- Use versioned validation rules.
- Use versioned architecture JSON schemas.
- Use reusable resource catalog definitions.
- Avoid hard-coded provider properties throughout frontend components.
- Keep discovery adapters separate from architecture management.
- Keep Terraform and Ansible generation independent.
- Add tests for every new resource type and relationship rule.
- Document unsupported capabilities.
- Keep provider-specific APIs behind adapter interfaces.

## Data Integrity

- Prevent invalid cross-client references.
- Prevent relationships between resources belonging to different architecture designs.
- Prevent duplicate resource IDs within a design.
- Prevent invalid revision references.
- Prevent approvals from referring to nonexistent revisions.
- Prevent exports from being associated with the wrong revision.
- Preserve historical data when restoring earlier revisions.
- Preserve discovery snapshot history.
- Avoid replacing architecture configuration with live configuration without user confirmation.
- Distinguish deleted resources from resources that were not discovered because of permission or API errors.

---

# Development Phases

Development must be performed incrementally. Do not attempt to implement all features in one large change.

## Architecture Foundation

Implement:

- Architecture design CRUD.
- Client/project/environment association.
- Cloud provider selection.
- Azure design wizard foundation.
- Common architecture JSON model.
- Azure resource catalog foundation.
- Resource metadata and schema management.
- Save and reopen architecture.
- Integration with existing cloud connection module.

Acceptance: A user can create an Azure architecture, configure its metadata, save it, reopen it and continue editing without requiring a live cloud connection.

## Azure Resource Catalog and Discovery

Implement:

- Dynamic Azure resource catalog.
- Azure Resource Manager discovery.
- Resource-specific detail retrieval.
- Subscription and resource group discovery.
- Region-based discovery.
- Asynchronous discovery jobs.
- Discovery progress and history.
- Discovery snapshots.
- Partial completion and error handling.
- Read-only permission handling.

Acceptance: A user can select an existing Azure connection, discover actual resources asynchronously and view the discovered inventory without changing live infrastructure.

## Resource Import and Architecture Modelling

Implement:

- Import preview.
- Selective resource import.
- Existing and proposed resource classification.
- Resource-specific configuration panels.
- Drag-and-drop canvas.
- Resource placement and layout persistence.
- Resource relationships.
- Dependency graph.
- Automatic prerequisite suggestions.
- Existing resource and proposed resource combinations.

Acceptance: A user can import actual Azure resources and combine them with proposed resources in one architecture design.

## Infrastructure Comparison

Implement:

- Architecture-to-inventory comparison.
- Resource matching.
- Property comparison.
- Relationship comparison.
- Missing-resource detection.
- Additional-resource detection.
- Stale inventory handling.
- Drift findings.
- Manual acceptance of differences.

Acceptance: A user can compare a selected architecture revision against a discovery snapshot and identify configuration differences without modifying cloud infrastructure.

## Validation Engine

Implement:

- Resource configuration validation.
- Networking validation.
- Dependency validation.
- Security validation.
- Reliability validation.
- Monitoring validation.
- Backup validation.
- Findings and remediation.
- Validation history.

Acceptance: The system identifies invalid configurations, missing dependencies and actionable architecture findings.

## Revision and Approval Management

Implement:

- Revision creation.
- Revision descriptions.
- Revision history.
- Revision comparison.
- Revision restoration.
- Draft status.
- In Review status.
- Approved status.
- Approval records.
- Review comments.
- Audit history.

Acceptance: A design can be reviewed and approved at a specific revision, and later modifications cannot silently retain the earlier approval.

## Cost Calculator

Implement:

- Azure Retail Prices API integration.
- Resource-level pricing.
- Usage assumptions.
- Monthly and annual cost.
- Scenario comparison.
- Cost coverage.
- Cost reports.
- Actual cost integration where supported and authorized.

Acceptance: A supported Azure architecture produces a cost estimate with clear assumptions, pricing date and unsupported resource information.

## Terraform Generator

Implement:

- AzureRM provider mapping.
- Terraform generation.
- Variables and outputs.
- Resource references.
- Dependency handling.
- Reusable modules.
- Environment configuration.
- Existing-resource handling.
- Formatting and validation integration.
- Export coverage report.

Acceptance: A supported Azure architecture generates a downloadable Terraform package with documented assumptions and no deployment execution.

## Ansible Generator

Implement:

- Package declarations.
- Package state.
- Service state.
- Reusable roles.
- Playbooks.
- Example inventory groups.
- Configuration coverage report.
- Manual execution documentation.

Acceptance: A user can export an Ansible package for approved IT-managed hosts without providing or storing host credentials.

## Diagram and Documentation Export

Implement:

- PNG export.
- JPG export.
- SVG export.
- PDF export.
- JSON export.
- Export history.
- Diagram revision identification.

Acceptance: The exported diagram and structured JSON accurately represent the selected architecture revision.

## Security and Hardening

Implement:

- Organization isolation.
- Client isolation.
- Project permissions.
- Role-based access.
- Approval permissions.
- Discovery permission validation.
- Audit verification.
- Archive retention.
- Export security.
- Large architecture testing.
- Regression testing.

Acceptance: All operations respect permissions, audit history and data isolation.

## AWS and GCP

Implement provider-specific adapters, resource catalogs, schemas, discovery, validation, pricing and Terraform generation for AWS and GCP.

Do not start these implementations until the Azure architecture model and provider adapter design are stable.

---

# Acceptance Criteria

The Architecture Designer must not be marked complete based only on the visual appearance of the canvas.

- **AD-001 – Design creation:** User can create an architecture.
- **AD-002 – Design editing:** User can edit a draft.
- **AD-003 – Design duplication:** Copy creates an independent architecture.
- **AD-004 – Design archival:** Design and history are preserved.
- **AD-005 – Design deletion:** Controlled deletion with audit and retention.
- **AD-006 – Client/project organization:** Designs are associated with the correct client and project.
- **AD-007 – Environment support:** Multiple independent environments are supported.
- **AD-008 – Cloud selection:** Azure, AWS and GCP provider selection is modelled.
- **AD-009 – Azure wizard:** Guided Azure workflow saves and resumes.
- **AD-010 – Dynamic resource catalog:** Resource definitions are metadata-driven and extensible.
- **AD-011 – Cloud connection integration:** Existing cloud connections can be selected securely.
- **AD-012 – Live resource discovery:** Actual cloud resources can be discovered through provider APIs.
- **AD-013 – Asynchronous discovery:** Discovery runs in background jobs.
- **AD-014 – Discovery snapshots:** Discovery results are stored with timestamps and scope.
- **AD-015 – Discovery refresh:** Users can refresh previously discovered resources.
- **AD-016 – Resource import:** Users can selectively import discovered resources.
- **AD-017 – Existing/proposed distinction:** Existing and proposed resources are distinguishable.
- **AD-018 – Resource configuration:** Resource-specific properties are configurable.
- **AD-019 – Canvas:** Resources can be dragged and dropped.
- **AD-020 – Relationships:** Typed resource relationships are supported.
- **AD-021 – Dependencies:** Missing prerequisites are identified.
- **AD-022 – Save/reopen:** Architecture and canvas layout persist.
- **AD-023 – Revision history:** Every saved revision is recorded.
- **AD-024 – Revision comparison:** Differences between revisions are displayed.
- **AD-025 – Revision restoration:** Restore creates a new revision.
- **AD-026 – Validation:** Configuration and relationship rules are validated.
- **AD-027 – Findings:** Findings include remediation and severity.
- **AD-028 – Infrastructure comparison:** Architecture can be compared against discovered live infrastructure.
- **AD-029 – Drift detection:** Configuration differences are identified without automatic remediation.
- **AD-030 – Cost calculator:** Supported resources receive cost estimates.
- **AD-031 – Cost scenarios:** Different usage assumptions can be compared.
- **AD-032 – Terraform export:** Supported cloud resources generate Terraform.
- **AD-033 – Terraform coverage:** Unsupported resources and properties are reported.
- **AD-034 – Existing resource export:** Existing resources are not blindly recreated.
- **AD-035 – Ansible export:** Packages and services generate reusable playbooks.
- **AD-036 – Ansible inventory:** Example inventory groups are generated.
- **AD-037 – Diagram export:** PNG, JPG, SVG and PDF are supported.
- **AD-038 – JSON export:** Structured architecture can be exported and re-imported.
- **AD-039 – Review lifecycle:** Draft can be submitted for review.
- **AD-040 – Approval lifecycle:** Specific revisions can be approved or rejected.
- **AD-041 – Approval history:** Approval records are preserved.
- **AD-042 – Archive history:** Archived designs preserve related records.
- **AD-043 – Access control:** Organization/client/project isolation is enforced.
- **AD-044 – Audit:** Important operations are recorded.
- **AD-045 – Deployment restriction:** Approval and exports never execute infrastructure changes.
- **AD-046 – Disconnected design:** Manual architecture design works without a cloud connection.
- **AD-047 – AWS extensibility:** Common architecture model supports future AWS adapter and discovery.
- **AD-048 – GCP extensibility:** Common architecture model supports future GCP adapter and discovery.

---

# Mandatory Development Instructions for Codex

The implementation must follow these instructions.

- First inspect the existing CloudArk codebase, architecture, database models, APIs, frontend structure, authentication, authorization and cloud connection implementation.
- Do not create a separate standalone application for Architecture Designer.
- Integrate the module into the existing application architecture and conventions.
- Reuse existing authentication, organization, client, project, database, cloud connection and audit services where appropriate.
- Do not create duplicate implementations of existing functionality.
- Do not break existing modules or API contracts without an approved migration plan.
- Do not replace existing working features simply to make implementation easier.
- Do not hard-code resource definitions directly into UI components.
- Do not hard-code the available cloud resources as an unchangeable list.
- Use metadata-driven resource catalogs and provider-specific configuration schemas.
- Use provider APIs and SDKs for live resource discovery.
- Do not assume that cloud resources are always connected or available.
- Support manual architecture design without live discovery.
- Support asynchronous resource discovery and refresh.
- Keep discovery snapshots separate from architecture definitions.
- Do not automatically import all discovered resources.
- Require user confirmation before importing discovered resources into a design.
- Maintain a single structured architecture model as the source of truth.
- Use separate provider adapters for Azure, AWS and GCP.
- Keep validation, discovery, comparison, cost estimation, Terraform generation and Ansible generation as separate services.
- Maintain revision and approval integrity.
- Never connect approval actions to infrastructure deployment.
- Never execute Terraform or Ansible.
- Never store infrastructure or host login credentials in generated artifacts.
- Use database migrations for schema changes.
- Never reset, drop or recreate an existing database to implement this module.
- Preserve existing user data.
- Add unit tests, integration tests and frontend tests for every implemented capability.
- Test organization and client isolation.
- Test discovery permissions and partial failures.
- Test asynchronous discovery and retries.
- Test resource import and refresh.
- Test revision comparison and restoration.
- Test approval immutability.
- Test resource dependency and relationship validation.
- Test live infrastructure comparison.
- Test Terraform generation using representative cloud architecture definitions.
- Test Ansible generation using representative host configuration definitions.
- Test exports for unsupported resource handling.
- Run regression tests for existing modules after changes.
- Document all unsupported functionality.
- Do not mark a feature complete unless its acceptance criteria and tests pass.

## Development Execution Process

Work on one phase at a time.

For each phase:

- Inspect the existing implementation.
- Identify reusable components and services.
- Identify missing functionality.
- Prepare the implementation plan.
- Identify database changes.
- Implement backend functionality.
- Implement frontend functionality.
- Add tests.
- Run migrations safely.
- Run backend tests.
- Run frontend tests and production build.
- Run relevant regression tests.
- Review security and access control.
- Update project documentation.
- Record completed requirements and outstanding gaps.

Do not begin the next phase until the current phase has passed its acceptance criteria.

Maintain an implementation tracking document with:

- Requirement ID.
- Current status.
- Existing implementation reference.
- Backend implementation status.
- Frontend implementation status.
- Test status.
- Outstanding issues.
- Completion evidence.

Allowed statuses:

- Not Started.
- Existing.
- Partially Implemented.
- In Progress.
- Completed.
- Blocked.

A requirement must not be marked Completed without implementation and test evidence.

---

# Official Technical Documentation References

Use official documentation as the technical source of truth.

## Microsoft Azure

- Azure Architecture Center: https://learn.microsoft.com/azure/architecture/
- Azure Well-Architected Framework: https://learn.microsoft.com/azure/well-architected/
- Cloud Adoption Framework: https://learn.microsoft.com/azure/cloud-adoption-framework/
- Azure Resource Manager resource dependencies: https://learn.microsoft.com/azure/azure-resource-manager/templates/resource-dependency
- Azure Resource Manager REST API: https://learn.microsoft.com/rest/api/resources/
- Azure Resource Graph: https://learn.microsoft.com/azure/governance/resource-graph/
- Azure Retail Prices API: https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices
- Azure Cost Management APIs: https://learn.microsoft.com/rest/api/cost-management/
- Azure Resource Provider documentation: https://learn.microsoft.com/azure/azure-resource-manager/management/resource-providers-and-types
- Azure SDK documentation: https://learn.microsoft.com/azure/developer/

## AWS

- AWS Architecture Center: https://aws.amazon.com/architecture/
- AWS Well-Architected Framework: https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
- AWS Resource Explorer: https://docs.aws.amazon.com/resource-explorer/latest/userguide/what-is.html
- AWS SDK documentation: https://docs.aws.amazon.com/sdkref/latest/guide/overview.html
- AWS Pricing API: https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/Welcome.html

## Google Cloud

- Google Cloud Architecture Framework: https://cloud.google.com/architecture/framework
- Google Cloud Asset Inventory: https://cloud.google.com/asset-inventory/docs/overview
- Google Cloud APIs: https://cloud.google.com/apis/docs/overview
- Google Cloud Pricing: https://cloud.google.com/billing/docs/how-to/get-pricing-information-api

## Terraform

- Terraform Documentation: https://developer.hashicorp.com/terraform/docs
- AzureRM Provider: https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs
- AWS Provider: https://registry.terraform.io/providers/hashicorp/aws/latest/docs
- Google Provider: https://registry.terraform.io/providers/hashicorp/google/latest/docs
- Terraform Language: https://developer.hashicorp.com/terraform/language
- Terraform Modules: https://developer.hashicorp.com/terraform/language/modules

## Ansible

- Ansible Documentation: https://docs.ansible.com/
- Ansible Package Module: https://docs.ansible.com/ansible/latest/collections/ansible/builtin/package_module.html
- Ansible Service Module: https://docs.ansible.com/ansible/latest/collections/ansible/builtin/service_module.html
- Ansible Inventory: https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html

---

# Final Product Definition

The final Architecture Designer must function as a complete cloud architecture management platform that supports both existing infrastructure and proposed infrastructure.

A user must be able to:

- Create a client and project architecture.
- Select Azure, AWS or GCP.
- Select an existing cloud connection or continue without one.
- Discover actual cloud resources using provider APIs.
- Run discovery asynchronously without keeping the browser open.
- View and refresh discovered resource inventory.
- Import selected live resources into an architecture.
- Create proposed resources manually.
- Combine existing and proposed resources in one design.
- Complete a guided cloud architecture wizard.
- Select and configure cloud resources using dynamic schemas.
- Design infrastructure visually.
- Establish resource relationships and dependencies.
- Save and reopen the architecture.
- Validate configurations and receive actionable findings.
- Compare the design against live infrastructure.
- Identify configuration differences and infrastructure drift.
- Estimate infrastructure costs.
- Create and compare architecture revisions.
- Submit a specific revision for review.
- Obtain approval with a complete audit record.
- Export supported infrastructure as Terraform.
- Export declared host baseline configuration as Ansible.
- Export diagrams as PNG, JPG, SVG and PDF.
- Export the architecture definition as JSON.
- Archive the complete design and its historical records.

The architecture model must remain the single source of truth for the entire module.

The initial implementation must focus on a complete and reliable Azure experience. The design must be extensible to AWS and GCP without requiring a complete rewrite of the common architecture engine.

**Critical restrictions:**

- Cloud discovery must be read-only.
- Discovery must support asynchronous execution.
- A live cloud connection must not be mandatory for architecture design.
- Existing and proposed resources must be clearly distinguishable.
- Importing discovered resources must require user confirmation.
- Architecture editing must never modify live infrastructure.
- Infrastructure comparison must never automatically remediate differences.
- Approval and export must never deploy infrastructure.
- Terraform and Ansible must only be generated as downloadable artifacts.
- No cloud resource or host configuration must be created, modified or deleted by this module.
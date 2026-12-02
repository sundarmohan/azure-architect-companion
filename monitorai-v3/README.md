# MonitorAI V3 development

MonitorAI V3 is a clean-slate application with React and TypeScript, FastAPI, and PostgreSQL. The Phase 7 foundation lives entirely in this directory.

The current Phase 1 release provides the signed-in shell, workspace administration, and placeholders for business modules. See the [implementation report](../PHASE1_IMPLEMENTATION_REPORT.md), [local and EC2 verification status](../PHASE1_TEST_RESULTS.md), and [Phase 1 EC2 runbook](deploy/PHASE1_EC2.md).

## Start the frontend

Use Node 22.12+ on the Node 22 line or Node 24+. From `monitorai-v3/frontend`:

```powershell
npm ci
npm run dev
```

Open [the local development dashboard](http://127.0.0.1:5178/). Start the V3 API on port 18083 so the frontend can load identity configuration and show database readiness through the Vite proxy.

## Verify the foundation

| Area | Command | Directory |
|---|---|---|
| UI tests | `npm test` | `monitorai-v3/frontend` |
| UI type check and build | `npm run build` | `monitorai-v3/frontend` |
| API tests | `python -m pytest` | `monitorai-v3/backend` |
| API schema | `/api/v3/openapi.json` | V3 web service |
| Health | `/health/live` and `/health/ready` | V3 web service |

Use a dedicated Python 3.12 virtual environment under `monitorai-v3/backend` and install `.[test]` before testing. The PostgreSQL integration test requires an isolated `monitorai_v3_test` database and dedicated web and worker roles. A normal no-database test run marks that test skipped.

## Phase 7 scope

The foundation includes the eight-area navigation shell, readiness, API conventions, a separate migration command, tenant and membership schema, row-level security, jobs and outbox tables, and an independent worker command. Increment 7.3 adds Entra sign-in, workspace selection, role permissions, and membership audit history. Connectors, inventory, and product workflows follow in Phase 8.

Increments 7.1 and 7.2 added the project files under `frontend/`, `backend/`, and `deploy/`, along with the local Compose and container definitions. The UI uses hash-based routes so that direct workspace links work with static hosting. The worker and outbox are foundations for later domain jobs and delivery handlers.

Verification on 2026-12-02:

- Frontend type check, production build, and four component tests passed.
- Nine backend tests passed against disposable PostgreSQL 18.4, including restricted-role tenant isolation and job claiming.
- The V3 migration passed an upgrade, downgrade to base, and second upgrade using a dedicated migration role.
- A smoke check served the built frontend and versioned API schema from FastAPI and returned ready with the restricted web role.
- Compose configuration passed validation. The Docker engine was unavailable, so the image build and container smoke test against Compose's PostgreSQL 16 remain pending.

Production cutover on the existing EC2 instance is Phase 10. The current deployment assets are for isolated local development.

See [the local Compose guide](deploy/README.md) for setup, service ports, and how to stop the V3 stack.

## Enable Microsoft Entra ID

Use single-directory app registrations. The API registration needs v2 access tokens and the delegated scope `access_as_user` under the default `api://<api-app-id>` URI. The separate browser registration needs permission to that scope and a Single-page application redirect URI at the served origin, such as `http://localhost:18083/sign-in-callback.html`. If the account uses the Vite origin, register that callback separately. [Microsoft Entra SPA configuration](https://learn.microsoft.com/en-us/entra/identity-platform/quickstart-single-page-app-sign-in)

Set these V3 web runtime variables together:

| Variable | Value |
|---|---|
| `MONITORAI_V3_OIDC_ISSUER` | `https://login.microsoftonline.com/<directory-id>/v2.0` |
| `MONITORAI_V3_OIDC_AUDIENCE` | API application client ID |
| `MONITORAI_V3_OIDC_CLIENT_ID` | Browser application client ID |

The browser uses MSAL authorization code with PKCE and a memory-only token cache. The API verifies signed delegated access tokens and maps the issuer and Entra object ID to V3 memberships. Configure Entra or local sign-in before opening a protected workspace.

For Entra enrollment, a trusted V3 database provisioner adds a row in `public.tenant` and maps the directory user's object ID to `public.principal` with the configured issuer. Add the matching `public.membership` with role `administrator`, `operator`, or `viewer`. Membership changes are recorded by the database and the event records the provisioning database role. Users & Roles displays the signed-in user's permissions. Local user creation and role assignment are available in the workspace administration UI. Entra enrollment remains a provisioner workflow.

## Phase 8A Azure connections and inventory

In Settings → Cloud Connections, a workspace administrator adds the Azure directory ID, service principal application ID, and subscription ID. An administrator or operator can queue a synchronization. Operations → Resource Health reads the resulting shared inventory. The current view reports health as unavailable until telemetry collection is added.

The worker accepts a deployment-provisioned JSON array through `MONITORAI_V3_AZURE_CREDENTIALS`. Each entry has `tenant_id` (the MonitorAI workspace UUID), `azure_tenant_id`, `client_id`, `subscription_id`, and `client_secret`. Use an approved identity with read access covering the selected subscription. Partial authorization can limit the resources Azure returns. Supply values through local protected configuration or your deployment secret store. Keep credentials out of the browser, source control, and command output. [Azure Resource Manager resource listing](https://learn.microsoft.com/en-us/rest/api/resources/resources/list?view=rest-resources-2021-04-01)

An active synchronization is shared across repeat requests. The worker follows at most 20 pages and collects at most 10,000 observed resources. It updates the inventory only after a complete collection within those limits. Provider errors preserve the last successful inventory. See the [tenant endpoints in the API schema](http://127.0.0.1:18083/api/v3/openapi.json) when the V3 service is running.

The initial collection covers Azure public-cloud inventory. Phase 1 disables the cloud API and shows module placeholders. Management hierarchy, resource relationships, managed identity, AWS, GCP, and live provider validation remain pending in the later cloud inventory slice.

### Review and verification

The review covered the V3 frontend and API entry points, Entra identity and role enforcement, PostgreSQL migrations and tenant isolation, the worker, and local deployment configuration. This increment adds the cloud workspace screens, the Azure collector and worker handler, and migration `v3_0003`. It addresses the worker's outbound network and transient database failures. Staging and production can require Entra configuration at startup.

- Ten frontend tests and the production build passed.
- Twenty-nine backend tests passed on disposable PostgreSQL 18.4. The migration upgraded from `v3_0002`, downgraded to base, and upgraded again.
- The integration test uses signed fixture tokens, restricted database roles, and mocked Azure. It verifies workspace isolation, duplicate sync handling, concurrent claims, worker ownership, and retention after a failed refresh.
- Compose configuration validated. Provider connectivity, container runtime recovery, and authenticated staging ingress still need separate validation.

Production review items include a release dependency lock, pinned base images, worker health, staging ingress verification, and a secrets rotation process. Phase 8B and later modules remain pending.

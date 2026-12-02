# MonitorAI V3.0 Phase 1 implementation

The Phase 1 code lives in [monitorai-v3](monitorai-v3/README.md). It uses the existing V3 React and TypeScript frontend, FastAPI service, and dedicated PostgreSQL migration history.

| Area | Phase 1 delivery |
|---|---|
| Shell | Eight navigation areas, requested subpages, breadcrumbs, responsive layout, dashboard links, and explicit empty states |
| Identity | Local sign-in with Argon2id and server-managed sessions, secure bootstrap, and existing optional Entra sign-in |
| Administration | Workspace role enforcement, user creation and role assignment, membership audit display, and persisted application settings |
| Database | Dedicated V3 schema, tenant-scoped tables and database roles, and Alembic migration `v3_0004` |
| Operations | API liveness and readiness, request IDs, structured request logs, and isolated Compose deployment assets |

## Architecture decisions

- Phase 1 runs alongside V2.2 on a dedicated V3 origin. The current brief supersedes the earlier plan to switch the V2.2 route at cutover. V2.2 serves its existing URL throughout this release.
- The local identity mode meets the Phase 1 requirement for password-backed login and secure administrator bootstrap. Entra is still available for organizations that configure it.
- The previously developed Azure inventory code stays in the V3 source tree. Phase 1 disables its API and leaves Cloud Connections and Resource Health as placeholders.
- A read-only role and permission catalog defines effective privileges. Administrators can assign the seeded roles to local accounts within their workspace.
- The Chrome smoke test uses an existing browser executable and a disposable V3 database. The EC2 manifest uses HTTPS and secure cookies. The local HTTP fixture uses the isolated development cookie option.

## Release evidence

See [test results](PHASE1_TEST_RESULTS.md), [deployment and recovery](PHASE1_DEPLOYMENT_GUIDE.md), and [pending items](PHASE1_PENDING_ITEMS.md). A production URL and release acceptance depend on successful EC2 preflight, rollout, and browser verification.

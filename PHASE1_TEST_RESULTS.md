# MonitorAI V3.0 Phase 1 test results

Local runs used disposable PostgreSQL 18.4, restricted V3 database roles, and synthetic administrator credentials. The automated browser test ran Chrome against the built frontend served by FastAPI on loopback.

| Check | Result |
|---|---|
| Frontend unit and component tests | 10 passed across 3 files |
| Frontend production build | Passed |
| Backend/API tests | 31 passed, including account bootstrap, authentication, logout revocation, role enforcement, tenant isolation, and settings |
| Alembic migrations | Upgraded to `v3_0004`, downgraded to base, and upgraded from empty using the dedicated migration role |
| Browser workflow | Passed protected deep links, sign-in, all module links, mobile dashboard width, settings, user creation, role assignment, audit access, and logout |
| Local restart persistence | Passed. Chrome verified saved settings and the assigned role after restarting the API and PostgreSQL |
| V3 Compose configuration | Development and Phase 1 manifests validated |
| EC2 preflight script | Bash syntax and invalid-argument handling passed locally |
| Docker image build and container health | Pending. The local Docker Linux engine was unavailable |
| V3 GitHub Actions | V3 verification workflow added. Remote execution pending |
| EC2 capacity and isolation preflight | Pending authorized host access |
| EC2 HTTPS and browser acceptance | Pending deployment |
| V2.2 live availability before and after release | Pending deployment |

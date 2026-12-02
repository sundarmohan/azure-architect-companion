# MonitorAI V3.0 Phase 1 deployment and recovery

Deploy V3 beside V2.2 using a dedicated release directory, Compose project, PostgreSQL database and volume, networks, runtime configuration, credentials, and HTTPS hostname.

## Preflight

Identify the intended instance using an authorized SSH or SSM connection. Capture OS, CPU and RAM, disk space, Docker and Compose versions, container and network names, listening ports, existing proxy and deployment paths, and firewall and EC2 security-group rules. Verify capacity for a concurrent PostgreSQL and web service, and that the proposed V3 upstream port and HTTPS hostname are available. Record the existing V2.2 public URL and baseline its availability before touching the V3 deployment.

Inspect from the host using the helper in the [EC2 operations runbook](monitorai-v3/deploy/PHASE1_EC2.md). Verify security-group rules separately through approved AWS access. A proxy already bound to HTTPS requires an isolated virtual host or a separate HTTPS ingress. Preserve the active V2.2 virtual host and endpoints.

## Release

1. Run the checks in [Phase 1 test results](PHASE1_TEST_RESULTS.md). Build the V3 image and verify migration and readiness with an isolated database.
2. Install the V3 release in its own path. Supply distinct V3 database credentials through a restricted runtime configuration and set the exact V3 HTTPS origin.
3. Start the V3 database, run the one-shot release migration, and start the loopback web service using the isolated [production Compose instructions](monitorai-v3/deploy/PHASE1_EC2.md#configure-the-isolated-release).
4. Run the V3 bootstrap command and enter the initial administrator password through its hidden prompt. Keep the password out of arguments and logs.
5. Confirm loopback readiness, configure the isolated HTTPS hostname, validate the proxy configuration, and verify existing routes and V3 HTTPS. The database stays on the internal network.
6. Verify browser login and logout, workspace navigation, user creation and role assignment, tenant access, restart persistence, and V2.2 public availability.

## Recovery

Identify the V3 Compose project before running recovery commands. Disable the V3 route if needed, then restore the last compatible V3 image and configuration. Preserve the V3 volume when stopping the project. Back up the database before applying migrations and restore verified backups into an independent recovery database for validation. Recover the V3 route only after readiness and authenticated smoke tests pass.

If an ingress change must be reverted, restore the saved configuration for the affected V3 route and verify the existing V2.2 route. Details depend on the host preflight and proxy configuration.

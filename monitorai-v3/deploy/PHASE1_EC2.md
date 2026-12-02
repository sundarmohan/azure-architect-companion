# Phase 1 EC2 operations

Phase 1 uses a dedicated HTTPS subdomain alongside V2.2. The V3 release directory, `.env.phase1`, Compose project, database, volume, network, credentials and logs are independent. The later production URL cutover is outside this release.

## Identify and inspect the host

Use the approved SSH or Session Manager identity. Verify the target instance ID out of band. From the approved host, run the read-only preflight with the proposed high loopback port and an existing parent directory for the new V3 release.

```bash
bash deploy/ec2-preflight.sh '<approved-instance-id>' '<free-high-port>' '<approved-release-parent>'
```

The script verifies instance identity, confirms the local Docker context and shows OS, CPU, memory, disk, container/network inventory and host listeners. Review active V2.2 load and projected peak headroom. The V3 web and database containers have memory caps of 512 MiB and 768 MiB respectively. Initial migration can add up to 256 MiB. Include host headroom, PostgreSQL data growth, container logs, backups and image space. Review the existing proxy layout, host firewall and attached AWS security groups through authorized read-only access. Keep V2.2 deploy credentials scoped to V2.2.

Use a separate V3 DNS name, the verified HTTPS listener and a reverse-proxy upstream of `127.0.0.1:<verified-port>`. The manifest requires the port explicitly. PostgreSQL stays on an internal Compose network with zero published ports. The proxy needs a host-accessible loopback connection. If it cannot reach the host's loopback safely, settle the proxy routing before deployment.

## Configure the isolated release

Run the V3 CI verification and build the image on a compatible build host. Publish the verified V3 image to the approved private registry under its own release tag. Record the resulting content digest. Stage the verified V3 deployment files under their dedicated release path and use that exact V3 digest and an approved PostgreSQL 16 digest reviewed for the host architecture.

In the V3 release directory, create a mode-0600 `.env.phase1` using your approved secrets mechanism. The launch manifest needs these keys:

| Variable | Value |
|---|---|
| `MONITORAI_V3_IMAGE` | Published V3 application image reference with `@sha256:` digest |
| `MONITORAI_V3_POSTGRES_IMAGE` | Approved PostgreSQL 16 image reference with `@sha256:` digest |
| `MONITORAI_V3_LOOPBACK_PORT` | Port verified by the host preflight |
| `MONITORAI_V3_PUBLIC_ORIGIN` | Exact dedicated V3 HTTPS origin, without a path or trailing slash |
| `MONITORAI_V3_DB_ADMIN_PASSWORD` | Dedicated bootstrap PostgreSQL password |
| `MONITORAI_V3_DB_MIGRATOR_PASSWORD` | Dedicated migration PostgreSQL password |
| `MONITORAI_V3_DB_WEB_PASSWORD` | Dedicated web PostgreSQL password |
| `MONITORAI_V3_DB_WORKER_PASSWORD` | Dedicated reserved PostgreSQL role password |

Generate four distinct random 64-character hex strings so connection URLs can embed them without substitutions. Keep all credentials in the V3 release secret file or the approved secret store. The production manifest requires local authentication, secure cookies and the pinned HTTPS origin. The later Azure business worker is outside the Phase 1 manifest.

Use the explicit V3 project name and manifest in every command. Commands assume the current directory is the new V3 release.

```bash
phase1() {
  docker compose --project-name monitorai-v3-phase1 --file compose.phase1.yml --env-file .env.phase1 "$@"
}
phase1 config --quiet
phase1 config --images
phase1 pull
phase1 up --detach --wait --wait-timeout 180
phase1 ps --all
```

Confirm the image listing contains the reviewed digests before pulling. The migration uses the V3 migration role and must succeed before web starts. Verify `http://127.0.0.1:<verified-port>/health/ready` on the EC2 host.

Bootstrap the first V3 administrator through the migration identity. Enter a unique password at the secure prompt and keep it in the organization's password manager.

```bash
phase1 run --rm migrate python -m app.bootstrap \
  --tenant-slug '<workspace-slug>' --tenant-name '<workspace-name>' --username '<admin-username>'
```

## Activate and verify HTTPS

Record the V2.2 endpoint response, service start times and health before the change. Have the authorized ingress owner back up the active configuration and validate an additive V3-only site stanza. Apply it through the existing proxy's graceful configuration reload workflow. Keep the V2.2 route and target exactly as recorded. Some proxy layouts require sharing a listener with V2.2. A new site configuration needs an isolated hostname and an approved upstream mapping before applying any change.

Use the dedicated V3 browser URL to verify certificate validity, unauthenticated access behavior, administrator sign-in, tenant selection, the dashboard, module navigation, user creation, role assignment, protected APIs and logout. Restart only the V3 web and database services through the V3 Compose project and confirm data persistence and readiness recovery. Recheck V2.2 endpoint health and service start times. Record commands and outcomes.

## Recovery and rollback

Before a later migration, take an encrypted, off-host V3 database backup. For a development recovery drill, use `pg_dump --format=custom` inside the V3 database container with the dedicated bootstrap role and a private output path, record a checksum and verify the archive with `pg_restore --list`. Recover to an independently named V3 database and verify against that database first. Keep PostgreSQL credentials and the encrypted archive metadata with the approved recovery store.

On initial release failure, restore the backed-up ingress configuration with the validated graceful reload workflow. Stop only the V3 Compose project with `phase1 down`. The V3 database volume persists for investigation and recovery. For later application rollback, reuse the previous verified image only with a compatible schema or recover V3 to a separately verified database. Keep V2.2 available throughout.

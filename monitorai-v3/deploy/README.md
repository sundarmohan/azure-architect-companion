# V3 development stack

Run these commands from `monitorai-v3/`. The stack requires Docker with Compose and uses port `18083` on loopback.

1. Copy `.env.example` to `.env`. Populate it with four distinct passwords generated for this stack. Use 64 hexadecimal characters per password so the migration and runtime passwords are valid in database URLs.
   For local password sign-in, use `MONITORAI_V3_LOCAL_AUTH=1`, `MONITORAI_V3_INSECURE_LOCAL_COOKIE=1` and the loopback origin `http://127.0.0.1:18083`. Reserve secure cookies and HTTPS for the deployed origin.
2. Validate the configuration without printing resolved environment values.

   ```sh
   docker compose config --quiet
   ```

3. Build the V3 image and start the stack.

   ```sh
   docker compose up --build --detach --wait
   docker compose ps --all
   curl --fail http://127.0.0.1:18083/health/live
   curl --fail http://127.0.0.1:18083/health/ready
   ```

4. Open `http://127.0.0.1:18083/` for the packaged frontend. Use `docker compose down` when done. This command preserves the development database volume.

For initial local administrator provisioning after migrations:

```sh
docker compose --project-name monitorai-v3-dev run --rm migrate python -m app.bootstrap \
  --tenant-slug '<workspace-slug>' --tenant-name '<workspace-name>' --username '<admin-username>'
```

The Compose project is named `monitorai-v3-dev`. PostgreSQL uses `monitorai_v3_dev` and an internal container network. The database has no host port. The SQL files under `postgres/` run when a new database volume is initialized. Editing `.env` alone does not rotate existing database passwords.

The one-shot `migrate` service uses `MONITORAI_V3_MIGRATION_DATABASE_URL` and owns the V3 database. The `web` service starts after the migration succeeds and uses a restricted role. The packaged frontend resides at `/app/static`. The optional `cloud-development` profile runs the earlier Azure collector for subsequent development. Its worker uses a separate role and outbound network and has no published ports.

## Recovery exercise for development

Use a separate recovery database and volume to verify restoration. Capture a custom-format logical dump from the development database, record its checksum, and inspect its archive listing before restoring. Verify application readiness and the expected records in the recovery environment. A production backup design must account for off-host encrypted storage, restoration permissions, and a recovery window. This Compose file is intended for local development.

## CI and production handover

The V3-only GitHub Actions workflow runs frontend/backend tests, builds the image, and checks container readiness against a disposable database. It does not publish or deploy. The [Phase 1 EC2 operations guide](PHASE1_EC2.md) covers the separate HTTPS deployment and recovery.

The Phase 1 EC2 manifest enables local authentication, requires identity at startup and uses secure session cookies. Verify authenticated access through the dedicated HTTPS route. Validate request limits, security headers and container recovery before releasing the URL.

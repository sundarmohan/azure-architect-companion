# Production database migrations

`deploy/deploy.sh` refuses every Alembic revision change unless it is listed in
`migration_plan()`. Each approved transition names the revision that application
rollback must return the schema to, or `-` when rollback restores only the
previous image.

| From (production) | To (candidate head) | Rollback schema target | Status |
|---|---|---|---|
| `0020_assessment_records` | `0036_azure_collection_state` | none (image only) | Applied with release `dc3d1cc` |
| `0036_azure_collection_state` | `0039_monitoring_intel` | `0036_azure_collection_state` | Applied (release `eef1c19`) |
| `0039_monitoring_intel` | `0040_monitoring_notify` | `0039_monitoring_intel` | Approved in script; not yet applied |

## Release 0039 → 0040 (monitoring notifications)

`0040_monitoring_notify` creates `monitoring_notification_channels` and adds two nullable columns
(`notified_severity`, `notified_at`) to `monitoring_intel_alerts`. No data is rewritten. The previous image
(head `0039`) cannot start on `0040`, so rollback runs `alembic downgrade 0039_monitoring_intel` first, which
drops the channel table (webhook configuration) and the two columns; a backup is taken before the downgrade.
Set `MONITORAI_PUBLIC_URL=https://<public host>` in `~/monitorai-v22/.env` to include MonitorAI links in
notifications (optional).

## Release 0036 → 0039 (monitoring intelligence)

### What changes

| Revision | Change | Effect on existing data |
|---|---|---|
| `0037_arch_discovery` | New tables `azure_discovery_jobs`, `azure_discovery_snapshots`, `azure_discovered_resources` | None |
| `0038_threshold_samples` | `azure_metric_thresholds.consecutive_samples INTEGER NOT NULL DEFAULT 1` and check `BETWEEN 1 AND 24` | Existing rows get `1`, which matches the previous single-sample behaviour |
| `0039_monitoring_intel` | New tables `monitoring_settings`, `monitoring_threshold_rules`, `monitoring_intel_alerts`, `monitoring_alert_events`, `monitoring_ip_records`, `monitoring_unused_reviews` | None. Names do not collide with the existing `monitoring_alerts` table (incidents, `0008`) |

No existing table is renamed or dropped, no column type changes, and no data is
rewritten. Alembic runs the three revisions in one PostgreSQL transaction, so a
failed upgrade leaves the database at `0036`.

### Application compatibility

- The **new image** requires `0039`.
- The **previous image** works with the added tables and the defaulted column, but it
  runs `alembic upgrade head` at startup (`backend/app/main.py`). On a database at
  `0039` that fails with an unknown revision, so the previous image cannot start
  until the schema is back at `0036`. This is why rollback downgrades first.
- While the migration runs, the previous container keeps serving. `0038` takes a
  brief exclusive lock on `azure_metric_thresholds`.

### Deployment order (automated by `deploy.sh`)

1. Pre-flight checks: the app and Postgres containers, a healthy database, the
   expected volume, no published database port, the app bound to `127.0.0.1:8003`.
2. Pull the candidate image, then log `Database revision: X; candidate head: Y`.
3. Refuse the release unless `X → Y` is an approved plan.
4. Back up the database to
   `~/monitorai-v22/releases/<release-id>/database-backup/monitorai-before-0039_monitoring_intel.dump`
   (`pg_dump -Fc`). The script validates it with `pg_restore --list`, then writes and
   checks a SHA-256 file. The directory is mode 700 and the files 600.
5. Run `alembic upgrade head` with the candidate image, then check that
   `alembic current` equals the head.
6. Record the previous image and the rollback revision (`0036_azure_collection_state`)
   in the release directory.
7. Start the candidate, then check health, the image, the database container, the
   port binding, `/health` and `401` from `/api/auth/me`. The workflow then runs the
   public Chromium smoke test.
8. If everything passes, the `finalize` step deletes the rollback state.

### Rollback (automatic on failure before finalize, or `deploy.sh rollback`)

1. Stop the candidate app.
2. Back up the current schema, including any alerts, settings and IP records
   created since the deploy, to `monitorai-before-rollback-to-0036_azure_collection_state.dump`,
   with the same checks as step 4.
3. Run `alembic downgrade 0036_azure_collection_state` with the candidate image,
   then confirm the revision. This drops only the tables and the column listed above.
4. Start the previous image and check `/health`.

If the backup or the downgrade fails, the script restarts the candidate image and
exits with "operator recovery required". It never starts the previous image on
an incompatible schema.

**Data impact of rollback:** monitoring alerts, settings, threshold rules, IP
classifications, unused-resource reviews, discovery snapshots and
`consecutive_samples` values created after the deploy are removed from the live
database. They remain in the rollback dump.

After `finalize`, the automatic rollback state is gone. A later manual rollback
must run the same downgrade first (see the recovery reference).

## Recovery reference

Keep the release directory until the migration and the authenticated production
checks are complete. Before you restore anything, stop application writes and
verify the archive checksum from its backup directory:

```bash
sha256sum --check monitorai-before-0039_monitoring_intel.dump.sha256
```

Manual schema rollback after finalize. Run it from `~/monitorai-v22`, with
`IMAGE` set to the 0039 image and `PREVIOUS` set to the image that should run
afterwards:

```bash
docker compose --env-file .env -f docker-compose.yml stop app
MONITORAI_IMAGE_REF="$IMAGE" docker compose --env-file .env -f docker-compose.yml \
  run --rm --no-deps -T app alembic downgrade 0036_azure_collection_state
MONITORAI_IMAGE_REF="$PREVIOUS" docker compose --env-file .env -f docker-compose.yml \
  up -d --no-deps --wait app
```

Restore is a manual operator action. Use the PostgreSQL container and the
credentials it already has in its environment. First restore into a newly
created recovery database and validate the recovered data. Change the
production database only under an approved recovery procedure. A representative
restore command, run inside the container:

```bash
pg_restore --username "$POSTGRES_USER" --dbname "$RECOVERY_DATABASE" \
  --clean --if-exists --no-owner --no-privileges /path/to/monitorai-before-0039_monitoring_intel.dump
```

Do not put database passwords or decrypted Azure credentials in the release
directory, the backup metadata, command history or the deployment logs.

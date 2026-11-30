#!/bin/bash
set -Eeuo pipefail
trap 'echo "Deployment command failed at line $LINENO" >&2' ERR
umask 077
cd "${DEPLOYMENT_DIR:-.}"
export COMPOSE_PROJECT_NAME=monitorai-v22
: "${RELEASE_ID:?}" "${DOCKER_IMAGE:?}" "${IMAGE_TAG:?}"
[[ "$RELEASE_ID" =~ ^[0-9]+-[0-9]+$ ]]
[[ "$IMAGE_TAG" =~ ^[0-9a-f]{40}$ ]]
test -s .env

release="releases/$RELEASE_ID"
state="$release/previous-image"
revision_state="$release/previous-revision"
backup_dir="$release/database-backup"
candidate="$DOCKER_IMAGE:$IMAGE_TAG"
export MONITORAI_IMAGE_REF="$candidate"
existing=(docker compose --env-file .env -f docker-compose.yml)
compose=(docker compose --project-directory "$PWD" --env-file .env -f "$release/docker-compose.yml")

# Approved schema transitions (see deploy/PRODUCTION_DATABASE_MIGRATION.md).
# Prints the revision that application rollback must downgrade to, or "-" when
# rollback restores only the previous image. Every other transition is refused.
migration_plan() {
    case "$1>$2" in
        "0020_assessment_records>0036_azure_collection_state") echo "-" ;;
        # 0037-0039 only add tables, one defaulted column and one check constraint.
        # The previous image runs "alembic upgrade head" at startup and cannot start
        # on a revision it does not know, so rollback downgrades to 0036 first.
        "0036_azure_collection_state>0039_monitoring_intel") echo "0036_azure_collection_state" ;;
        # 0040 adds one table and two nullable alert columns.
        "0039_monitoring_intel>0040_monitoring_notify") echo "0039_monitoring_intel" ;;
        *) return 1 ;;
    esac
}

backup_database() {
    local backup="$backup_dir/$1.dump"
    local checksum="$backup.sha256"
    mkdir -p "$backup_dir" || return 1
    chmod 700 "$backup_dir" || return 1
    test ! -e "$backup" && test ! -e "$checksum" || return 1
    "${existing[@]}" exec -T postgres sh -ec \
        'pg_dump --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --format=custom --no-owner --no-privileges' \
        > "$backup" || return 1
    test -s "$backup" || return 1
    chmod 600 "$backup" || return 1
    "${existing[@]}" exec -T postgres pg_restore --list < "$backup" >/dev/null || return 1
    (cd "$backup_dir" && sha256sum "$(basename "$backup")" > "$(basename "$checksum")") || return 1
    chmod 600 "$checksum" || return 1
    (cd "$backup_dir" && sha256sum --check "$(basename "$checksum")") || return 1
}

candidate_revision() {
    "${compose[@]}" run --rm --no-deps -T app alembic current | awk 'NF {print $1}'
}

rollback() {
    test -s "$state" || return 0
    local current previous
    previous=$(cat "$state")
    current=$("${compose[@]}" ps -aq app)
    if [[ -n "$current" ]]; then
        local image
        image=$(docker inspect --format '{{.Config.Image}}' "$current")
        if [[ "$image" != "$candidate" && "$image" != "$previous" ]]; then
            echo "Running app changed independently. Rollback stopped." >&2
            return 1
        fi
    fi
    if [[ -s "$revision_state" ]]; then
        local target
        target=$(cat "$revision_state")
        "${compose[@]}" stop app || return 1
        if ! backup_database "monitorai-before-rollback-to-$target" ||
            ! "${compose[@]}" run --rm --no-deps -T app alembic downgrade "$target" ||
            [[ "$(candidate_revision)" != "$target" ]]; then
            echo "Schema downgrade to $target failed. Restarting the candidate image; operator recovery required." >&2
            "${compose[@]}" up -d --no-deps --pull never --wait --wait-timeout 180 app || true
            return 1
        fi
        rm -f "$revision_state"
        echo "Database schema downgraded to $target"
    fi
    MONITORAI_IMAGE_REF="$previous" "${compose[@]}" up -d --no-deps --pull never --wait --wait-timeout 180 app || return 1
    curl -fsS http://127.0.0.1:8003/health || return 1
    rm -f "$state"
    echo "Previous application image restored"
}

case "${1:-deploy}" in
    rollback) rollback; exit ;;
    finalize) rm -f "$state" "$revision_state"; exit ;;
    deploy) ;;
    *) exit 2 ;;
esac

app=$("${existing[@]}" ps -q app)
db=$("${existing[@]}" ps -q postgres)
test -n "$app" && test -n "$db"
test "$(docker inspect --format '{{.State.Health.Status}}' "$db")" = healthy
test "$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}{{.Name}}{{end}}{{end}}' "$db")" = monitorai-v22_monitorai_pg_data
test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' "$db")" = 0
test "$("${existing[@]}" port app 8000)" = 127.0.0.1:8003

previous=$(docker inspect --format '{{.Config.Image}}' "$app")
docker image inspect "$previous" >/dev/null
"${compose[@]}" pull app

current=$("${existing[@]}" exec -T app alembic current | awk 'NF {print $1}')
head=$("${compose[@]}" run --rm --no-deps -T app alembic heads | awk 'NF {print $1}')
echo "Database revision: ${current:-none}; candidate head: ${head:-none}"
rollback_revision=""
if [[ -z "$current" || "$current" != "$head" ]]; then
    if ! plan=$(migration_plan "$current" "$head"); then
        echo "Schema-changing release requires a migration plan that preserves rollback compatibility." >&2
        exit 1
    fi
    if [[ "$plan" != "-" ]]; then
        rollback_revision="$plan"
    fi

    backup_database "monitorai-before-$head"

    "${compose[@]}" run --rm --no-deps -T app alembic upgrade head
    migrated=$(candidate_revision)
    if [[ "$migrated" != "$head" ]]; then
        echo "Database migration did not reach the candidate Alembic head." >&2
        exit 1
    fi
else
    "${compose[@]}" run --rm --no-deps -T app alembic upgrade head
fi

printf '%s\n' "$previous" > "$state"
if [[ -n "$rollback_revision" ]]; then
    printf '%s\n' "$rollback_revision" > "$revision_state"
fi
trap 'result=$?; if (( result != 0 )); then rollback || echo "Rollback requires operator recovery" >&2; fi; exit "$result"' EXIT
"${compose[@]}" up -d --no-deps --pull never --wait --wait-timeout 180 app
app=$("${compose[@]}" ps -q app)
test "$(docker inspect --format '{{.Config.Image}}' "$app")" = "$candidate"
test "$("${compose[@]}" ps -q postgres)" = "$db"
test "$("${compose[@]}" port app 8000)" = 127.0.0.1:8003
curl -fsS http://127.0.0.1:8003/health
test "$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:8003/api/auth/me)" = 401

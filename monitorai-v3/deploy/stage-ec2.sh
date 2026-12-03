#!/usr/bin/env bash
set -euo pipefail
umask 077

[[ "${V3_RELEASE_ID:?}" =~ ^[0-9]+-[0-9]+$ ]]
[[ "${V3_REGISTRY_IMAGE:?}" =~ ^ghcr\.io/sundarmohan/azure-architect-companion/monitorai-v3@sha256:[0-9a-f]{64}$ ]]
[[ "${V3_POSTGRES_IMAGE:?}" =~ ^(docker\.io/library/)?postgres@sha256:[0-9a-f]{64}$ ]]
[[ "${V3_PUBLIC_ORIGIN:?}" =~ ^https://[a-zA-Z0-9.-]+(:[0-9]{2,5})?$ ]]
root="$HOME/monitorai-v3"
release="$root/releases/$V3_RELEASE_ID"
[[ "$(pwd -P)" == "$release" && ! -L "$root" && ! -L "$root/releases" ]]
[[ "$(docker context inspect "$(docker context show)" --format '{{.Endpoints.docker.Host}}')" == unix:///* && -z "${DOCKER_HOST:-}" ]]

token=$(curl --noproxy '*' -fsS --max-time 5 -X PUT -H 'X-aws-ec2-metadata-token-ttl-seconds: 30' http://169.254.169.254/latest/api/token)
instance=$(curl --noproxy '*' -fsS --max-time 5 -H "X-aws-ec2-metadata-token: $token" http://169.254.169.254/latest/meta-data/instance-id)
unset token
[[ "$instance" == "${EXPECTED_INSTANCE:?}" && "$(uname -m)" == x86_64 ]]

project=monitorai-v3-phase1
port=18083
cfg="$root/.env.phase1"
exec 9>"$root/.release-lock"
flock -n 9
old_services() {
  for service in app postgres; do
    id=$(docker ps -q --filter label=com.docker.compose.project=monitorai-v22 --filter "label=com.docker.compose.service=$service")
    [[ "$id" =~ ^[0-9a-f]{12,64}$ ]] || return 1
    docker inspect --format '{{.Id}} {{.State.StartedAt}} {{.RestartCount}} {{.State.Running}}' "$id"
  done
}
old_before=$(old_services)
# Preserve the verified V2.2 baseline and only use the separate V3 port.
curl -fsS --max-time 5 http://127.0.0.1:8003/health >/dev/null
[[ -z "$(ss -H -ltn "sport = :$port")" ]]
[[ -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")" ]]
[[ "$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)" -ge 1800000 ]]
[[ "$(df -Pk "$root" "$(docker info --format '{{.DockerRootDir}}')" | awk 'NR > 1 && $4 < 4194304 {bad=1} END {print bad+0}')" == 0 ]]

# Never replace credentials for an existing volume. Reuse only this release's
# private configuration on a retry where no application containers exist.
if [[ ! -f "$cfg" ]]; then
  if docker volume inspect "${project}_database-data" >/dev/null 2>&1; then
    echo 'A V3 volume exists without its matching credentials. Restore the original V3 configuration.' >&2
    exit 1
  fi
  [[ ! -e "$cfg" && ! -L "$cfg" ]]
  (
    set -o noclobber
    for role in ADMIN MIGRATOR WEB WORKER; do
      printf 'MONITORAI_V3_DB_%s_PASSWORD=%s\n' "$role" "$(openssl rand -hex 32)"
    done >"$cfg"
  )
fi
[[ ! -L "$cfg" && -O "$cfg" && "$(stat -c '%a' "$cfg")" == 600 ]]
export MONITORAI_V3_IMAGE="$V3_REGISTRY_IMAGE" MONITORAI_V3_POSTGRES_IMAGE="$V3_POSTGRES_IMAGE"
export MONITORAI_V3_LOOPBACK_PORT="$port" MONITORAI_V3_PUBLIC_ORIGIN="$V3_PUBLIC_ORIGIN"
for role in ADMIN MIGRATOR WEB WORKER; do
  unset "MONITORAI_V3_DB_${role}_PASSWORD"
  grep -Eq "^MONITORAI_V3_DB_${role}_PASSWORD=[0-9a-f]{64}$" "$cfg"
done

compose() {
  docker compose --project-name "$project" --file "$release/compose.phase1.yml" --env-file "$cfg" "$@"
}
auth_dir=$(mktemp -d)
cleanup() {
  rm -f -- "$auth_dir/config.json"
  rmdir -- "$auth_dir"
}
trap cleanup EXIT
export DOCKER_CONFIG="$auth_dir"
printf '%s\n' "${V3_REGISTRY_TOKEN:?}" | docker login ghcr.io -u "${V3_REGISTRY_USER:?}" --password-stdin >/dev/null
unset V3_REGISTRY_TOKEN
compose config --quiet
compose pull
compose up --detach --wait --wait-timeout 180

endpoint="http://127.0.0.1:$port"
verify() {
  curl -fsS --max-time 10 "$endpoint/health/live" | grep -q '"status":"alive"'
  curl -fsS --max-time 10 "$endpoint/health/ready" | grep -q '"migration":"current"'
  curl -fsS --max-time 10 "$endpoint/" | grep -q '<title>MonitorAI V3'
  curl -fsS --max-time 10 "$endpoint/api/v3/auth/config" | grep -q '"local_enabled":true'
  [[ "$(curl -sS --max-time 10 -o /dev/null -w '%{http_code}' "$endpoint/api/v3/auth/session")" == 401 ]]
}
verify
echo 'V3 loopback frontend, API, PostgreSQL migration and auth gate verified.'

db_state() {
  compose exec -T db psql -X -U monitorai_v3_bootstrap -d monitorai_v3_phase1 -Atc \
    "SELECT system_identifier FROM pg_control_system(); SELECT version_num FROM public.alembic_version;"
}
before=$(db_state)
[[ "$before" == *v3_0004 ]]
compose restart db web
for ((try=1; try<=30; try++)); do
  verify 2>/dev/null && break
  sleep 3
done
verify
[[ "$(db_state)" == "$before" ]]
echo 'V3 web and database recovered after restart, using the same database identity and migration.'
[[ "$(old_services)" == "$old_before" ]]
curl -fsS --max-time 5 http://127.0.0.1:8003/health >/dev/null
echo 'V2.2 app and database container IDs, start times and restart counts match pre-stage values.'

# Persist non-secret release settings for later Compose recovery.
printf 'MONITORAI_V3_IMAGE=%s\nMONITORAI_V3_POSTGRES_IMAGE=%s\nMONITORAI_V3_LOOPBACK_PORT=%s\nMONITORAI_V3_PUBLIC_ORIGIN=%s\n' \
  "$V3_REGISTRY_IMAGE" "$V3_POSTGRES_IMAGE" "$port" "$V3_PUBLIC_ORIGIN" >"$release/release.env"

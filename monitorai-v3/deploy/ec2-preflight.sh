#!/usr/bin/env bash
# Read-only checks for the first V3 Phase 1 installation.
set -eu

usage() {
  echo "Usage: bash deploy/ec2-preflight.sh <expected-instance-id> <candidate-loopback-port> <release-parent>" >&2
}

if [[ $# -ne 3 || ! "$1" =~ ^i-[0-9a-f]{8,17}$ || ! "$2" =~ ^[0-9]{4,5}$ || ! -d "$3" ]]; then
  usage
  exit 2
fi
expected_instance=$1
port=$((10#$2))
release_parent=$(cd -- "$3" && pwd -P)
if (( port < 1024 || port > 65535 )); then
  usage
  exit 2
fi

for tool in curl docker ss df awk nproc; do
  command -v "$tool" >/dev/null || { printf 'Required command unavailable: %s\n' "$tool" >&2; exit 1; }
done

token=$(curl --noproxy '*' --proto '=http' -fsS --max-time 3 -X PUT \
  -H 'X-aws-ec2-metadata-token-ttl-seconds: 30' 'http://169.254.169.254/latest/api/token')
actual_instance=$(printf 'header = "X-aws-ec2-metadata-token: %s"\n' "$token" |
  curl --config - --noproxy '*' --proto '=http' -fsS --max-time 3 'http://169.254.169.254/latest/meta-data/instance-id')
unset token
if [[ "$expected_instance" != "$actual_instance" ]]; then
  echo 'The EC2 instance does not match the approved identity.' >&2
  exit 1
fi

if [[ -n "${DOCKER_HOST:-}" ]]; then
  echo 'Use the approved local EC2 Docker context without DOCKER_HOST overrides.' >&2
  exit 1
fi
docker_endpoint=$(docker context inspect "$(docker context show)" --format '{{.Endpoints.docker.Host}}')
case "$docker_endpoint" in
  unix:///*) ;;
  *) echo 'Expected a local Docker Unix socket.' >&2; exit 1 ;;
esac
docker_root=$(docker info --format '{{.DockerRootDir}}')

printf 'Verified EC2 instance %s\n' "$actual_instance"
awk '/^PRETTY_NAME=/{print}' /etc/os-release
printf 'Architecture: %s\nCPU cores: %s\n' "$(uname -m)" "$(nproc)"
awk '/^(MemTotal|MemAvailable):/{print}' /proc/meminfo
df -h -- "$release_parent" "$docker_root"
docker version --format 'Docker server: {{.Server.Version}}'
docker compose version
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
docker network ls
printf 'Release directory parent: %s\n' "$release_parent"
ss -ltn

if [[ -n "$(ss -H -ltn "sport = :$port")" ]]; then
  printf 'Candidate loopback port %s is already occupied.\n' "$port" >&2
  exit 1
fi
if [[ -n "$(docker ps -aq --filter label=com.docker.compose.project=monitorai-v3-phase1)" ]]; then
  echo 'A V3 Phase 1 stack already exists. Follow the V3 upgrade runbook.' >&2
  exit 1
fi

echo 'Read-only checks passed. Review peak host headroom, security groups and HTTPS routing before launch.'

#!/usr/bin/env bash
# Exercise the public ZIPs from a separate LAN client in a disposable Linux runner.
set -euo pipefail
if [[ $# != 2 ]]; then
  echo "Usage: $0 VERIFIED_V030_DOWNLOAD INDEPENDENT_TRUSTED_ROOT" >&2
  exit 2
fi

current_download=$(realpath "$1")
trusted_root=$(realpath "$2")
tools=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d "${TMPDIR:-/tmp}/bom-accept.XXXXXXXX")
current="$scratch/current"
previous="$scratch/previous"
previous_download="$scratch/previous-download"
suffix=${scratch##*.}
project="bom-accept-${suffix,,}"
ns="bom-client-$suffix"
server_link="srv-$suffix"
client_link="cli-$suffix"
server_ip=198.18.0.1
client=(sudo ip netns exec "$ns")
active=
created_namespace=
created_link=

die() {
  echo "$*" >&2
  exit 1
}

compose() (
  cd "$1"
  shift
  docker compose "$@"
)

cleanup() {
  status=$?
  if [[ -n "$active" ]]; then
    compose "$active" down || status=1
  fi
  if [[ -n "$created_namespace" ]]; then
    sudo ip netns del "$ns" || status=1
  fi
  if [[ -n "$created_link" ]] && ip link show "$server_link" >/dev/null 2>&1; then
    sudo ip link del "$server_link" || status=1
  fi
  rm -rf -- "$scratch" || status=1
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Exclude host overrides and registry credentials from Docker invocations. The empty GHCR
# entry keeps the client from discovering a workstation credential store by default.
while IFS= read -r variable; do
  case "$variable" in
    BOM_DIFF_*|COMPOSE_*) unset "$variable" ;;
  esac
done < <(compgen -e)
unset DOCKER_HOST DOCKER_CONTEXT DOCKER_AUTH_CONFIG DOCKER_DEFAULT_PLATFORM REGISTRY_AUTH_FILE
export DOCKER_CONFIG="$scratch/anonymous-docker" COMPOSE_PROJECT_NAME="$project"
mkdir -m 700 "$DOCKER_CONFIG"
printf '%s\n' '{"auths":{"ghcr.io":{}}}' > "$DOCKER_CONFIG/config.json"

extract() {
  python3 -B - "$tools" "$@" <<'PY'
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import zip_release as z

version = sys.argv[2]
download, target = map(Path, sys.argv[3:])
manifest_bytes = (download / "MANIFEST.json").read_bytes()
manifest = z.public_json(manifest_bytes)
z.require(manifest["version"] == version, f"Expected verified ZIP for {version}")
z.check_zip(download / f"bom-differ-{version}-linux-amd64.zip", manifest_bytes, target)
print(z.check_compose(target, manifest))
PY
}
default_port=$(extract 0.3.0 "$current_download" "$current")

# Keep the prior material subject to the same anonymous release and offline proof checks.
python3 -B "$tools/verify_release.py" --version 0.2.0 \
  --backend-package p-r-t-r/bom-differ-backend --gateway-package p-r-t-r/bom-differ-gateway \
  --output "$previous_download"
python3 -B "$tools/verify_offline.py" --directory "$previous_download" --trusted-root "$trusted_root" \
  --workflow-commit 76a94612e3c6aafd80d2e95b76a1de02d69940d8
previous_port=$(extract 0.2.0 "$previous_download" "$previous")
[[ "$default_port" == 8080 && "$previous_port" == 8080 ]] || die "Unexpected customer default port"

expect_removed() {
  local containers networks volumes filter="label=com.docker.compose.project=$project"
  containers=$(docker ps -aq --filter "$filter")
  networks=$(docker network ls -q --filter "$filter")
  volumes=$(docker volume ls -q --filter "$filter")
  [[ -z "$containers$networks$volumes" ]] || die "Compose resources remain for $project"
}
expect_removed
for role in backend gateway; do
  image_id=$(jq -er --arg role "$role" '.images[$role].imageId' "$current/MANIFEST.json")
  if docker image inspect "$image_id" >/dev/null 2>&1; then
    die "Cold anonymous startup requires an uncached $role image"
  fi
done

sudo ip netns add "$ns"
created_namespace=1
sudo ip link add "$server_link" type veth peer name "$client_link"
created_link=1
sudo ip link set "$client_link" netns "$ns"
sudo ip addr add "$server_ip/30" dev "$server_link"
sudo ip link set "$server_link" up
"${client[@]}" ip addr add 198.18.0.2/30 dev "$client_link"
"${client[@]}" ip link set "$client_link" up
"${client[@]}" ip link set lo up

printf 'Name,Quantity\nTEST-R1,1\n' > "$scratch/old.csv"
printf 'Name,Quantity\nTEST-R1,3\nTEST-C1,2\n' > "$scratch/new.csv"

healthy_since() {
  local role=$1 container=$2 expected=$3 deadline=$((SECONDS + 120)) state
  while (( SECONDS < deadline )); do
    state=$(docker inspect --format '{{.Image}} {{.State.Running}} {{.State.Health.Status}} {{.State.StartedAt}}' "$container")
    [[ "$state" == "$expected "* ]] || die "Running $role image differs from MANIFEST.json"
    if [[ "$state" == "$expected true healthy "* ]]; then
      echo "${state##* }"
      return
    fi
    sleep 1
  done
  die "$role did not become healthy"
}

probe() {
  local version=$1 endpoint=$2
  local curl=("${client[@]}" curl --disable --noproxy '*' -fsS --max-time 40)
  "${curl[@]}" "$endpoint/" >/dev/null
  "${curl[@]}" "$endpoint/api/config" | jq -e --arg version "$version" \
    '.version == $version and .auth.enabled == false and .storage == "none"' >/dev/null
  "${curl[@]}" --header "Origin: $endpoint" \
    --form "old_file=@$scratch/old.csv" --form "new_file=@$scratch/new.csv" "$endpoint/api/diff" |
    jq -e --arg version "$version" '(.rows | length == 2) and (.copy_tsv | length > 0) and
      any(.rows[]; .name == "TEST-R1" and .status == "changed" and .old_quantity == 1 and
        .new_quantity == 3 and .delta == 2 and ($version == "0.2.0" or .delta_exact == "2")) and
      any(.rows[]; .name == "TEST-C1" and .status == "added" and .delta == 2)' >/dev/null
}

declare -A containers started image_ids
check_installation() {
  local version=$1 bind=$2 port=$3 role
  [[ "$(compose "$active" port gateway 8080)" == "$bind:$port" ]] || die "Unexpected gateway binding"
  for role in backend gateway; do
    image_ids[$role]=$(jq -er --arg role "$role" '.images[$role].imageId' "$active/MANIFEST.json")
    containers[$role]=$(compose "$active" ps --all -q "$role")
    [[ -n "${containers[$role]}" ]] || die "Missing $role container"
    started[$role]=$(healthy_since "$role" "${containers[$role]}" "${image_ids[$role]}")
  done
  probe "$version" "http://$server_ip:$port"
}

start() {
  active=$1
  compose "$active" up -d
  check_installation "$2" "$3" "$4"
}

stop() {
  local port=$1
  compose "$active" down
  expect_removed
  active=
  local curl_status=0
  "${client[@]}" curl --disable --noproxy '*' -sS --max-time 3 "http://$server_ip:$port/" \
    >/dev/null 2>&1 || curl_status=$?
  [[ "$curl_status" == 7 ]] || die "Expected connection refusal after removal, curl returned $curl_status"
}

echo "Starting v0.3.0 with the shipped defaults and anonymous Docker config"
start "$current" 0.3.0 0.0.0.0 "$default_port"
"${client[@]}" runuser -u "$(id -un)" -- timeout 180 node "$tools/accept_browser_v030.mjs" \
  "http://$server_ip:$default_port/" "$scratch"

echo "Restarting v0.3.0 and verifying both containers and LAN comparison"
compose "$active" restart
for role in backend gateway; do
  [[ "$(compose "$active" ps --all -q "$role")" == "${containers[$role]}" ]] || die "Restart replaced $role"
  after=$(healthy_since "$role" "${containers[$role]}" "${image_ids[$role]}")
  [[ "$after" != "${started[$role]}" ]] || die "$role did not restart"
done
probe 0.3.0 "http://$server_ip:$default_port"
stop "$default_port"

# The old directory and its .env stay intact throughout the documented upgrade and rollback.
custom_port=$(python3 -B - "$default_port" <<'PY'
import socket
import sys

default = int(sys.argv[1])
while True:
    with socket.socket() as custom:
        custom.bind(("0.0.0.0", 0))
        port = custom.getsockname()[1]
    if port != default:
        print(port)
        break
PY
)
printf 'BOM_DIFF_CUSTOMER_BIND=%s\nBOM_DIFF_CUSTOMER_PORT=%s\n' "$server_ip" "$custom_port" > "$previous/.env"
cp "$previous/.env" "$scratch/customer.env"

echo "Establishing v0.2.0 baseline with a custom LAN bind and port"
start "$previous" 0.2.0 "$server_ip" "$custom_port"
stop "$custom_port"

echo "Upgrading to v0.3.0 with the same project and retained settings"
cp "$previous/.env" "$current/.env"
start "$current" 0.3.0 "$server_ip" "$custom_port"
cmp "$current/.env" "$scratch/customer.env"
stop "$custom_port"

echo "Rolling back to the saved v0.2.0 package and settings"
cmp "$previous/.env" "$scratch/customer.env"
start "$previous" 0.2.0 "$server_ip" "$custom_port"
stop "$custom_port"
echo "Public ZIP startup, LAN browser, restart, upgrade, rollback and removal passed"

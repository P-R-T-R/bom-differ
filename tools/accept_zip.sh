#!/usr/bin/env bash
# The separate client has its own network namespace and reaches the gateway via a veth.
set -euo pipefail
download=$(realpath "$1")
tools=$(cd "$(dirname "$0")" && pwd)
scratch=$(mktemp -d)
customer="$scratch/customer"
port=$(python3 -B - "$tools" "$download" "$customer" <<'PY'
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import zip_release as z

download, target = map(Path, sys.argv[2:])
manifest = (download / "MANIFEST.json").read_bytes()
identity = json.loads(manifest)
z.require(identity["version"] == "0.2.0", "Expected the v0.2.0 customer ZIP")
archive, _ = z.asset_names("0.2.0")
z.check_zip(download / archive, manifest, target)
print(z.check_compose(target, identity))
PY
)
cd "$customer"
export COMPOSE_PROJECT_NAME="bom-accept-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}"
export DOCKER_CONFIG="$scratch/anonymous-docker"
mkdir -m 700 "$DOCKER_CONFIG"
ns=bom-client
client=(sudo ip netns exec "$ns")
cleanup() {
  docker compose down --volumes --remove-orphans
  sudo ip netns del "$ns" || true
  sudo ip link del bom-server || true
}
trap cleanup EXIT
sudo ip netns add "$ns"
sudo ip link add bom-server type veth peer name bom-browser
sudo ip link set bom-browser netns "$ns"
sudo ip addr add 198.18.0.1/30 dev bom-server
sudo ip link set bom-server up
"${client[@]}" ip addr add 198.18.0.2/30 dev bom-browser
"${client[@]}" ip link set bom-browser up
"${client[@]}" ip link set lo up
url="http://198.18.0.1:$port"
docker compose up -d --wait --wait-timeout 120
for role in backend gateway; do
  expected=$(jq -er --arg role "$role" '.images[$role].imageId' MANIFEST.json)
  test "$(docker inspect --format '{{.Image}}' "$(docker compose ps -q "$role")")" = "$expected"
done

printf 'Name,Quantity\nTEST-R1,1\n' > "$scratch/old.csv"
printf 'Name,Quantity\nTEST-R1,3\nTEST-C1,2\n' > "$scratch/new.csv"
probe() {
  "${client[@]}" curl --noproxy '*' -fsS --max-time 20 "$url/api/config" | jq -e 'type == "object"' >/dev/null
  "${client[@]}" curl --noproxy '*' -fsS --max-time 40 --header "Origin: $url" \
      --form "old_file=@$scratch/old.csv" --form "new_file=@$scratch/new.csv" "$url/api/diff" |
    jq -e '(.rows | length == 2) and (.copy_tsv | length > 0) and
      any(.rows[]; .name == "TEST-R1" and .status == "changed" and .old_quantity == 1 and .new_quantity == 3 and .delta == 2) and
      any(.rows[]; .name == "TEST-C1" and .status == "added" and .delta == 2)' >/dev/null
}
probe
"${client[@]}" runuser -u "$(id -un)" -- timeout 100 node "$tools/accept_browser.mjs" "$url/" "$scratch"
docker compose restart
docker compose up -d --wait --wait-timeout 120
probe
cleanup
trap - EXIT
test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME")"
test -z "$(docker network ls -q --filter "label=com.docker.compose.project=$COMPOSE_PROJECT_NAME")"

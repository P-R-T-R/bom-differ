#!/bin/sh
set -eu
bundle=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
. "$bundle/lib.sh"
load_settings
require_credentials

url="http://127.0.0.1:$port"
tmp=$(mktemp -d)
trap 'rm -f -- "$tmp/old.csv" "$tmp/new.csv" "$tmp/result.json"; rmdir -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
printf 'Name,Quantity\nTEST-R1,1\n' > "$tmp/old.csv"
printf 'Name,Quantity\nTEST-R1,3\nTEST-C1,2\n' > "$tmp/new.csv"

# Use a curl config on stdin so the password is absent from process arguments.
auth_curl() {
    username=$(cat "$state/credentials/backend/username")
    password=$(cat "$state/credentials/backend/password")
    case "$username" in
        ''|*[!a-zA-Z0-9_-]*) fail 'Invalid generated username file.' ;;
    esac
    case "$password" in
        ''|*[!a-f0-9]*) fail 'Invalid generated password file.' ;;
    esac
    printf 'user = "%s:%s"\n' "$username" "$password" |
        curl --disable --config - --noproxy '*' --max-time 20 "$@"
}

[ "$(curl --disable --noproxy '*' --max-time 20 --silent --output /dev/null --write-out '%{http_code}' "$url/")" = 401 ] ||
    fail 'Anonymous frontend request did not receive 401.'
[ "$(curl --disable --noproxy '*' --max-time 20 --silent --output /dev/null --write-out '%{http_code}' "$url/api/config")" = 401 ] ||
    fail 'Anonymous API request did not receive 401.'
auth_curl --fail --silent --show-error --output /dev/null "$url/"
auth_curl --fail --silent --show-error --output "$tmp/result.json" \
    --form "old_file=@$tmp/old.csv" --form "new_file=@$tmp/new.csv" "$url/api/diff"

# Read JSON using the installed backend's standard library. Output contains synthetic data only.
compose exec -T backend python -c '
import json
import sys

result = json.load(sys.stdin)
expected = {"TEST-R1": ("changed", 1, 3, 2), "TEST-C1": ("added", 0, 2, 2)}
actual = {
    row["name"]: (row["status"], row["old_quantity"], row["new_quantity"], row["delta"])
    for row in result["rows"]
}
if actual != expected or not result["copy_tsv"]:
    raise SystemExit("Synthetic diff failed")
' < "$tmp/result.json"
printf 'Authentication and synthetic BOM comparison passed.\n'

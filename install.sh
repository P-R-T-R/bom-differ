#!/bin/sh
set -eu
bundle=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
. "$bundle/lib.sh"
load_settings
require_credentials
verify_bundle
[ "$(docker version --format '{{.Server.Os}}/{{.Server.Arch}}')" = linux/amd64 ] ||
    fail 'The Docker daemon must run Linux on amd64.'
load_image() {
    role=$1
    name=$(release_value "${2}_IMAGE")
    if ! inspect_image_id "$name" >/dev/null; then
        docker image load --input "$bundle/images/$role.tar"
    fi
    resolve_image_id "$2" >/dev/null
}

load_image backend BACKEND
load_image gateway GATEWAY
compose config --quiet
compose up --detach --wait --wait-timeout 90 --pull never --no-build
printf 'bom differ %s ready at http://127.0.0.1:%s/.\n' "$(release_value RELEASE_VERSION)" "$port"

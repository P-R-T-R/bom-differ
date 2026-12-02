#!/bin/sh
# Shell helpers shared by the release's entry points.
set -eu

fail() {
    printf '%s\n' "$*" >&2
    exit 1
}

check_memory() {
    case "$1" in
        ''|0*|*[!0-9]*|?????*) fail "Invalid $4 memory limit." ;;
    esac
    [ "$1" -ge "$2" ] && [ "$1" -le "$3" ] ||
        fail "Use $2 through $3 MiB for $4 memory."
}

check_cpus() {
    case "$1" in
        0.25|0.5|1|2|4) ;;
        *) fail "Use 0.25, 0.5, 1, 2 or 4 for $2 CPUs." ;;
    esac
}

load_settings() {
    project=${BOM_DIFF_CUSTOMER_PROJECT:-bom-differ-customer}
    case "$project" in
        [!a-z0-9]*|*[!a-z0-9_-]*) fail 'Invalid Compose project name.' ;;
    esac

    port=${BOM_DIFF_CUSTOMER_PORT:-18021}
    case "$port" in
        ''|0*|*[!0-9]*|??????*) fail 'Use a port from 1024 to 65535.' ;;
    esac
    [ "$port" -ge 1024 ] && [ "$port" -le 65535 ] ||
        fail 'Use a port from 1024 to 65535.'

    state_home=${XDG_STATE_HOME:-"$HOME/.local/state"}
    state=${BOM_DIFF_CUSTOMER_STATE_DIR:-"$state_home/bom-differ/$project"}
    case "$state" in
        /*) ;;
        *) fail 'Use an absolute BOM_DIFF_CUSTOMER_STATE_DIR.' ;;
    esac
    BOM_DIFF_CUSTOMER_STATE_DIR=$state
    BOM_DIFF_CUSTOMER_PORT=$port
    export BOM_DIFF_CUSTOMER_STATE_DIR BOM_DIFF_CUSTOMER_PORT
    check_memory "${BOM_DIFF_CUSTOMER_BACKEND_MEMORY_MB:-256}" 128 4096 backend
    check_memory "${BOM_DIFF_CUSTOMER_GATEWAY_MEMORY_MB:-96}" 64 1024 gateway
    check_cpus "${BOM_DIFF_CUSTOMER_BACKEND_CPUS:-0.5}" backend
    check_cpus "${BOM_DIFF_CUSTOMER_GATEWAY_CPUS:-0.25}" gateway
}

release_value() {
    sed -n "s/^$1=//p" "$bundle/release.env"
}

verify_bundle() {
    (cd "$bundle" && sha256sum -c --strict SHA256SUMS)
}

require_credentials() {
    [ -s "$state/credentials/backend/username" ] &&
        [ -s "$state/credentials/backend/password" ] &&
        [ -s "$state/credentials/htpasswd" ] ||
        fail 'Credentials are missing. Run ./init-auth.sh for this project before installation.'
}

inspect_image_id() {
    docker image inspect --format '{{.Id}}' "$1" 2>/dev/null
}

resolve_image_id() {
    image_ref=$(release_value "${1}_IMAGE")
    config_digest=$(release_value "${1}_IMAGE_ID")
    manifest_digest=$(release_value "${1}_MANIFEST_DIGEST")
    for pinned in "$config_digest" "$manifest_digest"; do
        printf '%s\n' "$pinned" | grep -Eq '^sha256:[0-9a-f]{64}$' ||
            fail "Invalid pinned digest for $image_ref."
    done

    image_id=$(inspect_image_id "$image_ref" || true)
    if [ -z "$image_id" ]; then
        # An image may still be present by digest after its tag was removed.
        for pinned in "$manifest_digest" "$config_digest"; do
            image_id=$(inspect_image_id "$pinned" || true)
            [ -z "$image_id" ] || break
        done
    fi
    case "$image_id" in
        "$config_digest"|"$manifest_digest") ;;
        '') fail "Image $image_ref is missing. Run ./install.sh to load it." ;;
        *) fail "Docker tag $image_ref has an unexpected image ID. Resolve the tag collision before retrying." ;;
    esac
    [ "$(inspect_image_id "$image_id" || true)" = "$image_id" ] ||
        fail "Docker cannot resolve the verified immutable ID for $image_ref."
    printf '%s\n' "$image_id"
}

compose() {
    backend_id=$(resolve_image_id BACKEND) || return
    gateway_id=$(resolve_image_id GATEWAY) || return
    BACKEND_IMAGE_ID=$backend_id GATEWAY_IMAGE_ID=$gateway_id \
        docker compose --project-directory "$bundle" --env-file "$bundle/release.env" \
        --file "$bundle/compose.yaml" --project-name "$project" "$@"
}

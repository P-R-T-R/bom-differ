#!/bin/sh
set -eu
bundle=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
. "$bundle/lib.sh"
load_settings

[ "$#" -le 1 ] || fail 'Usage: ./init-auth.sh [username]'
username=${1:-operator}
case "$username" in
    ''|*[!a-zA-Z0-9_-]*) fail 'Use letters, numbers, underscore or hyphen for the username.' ;;
esac
[ "${#username}" -le 64 ] || fail 'Use a username of at most 64 characters.'

umask 077
mkdir -p -- "$state"
[ ! -e "$state/credentials" ] || fail 'Credentials already exist for this project.'
tmp=$(mktemp -d "$state/.credentials.XXXXXXXX")
trap 'rm -f -- "$tmp/backend/username" "$tmp/backend/password" "$tmp/htpasswd"; rmdir -- "$tmp/backend" "$tmp"' EXIT
trap 'exit 1' HUP INT TERM

mkdir -- "$tmp/backend"
printf '%s\n' "$username" > "$tmp/backend/username"
password=$(openssl rand -hex 32)
password=$(printf '%s' "$password" | tr -d '\r')
case "$password" in
    *[!a-f0-9]*) fail 'OpenSSL did not generate a hexadecimal password.' ;;
esac
[ "${#password}" -eq 64 ] || fail 'OpenSSL did not generate a 256-bit password.'
printf '%s\n' "$password" > "$tmp/backend/password"
hash=$(openssl passwd -apr1 -stdin < "$tmp/backend/password")
hash=$(printf '%s' "$hash" | tr -d '\r')
[ -n "$hash" ] || fail 'Could not generate the Nginx password hash.'
printf '%s:%s\n' "$username" "$hash" > "$tmp/htpasswd"
# The bind-mounted files must be readable by the two non-root image UIDs.
# The mode-0700 host directory prevents access by other local users.
chmod 0755 "$tmp/backend"
chmod 0644 "$tmp/backend/username" "$tmp/backend/password" "$tmp/htpasswd"
mv -T -- "$tmp" "$state/credentials"
trap - EXIT HUP INT TERM
printf 'Credentials created for %s in %s/credentials.\n' "$username" "$state"

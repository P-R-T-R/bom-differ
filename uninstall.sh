#!/bin/sh
set -eu
bundle=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
. "$bundle/lib.sh"
load_settings

compose down
printf 'Removed Compose project %s. Its images and operator credentials are available for reinstall.\n' "$project"

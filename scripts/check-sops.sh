#!/usr/bin/env bash
set -Eeuo pipefail
set +x

# Block any *.sops.* files from being committed now that SOPS is retired.
if [[ $# -gt 0 ]]; then
    echo "ERROR: SOPS is retired in this repository; store secrets in Bitwarden Secrets Manager instead:" >&2
    for FILE in "$@"; do
        echo "  - $FILE" >&2
    done
    exit 1
fi

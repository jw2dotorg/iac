#!/usr/bin/env bash
set -Eeuo pipefail

# Verify that every passed *.sops.* file is encrypted with SOPS before commit.
FAILED=0

for FILE in "$@"; do
    [[ -f "$FILE" ]] || continue
    [[ "$(basename "$FILE")" == ".sops.yaml" ]] && continue

    if ! grep -qE '^sops:' "$FILE"; then
        echo "ERROR: unencrypted SOPS file (missing 'sops:' metadata): $FILE" >&2
        FAILED=1
        continue
    fi

    if ! grep -q 'ENC\[AES256_GCM,' "$FILE"; then
        echo "ERROR: SOPS file contains no ENC[AES256_GCM,...] values: $FILE" >&2
        FAILED=1
    fi
done

if [[ "$FAILED" -ne 0 ]]; then
    echo "Encrypt with: sops --encrypt --in-place <file>" >&2
    exit 1
fi

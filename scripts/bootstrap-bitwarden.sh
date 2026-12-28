#!/usr/bin/env bash
set -Eeuo pipefail
set +x

# Bootstrap external-secrets/bws-access-token from the Bitwarden Secrets Manager
# "bootstrap" project. Uses BWS_ACCESS_TOKEN, ~/.config/bws/token, or ~/.config/bws/config.
# Pass --talos to write talos/talsecret.yaml (do not commit it!).

if [[ -z "${BWS_ACCESS_TOKEN:-}" && -f "${HOME}/.config/bws/token" ]]; then
    BWS_ACCESS_TOKEN="$(<"${HOME}/.config/bws/token")"
    export BWS_ACCESS_TOKEN
fi

BOOTSTRAP_PROJECT_ID="${BWS_BOOTSTRAP_PROJECT_ID:-$(
    bws project list -o json | jq -er '.[] | select(.name == "bootstrap") | .id'
)}"

get_secret() {
    local key="$1"
    bws secret list "$BOOTSTRAP_PROJECT_ID" -o json \
        | jq -er --arg key "$key" '[.[] | select(.key == $key)] | if length == 1 then .[0].value else error("Expected exactly one secret named " + $key) end'
}

if [[ "${1:-}" == "--talos" ]]; then
    ROOT_DIR="$(git rev-parse --show-toplevel)"
    get_secret "talsecret" | base64 -d > "${ROOT_DIR}/talos/talsecret.yaml"
    chmod 600 "${ROOT_DIR}/talos/talsecret.yaml"
    echo "Wrote ${ROOT_DIR}/talos/talsecret.yaml (mode 600; do not commit)."
    exit 0
fi

TOKEN="$(get_secret "bws-access-token")"

kubectl create namespace external-secrets --dry-run=client -o yaml \
    | kubectl apply --server-side -f - >/dev/null

kubectl -n external-secrets create secret generic bws-access-token \
    --from-literal="token=${TOKEN}" \
    --dry-run=client -o yaml \
    | kubectl annotate --local -f - kustomize.toolkit.fluxcd.io/prune=disabled -o yaml \
    | kubectl apply --server-side -f - >/dev/null

echo "Applied external-secrets/bws-access-token (prune disabled)."

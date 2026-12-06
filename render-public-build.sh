#!/bin/bash
# Separate opt-in public configuration. Never use the development server.
set -euo pipefail
cd "$(dirname "$0")"
[[ "${NOVA_REVIEWED:-}" == yes ]] || { echo 'Explicit review required' >&2; exit 1; }
[[ ! -e public ]] || { echo 'public already exists' >&2; exit 1; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
args=(--out "$TMP/site" --domain "${NOVA_DOMAIN:?}" --operator "${NOVA_OPERATOR:?}" --contact "${NOVA_CONTACT:?}" --reviewed)
[[ -z "${NOVA_SEARCH_CONSOLE:-}" ]] || args+=(--search-console "$NOVA_SEARCH_CONSOLE")
[[ -z "${NOVA_ADSENSE:-}" ]] || args+=(--adsense "$NOVA_ADSENSE")
python3 release/publish_candidate.py "${args[@]}"
mv "$TMP/site" public

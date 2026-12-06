#!/bin/bash
# Render static preview: no backend, no ads, no indexing.
set -euo pipefail
cd "$(dirname "$0")"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 release/build.py --out "$TMP/site"
python3 release/preflight.py "$TMP/site"
if [ -e public ]; then echo 'public already exists; refusing to overwrite' >&2; exit 1; fi
mv "$TMP/site" public

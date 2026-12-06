#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo 'Python 3 gerekli.' >&2; exit 1; }
python3 release/preview_server.py

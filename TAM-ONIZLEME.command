#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
python3 release/full_preview.py

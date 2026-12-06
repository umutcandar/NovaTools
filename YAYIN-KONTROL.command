#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
read -r -p 'Kendi HTTPS adresinizi girin: ' ORIGIN
read -r -p 'Önizleme mi, indekslenebilir yayın mı? (1/2): ' MODE
case "$MODE" in
  1) python3 release/live_check.py "$ORIGIN" --report QA-LIVE-PREVIEW.json ;;
  2) python3 release/live_check.py "$ORIGIN" --publish --report QA-LIVE-PUBLIC.json ;;
  *) echo 'Geçersiz seçim'; exit 1 ;;
esac
printf '\nHTTPS kontrolleri geçti. Bu sonuç tam tarayıcı ve lisans denetiminin yerine geçmez.\n'

#!/usr/bin/env sh
# Druckreif aus dem Quelltext starten (Linux/macOS). Braucht Python 3.10+ und Pango.
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
export DRUCKREIF_DATEN="${DRUCKREIF_DATEN:-$PWD/daten}"
( sleep 2; command -v xdg-open >/dev/null && xdg-open http://localhost:8091/ ) &
exec python -m druckreif.app

#!/bin/sh
# Baut Druckreif-Setup.run. Aufruf aus dem Repository-Wurzelordner, im Bau-Bild
# (linux/Dockerfile):  sh linux/bauen.sh <commit> <baunummer>
set -eu
stand="${1:-lokal}"; bau="${2:-0}"
printf 'STAND = "%s"\nNUMMER = %s\n' "$stand" "$bau" > druckreif/_stand.py
trap 'rm -f druckreif/_stand.py' EXIT
python -m PyInstaller --noconfirm --clean --log-level WARN paket/druckreif.spec
python linux/laufzeit.py --ziel dist/Druckreif/_internal --glibc build/glibc.txt \
  ${DRUCKREIF_SCHRIFTEN:+--schriften "$DRUCKREIF_SCHRIFTEN"} ${DRUCKREIF_REGELN:+--regeln "$DRUCKREIF_REGELN"}
python paket/lizenzen.py --ziel dist/Druckreif/_internal
python linux/packen.py --programm dist/Druckreif --glibc build/glibc.txt --stand "$stand" --bau "$bau" \
  --aus build/installer/Druckreif-Setup.run

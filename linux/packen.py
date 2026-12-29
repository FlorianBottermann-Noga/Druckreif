"""Baut aus dem Programmordner die eine Datei Druckreif-Setup.run.

Vorn steht linux/setup.sh (lesbar), dahinter das Programm als tar.gz. gzip und
nicht xz: Das kann jedes Linux ohne Nachinstallieren.

  python linux/packen.py --programm dist/Druckreif --glibc build/glibc.txt \\
      --stand <commit> --bau <nummer> --aus build/installer/Druckreif-Setup.run
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import re
import tarfile
from pathlib import Path

HIER = Path(__file__).resolve().parent


def paket(ordner: Path) -> tuple[bytes, int]:
    """(tar.gz, ausgepackte Groesse) - ohne Besitzer, damit nichts vom Bau-Rechner mitkommt."""

    groesse = 0

    def sauber(eintrag: tarfile.TarInfo) -> tarfile.TarInfo:
        nonlocal groesse
        groesse += eintrag.size
        eintrag.uid = eintrag.gid = 0
        eintrag.uname = eintrag.gname = ""
        if eintrag.isfile() or eintrag.isdir():
            eintrag.mode = 0o755 if eintrag.isdir() or eintrag.mode & 0o111 else 0o644
        return eintrag

    roh = io.BytesIO()
    with tarfile.open(fileobj=roh, mode="w", format=tarfile.GNU_FORMAT) as archiv:
        for pfad in sorted(ordner.iterdir()):
            archiv.add(pfad, arcname=pfad.name, filter=sauber)
    return gzip.compress(roh.getvalue(), 9, mtime=0), groesse


def main() -> None:
    teile = argparse.ArgumentParser()
    teile.add_argument("--programm", required=True, type=Path)
    teile.add_argument("--glibc", required=True, type=Path)
    teile.add_argument("--stand", required=True)
    teile.add_argument("--bau", required=True)
    teile.add_argument("--aus", required=True, type=Path)
    a = teile.parse_args()

    from PIL import Image
    Image.open(HIER.parent / "statisch" / "druckreif.ico").convert("RGBA").resize((256, 256), Image.LANCZOS).save(
        a.programm / "druckreif.png")
    (a.programm / "deinstallieren.sh").write_text(
        '#!/bin/sh\n# Entfernt Druckreif. Werke und Einstellungen bleiben.\n'
        + _deinstallieren((HIER / "setup.sh").read_text("utf-8")), "utf-8")

    daten, groesse = paket(a.programm)
    werte = {"STAND": a.stand, "BAU": a.bau, "GLIBC": a.glibc.read_text().strip(),
             "PAKETSUMME": hashlib.sha256(daten).hexdigest(), "PLATZ_MB": str(2 * groesse // 1_000_000 + 50)}
    for name, wert in werte.items():
        if not re.fullmatch(r"[0-9A-Za-z._-]+", wert):
            raise SystemExit(f"{name}: unerwarteter Wert {wert!r}")
    skript = (HIER / "setup.sh").read_text("utf-8")
    werte["PAKETZEILE"] = str(skript.count("\n") + 1)
    for name, wert in werte.items():
        skript = skript.replace(f"@{name}@", wert)
    if re.search(r"='@[A-Z_]+@'", skript):
        raise SystemExit("setup.sh: nicht alle Werte eingesetzt")
    a.aus.parent.mkdir(parents=True, exist_ok=True)
    a.aus.write_bytes(skript.encode("utf-8") + daten)
    a.aus.chmod(0o755)
    print(f"{a.aus}: {a.aus.stat().st_size / 1e6:.1f} MB, ausgepackt {groesse / 1e6:.0f} MB, glibc {werte['GLIBC']}")


def _deinstallieren(setup: str) -> str:
    """Der Installer kann beides; ins Programm kommt nur der Teil zum Entfernen."""

    teile = re.split(r"(?m)^# -{20,} (.+)$", setup)
    abschnitte = {teile[i]: teile[i + 1] for i in range(1, len(teile), 2)}
    anfang = teile[0][teile[0].index("set -eu"):]
    anfang = anfang[:anfang.index("STAND=")] + "STILL=''\nDEINSTALLIEREN=ja\n" + anfang[anfang.index("[ -n \"${HOME:-}\" ]"):]
    return anfang + abschnitte["Meldungen"] + abschnitte["Laufendes Programm"] + abschnitte["Entfernen"]


if __name__ == "__main__":
    main()

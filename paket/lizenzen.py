"""Legt alle Lizenztexte ins Programm: _internal/lizenzen.

  LICENSE, LIZENZEN-DRITTER.md   Druckreif selbst und die Uebersicht
  python/<Paket>-<Fassung>/      jedes mitgelieferte Python-Paket (aus seinen
                                 Metadaten), Python selbst und der Starter von PyInstaller
  UEBERSICHT.txt                 alle Python-Pakete mit Fassung, Lizenz und Quelle

Die Systembibliotheken (Pango, GLib ...) legt vorher linux/laufzeit.py bzw.
windows/laufzeit.py dazu. Fehlt ein Text oder taucht eine Bibliothek auf, die
nicht weitergegeben werden soll, bricht der Bau ab.

Aufruf (nach laufzeit.py):  python paket/lizenzen.py --ziel dist/Druckreif/_internal
"""

from __future__ import annotations

import argparse
import importlib.metadata as metadaten
import os
import re
import shutil
import sys
from pathlib import Path

from packaging.requirements import Requirement

WURZEL = Path(__file__).resolve().parent.parent
LIZENZDATEI = re.compile(r"^(licen[sc]e|copying|notice|authors)", re.I)
# GPL ohne Ausnahme oder aehnlich streng: gehoeren nicht in dieses Programm.
UNERWUENSCHT = re.compile(r"^lib(readline|gdbm|db-)|^(readline|_gdbm)\.", re.I)


def pakete() -> dict[str, metadaten.Distribution]:
    """Alles, was requirements.txt nach sich zieht, und was der Bau dazulegt."""

    offen = [z.split("#")[0].strip() for z in (WURZEL / "requirements.txt").read_text("utf-8").splitlines()]
    offen = [z for z in offen if z] + ["pyinstaller", *(["pystray"] if sys.platform == "win32" else [])]
    gesehen: dict[str, metadaten.Distribution] = {}
    while offen:
        anforderung = Requirement(offen.pop())
        name = re.sub(r"[-_.]+", "-", anforderung.name).lower()
        if name in gesehen:
            continue
        paket = metadaten.distribution(anforderung.name)
        gesehen[name] = paket
        if name == "pyinstaller":   # davon liegt nur der Starter im Programm
            continue
        for zeile in paket.requires or []:
            weitere = Requirement(zeile)
            extras = anforderung.extras or {""}
            if weitere.marker is None or any(weitere.marker.evaluate({"extra": e}) for e in extras):
                offen.append(str(weitere).split(";")[0])
    return dict(sorted(gesehen.items()))


def lizenzname(paket: metadaten.Distribution) -> str:
    angaben = paket.metadata
    if angaben.get("License-Expression"):
        return angaben["License-Expression"]
    aus_klassen = [k.split(" :: ")[-1] for k in angaben.get_all("Classifier", []) if k.startswith("License ::")]
    return ", ".join(aus_klassen) or (angaben.get("License") or "siehe Lizenztext").splitlines()[0]


def quelle(paket: metadaten.Distribution) -> str:
    return f"https://pypi.org/project/{paket.metadata['Name']}/{paket.version}/"


def main() -> None:
    teile = argparse.ArgumentParser()
    teile.add_argument("--ziel", required=True, type=Path)
    a = teile.parse_args()

    fremd = [p.name for p in a.ziel.rglob("*") if UNERWUENSCHT.match(p.name)]
    if fremd:
        sys.exit("Darf nicht mitgeliefert werden: " + ", ".join(fremd))

    ziel = a.ziel / "lizenzen"
    ziel.mkdir(exist_ok=True)
    for name in ("LICENSE", "LIZENZEN-DRITTER.md"):
        shutil.copy2(WURZEL / name, ziel / name)
    shutil.rmtree(ziel / "python", ignore_errors=True)
    zeilen, ohne = [], []
    for name, paket in pakete().items():
        texte = [f for f in paket.files or [] if LIZENZDATEI.match(f.name) and ".dist-info" in f.parts[0]]
        if not texte:
            ohne.append(name)
        ordner = ziel / "python" / f"{name}-{paket.version}"
        ordner.mkdir(parents=True)
        for datei in texte:
            shutil.copyfile(paket.locate_file(datei), ordner / datei.name)
        zeilen.append(f"{name} {paket.version}\n    Lizenz: {lizenzname(paket)}\n    Quelle: {quelle(paket)}\n")
    if ohne:
        sys.exit("Kein Lizenztext gefunden: " + ", ".join(ohne))

    ordner = ziel / "python" / f"python-{sys.version.split()[0]}"
    ordner.mkdir()
    for text in (Path(os.__file__).parent / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt"):
        if text.is_file():
            shutil.copyfile(text, ordner / "LICENSE.txt")
            break
    else:
        sys.exit("Kein Lizenztext von Python gefunden")
    zeilen.append(f"python {sys.version.split()[0]}\n    Lizenz: PSF-2.0\n    Quelle: https://www.python.org/downloads/source/\n")
    (ziel / "UEBERSICHT.txt").write_text("Mitgelieferte Python-Pakete\n===========================\n\n" + "\n".join(zeilen), "utf-8")
    print(f"Lizenztexte: {len(zeilen)} Python-Pakete, {len(list(ziel.rglob('*')))} Dateien in {ziel}")


if __name__ == "__main__":
    main()

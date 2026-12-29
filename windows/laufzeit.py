"""Legt die Satz-Laufzeit neben Druckreif.exe.

  gtk/          Pango, HarfBuzz, Fontconfig, GLib ... aus MSYS2 (UCRT64), genau
                die DLLs, die von WeasyPrint aus erreichbar sind - ermittelt aus
                den Import-Tabellen, nicht geraten.
  gtk/lizenzen  die Lizenztexte dieser Pakete (LGPL & Co.)
  fontconfig/   Ersatzschriften und Fontconfig-Regeln aus dem Linux-Referenzbild
                (Debian): Fehlt einer Buchschrift ein Zeichen, springt unter
                Windows dieselbe Schrift ein wie unter Linux.

Aufruf (Windows, nach PyInstaller):
  python windows/laufzeit.py --msys C:/msys64/ucrt64 --referenz <ordner> --ziel dist/Druckreif/_internal
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import pefile

# Was WeasyPrint per dlopen laedt (text/ffi.py). harfbuzz-vector bleibt bewusst
# draussen: Das Linux-Referenzbild hat es nicht, also auch Windows nicht.
WURZELN = ["libgobject-2.0-0.dll", "libpango-1.0-0.dll", "libharfbuzz-0.dll", "libharfbuzz-subset-0.dll",
           "libfontconfig-1.dll", "libpangoft2-1.0-0.dll"]
NIE = {"libharfbuzz-vector-0.dll"}


def huelle(bin_ordner: Path) -> list[Path]:
    vorhanden = {p.name.lower(): p for p in bin_ordner.glob("*.dll")}
    gesehen: dict[str, Path] = {}
    offen = [n.lower() for n in WURZELN]
    while offen:
        name = offen.pop()
        if name in gesehen or name in NIE or name not in vorhanden:
            continue
        pfad = vorhanden[name]
        gesehen[name] = pfad
        pe = pefile.PE(str(pfad), fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                                               pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
        for eintrag in [*getattr(pe, "DIRECTORY_ENTRY_IMPORT", []), *getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", [])]:
            offen.append(eintrag.dll.decode("ascii", "replace").lower())
        pe.close()
    fehlt = [n for n in (w.lower() for w in WURZELN) if n not in gesehen]
    if fehlt:
        sys.exit(f"Nicht in {bin_ordner}: {', '.join(fehlt)}")
    return sorted(gesehen.values())


def main() -> None:
    teile = argparse.ArgumentParser()
    teile.add_argument("--msys", required=True, type=Path)
    teile.add_argument("--referenz", required=True, type=Path)
    teile.add_argument("--ziel", required=True, type=Path)
    a = teile.parse_args()

    gtk = a.ziel / "gtk"
    shutil.rmtree(gtk, ignore_errors=True)
    gtk.mkdir(parents=True)
    for dll in huelle(a.msys / "bin"):
        shutil.copy2(dll, gtk / dll.name)
        print("gtk/", dll.name)
    lizenzen = a.msys / "share" / "licenses"
    if lizenzen.is_dir():
        shutil.copytree(lizenzen, gtk / "lizenzen")
    vorsatz = "mingw-w64-ucrt-x86_64-"
    staende = sorted(p.name.removeprefix(vorsatz) for p in (a.msys.parent / "var/lib/pacman/local").glob(vorsatz + "*"))
    if not staende or not lizenzen.is_dir():
        sys.exit("MSYS2: Lizenztexte oder Paketliste fehlen")
    (gtk / "lizenzen" / "BIBLIOTHEKEN.txt").write_text(
        "Pakete aus MSYS2, aus denen die Bibliotheken stammen (Quelltexte: https://repo.msys2.org/mingw/sources/)\n\n"
        + "\n".join(staende) + "\n", "utf-8")

    fc = a.ziel / "fontconfig"
    shutil.rmtree(fc, ignore_errors=True)
    shutil.copytree(a.referenz / "schriften", fc / "schriften")
    # Nutzer- und Ortsregeln weglassen: Im Referenzbild zeigen sie ins Leere,
    # unter Windows koennten sie fremde Schriften einschleusen.
    shutil.copytree(a.referenz / "conf.d", fc / "conf.d",
                    ignore=shutil.ignore_patterns("50-user.conf", "51-local.conf"))
    print("fontconfig/schriften:", ", ".join(sorted(p.name for p in (fc / "schriften").rglob("*.ttf"))))
    print("fontconfig/conf.d:", len(list((fc / "conf.d").glob("*.conf"))), "Regeln")


if __name__ == "__main__":
    main()

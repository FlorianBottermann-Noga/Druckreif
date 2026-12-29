"""Legt die Satz-Laufzeit in das Linux-Programm (Gegenstueck zu windows/laufzeit.py).

  _internal/lib*.so*    Pango, HarfBuzz, Fontconfig, GLib ... aus dem
                        Referenzbild - genau die Bibliotheken, die von
                        WeasyPrint aus erreichbar sind (ermittelt mit ldd).
                        Der Starter stellt _internal in den Suchpfad.
  _internal/lizenzen    die Lizenztexte dieser Pakete (LGPL & Co.)
  _internal/fontconfig  Ersatzschriften und Fontconfig-Regeln des Referenzbilds

Nicht dabei ist nur die C-Bibliothek (glibc): Sie gehoert zum System. Welche
Fassung das Programm mindestens braucht, steht danach in build/glibc.txt; der
Installer prueft sie.

Aufruf (im Bau-Bild, nach PyInstaller):
  python linux/laufzeit.py --ziel dist/Druckreif/_internal --glibc build/glibc.txt
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Was WeasyPrint per dlopen laedt (text/ffi.py). harfbuzz-vector bleibt bewusst
# draussen: Das Referenzbild hat es nicht (siehe programm._nur_eigene_bibliotheken).
WURZELN = ["libgobject-2.0.so.0", "libpango-1.0.so.0", "libharfbuzz.so.0", "libharfbuzz-subset.so.0",
           "libfontconfig.so.1", "libpangoft2-1.0.so.0"]
# glibc und der Lader kommen vom System.
SYSTEM = re.compile(r"^(linux-vdso|ld-linux.*|libc|libm|libmvec|libpthread|libdl|librt|libresolv|libutil|libnsl|libanl)\.so")


def suchen(name: str) -> Path:
    aus = subprocess.run(["ldconfig", "-p"], capture_output=True, text=True, check=True).stdout
    for zeile in aus.splitlines():
        if zeile.strip().startswith(name + " ") and "x86-64" in zeile:
            return Path(zeile.split("=>")[1].strip())
    sys.exit(f"Im Bau-Bild fehlt {name}")


def huelle() -> dict[str, Path]:
    gesehen: dict[str, Path] = {}
    for wurzel in WURZELN:
        pfad = suchen(wurzel)
        gesehen[wurzel] = pfad
        aus = subprocess.run(["ldd", str(pfad)], capture_output=True, text=True, check=True).stdout
        for zeile in aus.splitlines():
            treffer = re.match(r"\s*(\S+) => (\S+)", zeile)
            if not treffer:
                continue
            name, ort = treffer.groups()
            if ort == "not":
                sys.exit(f"{wurzel}: {name} nicht gefunden")
            if not SYSTEM.match(name):
                gesehen[name] = Path(ort)
    return gesehen


def lizenz(datei: Path, ziel: Path) -> str:
    """Kopiert den Lizenztext des Debian-Pakets, aus dem die Bibliothek stammt; gibt Paket und Fassung zurueck."""

    for kandidat in (datei, datei.resolve()):
        for pfad in {str(kandidat), str(kandidat).removeprefix("/usr")}:
            aus = subprocess.run(["dpkg", "-S", pfad], capture_output=True, text=True)
            if aus.returncode == 0:
                paket = aus.stdout.split(":")[0]
                text = Path("/usr/share/doc") / paket / "copyright"
                if text.is_file():
                    shutil.copy2(text, ziel / f"{paket}.txt")
                    return subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${Version}  (Quellpaket ${source:Package} ${source:Version})", paket],
                                          capture_output=True, text=True, check=True).stdout
    sys.exit(f"Kein Lizenztext gefunden: {datei}")


def glibc(ordner: Path) -> str:
    """Die hoechste glibc-Fassung, die eine der Dateien verlangt."""

    hoechste = (0, 0)
    for datei in ordner.rglob("*"):
        if datei.is_symlink() or not datei.is_file():
            continue
        with open(datei, "rb") as f:
            if f.read(4) != b"\x7fELF":
                continue
        aus = subprocess.run(["objdump", "-T", str(datei)], capture_output=True, text=True).stdout
        for treffer in re.finditer(r"GLIBC_(\d+)\.(\d+)", aus):
            hoechste = max(hoechste, (int(treffer[1]), int(treffer[2])))
    return f"{hoechste[0]}.{hoechste[1]}"


def main() -> None:
    teile = argparse.ArgumentParser()
    teile.add_argument("--ziel", required=True, type=Path)
    teile.add_argument("--glibc", required=True, type=Path)
    teile.add_argument("--schriften", type=Path, default=Path("/usr/share/fonts"))
    teile.add_argument("--regeln", type=Path, default=Path("/etc/fonts/conf.d"))
    a = teile.parse_args()

    lizenzen = a.ziel / "lizenzen"
    shutil.rmtree(lizenzen, ignore_errors=True)
    lizenzen.mkdir()
    staende = set()
    for name, pfad in sorted(huelle().items()):
        ziel = a.ziel / name
        ziel.unlink(missing_ok=True)
        shutil.copyfile(pfad, ziel)      # folgt Verknuepfungen
        ziel.chmod(0o644)
        staende.add(lizenz(pfad, lizenzen))
        print(name, "<-", pfad.resolve())
    # Was PyInstaller fuer Python dazugelegt hat (OpenSSL, bzip2 ...). Dateien mit Pruefziffer im Namen
    # gehoeren zu Pillow; deren Lizenzen stehen bei Pillow.
    for datei in sorted(a.ziel.glob("lib*.so*")):
        if not (re.search(r"-[0-9a-f]{8}\.so", datei.name) or datei.name.startswith("libpython")):
            staende.add(lizenz(suchen(datei.name), lizenzen))
    (lizenzen / "BIBLIOTHEKEN.txt").write_text("Bibliotheken aus Debian (Quelltexte: https://snapshot.debian.org/)\n\n"
                                               + "\n".join(sorted(staende)) + "\n", "utf-8")

    fc = a.ziel / "fontconfig"
    shutil.rmtree(fc, ignore_errors=True)
    shutil.copytree(a.schriften, fc / "schriften", ignore=shutil.ignore_patterns(".uuid"))
    shutil.copyfile("/usr/share/doc/fonts-dejavu-core/copyright", fc / "schriften" / "LIZENZ.txt")
    # Nutzer- und Ortsregeln weglassen, wie unter Windows: Sie koennten Schriften des Rechners einschleusen.
    shutil.copytree(a.regeln, fc / "conf.d", ignore=shutil.ignore_patterns("50-user.conf", "51-local.conf", "README"))
    print("fontconfig/schriften:", ", ".join(sorted(p.name for p in (fc / "schriften").rglob("*.ttf"))))
    print("fontconfig/conf.d:", len(list((fc / "conf.d").glob("*.conf"))), "Regeln")

    a.glibc.parent.mkdir(parents=True, exist_ok=True)
    a.glibc.write_text(glibc(a.ziel.parent) + "\n")
    print("braucht glibc", a.glibc.read_text().strip())


if __name__ == "__main__":
    main()

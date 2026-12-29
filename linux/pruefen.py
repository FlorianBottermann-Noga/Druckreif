"""Abnahme von Druckreif-Setup.run in frischen Linux-Umgebungen.

Je Umgebung ein nackter Container ohne Pango, ohne Schriften, ohne Python:
installieren, starten, ein Werk einlesen, alle Ausgaben erzeugen, noch einmal
starten, darueber installieren (wie die Aktualisierung), eine beschaedigte
Datei ablehnen, den Referenzsatz setzen, beenden, entfernen.

  python linux/pruefen.py --setup build/installer/Druckreif-Setup.run --stand <commit> \\
      --helfer druckreif:referenz --aus build/abnahme debian:12-slim ubuntu:24.04 fedora:43

``--helfer`` ist ein Bild mit Python; es spricht im Netz des Containers mit
dem Programm, denn das ist nur unter 127.0.0.1 erreichbar.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HIER = Path(__file__).resolve().parent

HEIM = "/home/Test Nutzer $5"          # Leerzeichen und Dollar: Der Pfad steht in Skript und Menueeintrag
ORT = f"{HEIM}/.local/share/druckreif"

# Laeuft im Helfer: liest Auftraege {"weg", "koerper", "roh"} und antwortet je Zeile.
KUNDE = r"""
import json, sys, urllib.error, urllib.request
a = json.loads(sys.argv[1])
kopf = {"Content-Type": "application/json", **({"X-Druckreif": "1"} if a.get("kopf", True) else {})}
daten = json.dumps(a["koerper"]).encode() if "koerper" in a else None
try:
    with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8091" + a["weg"], data=daten, headers=kopf), timeout=120) as r:
        inhalt = r.read(); status = r.status
except urllib.error.HTTPError as f:
    inhalt = f.read(); status = f.code
except OSError as f:
    print(json.dumps({"status": 0, "fehler": str(f)})); sys.exit()
print(json.dumps({"status": status, "laenge": len(inhalt), "anfang": inhalt[:8].decode("latin-1"),
                  "text": inhalt.decode("utf-8", "replace") if len(inhalt) < 200000 else ""}))
"""


class Abnahme:
    def __init__(self, bild: str, a: argparse.Namespace):
        self.bild, self.a = bild, a
        self.name = "druckreif-abnahme-" + re.sub(r"[^a-z0-9]+", "-", bild.lower())
        self.zeilen: list[str] = []

    def sagen(self, text: str) -> None:
        self.zeilen.append(text)
        print(f"[{self.bild}] {text}", flush=True)

    def docker(self, *teile: str, muss: bool = True) -> str:
        lauf = subprocess.run(["docker", *teile], capture_output=True, text=True, timeout=400)
        if muss and lauf.returncode:
            raise AssertionError(f"docker {' '.join(teile)[:300]}\n{lauf.stdout[-3000:]}{lauf.stderr[-3000:]}")
        return lauf.stdout + lauf.stderr

    def drin(self, befehl: str, muss: bool = True, wer: str = "pruefer") -> str:
        # env -i: Das Referenzbild bringt eigene DRUCKREIF_-Angaben mit, ein Desktop nicht.
        return self.docker("exec", "-u", wer, "-w", "/tmp", self.name, "env", "-i", f"HOME={HEIM}", "DISPLAY=:0", "LANG=C.UTF-8",
                           "PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "sh", "-c", befehl, muss=muss)

    def fragen(self, weg: str, **auftrag) -> dict:
        return json.loads(self.docker("run", "--rm", "--network", f"container:{self.name}", "--entrypoint", "python",
                                      self.a.helfer, "-c", KUNDE, json.dumps({"weg": weg, **auftrag})).strip().splitlines()[-1])

    def gesund(self, sekunden: int = 60) -> dict:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            antwort = self.fragen("/gesund")
            if antwort["status"] == 200:
                return json.loads(antwort["text"])
            time.sleep(1)
        raise AssertionError("Druckreif antwortet nicht\n" + self.drin(f'tail -n 40 "{self._sh(ORT)}/protokoll.txt"', muss=False))

    @staticmethod
    def _sh(pfad: str) -> str:
        return pfad.replace("$", r"\$")

    def warten(self, befehl: str, sekunden: int = 30) -> str:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            aus = self.drin(befehl, muss=False)
            if aus.strip():
                return aus
            time.sleep(0.5)
        raise AssertionError(f"Vergeblich gewartet auf: {befehl}")

    def pid(self) -> str:
        return self.drin(f'cat "{self._sh(ORT)}/druckreif.pid"').strip()

    # ------------------------------------------------------------------ Ablauf
    def lauf(self) -> bool:
        try:
            self.docker("rm", "-f", self.name, muss=False)
            self.docker("run", "-d", "--name", self.name, "--init", "-v", f"{self.a.setup.resolve()}:/setup/Druckreif-Setup.run:ro",
                        self.bild, "sleep", "1500")
            self.ablauf()
            self.sagen("bestanden")
            return True
        except Exception as fehler:  # noqa: BLE001 - jede Umgebung fuer sich
            self.sagen(f"FEHLER: {fehler}")
            print(self.drin(f'tail -n 40 "{self._sh(ORT)}/protokoll.txt" "{self._sh(ORT)}/installation.log"', muss=False))
            return False
        finally:
            self.docker("rm", "-f", self.name, muss=False)

    def ablauf(self) -> None:
        heim, ort = self._sh(HEIM), self._sh(ORT)
        setup = "/setup/Druckreif-Setup.run"
        fremd = self.drin("ldconfig -p 2>/dev/null | grep -c -E 'libpango|libharfbuzz' ; ls /usr/share/fonts 2>/dev/null | wc -l", wer="root").split()
        self.sagen(f"Pango/HarfBuzz im System: {fremd[0]}, Schriftordner: {fremd[1]}")
        self.drin(f'useradd -m -d "{heim}" pruefer', wer="root")
        self.drin(f'mkdir -p "{heim}/Schreibtisch" "{heim}/Dokumente" "{heim}/.config" /tmp/aufrufe && '
                  f"printf '%s\\n' 'XDG_DESKTOP_DIR=\"$HOME/Schreibtisch\"' 'XDG_DOCUMENTS_DIR=\"$HOME/Dokumente\"' "
                  f'> "{heim}/.config/user-dirs.dirs"')
        # Statt Browser und Hinweisen: aufschreiben, womit sie aufgerufen werden.
        self.drin("for p in xdg-open notify-send; do printf '%s\\n' '#!/bin/sh' "
                  "'{ echo \"$(basename \"$0\") $*\"; env | grep -E \"^(LD_LIBRARY_PATH|FONTCONFIG|_PYI|DRUCKREIF)\" ; } >> /tmp/aufrufe/liste' "
                  "> /usr/local/bin/$p; chmod 755 /usr/local/bin/$p; done", wer="root")

        self.sagen(self.drin(f"sh {setup}").strip().replace("\n", " | "))
        g = self.gesund()
        assert g["art"] == "linux" and g["stand"] == self.a.stand, g
        aufruf = self.warten("cat /tmp/aufrufe/liste")
        assert aufruf.strip() == "xdg-open http://localhost:8091/", f"Browser: {aufruf!r}"

        # Menue, Desktop, Befehl
        eintrag = self.drin(f'test "$(cat "{heim}/.local/share/applications/druckreif.desktop")" = "$(cat "{heim}/Schreibtisch/Druckreif.desktop")" && '
                            f'test -x "{heim}/Schreibtisch/Druckreif.desktop" && test -s "{heim}/.local/share/icons/hicolor/256x256/apps/druckreif.png" && '
                            f'cat "{heim}/Schreibtisch/Druckreif.desktop"')
        if shutil.which("desktop-file-validate"):
            datei = self.a.aus / f"{self.name}.desktop"
            datei.write_text(eintrag, "utf-8")
            pruefung = subprocess.run(["desktop-file-validate", str(datei)], capture_output=True, text=True)
            assert pruefung.returncode == 0, pruefung.stdout + pruefung.stderr
        exec_zeile = re.search(r'^Exec="(.*)"$', eintrag, re.M)[1]
        befehl = re.sub(r"\\(.)", r"\1", re.sub(r"\\\\", r"\\", exec_zeile)).replace("%%", "%")
        assert befehl == f"{ORT}/programm/Druckreif", befehl

        # Arbeiten wie in der Oberflaeche
        assert self.fragen("/api/werke", koerper={}, kopf=False)["status"] == 403
        p = json.loads(self.fragen("/api/programm")["text"])
        assert p["daten"] == f"{HEIM}/Dokumente/Druckreif", p
        werk = json.loads(self.fragen("/api/einlesen", koerper={"typ": "chronik", "text":
                          "# Probe\n\n## 1989 – Wende\n\nText „im“ Satz.\n\n## 2001 – Neubau\n\nMehr Text."})["text"])["werke"][0]
        for art, anfang in (("druck.pdf", "%PDF-"), ("bildschirm.pdf", "%PDF-"), ("buch.epub", "PK"), ("web.html", "<!"), ("expose.pdf", "%PDF-")):
            antwort = self.fragen(f"/api/werke/{werk}/export/{art}")
            assert antwort["status"] == 200 and antwort["anfang"].lstrip().startswith(anfang) and antwort["laenge"] > 2000, (art, antwort)
        assert self.fragen("/api/programm/oeffnen", koerper={"was": "daten"})["status"] == 200
        self.warten(f'grep -F "xdg-open {heim}/Dokumente/Druckreif" /tmp/aufrufe/liste')
        self.drin(f'test "$(stat -c %a "{heim}/.config/druckreif/einstellungen.json")" = 600')

        # Zertifikate des Systems finden (Fedora legt sie woanders ab als Debian): GitHub antwortet.
        if self.a.netz and self.drin("ls /etc/ssl/certs/ca-certificates.crt /etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem 2>/dev/null", muss=False).strip():
            antwort = json.loads(self.fragen("/api/programm/pruefen", koerper={})["text"])
            assert antwort["nachgesehen"] or "keine fertige Fassung" in antwort["fehler"], antwort["fehler"]
            self.sagen(f"GitHub erreichbar, Zertifikate gefunden ({antwort['fehler'] or 'nachgesehen'})")

        # Nur eigene Bibliotheken: Pango & Co. kommen aus dem Programmordner, nichts vom System.
        nummer = self.pid()
        karten = self.drin(f"cat /proc/{nummer}/maps")
        pfade = {z.split(None, 5)[5] for z in karten.splitlines() if len(z.split(None, 5)) == 6 and ".so" in z}
        satz = [x for x in pfade if re.search(r"/lib(pango|harfbuzz|fontconfig|freetype|glib|gobject|fribidi|graphite)", x)]
        assert len(satz) >= 7 and all(x.startswith(ORT) for x in satz), satz

        # Noch einmal oeffnen: weckt das laufende Programm und endet selbst
        self.drin(f'timeout 30 "{heim}/.local/bin/druckreif"')
        self.warten(f'grep "Weiterer Start" "{ort}/protokoll.txt"')
        assert self.pid() == nummer
        self.warten("test $(grep -c 'xdg-open http://localhost:8091/' /tmp/aufrufe/liste) -ge 2 && echo ja")

        # Darueber installieren, genau wie die Aktualisierung es tut. Das geloeschte Desktop-Symbol bleibt geloescht.
        self.drin(f'rm "{heim}/Schreibtisch/Druckreif.desktop"')
        self.drin(f"sh {setup} --still")
        self.warten(f'n=$(cat "{ort}/druckreif.pid"); [ "$n" != {nummer} ] && kill -0 "$n" && echo ja')
        assert self.gesund()["stand"] == self.a.stand
        self.drin(f'! kill -0 {nummer} 2>/dev/null && test ! -e "{heim}/Schreibtisch/Druckreif.desktop" && test ! -e "{ort}/programm.alt" && test ! -e "{ort}/programm.neu"')

        # Eine halbe Datei aendert nichts, und Druckreif laeuft danach (wieder).
        self.drin(f'head -c 9000000 {setup} > /tmp/halb.run; ! sh /tmp/halb.run --still; grep "unvollständig" "{ort}/installation.log"')
        self.warten(f'n=$(cat "{ort}/druckreif.pid"); kill -0 "$n" && echo ja')
        assert self.gesund()["stand"] == self.a.stand

        # Referenzsatz mit dem installierten Programm (neben dem laufenden)
        self.drin(f'"{heim}/.local/bin/druckreif" --referenzsatz /tmp/satz || {{ tail -n 40 /tmp/satz/protokoll.txt; exit 1; }}')
        ziel = self.a.aus / f"satz-{self.name.removeprefix('druckreif-abnahme-')}"
        shutil.rmtree(ziel, ignore_errors=True)
        self.docker("cp", f"{self.name}:/tmp/satz", str(ziel))
        self.sagen(f"Referenzsatz gesetzt: {len(list(ziel.iterdir()))} Dateien")

        # Beenden und entfernen: Werke und Einstellungen bleiben
        self.drin(f'timeout 30 "{heim}/.local/bin/druckreif" --beenden')
        assert self.fragen("/gesund")["status"] == 0
        self.befehl()
        self.drin(f"sh \"{ort}/programm/deinstallieren.sh\"")
        self.drin(f'test ! -e "{ort}/programm" && test ! -e "{heim}/.local/share/applications/druckreif.desktop" && '
                  f'test ! -L "{heim}/.local/bin/druckreif" && test ! -e "{heim}/Schreibtisch/Druckreif.desktop"')
        self.drin(f'test -f "{heim}/Dokumente/Druckreif/werke/{werk}/werk.json" && test -f "{heim}/.config/druckreif/einstellungen.json"')
        fremdes = self.drin("grep -E '^(LD_LIBRARY_PATH|FONTCONFIG|_PYI|DRUCKREIF)' /tmp/aufrufe/liste", muss=False).strip()
        assert not fremdes, f"Fremde Programme sehen Druckreifs Umgebung: {fremdes}"


    def befehl(self) -> None:
        """Der Befehl aus dem README, nur mit Dateien von hier statt von GitHub."""

        holen = self.drin("command -v curl >/dev/null && echo 'curl -fsSL' || { command -v wget >/dev/null && echo 'wget -qO-'; }", muss=False).strip()
        if not holen and self.a.netz:
            self.drin("apt-get update -q && apt-get install -y -q --no-install-recommends wget", wer="root")
            holen = "wget -qO-"
        if not holen:
            self.sagen("kein curl und kein wget: Installation per Befehl nicht geprueft")
            self.drin("sh /setup/Druckreif-Setup.run --nicht-starten")
            return
        dienst = f"{self.name}-dienst"
        try:
            self.docker("run", "-d", "--name", dienst, "--network", f"container:{self.name}", "--user", "0",
                        "-v", f"{self.a.setup.resolve()}:/quelle/Druckreif-Setup.run:ro",
                        "-v", f"{HIER.parent / 'installieren.sh'}:/quelle/installieren.sh:ro", "--entrypoint", "sh", self.a.helfer, "-c",
                        "cd /quelle && sha256sum Druckreif-Setup.run > SHA256SUMS && exec python -m http.server 9123 --bind 127.0.0.1")
            zeile = f"export DRUCKREIF_QUELLE=http://127.0.0.1:9123; {holen} $DRUCKREIF_QUELLE/installieren.sh | sh"
            for _ in range(20):
                aus = self.drin(zeile, muss=False)
                if "ist installiert" in aus or "ist erneuert" in aus:
                    break
                time.sleep(0.5)
            else:
                raise AssertionError(f"Installation per Befehl: {aus}")
            assert self.gesund()["stand"] == self.a.stand
            # Eine verfaelschte Datei wird nicht ausgefuehrt.
            self.docker("exec", dienst, "sh", "-c", "sed -i 's/^......../00000000/' /quelle/SHA256SUMS")
            assert "unvollständig oder beschädigt" in self.drin(zeile, muss=False)
            self.sagen(f"per Befehl installiert ({holen} … | sh)")
        finally:
            self.docker("rm", "-f", dienst, muss=False)


def main() -> int:
    teile = argparse.ArgumentParser()
    teile.add_argument("--setup", required=True, type=Path)
    teile.add_argument("--stand", required=True)
    teile.add_argument("--helfer", required=True)
    teile.add_argument("--aus", required=True, type=Path)
    teile.add_argument("--netz", action="store_true", help="auch die Verbindung zu GitHub pruefen")
    teile.add_argument("bilder", nargs="+")
    a = teile.parse_args()
    a.aus.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as gruppe:
        gut = list(gruppe.map(lambda b: Abnahme(b, a).lauf(), a.bilder))
    print("\nERGEBNIS:", ", ".join(f"{b} {'bestanden' if g else 'FEHLER'}" for b, g in zip(a.bilder, gut)))
    return 0 if all(gut) else 1


if __name__ == "__main__":
    sys.exit(main())

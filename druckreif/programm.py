"""Druckreif als Programm auf dem eigenen Rechner - Windows und Linux.

Ein Doppelklick auf "Druckreif" startet den Satzserver im Hintergrund und
oeffnet Druckreif im Browser. Laeuft Druckreif schon, holt ein weiterer
Doppelklick den neuesten geprueften Stand (falls es einen gibt) und oeffnet
sonst das Fenster. Kein Python, nichts weiter zu installieren:
Python, WeasyPrint, Pango, HarfBuzz und alle Schriften liegen im Programmordner.

Unter Windows liegt ein Symbol im Infobereich der Taskleiste. Unter Linux
haengt es vom Desktop ab, ob es so einen Bereich gibt; dort steht dasselbe
im Rechtsklick-Menue des Programmsymbols und in den Einstellungen.

Gleicher Satz ueberall: Der Programmordner bringt neben den Buchschriften die
Ersatzschriften (DejaVu) und die Fontconfig-Regeln des Referenzsystems mit;
Schriften des Rechners spielen keine Rolle. Ob das Ergebnis Seite fuer Seite
gleich ist, prueft GitHub vor jeder Freigabe mit dem Referenzsatz (siehe
referenz.py). Was die Systeme unterscheidet, steht in system.py.

Ablage (Windows / Linux):
  %APPDATA%\\Druckreif  /  ~/.config/druckreif
      einstellungen.json   Datenordner, Port, Heimnetz
  %LOCALAPPDATA%\\Druckreif  /  ~/.local/share/druckreif
      protokoll.txt        Protokoll
  Werke: Dokumente\\Druckreif (Windows: C:\\Druckreif\\daten, falls schon vorhanden)

Aufruf (Druckreif.exe unter Windows, druckreif unter Linux):
  Druckreif                      normal (Browser, Aktualisierung)
  Druckreif --werke | --eingang  den Ordner oeffnen
  Druckreif --beenden            das laufende Programm beenden
  Druckreif --dienst             ohne Symbol und Browser (Pruefung in der CI)
  Druckreif --referenzsatz DIR   Referenzsatz setzen und beenden
"""

from __future__ import annotations

import json
import logging
import logging.handlers
import os
import secrets
import socket
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from . import system
from .system import PROGRAMMNAME, WINDOWS, einstellungsordner, lokalordner, meldung

ART = system.art()


# ------------------------------------------------------------------ Orte

def basis() -> Path:
    """Wo Vorlagen, Schriften und Bibliotheken liegen."""

    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ Einstellungen

VORGABEN = {"daten": "", "port": 8091, "heimnetz": False, "zugangscode": "", "automatisch_aktualisieren": True,
            "versuchter_stand": ""}   # zuletzt automatisch installierter Stand: kein zweiter Versuch beim Start


def einstellungen_laden() -> dict:
    datei = einstellungsordner() / "einstellungen.json"
    werte = dict(VORGABEN)
    try:
        werte.update({k: v for k, v in json.loads(datei.read_text("utf-8")).items() if k in VORGABEN})
    except (OSError, ValueError):
        pass
    if not werte["daten"]:
        alt = Path("C:/Druckreif/daten")   # Werke aus der Docker-Zeit weiterverwenden
        werte["daten"] = str(alt if WINDOWS and (alt / "werke").is_dir() else system.dokumente() / PROGRAMMNAME)
        einstellungen_speichern(werte)
    return werte


def einstellungen_speichern(werte: dict) -> None:
    ordner = einstellungsordner()
    ordner.mkdir(parents=True, exist_ok=True)
    # Enthaelt den Zugangscode fuers Heimnetz: nur fuer dieses Benutzerkonto lesbar.
    system.privat_schreiben(ordner / "einstellungen.json", json.dumps(werte, indent=2, ensure_ascii=False).encode("utf-8"))


# ------------------------------------------------------------------ Satzumgebung

_FONTS_CONF = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
<!-- Von Druckreif erzeugt: nur die mitgelieferten Schriften, Regeln wie im Referenzsystem. -->
<fontconfig>
  <dir>{schriften}</dir>
  <cachedir>{cache}</cachedir>
  <include ignore_missing="yes">{regeln}</include>
</fontconfig>
"""


_DLL_ORDNER: list = []   # Griffe von os.add_dll_directory am Leben halten


def satzumgebung_einrichten() -> None:
    """Pango, HarfBuzz und Fontconfig aus dem Programmordner verwenden.

    Muss vor dem ersten ``import weasyprint`` laufen.
    """

    wurzel = Path(os.environ.get("DRUCKREIF_LAUFZEIT") or basis())
    gtk = wurzel / "gtk"
    if WINDOWS and gtk.is_dir():
        os.environ["WEASYPRINT_DLL_DIRECTORIES"] = str(gtk)
        if hasattr(os, "add_dll_directory"):
            _DLL_ORDNER.append(os.add_dll_directory(str(gtk)))
        os.environ["PATH"] = str(gtk) + os.pathsep + os.environ.get("PATH", "")
    elif getattr(sys, "frozen", False):
        _nur_eigene_bibliotheken()
    fontconfig = wurzel / "fontconfig"
    if fontconfig.is_dir():
        lokal = lokalordner()
        (lokal / "fontconfig-cache").mkdir(parents=True, exist_ok=True)
        datei = lokal / "fonts.conf"
        inhalt = _FONTS_CONF.format(schriften=(fontconfig / "schriften").as_posix(),
                                    cache=(lokal / "fontconfig-cache").as_posix(),
                                    regeln=(fontconfig / "conf.d").as_posix())
        if not datei.is_file() or datei.read_text("utf-8") != inhalt:
            datei.write_text(inhalt, "utf-8")
        os.environ["FONTCONFIG_FILE"] = str(datei)
        os.environ["FONTCONFIG_PATH"] = str(fontconfig)


def _nur_eigene_bibliotheken() -> None:
    """Linux: Pango & Co. liegen im Programmordner, den der Starter in den
    Suchpfad stellt. Was dort bewusst fehlt, darf WeasyPrint nicht vom System
    des Rechners nehmen: harfbuzz-vector hat auch das Referenzsystem nicht."""

    import cffi

    urspruenglich = cffi.FFI.dlopen

    def dlopen(self, name, flags=0):
        if isinstance(name, str) and "harfbuzz-vector" in name:
            raise OSError(f"{name}: gehört nicht zu Druckreif")
        return urspruenglich(self, name, flags)

    cffi.FFI.dlopen = dlopen


def _stand() -> tuple[str, int]:
    """(Commit, Baunummer) des laufenden Programms. Die Baunummer waechst mit
    jedem Bau; nur ein hoeherer Stand gilt als neuer."""

    try:
        from . import _stand as stand_modul  # beim Bauen erzeugt
        return stand_modul.STAND, int(getattr(stand_modul, "NUMMER", 0))
    except ImportError:
        return os.environ.get("DRUCKREIF_STAND", "lokal"), 0


def _lan_adresse() -> str:
    """Die IPv4-Adresse im Heimnetz (ohne Paket ins Netz zu senden)."""

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.0.1", 9))   # UDP: legt nur die Route fest
            adresse = s.getsockname()[0]
            if not adresse.startswith("127."):
                return adresse
    except OSError:
        pass
    return ""


# ------------------------------------------------------------------ Hilfen

def _protokoll_einrichten() -> logging.Logger:
    ordner = lokalordner()
    ordner.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(ordner / "protokoll.txt", maxBytes=1_000_000, backupCount=2,
                                                   encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    wurzel = logging.getLogger()
    wurzel.setLevel(logging.INFO)
    wurzel.addHandler(handler)
    return logging.getLogger("druckreif")


def _gesund(port: int) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/gesund", timeout=1.5) as antwort:
            return json.loads(antwort.read())
    except Exception:  # noqa: BLE001
        return None


def _laufendes_wecken(port: int) -> bool:
    """Ein weiterer Doppelklick, waehrend Druckreif schon laeuft: Das laufende
    Programm holt dann einen neuen Stand oder oeffnet das Fenster. False, wenn
    es nicht antwortet (etwa ein Stand, der das noch nicht kennt)."""

    return _laufendes_bitten(port, "geweckt")


def _laufendes_beenden() -> int:
    port = einstellungen_laden()["port"]
    if not _gesund(port):
        return 0
    if not _laufendes_bitten(port, "beenden"):
        meldung("Druckreif hat nicht geantwortet und läuft weiter.", fehler=True)
        return 1
    for _ in range(40):
        if _port_frei(port):
            return 0
        time.sleep(0.25)
    return 1


def _laufendes_bitten(port: int, was: str) -> bool:
    anfrage = urllib.request.Request(f"http://127.0.0.1:{port}/api/programm/{was}", data=b"{}", method="POST",
                                     headers={"X-Druckreif": "1", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(anfrage, timeout=5) as antwort:
            return bool(json.loads(antwort.read()).get("ok"))
    except Exception:  # noqa: BLE001
        return False


def _port_frei(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        return probe.connect_ex(("127.0.0.1", port)) != 0


# ------------------------------------------------------------------ Programm

class Programm:
    """Haelt Server, Symbol und Aktualisierung zusammen. Die Oberflaeche
    spricht ueber /api/programm mit dieser Klasse."""

    def __init__(self, dienst: bool = False):
        self.dienst = dienst
        self.protokoll = _protokoll_einrichten()
        self.einstellungen = einstellungen_laden()
        self.stand, self.nummer = _stand()
        # Bis Bau 32 lag hier ein GitHub-Token; das Repository ist inzwischen oeffentlich.
        (einstellungsordner() / "zugang.bin").unlink(missing_ok=True)
        self.server = None
        self.beendet = threading.Event()   # erst "Beenden" haelt das Programm an, kein Neustart des Servers
        self.symbol = None
        self.neu: dict | None = None
        self.nachgesehen = False           # hat GitHub seit dem Start geantwortet?
        self.letzter_fehler = ""
        self.aktualisiert_gerade = False
        self.sprachpaket_laden = {"laeuft": False, "geladen": 0, "gesamt": 0, "fehler": ""}

    # --- Pfade und Adressen
    @property
    def daten(self) -> Path:
        return Path(self.einstellungen["daten"])

    @property
    def port(self) -> int:
        return int(self.einstellungen["port"])

    @property
    def adresse(self) -> str:
        return f"http://localhost:{self.port}/"

    def heimnetz_adresse(self) -> str:
        if not self.einstellungen["heimnetz"]:
            return ""
        adressen = [f"http://{socket.gethostname()}:{self.port}/"]
        if ip := _lan_adresse():
            adressen.append(f"http://{ip}:{self.port}/")
        return "  ·  ".join(adressen)

    # --- Server
    def _app_umgebung(self) -> None:
        os.environ["DRUCKREIF_DATEN"] = str(self.daten)
        os.environ["DRUCKREIF_EINGANG"] = str(self.daten / "eingang")
        os.environ["DRUCKREIF_STAND"] = self.stand
        os.environ["DRUCKREIF_ART"] = ART
        if self.einstellungen["heimnetz"] and self.einstellungen["zugangscode"]:
            os.environ["DRUCKREIF_ZUGANGSCODE"] = self.einstellungen["zugangscode"]
        else:
            os.environ.pop("DRUCKREIF_ZUGANGSCODE", None)

    def server_starten(self) -> None:
        (self.daten / "eingang").mkdir(parents=True, exist_ok=True)
        self._app_umgebung()   # vor dem ersten Import von app/speicher

        from waitress import create_server

        from .app import erzeuge
        # Ins Heimnetz nur mit Zugangscode - fehlt er (Datei von Hand bearbeitet), bleibt es beim Rechner.
        offen = self.einstellungen["heimnetz"] and bool(self.einstellungen["zugangscode"])
        adresse = "0.0.0.0" if offen else "127.0.0.1"
        self.server = create_server(erzeuge(programm=self), host=adresse, port=self.port, threads=6)
        threading.Thread(target=self.server.run, name="satzserver", daemon=True).start()
        self.protokoll.info("Druckreif %s läuft auf %s:%s, Werke in %s", self.stand, adresse, self.port, self.daten)

    def server_stoppen(self) -> None:
        """Schliesst auch offene Verbindungen: Ein Geraet im Heimnetz, dessen
        Browser die Verbindung offen haelt, darf nach dem Abschalten nicht weiterarbeiten."""

        if self.server:
            server, self.server = self.server, None
            try:
                from waitress import wasyncore
                server.close()
                wasyncore.close_all(server._map)
                server.task_dispatcher.shutdown(cancel_pending=True, timeout=5)
            except Exception:  # noqa: BLE001
                self.protokoll.exception("Server ließ sich nicht sauber beenden")

    def neu_starten(self) -> None:
        self.server_stoppen()
        time.sleep(0.5)
        try:
            self.server_starten()
        except OSError as fehler:
            self.protokoll.exception("Neustart des Servers fehlgeschlagen")
            self.letzter_fehler = f"Druckreif konnte nicht neu starten: {fehler}"
            self._melden("Druckreif konnte nicht neu starten", str(fehler))

    # --- fuer die Oberflaeche
    def status(self) -> dict:
        return {
            "stand": self.stand,
            "neuer_stand": (self.neu or {}).get("stand", ""),
            "neuer_stand_datum": (self.neu or {}).get("datum", ""),
            "nachgesehen": self.nachgesehen,
            "automatisch": self.einstellungen["automatisch_aktualisieren"],
            "daten": str(self.daten),
            "eingang": str(self.daten / "eingang"),
            "heimnetz": self.einstellungen["heimnetz"],
            "heimnetz_adresse": self.heimnetz_adresse(),
            "zugangscode": self.einstellungen["zugangscode"] if self.einstellungen["heimnetz"] else "",
            "fehler": self.letzter_fehler,
            "protokoll": str(lokalordner() / "protokoll.txt"),
        }

    def pruefen(self, zeitlimit: float = 20.0) -> dict:
        from . import aktualisierung

        try:
            stand = aktualisierung.neuester_stand(zeitlimit)
            self.neu = stand if aktualisierung.ist_neuer(stand, self.stand, self.nummer) else None
            self.nachgesehen, self.letzter_fehler = True, ""
        except aktualisierung.AktualisierungsFehler as fehler:
            self.letzter_fehler = str(fehler)
        except Exception as fehler:  # noqa: BLE001 - eine Pruefung darf nie den Start verhindern
            self.protokoll.exception("Prüfung auf Aktualisierungen fehlgeschlagen")
            self.letzter_fehler = f"Prüfung fehlgeschlagen: {fehler}"
        return self.status()

    def aktualisieren(self) -> None:
        """Laedt den neuen Stand und installiert ihn; das Programm beendet sich dabei."""

        from . import aktualisierung

        if self.aktualisiert_gerade:
            return
        self.pruefen()   # immer frisch: der gemerkte Stand kann ueberholt sein
        if not self.neu:
            raise aktualisierung.AktualisierungsFehler(self.letzter_fehler or "Druckreif ist auf dem neuesten Stand.")
        self.aktualisiert_gerade = True
        try:
            self._melden("Druckreif wird aktualisiert …", "Der neue Stand wird geladen und installiert. "
                         "Druckreif startet danach von selbst.")
            installer = aktualisierung.installer_laden(self.neu)
            self.protokoll.info("Installiere Stand %s", self.neu.get("stand"))
            aktualisierung.installieren(installer)
        except Exception:
            self.aktualisiert_gerade = False
            raise
        threading.Timer(1.0, self.beenden).start()

    def einstellung(self, schluessel: str, wert) -> dict:
        if schluessel == "heimnetz":
            self.einstellungen["heimnetz"] = bool(wert)
            if wert and not self.einstellungen["zugangscode"]:
                self.einstellungen["zugangscode"] = "-".join(secrets.token_hex(2) for _ in range(3))
            einstellungen_speichern(self.einstellungen)
            threading.Timer(0.3, self.neu_starten).start()
        elif schluessel == "automatisch_aktualisieren":
            self.einstellungen["automatisch_aktualisieren"] = bool(wert)
            einstellungen_speichern(self.einstellungen)
        else:
            raise ValueError("Unbekannte Einstellung.")
        return self.status()

    # --- Sprachpaket (Rechtschreibung und Grammatik)
    def sprachpaket_stand(self) -> dict:
        return dict(self.sprachpaket_laden)

    def sprachpaket(self, aktion: str) -> dict:
        from . import sprache

        if aktion == "entfernen":
            if self.sprachpaket_laden["laeuft"]:
                raise ValueError("Das Sprachpaket wird gerade geladen.")
            sprache.entfernen()
            self.sprachpaket_laden.update(fehler="")
        elif aktion == "laden":
            if not self.sprachpaket_laden["laeuft"]:
                self.sprachpaket_laden.update(laeuft=True, geladen=0, gesamt=0, fehler="")
                threading.Thread(target=self._sprachpaket_laden, name="sprachpaket", daemon=True).start()
        else:
            raise ValueError("Unbekannte Aktion.")
        return self.sprachpaket_stand()

    def _sprachpaket_laden(self) -> None:
        from . import sprache

        def fortschritt(geladen, gesamt):
            self.sprachpaket_laden.update(geladen=geladen, gesamt=gesamt)

        try:
            angaben = sprache.laden(fortschritt)
            self.protokoll.info("Sprachpaket %s installiert", angaben.get("version"))
        except sprache.SprachFehler as fehler:
            self.sprachpaket_laden["fehler"] = str(fehler)
        except Exception as fehler:  # noqa: BLE001
            self.protokoll.exception("Sprachpaket ließ sich nicht laden")
            self.sprachpaket_laden["fehler"] = f"Das Sprachpaket ließ sich nicht laden: {fehler}"
        finally:
            self.sprachpaket_laden["laeuft"] = False

    def oeffnen(self, was: str) -> None:
        ziel = {"daten": self.daten, "eingang": self.daten / "eingang", "protokoll": lokalordner(),
                "lizenzen": basis() / "lizenzen"}.get(was)
        if not ziel:
            raise ValueError("Unbekannter Ordner.")
        ziel.mkdir(parents=True, exist_ok=True)
        system.ordner_oeffnen(ziel)

    # --- Symbol im Infobereich (Windows) und Hinweise
    def _melden(self, titel: str, text: str) -> None:
        if not WINDOWS:
            if not self.dienst:
                system.hinweis(titel, text)
        elif self.symbol:
            try:
                self.symbol.notify(text, titel)
            except Exception:  # noqa: BLE001
                pass

    def browser(self, *_argumente) -> None:
        system.browser_oeffnen(self.adresse)

    def geweckt(self) -> dict:
        """Doppelklick auf "Druckreif", waehrend es schon laeuft: wie ein Start.
        Gibt es einen neueren geprueften Stand, wird er installiert (Druckreif
        startet danach mit dem Browser neu), sonst oeffnet sich das Fenster.
        Im Hintergrund, damit der zweite Start nicht auf GitHub wartet."""

        threading.Thread(target=self._geweckt, name="geweckt", daemon=True).start()
        return {"ok": True}

    def _geweckt(self) -> None:
        self.protokoll.info("Weiterer Start: sehe nach einem neuen Stand.")
        try:
            if self._beim_start_aktualisieren():
                return
        except Exception:  # noqa: BLE001 - dann eben mit dem vorhandenen Stand
            self.protokoll.exception("Aktualisierung beim weiteren Start fehlgeschlagen")
        self.browser()

    def _symbol_starten(self) -> None:
        import pystray
        from PIL import Image

        def heimnetz_umschalten(_symbol, _eintrag):
            status = self.einstellung("heimnetz", not self.einstellungen["heimnetz"])
            if status["heimnetz"]:
                meldung(f"Druckreif ist jetzt im Heimnetz erreichbar:\n\n{status['heimnetz_adresse']}\n\n"
                        f"Zugangscode: {status['zugangscode']}\n\nFragt Windows nach der Firewall, "
                        "„Private Netzwerke“ erlauben.")

        def aktualisieren(_symbol, _eintrag):
            try:
                self.aktualisieren()
            except Exception as fehler:  # noqa: BLE001
                self._melden("Keine Aktualisierung", str(fehler))

        menue = pystray.Menu(
            pystray.MenuItem("Druckreif öffnen", self.browser, default=True),
            pystray.MenuItem("Werke-Ordner öffnen", lambda *_: self.oeffnen("daten")),
            pystray.MenuItem("Bilder-Eingang öffnen", lambda *_: self.oeffnen("eingang")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Im Heimnetz erreichbar", heimnetz_umschalten,
                             checked=lambda _eintrag: self.einstellungen["heimnetz"]),
            pystray.MenuItem("Auf neuen Stand aktualisieren", aktualisieren),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Beenden", lambda *_: self.beenden()),
        )
        bild = Image.open(basis() / "statisch" / "druckreif.ico")
        self.symbol = pystray.Icon(PROGRAMMNAME, bild, f"Druckreif ({self.stand[:7]})", menue)
        self.symbol.run()   # blockiert bis "Beenden"

    def beenden(self, *_argumente) -> None:
        self.protokoll.info("Druckreif wird beendet.")
        self.beendet.set()
        self.server_stoppen()
        if self.symbol:
            self.symbol.stop()
        else:
            from . import sprache
            sprache.dienst.stoppen()   # os._exit ueberspringt atexit
            os._exit(0)

    def beenden_gleich(self) -> dict:
        """Aus der Oberflaeche: erst antworten, dann beenden."""

        threading.Timer(0.5, self.beenden).start()
        return {"ok": True}

    # --- Ablauf
    def _beim_start_aktualisieren(self) -> bool:
        """Gibt es einen neueren geprueften Stand, wird er installiert (True)."""

        if not self.einstellungen["automatisch_aktualisieren"]:
            return False
        self.pruefen(zeitlimit=5)   # ohne Netz nicht lange warten
        if not self.neu:
            return False
        if self.neu.get("stand") == self.einstellungen.get("versuchter_stand"):
            # Diesen Stand hat ein frueherer Start schon zu installieren versucht
            # und laeuft trotzdem noch nicht: nicht bei jedem Start erneut.
            self.protokoll.warning("Stand %s wurde schon einmal installiert, ohne anzukommen – "
                                   "nur noch von Hand.", self.neu.get("stand"))
            self.letzter_fehler = ("Die letzte automatische Aktualisierung ist nicht angekommen. "
                                   "Bitte von Hand aktualisieren; Einzelheiten im Protokoll.")
            return False
        self.einstellungen["versuchter_stand"] = self.neu.get("stand", "")
        einstellungen_speichern(self.einstellungen)
        try:
            self.aktualisieren()
            return True
        except Exception as fehler:  # noqa: BLE001 - lieber mit dem alten Stand arbeiten
            self.protokoll.warning("Aktualisierung fehlgeschlagen: %s", fehler)
            self.letzter_fehler = str(fehler)
            return False

    def ausfuehren(self) -> int:
        antwort = _gesund(self.port)
        if antwort and antwort.get("art") == ART:
            if not self.dienst:
                self.browser()
            return 0
        if antwort or not _port_frei(self.port):
            for _ in range(30):   # vielleicht beendet sich gerade ein frueheres Druckreif
                if _port_frei(self.port):
                    break
                time.sleep(0.5)
            else:
                befehl = (f"Get-NetTCPConnection -LocalPort {self.port} -State Listen" if WINDOWS
                          else f"ss -ltnp 'sport = :{self.port}'")
                meldung(f"Port {self.port} ist von einem anderen Programm belegt. "
                        f"Welches es ist, zeigt im {'PowerShell-Fenster' if WINDOWS else 'Terminal'}: {befehl}", fehler=True)
                return 1
        if not self.dienst and self._beim_start_aktualisieren():
            if self.symbol is None:
                time.sleep(2)
            return 0
        try:
            self.server_starten()
        except OSError as fehler:
            meldung(f"Druckreif konnte nicht starten:\n{fehler}", fehler=True)
            return 1
        for _ in range(40):
            if _gesund(self.port):
                break
            time.sleep(0.25)
        if self.dienst:
            try:
                while True:
                    time.sleep(3600)
            except KeyboardInterrupt:
                return 0
        self.browser()
        threading.Thread(target=self._nachsehen, name="nachsehen", daemon=True).start()
        if not WINDOWS:
            self.beendet.wait()
            return 0
        try:
            self._symbol_starten()
        except Exception:  # noqa: BLE001 - ohne Symbol weiterlaufen
            self.protokoll.exception("Symbol im Infobereich nicht verfügbar")
            self.beendet.wait()
        return 0

    NACHSEHEN_ERST = 5          # Sekunden nach dem Start
    NACHSEHEN_ALLE = 6 * 3600   # danach: Druckreif laeuft oft tagelang

    def _nachsehen(self) -> None:
        """Sieht regelmaessig nach einem neuen Stand und meldet jeden einmal.
        Ist "Automatisch aktualisieren" aus, fragt Druckreif GitHub nie von selbst."""

        gemeldet = ""
        if self.beendet.wait(self.NACHSEHEN_ERST):
            return
        while True:
            if self.einstellungen["automatisch_aktualisieren"]:
                self.pruefen()
                if self.neu and self.neu.get("stand") != gemeldet:
                    gemeldet = self.neu.get("stand", "")
                    self._melden("Neuer Stand von Druckreif", (
                        "Doppelklick auf „Druckreif“ auf dem Desktop holt ihn – oder Rechtsklick auf das Symbol → "
                        "„Auf neuen Stand aktualisieren“.") if WINDOWS else
                        "Druckreif noch einmal öffnen holt ihn (Desktop oder Programmübersicht).")
            if self.beendet.wait(self.NACHSEHEN_ALLE):
                return


def main(argumente: list[str] | None = None) -> int:
    argumente = list(sys.argv[1:] if argumente is None else argumente)
    if sys.stdout is None:   # Fensterprogramm ohne Konsole
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = sys.stdout
    satzumgebung_einrichten()
    if argumente[:1] == ["--referenzsatz"] and len(argumente) >= 2:
        # Fuer die Freigabe in der CI: Satz und Fehler in eine Datei neben dem Ergebnis.
        ziel = Path(argumente[1])
        ziel.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(ziel / "protokoll.txt", "w", encoding="utf-8")  # noqa: SIM115
        logging.basicConfig(stream=sys.stdout, level=logging.INFO)
        from . import referenz
        try:
            referenz.setzen(str(ziel))
        except Exception:  # noqa: BLE001
            logging.exception("Referenzsatz fehlgeschlagen")
            return 1
        finally:
            sys.stdout.flush()
        return 0
    if argumente[:1] and argumente[0] in ("--werke", "--eingang"):
        daten = Path(einstellungen_laden()["daten"])
        ordner = daten / "eingang" if argumente[0] == "--eingang" else daten
        ordner.mkdir(parents=True, exist_ok=True)
        try:
            system.ordner_oeffnen(ordner)
        except ValueError as fehler:
            meldung(str(fehler), fehler=True)
            return 1
        return 0
    if argumente[:1] == ["--beenden"]:
        return _laufendes_beenden()
    dienst = "--dienst" in argumente
    einzel = system.Einzelinstanz()
    if not einzel.erwerben() and not dienst:
        port = einstellungen_laden()["port"]
        if not _laufendes_wecken(port):
            system.browser_oeffnen(f"http://localhost:{port}/")
        return 0
    try:
        programm = Programm(dienst=dienst)
        if not WINDOWS:   # Abmelden, Herunterfahren, Installer: geordnet beenden
            for zeichen in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                signal.signal(zeichen, programm.beenden)
        return programm.ausfuehren()
    except Exception as fehler:  # noqa: BLE001
        logging.getLogger("druckreif").exception("Start fehlgeschlagen")
        meldung(f"Druckreif konnte nicht starten:\n{fehler}\n\nDetails: {lokalordner() / 'protokoll.txt'}", fehler=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())

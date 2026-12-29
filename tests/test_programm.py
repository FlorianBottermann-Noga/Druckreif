"""Tests fuer das installierte Programm (Windows und Linux): Einstellungen,
Programm-Schnittstelle, Aktualisierung (ohne Netz), Satz-Laufzeit."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys

import pytest

from druckreif import aktualisierung, programm, system

nur_linux = pytest.mark.skipif(system.WINDOWS, reason="Linux")


@pytest.fixture()
def profil(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lokal"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "roaming"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "lokal"))
    monkeypatch.setattr(system, "dokumente", lambda: tmp_path / "Dokumente")
    return tmp_path


def test_einstellungen_vorgaben_und_speichern(profil):
    werte = programm.einstellungen_laden()
    assert werte["daten"] == str(profil / "Dokumente" / "Druckreif")
    assert werte["port"] == 8091 and werte["heimnetz"] is False
    werte["heimnetz"] = True
    programm.einstellungen_speichern(werte)
    assert programm.einstellungen_laden()["heimnetz"] is True
    # Unbekannte Schluessel werden ignoriert, kaputte Dateien ersetzt.
    (system.einstellungsordner() / "einstellungen.json").write_text("{kaputt", "utf-8")
    assert programm.einstellungen_laden()["port"] == 8091


def test_satzumgebung_schreibt_fonts_conf(profil, tmp_path, monkeypatch):
    laufzeit = tmp_path / "laufzeit"
    (laufzeit / "fontconfig" / "schriften").mkdir(parents=True)
    (laufzeit / "fontconfig" / "conf.d").mkdir()
    monkeypatch.setenv("DRUCKREIF_LAUFZEIT", str(laufzeit))
    for name in ("FONTCONFIG_FILE", "FONTCONFIG_PATH", "PATH"):   # danach wieder wie vorher, auch wenn sie fehlten
        monkeypatch.setenv(name, os.environ.get(name, ""))
    programm.satzumgebung_einrichten()
    conf = (system.lokalordner() / "fonts.conf").read_text("utf-8")
    assert os.environ["FONTCONFIG_FILE"].endswith("fonts.conf")
    assert (laufzeit / "fontconfig" / "schriften").as_posix() in conf
    assert "<cachedir>" in conf and "conf.d" in conf


class _Programm:
    """Steht fuer programm.Programm - die Schnittstelle zaehlt."""

    def __init__(self):
        self.aufrufe = []

    def status(self):
        return {"stand": "abc", "nachgesehen": False}

    def pruefen(self):
        return self.status()

    def aktualisieren(self):
        raise aktualisierung.AktualisierungsFehler("Druckreif ist auf dem neuesten Stand.")

    def einstellung(self, schluessel, wert):
        self.aufrufe.append((schluessel, wert))
        return self.status()

    def oeffnen(self, was):
        self.aufrufe.append(("oeffnen", was))

    def geweckt(self):
        self.aufrufe.append(("geweckt",))
        return {"ok": True}

    def beenden_gleich(self):
        self.aufrufe.append(("beenden",))
        return {"ok": True}


def test_programm_schnittstelle_nur_lokal_und_nur_als_programm():
    from druckreif.app import erzeuge

    ohne = erzeuge().test_client()
    assert ohne.get("/api/vorgaben").get_json()["programm"] is False
    assert ohne.get("/api/programm").status_code == 404

    halb = _Programm()
    mit = erzeuge(programm=halb).test_client()
    assert mit.get("/api/vorgaben").get_json()["programm"] is True
    assert mit.get("/api/programm").get_json()["stand"] == "abc"
    kopf = {"X-Druckreif": "1"}
    assert mit.post("/api/programm/pruefen", headers=kopf).status_code == 200
    assert mit.post("/api/programm/einstellung", json={"schluessel": "heimnetz", "wert": True}).status_code == 403
    assert mit.post("/api/programm/aktualisieren", headers=kopf).status_code == 409
    assert mit.post("/api/programm/geweckt").status_code == 403   # nur mit eigenem Kopf, keine fremde Seite
    assert mit.post("/api/programm/geweckt", headers=kopf).get_json() == {"ok": True}
    assert ("geweckt",) in halb.aufrufe
    assert mit.post("/api/programm/beenden").status_code == 403
    assert mit.post("/api/programm/beenden", headers=kopf).get_json() == {"ok": True}
    # Aus dem Heimnetz: kein Zugriff auf Ordner und Aktualisierung.
    fremd = {"REMOTE_ADDR": "192.168.1.20"}
    assert mit.get("/api/programm", environ_base=fremd).status_code == 404
    assert mit.post("/api/programm/pruefen", headers=kopf, environ_base=fremd).status_code == 404
    assert mit.post("/api/programm/beenden", headers=kopf, environ_base=fremd).status_code == 404
    assert mit.get("/api/vorgaben", environ_base=fremd).get_json()["programm"] is False
    assert mit.get("/gesund").get_json()["art"] == system.art()


@pytest.mark.parametrize("windows", [True, False])
def test_neuester_stand_und_pruefsumme(monkeypatch, tmp_path, profil, windows):
    """Beide Installer liegen in derselben Freigabe; jedes System nimmt seinen."""

    monkeypatch.setattr(system, "WINDOWS", windows)
    exe, run = b"MZ" + b"\0" * 100, b"#!/bin/sh\n" + b"\1" * 90
    stand = {"stand": "f" * 40, "datum": "2026-12-10", "sha256": hashlib.sha256(exe).hexdigest(),
             "linux": {"sha256": hashlib.sha256(run).hexdigest()}}
    ort = "https://github.com/FlorianBottermann-Noga/Druckreif/releases/download/entwicklung/"
    antworten = {ort + "stand.json": json.dumps(stand).encode(),
                 ort + "Druckreif-Setup.exe": exe, ort + "Druckreif-Setup.run": run}
    monkeypatch.setattr(aktualisierung, "_holen", lambda url, zeitlimit=20.0: antworten[url])
    neu = aktualisierung.neuester_stand()
    eigen = ort + ("Druckreif-Setup.exe" if windows else "Druckreif-Setup.run")
    assert neu["stand"] == "f" * 40 and neu["installer_url"] == eigen
    monkeypatch.setattr(aktualisierung.tempfile, "gettempdir", lambda: str(tmp_path))
    geladen = aktualisierung.installer_laden(neu)
    assert geladen.read_bytes() == (exe if windows else run)
    assert geladen.suffix == (".exe" if windows else ".run")
    antworten[eigen] = b"verfaelscht"
    with pytest.raises(aktualisierung.AktualisierungsFehler, match="Prüfsumme"):
        aktualisierung.installer_laden(neu)
    # Ohne brauchbare Pruefsumme fuer dieses System gibt es keinen "neuesten Stand".
    for kaputt in ({**stand, "stand": "../x"}, {k: v for k, v in stand.items() if k != ("sha256" if windows else "linux")}, []):
        antworten[ort + "stand.json"] = json.dumps(kaputt).encode()
        with pytest.raises(aktualisierung.AktualisierungsFehler, match="unerwartete Antwort"):
            aktualisierung.neuester_stand()


def test_github_fehler_verstaendlich(tmp_path):
    import http.server
    import threading

    class Weg(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_error(int(self.path[1:]))

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Weg)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        ort = f"http://127.0.0.1:{server.server_port}"
        with pytest.raises(aktualisierung.AktualisierungsFehler, match="keine fertige Fassung"):
            aktualisierung._holen(ort + "/404")
        with pytest.raises(aktualisierung.AktualisierungsFehler, match="503"):
            aktualisierung.herunterladen(ort + "/503", tmp_path / "x")
    finally:
        server.shutdown()
        server.server_close()
    with pytest.raises(aktualisierung.AktualisierungsFehler, match="nicht erreichbar"):
        aktualisierung._holen(ort + "/404", zeitlimit=2)


def test_altes_token_wird_geloescht_und_pruefen_merkt_sich_das_ergebnis(monkeypatch, profil):
    alt = system.einstellungsordner() / "zugang.bin"
    alt.parent.mkdir(parents=True, exist_ok=True)
    alt.write_bytes(b"alt")
    halb = programm.Programm(dienst=True)
    assert not alt.exists()
    assert halb.status()["nachgesehen"] is False

    def nicht_erreichbar(*_):
        raise aktualisierung.AktualisierungsFehler("GitHub ist nicht erreichbar.")

    monkeypatch.setattr(aktualisierung, "neuester_stand", nicht_erreichbar)
    stand = halb.pruefen()
    assert (stand["nachgesehen"], stand["fehler"]) == (False, "GitHub ist nicht erreichbar.")
    monkeypatch.setattr(aktualisierung, "neuester_stand", lambda *_: {"stand": halb.stand, "nummer": halb.nummer})
    stand = halb.pruefen()
    assert (stand["nachgesehen"], stand["fehler"], stand["neuer_stand"]) == (True, "", "")


def test_nur_hoeherer_bau_ist_neu():
    assert aktualisierung.ist_neuer({"stand": "b", "nummer": 12}, "a", 11)
    assert not aktualisierung.ist_neuer({"stand": "b", "nummer": 10}, "a", 11)   # Freigabe faellt zurueck
    assert not aktualisierung.ist_neuer({"stand": "a", "nummer": 12}, "a", 11)
    assert aktualisierung.ist_neuer({"stand": "b"}, "a", 11)                     # alte stand.json ohne Nummer
    assert aktualisierung.ist_neuer({"stand": "b", "nummer": 3}, "lokal", 0)
    assert not aktualisierung.ist_neuer({}, "a", 1)


def test_weiterer_start_weckt_das_laufende_programm():
    """Doppelklick, waehrend Druckreif laeuft: Der zweite Start erreicht das
    laufende Programm ueber 127.0.0.1 - genau so, wie main() es tut."""

    import threading

    from werkzeug.serving import make_server

    from druckreif.app import erzeuge

    halb = _Programm()
    server = make_server("127.0.0.1", 0, erzeuge(programm=halb), threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        assert programm._laufendes_wecken(server.server_port) is True
        assert ("geweckt",) in halb.aufrufe
    finally:
        server.shutdown()
    # Antwortet nichts (oder ein alter Stand ohne diese Schnittstelle), oeffnet main() nur den Browser.
    assert programm._laufendes_wecken(server.server_port) is False


def _halbes_programm(monkeypatch, aktualisiert):
    """programm.Programm ohne Server, Symbol und Netz."""

    import logging
    import threading

    halb = object.__new__(programm.Programm)
    halb.protokoll = logging.getLogger("druckreif-test")
    halb.beendet = threading.Event()
    halb.fenster = 0

    def beim_start():
        if isinstance(aktualisiert, Exception):
            raise aktualisiert
        return aktualisiert

    monkeypatch.setattr(halb, "_beim_start_aktualisieren", beim_start, raising=False)
    monkeypatch.setattr(halb, "browser", lambda *_: setattr(halb, "fenster", halb.fenster + 1), raising=False)
    return halb


@pytest.mark.parametrize(("aktualisiert", "fenster"), [(True, 0), (False, 1), (RuntimeError("kein Netz"), 1)])
def test_geweckt_holt_neuen_stand_oder_oeffnet_das_fenster(monkeypatch, aktualisiert, fenster):
    halb = _halbes_programm(monkeypatch, aktualisiert)
    halb._geweckt()
    # Wird aktualisiert, oeffnet erst der neue Stand nach dem Neustart das Fenster.
    assert halb.fenster == fenster


def test_nachsehen_regelmaessig_und_jeden_stand_einmal_melden(monkeypatch):
    halb = _halbes_programm(monkeypatch, False)
    halb.einstellungen = {"automatisch_aktualisieren": True}
    monkeypatch.setattr(programm.Programm, "NACHSEHEN_ERST", 0)
    monkeypatch.setattr(programm.Programm, "NACHSEHEN_ALLE", 0)
    staende = iter(["a", "a", "b", None, "b"])
    meldungen = []

    def pruefen():
        stand = next(staende, None)
        halb.neu = {"stand": stand} if stand else None
        halb.runden = getattr(halb, "runden", 0) + 1
        if halb.runden >= 5:
            halb.beendet.set()

    monkeypatch.setattr(halb, "pruefen", pruefen, raising=False)
    monkeypatch.setattr(halb, "_melden", lambda titel, text: meldungen.append(text), raising=False)
    halb._nachsehen()
    assert halb.runden == 5
    # Ausgeschaltet: keine Anfrage von selbst.
    halb.einstellungen = {"automatisch_aktualisieren": False}
    halb.beendet.clear()
    monkeypatch.setattr(halb.beendet, "wait", lambda *_, zahl=iter([False, False, True]): next(zahl))
    halb._nachsehen()
    assert halb.runden == 5
    assert len(meldungen) == 2   # "a" und "b" je einmal
    assert ("Doppelklick" if system.WINDOWS else "noch einmal öffnen") in meldungen[0]


# ------------------------------------------------------------------ Linux

@nur_linux
def test_ordner_nach_xdg(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME"):
        monkeypatch.delenv(name, raising=False)
    assert system.einstellungsordner() == tmp_path / ".config" / "druckreif"
    assert system.lokalordner() == tmp_path / ".local" / "share" / "druckreif"
    assert system.dokumente() == tmp_path / "Documents"
    (tmp_path / "Dokumente").mkdir()
    assert system.dokumente() == tmp_path / "Dokumente"
    (tmp_path / ".config").mkdir()
    dirs = tmp_path / ".config" / "user-dirs.dirs"
    dirs.write_text('XDG_DESKTOP_DIR="$HOME/Schreibtisch"\nXDG_DOCUMENTS_DIR="$HOME/Eigene \\"Akten\\""\n', "utf-8")
    assert system.dokumente() == tmp_path / 'Eigene "Akten"'
    dirs.write_text('XDG_DOCUMENTS_DIR="$HOME/"\n', "utf-8")   # kein eigener Ordner eingestellt
    assert system.dokumente() == tmp_path / "Dokumente"
    monkeypatch.setenv("XDG_DATA_HOME", "relativ")             # laut Vorgabe ungueltig
    assert system.lokalordner() == tmp_path / ".local" / "share" / "druckreif"


@nur_linux
def test_einstellungen_nur_fuer_das_eigene_konto(profil):
    programm.einstellungen_speichern(programm.einstellungen_laden())   # enthaelt den Zugangscode
    assert (system.einstellungsordner() / "einstellungen.json").stat().st_mode & 0o077 == 0


@nur_linux
def test_fremde_programme_sehen_druckreifs_satzumgebung_nicht(monkeypatch):
    """Der Browser bekaeme sonst Druckreifs Bibliotheken und nur seine Schriften."""

    monkeypatch.setenv("FONTCONFIG_FILE", "/druckreif/fonts.conf")
    monkeypatch.setattr(system, "_ANFANG", {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/druckreif/_internal",
                                            "LD_LIBRARY_PATH_ORIG": "/eigenes", "_PYI_ARCHIVE_FILE": "x"})
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert system.fremde_umgebung() == {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/eigenes"}
    monkeypatch.setattr(system, "_ANFANG", {"PATH": "/usr/bin", "LD_LIBRARY_PATH": "/druckreif/_internal"})
    assert system.fremde_umgebung() == {"PATH": "/usr/bin"}


@nur_linux
def test_nur_ein_druckreif_je_benutzer(profil):
    eins = system.Einzelinstanz()
    assert eins.erwerben()
    assert (system.lokalordner() / "druckreif.pid").read_text().strip() == str(os.getpid())
    probe = "from druckreif import system; print(system.Einzelinstanz().erwerben())"
    aus = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
    assert aus.stdout.strip() == "False"
    # Der vergebliche zweite Start hat die Prozessnummer nicht ueberschrieben.
    assert (system.lokalordner() / "druckreif.pid").read_text().strip() == str(os.getpid())
    eins.griff.close()
    aus = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, check=True)
    assert aus.stdout.strip() == "True"


@nur_linux
def test_browser_oeffnen_ueber_das_system(tmp_path, monkeypatch):
    import time

    ordner = tmp_path / "bin"
    ordner.mkdir()
    (ordner / "xdg-open").write_text('#!/bin/sh\nprintf %s "$1" > "$ZIEL.teil" && /bin/mv "$ZIEL.teil" "$ZIEL"\n')
    (ordner / "xdg-open").chmod(0o755)
    monkeypatch.setattr(system, "_ANFANG", {"PATH": str(ordner), "ZIEL": str(tmp_path / "aufruf")})
    assert system.browser_oeffnen("http://localhost:8091/")
    for _ in range(100):
        if (tmp_path / "aufruf").exists():
            break
        time.sleep(0.05)
    assert (tmp_path / "aufruf").read_text() == "http://localhost:8091/"
    monkeypatch.setattr(system, "_ANFANG", {"PATH": str(tmp_path / "leer")})
    assert system.browser_oeffnen("http://localhost:8091/") is False
    with pytest.raises(ValueError, match="Der Ordner liegt hier"):
        system.ordner_oeffnen(tmp_path)

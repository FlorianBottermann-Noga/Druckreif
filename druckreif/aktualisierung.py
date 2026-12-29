"""Aktualisierung des Programms auf den neuesten geprueften Stand.

GitHub baut bei jedem Push das Programm fuer Windows und Linux, prueft beide
(Tests, Satzgleichheit mit dem Referenzsatz, Installation, Start) und legt die
Installer erst danach in die Freigabe ``entwicklung``:

    Druckreif-Setup.exe   der Installer fuer Windows
    Druckreif-Setup.run   der Installer fuer Linux
    stand.json            {"stand": <commit>, "nummer": <Baunummer>, "datum": ...,
                           "sha256": <Windows>, "linux": {"sha256": <Linux>}}
    SHA256SUMS            dieselben Pruefsummen fuer die Installation per Befehl

Das Programm fragt beim Start und auf Wunsch nach, ob es einen neueren
Stand gibt, laedt den Installer, prueft die Pruefsumme und installiert
still. Die Dateien sind oeffentlich: Es braucht keine Anmeldung und schickt
nichts mit ausser der Anfrage selbst.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from . import system

REPOSITORY = "FlorianBottermann-Noga/Druckreif"
SEITE = f"https://github.com/{REPOSITORY}"
MARKE = "entwicklung"


class AktualisierungsFehler(Exception):
    pass


def adresse(marke: str, datei: str) -> str:
    """Wo eine Datei einer Freigabe liegt - ohne die Schnittstelle von GitHub,
    die Anfragen ohne Anmeldung auf 60 je Stunde begrenzt."""

    return f"{SEITE}/releases/download/{marke}/{datei}"


# ------------------------------------------------------------------ GitHub

# Wo Linux-Systeme ihre Zertifikate sammeln. Das mitgelieferte OpenSSL kennt nur
# den Ort von Debian; Fedora, openSUSE und andere haben einen eigenen.
ZERTIFIKATE = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem",
               "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")


def _ssl_kontext() -> ssl.SSLContext:
    kontext = ssl.create_default_context()
    if not system.WINDOWS and not os.environ.get("SSL_CERT_FILE"):
        for datei in ZERTIFIKATE:
            if os.path.isfile(datei):
                kontext.load_verify_locations(cafile=datei)
                break
    return kontext


def _oeffnen(url: str, zeitlimit: float):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Druckreif"}),
                                  timeout=zeitlimit, context=_ssl_kontext())


def _fehler(fehler: Exception, sonst: str) -> AktualisierungsFehler:
    if isinstance(fehler, urllib.error.HTTPError):
        if fehler.code == 404:
            return AktualisierungsFehler("Auf GitHub liegt gerade keine fertige Fassung. Bitte später noch einmal versuchen.")
        return AktualisierungsFehler(f"GitHub antwortet gerade nicht wie erwartet ({fehler.code}). Bitte später noch einmal versuchen.")
    return AktualisierungsFehler(sonst)


# HTTPException: etwa eine abgebrochene Verbindung (IncompleteRead)
_NETZFEHLER = (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException)


def _holen(url: str, zeitlimit: float = 20.0) -> bytes:
    try:
        with _oeffnen(url, zeitlimit) as antwort:
            return antwort.read()
    except _NETZFEHLER as fehler:
        raise _fehler(fehler, "GitHub ist nicht erreichbar.") from fehler


def herunterladen(url: str, ziel: Path, fortschritt=None, zeitlimit: float = 60.0) -> str:
    """Laedt eine Datei der Freigabe in Stuecken nach ``ziel`` (fuer grosse Dateien
    wie das Sprachpaket) und gibt ihre SHA-256-Pruefsumme zurueck.
    ``fortschritt(geladen, gesamt)`` wird zwischendurch aufgerufen."""

    summe, geladen = hashlib.sha256(), 0
    try:
        with _oeffnen(url, zeitlimit) as antwort, open(ziel, "wb") as datei:
            gesamt = int(antwort.headers.get("Content-Length") or 0)
            while stueck := antwort.read(1024 * 1024):
                datei.write(stueck)
                summe.update(stueck)
                geladen += len(stueck)
                if fortschritt:
                    fortschritt(geladen, gesamt)
    except _NETZFEHLER as fehler:
        raise _fehler(fehler, "Die Datei ließ sich nicht vollständig laden – bitte noch einmal versuchen.") from fehler
    return summe.hexdigest()


def installer_name() -> str:
    return "Druckreif-Setup.exe" if system.WINDOWS else "Druckreif-Setup.run"


def neuester_stand(zeitlimit: float = 20.0) -> dict:
    """{"stand", "nummer", "datum", "sha256", "installer_url"} des neuesten geprueften Stands."""

    daten = _holen(adresse(MARKE, "stand.json"), zeitlimit)
    try:
        stand = json.loads(daten)
        if not system.WINDOWS:   # oben steht seit jeher die Pruefsumme fuer Windows
            stand["sha256"] = stand["linux"]["sha256"]
        if not (re.fullmatch(r"[0-9a-f]{40}", stand["stand"]) and re.fullmatch(r"[0-9a-f]{64}", stand["sha256"])):
            raise ValueError("stand.json unvollstaendig")
    except (ValueError, KeyError, TypeError) as fehler:
        raise AktualisierungsFehler("GitHub hat eine unerwartete Antwort geschickt.") from fehler
    stand["installer_url"] = adresse(MARKE, installer_name())
    return stand


def ist_neuer(stand: dict, eigener: str, eigene_nummer: int) -> bool:
    """Nur ein hoeherer Bau gilt als neu - nie ein aelterer, falls die
    Freigabe einmal zurueckfaellt. Ohne Nummern zaehlt der Commit."""

    if not stand.get("stand") or stand["stand"] == eigener:
        return False
    try:
        nummer = int(stand.get("nummer") or 0)
    except (TypeError, ValueError):
        nummer = 0
    if nummer and eigene_nummer:
        return nummer > eigene_nummer
    return True


def installer_laden(stand: dict) -> Path:
    daten = _holen(stand["installer_url"], zeitlimit=60)
    if hashlib.sha256(daten).hexdigest() != stand.get("sha256"):
        raise AktualisierungsFehler("Der geladene Installer ist beschädigt (Prüfsumme stimmt nicht).")
    if system.WINDOWS:
        ordner = Path(tempfile.gettempdir())
    else:   # /tmp teilen sich alle Benutzer, der eigene Ordner gehoert nur uns
        ordner = system.lokalordner() / "installer"
        ordner.mkdir(parents=True, exist_ok=True)
    endung = Path(installer_name()).suffix
    for alt in ordner.glob(f"Druckreif-Setup-*{endung}"):   # fruehere Installer aufraeumen
        try:
            alt.unlink()
        except OSError:
            pass   # laeuft vielleicht noch
    ziel = ordner / f"Druckreif-Setup-{stand['stand'][:12]}{endung}"
    ziel.write_bytes(daten)
    return ziel


def installieren(installer: Path) -> None:
    """Startet den Installer still. Er schliesst das laufende Programm und
    startet danach den neuen Stand."""

    if not system.WINDOWS:
        subprocess.Popen(["/bin/sh", str(installer), "--still"], env=system.fremde_umgebung(), cwd="/",
                         start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
        return
    schalter = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS"]
    flags = 0x00000008 | 0x00000200   # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([str(installer), *schalter], creationflags=flags, close_fds=True,
                     cwd=os.path.dirname(installer))

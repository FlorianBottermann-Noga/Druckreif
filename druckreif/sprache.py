"""Rechtschreibung und Grammatik - ohne Internet, ohne KI.

Druckreif prueft mit LanguageTool (LGPL 2.1), einem regelbasierten
Pruefprogramm: Woerterbuecher und einige tausend Grammatikregeln, kein
Sprachmodell. Es laeuft als kleiner Java-Dienst auf diesem Rechner und ist
nur von hier aus erreichbar (127.0.0.1).

Das **Sprachpaket** (LanguageTool mit Deutsch und Englisch und eine schlanke
Java-Laufzeit) gehoert nicht zum Installer: Es ist rund 150 MB gross und
aendert sich selten. GitHub baut es aus Maven Central (sprachpaket/pom.xml),
prueft es unter Windows und Linux und legt es in die Freigabe ``sprachpaket``
(je System eine Datei, weil die Java-Laufzeit dazugehoert). Druckreif laedt es
auf Wunsch von dort und prueft die Pruefsumme.

    <Ort>/paket.json     {"version": ..., "languagetool": ...}
    <Ort>/libs/*.jar     LanguageTool und seine Bibliotheken
    <Ort>/laufzeit/      Java-Laufzeit (jlink); fehlt sie, gilt "java" im PATH

Ort: ``DRUCKREIF_SPRACHPAKET`` oder %LOCALAPPDATA%\\Druckreif\\sprachpaket
(Linux: ~/.local/share/druckreif/sprachpaket).

Der Dienst startet erst, wenn jemand prueft, und beendet sich nach zehn
Minuten ohne Pruefung wieder: LanguageTool belegt beim Pruefen bis zu
etwa 700 MB Arbeitsspeicher.

Was Druckreif ohnehin setzt (typografische Anfuehrungszeichen,
Gedankenstriche, Auslassungspunkte, Leerzeichen), meldet die Pruefung nicht:
Ein Befund faellt weg, wenn der gesetzte Text mit und ohne den Vorschlag
gleich aussaehe.
"""

from __future__ import annotations

import atexit
import hashlib
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from html import escape
from pathlib import Path

from . import auszeichnung, mikrotypografie, speicher, system

MARKE = "sprachpaket"                     # Freigabe auf GitHub
PAKETDATEI = "Druckreif-Sprachpaket.zip" if system.WINDOWS else "Druckreif-Sprachpaket-Linux.zip"
BESCHREIBUNG = "sprachpaket.json"
SPEICHER_MB = 640                         # Java-Heap; mit Laufzeit rund 700 MB
RUHEZEIT = 600                            # Sekunden ohne Pruefung bis zum Beenden
STARTZEIT = 120                           # so lange darf der Start dauern
GROESSTE_ENTPACKUNG = 1024 * 1024 * 1024  # Schutz gegen ein beschaedigtes Paket

# Was die Druckpruefung schon meldet (Anfuehrungszeichen und Klammern je
# Absatz) - doppelt waere es nur laut. Ein Dialog ueber mehrere Absaetze
# laesst sie im Deutschen ausserdem bewusst offen.
AUS = ("DE_UNPAIRED_QUOTES", "UNPAIRED_BRACKETS", "EN_UNPAIRED_QUOTES", "EN_UNPAIRED_BRACKETS")

SPRACHEN = {"de": "de-DE", "de-de": "de-DE", "de-at": "de-AT", "de-ch": "de-CH",
            "en": "en-US", "en-us": "en-US", "en-gb": "en-GB"}

ARTEN = {
    "rechtschreibung": "Rechtschreibung",
    "grammatik": "Grammatik",
    "zeichensetzung": "Zeichensetzung",
    "stil": "Stil",
}

protokoll = logging.getLogger("druckreif.sprache")


class SprachFehler(Exception):
    """Fuer die Oberflaeche: verstaendliche Meldung, kein Absturz."""


# ------------------------------------------------------------------ Paket

def ort() -> Path:
    eigen = os.environ.get("DRUCKREIF_SPRACHPAKET")
    if eigen:
        return Path(eigen)
    return system.lokalordner() / "sprachpaket"


def paket() -> dict | None:
    """Angaben zum installierten Paket - oder None."""

    wurzel = ort()
    if not any((wurzel / "libs").glob("languagetool-server-*.jar")):
        return None
    try:
        angaben = json.loads((wurzel / "paket.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        angaben = {}
    if not isinstance(angaben, dict):
        angaben = {}
    server = next((wurzel / "libs").glob("languagetool-server-*.jar"))
    angaben.setdefault("languagetool", server.stem.rsplit("-", 1)[-1])
    angaben.setdefault("version", angaben["languagetool"])
    return angaben


def _java() -> str | None:
    for kandidat in (ort() / "laufzeit" / "bin" / "java.exe", ort() / "laufzeit" / "bin" / "java"):
        if kandidat.is_file():
            return str(kandidat)
    return shutil.which("java")


def entpacken(zip_datei: Path) -> None:
    """Paket an seinen Ort legen: erst daneben auspacken, dann tauschen."""

    ziel = ort()
    neu = ziel.with_name(ziel.name + ".neu")
    shutil.rmtree(neu, ignore_errors=True)
    try:
        with zipfile.ZipFile(zip_datei) as archiv:
            summe = 0
            for eintrag in archiv.infolist():
                name = eintrag.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/") or ":" in name:
                    raise SprachFehler("Das Sprachpaket enthält einen ungültigen Pfad.")
                summe += eintrag.file_size
                if summe > GROESSTE_ENTPACKUNG:
                    raise SprachFehler("Das Sprachpaket ist unerwartet groß.")
            archiv.extractall(neu)
            # zipfile setzt keine Rechte: die Java-Laufzeit muss ausfuehrbar sein (ausser unter Windows egal)
            for eintrag in archiv.infolist():
                modus = eintrag.external_attr >> 16
                if modus & 0o111 and not eintrag.is_dir():
                    os.chmod(neu / eintrag.filename, (modus & 0o777) | 0o400)
    except zipfile.BadZipFile as fehler:
        shutil.rmtree(neu, ignore_errors=True)
        raise SprachFehler("Das Sprachpaket ist beschädigt.") from fehler
    except Exception:
        shutil.rmtree(neu, ignore_errors=True)
        raise
    if not any((neu / "libs").glob("languagetool-server-*.jar")):
        shutil.rmtree(neu, ignore_errors=True)
        raise SprachFehler("Im Sprachpaket fehlt LanguageTool.")
    dienst.stoppen()
    alt = ziel.with_name(ziel.name + ".alt")
    shutil.rmtree(alt, ignore_errors=True)
    if ziel.exists():
        ziel.rename(alt)
    neu.rename(ziel)
    shutil.rmtree(alt, ignore_errors=True)


def entfernen() -> None:
    dienst.stoppen()
    for name in ("", ".neu", ".alt"):
        shutil.rmtree(ort().with_name(ort().name + name), ignore_errors=True)


def beschreibung_laden() -> dict:
    """{"version", "languagetool", "sha256", "url"} der Freigabe auf GitHub."""

    from . import aktualisierung

    try:
        angaben = json.loads(aktualisierung._holen(aktualisierung.adresse(MARKE, BESCHREIBUNG)))
        if not system.WINDOWS:   # oben steht die Pruefsumme fuer Windows
            angaben["sha256"] = angaben["linux"]["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", angaben["sha256"]):
            raise ValueError("sprachpaket.json unvollständig")
    except aktualisierung.AktualisierungsFehler as fehler:
        raise SprachFehler(str(fehler)) from fehler
    except (ValueError, KeyError, TypeError) as fehler:
        raise SprachFehler("GitHub hat eine unerwartete Antwort geschickt.") from fehler
    angaben["url"] = aktualisierung.adresse(MARKE, PAKETDATEI)
    return angaben


def laden(fortschritt=None) -> dict:
    """Laedt das Sprachpaket von GitHub, prueft die Pruefsumme und installiert es."""

    from . import aktualisierung

    angaben = beschreibung_laden()
    temp = ort().with_name("sprachpaket-laden.zip")
    temp.parent.mkdir(parents=True, exist_ok=True)
    try:
        try:
            summe = aktualisierung.herunterladen(angaben["url"], temp, fortschritt)
        except aktualisierung.AktualisierungsFehler as fehler:
            raise SprachFehler(str(fehler)) from fehler
        if summe != angaben["sha256"]:
            raise SprachFehler("Das geladene Sprachpaket ist beschädigt (Prüfsumme stimmt nicht).")
        entpacken(temp)
    finally:
        temp.unlink(missing_ok=True)
    return paket() or {}


# ------------------------------------------------------------------ Dienst

def _freier_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _Auftrag:
    """Windows: Der Java-Dienst endet mit Druckreif, auch wenn Druckreif abstuerzt
    (Job-Objekt mit KILL_ON_JOB_CLOSE)."""

    def __init__(self):
        self.griff = None
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            class Grenzen(ctypes.Structure):
                _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                            ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                            ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                            ("SchedulingClass", wintypes.DWORD)]

            class Zaehler(ctypes.Structure):
                _fields_ = [(n, ctypes.c_uint64) for n in ("Read", "Write", "Other", "ReadT", "WriteT", "OtherT")]

            class Erweitert(ctypes.Structure):
                _fields_ = [("Basic", Grenzen), ("Io", Zaehler), ("ProcessMemoryLimit", ctypes.c_size_t),
                            ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                            ("PeakJobMemoryUsed", ctypes.c_size_t)]

            kernel32 = ctypes.windll.kernel32
            kernel32.CreateJobObjectW.restype = wintypes.HANDLE
            griff = kernel32.CreateJobObjectW(None, None)
            info = Erweitert()
            info.Basic.LimitFlags = 0x2000   # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if griff and kernel32.SetInformationJobObject(griff, 9, ctypes.byref(info), ctypes.sizeof(info)):
                self.griff = griff
        except Exception:  # noqa: BLE001 - ohne Job-Objekt beendet atexit den Dienst
            protokoll.exception("Job-Objekt nicht verfügbar")

    def aufnehmen(self, prozess: subprocess.Popen) -> None:
        if self.griff:
            import ctypes
            ctypes.windll.kernel32.AssignProcessToJobObject(self.griff, int(prozess._handle))


def _mit_druckreif_beenden() -> None:
    """Linux: endet Druckreif, endet auch LanguageTool - auch nach einem
    Absturz. Unter Windows erledigt das das Job-Objekt."""

    import ctypes
    import signal

    try:
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        pass


class Dienst:
    """Der LanguageTool-Server: startet bei Bedarf, endet nach RUHEZEIT."""

    def __init__(self):
        self.prozess: subprocess.Popen | None = None
        self.port = 0
        self.zustand = "aus"          # aus | startet | bereit | fehler
        self.fehler = ""
        self.sperre = threading.Lock()
        self.laufend = 0              # Pruefungen, die gerade laufen
        self.zuletzt = 0.0
        self.waechter: threading.Thread | None = None
        self.auftrag: _Auftrag | None = None
        atexit.register(self.stoppen)

    def _protokolldatei(self) -> Path:
        return ort().with_name("sprachpruefung.txt")

    def _starten(self) -> None:
        if not paket():
            raise SprachFehler("Das Sprachpaket ist nicht installiert (Einstellungen › Rechtschreibung).")
        java = _java()
        if not java:
            raise SprachFehler("Im Sprachpaket fehlt die Java-Laufzeit. Bitte das Sprachpaket neu laden.")
        self.port = _freier_port()
        befehl = [java, "-Xms32m", f"-Xmx{SPEICHER_MB}m", "-XX:+UseSerialGC", "-Djava.awt.headless=true",
                  "-Dfile.encoding=UTF-8", "-cp", str(ort() / "libs" / "*"),
                  "org.languagetool.server.HTTPServer", "--port", str(self.port)]
        umgebung = {k: v for k, v in system.fremde_umgebung().items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS")}
        self.zustand, self.fehler = "startet", ""
        try:
            with open(self._protokolldatei(), "wb") as log:
                self.prozess = subprocess.Popen(
                    befehl, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=umgebung,
                    cwd=str(ort()), creationflags=0x08000000 if sys.platform == "win32" else 0,   # CREATE_NO_WINDOW
                    preexec_fn=_mit_druckreif_beenden if sys.platform.startswith("linux") else None)
        except OSError as fehler:
            self.zustand = "fehler"
            raise SprachFehler(f"Die Prüfung ließ sich nicht starten ({fehler.strerror or fehler}). "
                               "Bitte das Sprachpaket neu laden.") from fehler
        if self.auftrag is None:
            self.auftrag = _Auftrag()
        self.auftrag.aufnehmen(self.prozess)
        ende = time.monotonic() + STARTZEIT
        while time.monotonic() < ende:
            if self.prozess.poll() is not None:
                self.prozess = None
                raise SprachFehler("Die Prüfung ließ sich nicht starten. " + self._protokollende())
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/v2/languages", timeout=2):
                    self.zustand = "bereit"
                    break
            except (urllib.error.URLError, OSError):
                time.sleep(0.3)
        else:
            self._beenden()
            raise SprachFehler("Die Prüfung startet nicht (Zeitüberschreitung).")
        if not self.waechter or not self.waechter.is_alive():
            self.waechter = threading.Thread(target=self._wachen, name="sprachpruefung", daemon=True)
            self.waechter.start()

    def _protokollende(self) -> str:
        try:
            zeilen = self._protokolldatei().read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return ""
        wichtig = [z for z in zeilen if "Exception" in z or "Error" in z or "rror:" in z]
        return (wichtig or zeilen or [""])[-1][:300]

    def _wachen(self) -> None:
        while True:
            time.sleep(15)
            with self.sperre:
                if not self.prozess:
                    return
                if self.prozess.poll() is not None:
                    self.prozess, self.zustand = None, "aus"
                    return
                if not self.laufend and time.monotonic() - self.zuletzt > RUHEZEIT:
                    self._beenden()
                    return

    def _beenden(self) -> None:
        prozess, self.prozess = self.prozess, None
        self.zustand = "aus"
        if prozess and prozess.poll() is None:
            prozess.terminate()
            try:
                prozess.wait(10)
            except subprocess.TimeoutExpired:
                prozess.kill()

    def stoppen(self) -> None:
        with self.sperre:
            self._beenden()

    def status(self) -> dict:
        if self.prozess and self.prozess.poll() is not None:
            self.prozess, self.zustand = None, "aus"
        return {"zustand": self.zustand, "fehler": self.fehler}

    def anfrage(self, daten: dict, zeitlimit: float = 600) -> dict:
        with self.sperre:
            if not self.prozess or self.prozess.poll() is not None:
                try:
                    self._starten()
                except SprachFehler as fehler:
                    self.zustand, self.fehler = "fehler", str(fehler)
                    raise
            self.laufend += 1
            port = self.port
        try:
            koerper = urllib.parse.urlencode(daten).encode("utf-8")
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/v2/check", koerper, timeout=zeitlimit) as antwort:
                    return json.loads(antwort.read())
            except urllib.error.HTTPError as fehler:
                text = fehler.read().decode("utf-8", "replace")[:200]
                raise SprachFehler(f"Die Prüfung meldet einen Fehler: {text}") from fehler
            except (urllib.error.URLError, OSError, ValueError) as fehler:
                raise SprachFehler("Die Prüfung antwortet nicht.") from fehler
        finally:
            with self.sperre:
                self.laufend -= 1
                self.zuletzt = time.monotonic()


dienst = Dienst()


# ------------------------------------------------------------------ Text fuer LanguageTool

def _maske(zeile: str) -> list[bool]:
    """True fuer Zeichen der Auszeichnung (*, **, _) innerhalb einer Zeile."""

    maske = [False] * len(zeile)
    for muster in (auszeichnung._FETTKURSIV, auszeichnung._FETT, auszeichnung._KURSIV, auszeichnung._KURSIV_STRICH):
        for treffer in muster.finditer(zeile):
            for i in list(range(treffer.start(), treffer.start(1))) + list(range(treffer.end(1), treffer.end())):
                maske[i] = True
    return maske


def annotation(text: str) -> list[dict]:
    """Der Text als LanguageTool-Annotation: Auszeichnung (## , > , *, Bildzeilen,
    Szenenwechsel) ist "markup" und wird nicht geprueft. Aneinandergereiht ergeben
    alle Teile genau den Text - die Positionen der Befunde gelten also im Text."""

    teile: list[tuple[bool, str]] = []   # (ist_auszeichnung, text)

    def dazu(markup: bool, stueck: str) -> None:
        if not stueck:
            return
        if teile and teile[-1][0] == markup:
            teile[-1] = (markup, teile[-1][1] + stueck)
        else:
            teile.append((markup, stueck))

    def fliesstext(stueck: str) -> None:
        maske = _maske(stueck)
        for zeichen, ist in zip(stueck, maske):
            dazu(ist, zeichen)

    for zeile in (text or "").split("\n"):
        if auszeichnung._SZENE.match(zeile):
            dazu(True, zeile)
        elif treffer := re.match(r"^(\s*#{1,3}\s+)(.*?)(\s*#*\s*)$", zeile):
            dazu(True, treffer.group(1)); fliesstext(treffer.group(2)); dazu(True, treffer.group(3))
        elif treffer := re.match(r"^(\s*!\[)([^\]]*)(\]\([^)\s]+\)\s*)$", zeile):
            dazu(True, treffer.group(1)); fliesstext(treffer.group(2)); dazu(True, treffer.group(3))
        elif treffer := re.match(r"^(\s*>\s?)(.*)$", zeile):
            dazu(True, treffer.group(1)); fliesstext(treffer.group(2))
        else:
            fliesstext(zeile)
        dazu(False, "\n")
    if teile and teile[-1] == (False, "\n"):
        teile.pop()
    elif teile and teile[-1][0] is False and teile[-1][1].endswith("\n"):
        teile[-1] = (False, teile[-1][1][:-1])
    return [{"markup": s} if m else {"text": s} for m, s in teile]


# ------------------------------------------------------------------ Befunde

def _art(treffer: dict) -> str:
    regel = treffer.get("rule") or {}
    kategorie = (regel.get("category") or {}).get("id", "")
    typ = regel.get("issueType", "")
    if typ == "misspelling" or kategorie == "TYPOS":
        return "rechtschreibung"
    if kategorie in ("PUNCTUATION", "HILFESTELLUNG_KOMMASETZUNG", "TYPOGRAPHY") or typ in ("typographical", "whitespace"):
        return "zeichensetzung"
    if kategorie in ("STYLE", "REDUNDANCY", "COLLOQUIALISMS", "EMPFOHLENE_RECHTSCHREIBUNG", "WIKIPEDIA",
                     "CREATIVE_WRITING", "TEXT_ANALYSIS", "PLAIN_ENGLISH") or typ == "style":
        return "stil"
    return "grammatik"


def _absatz(text: str, start: int, ende: int) -> tuple[int, int]:
    links = text.rfind("\n\n", 0, start)
    rechts = text.find("\n\n", ende)
    return (0 if links < 0 else links + 2), (len(text) if rechts < 0 else rechts)


def _gesetzt(text: str) -> str:
    return mikrotypografie.veredele(escape(text, quote=False), "de")


def _typografie_erledigt(text: str, start: int, ende: int, ersatz: str) -> bool:
    """Saehe der gesetzte Absatz mit dem Vorschlag genauso aus wie ohne?"""

    a, b = _absatz(text, start, ende)
    vorher = text[a:b]
    nachher = text[a:start] + ersatz + text[ende:b]
    return _gesetzt(vorher) == _gesetzt(nachher)


def kennung(regel: str, wort: str, vor: str, nach: str) -> str:
    """Bleibt gleich, wenn sich davor oder danach im Text etwas verschiebt."""

    roh = f"{regel}|{wort}|{vor[-16:]}|{nach[:16]}"
    return hashlib.sha1(roh.encode("utf-8")).hexdigest()[:16]


def befunde(text: str, antwort: dict, woerter: set[str], typografie: bool) -> list[dict]:
    ergebnis = []
    klein = {w.lower() for w in woerter}
    for treffer in antwort.get("matches", []):
        start, laenge = int(treffer.get("offset", 0)), int(treffer.get("length", 0))
        if start < 0 or laenge <= 0 or start + laenge > len(text):
            continue
        wort = text[start:start + laenge]
        art = _art(treffer)
        regel = (treffer.get("rule") or {}).get("id", "")
        if art == "rechtschreibung":
            schlicht = wort.strip(" .,;:!?\"'„“‚‘»«()[]")
            if schlicht in woerter or schlicht.lower() in klein:
                continue
        vorschlaege = [r.get("value", "") for r in treffer.get("replacements", [])[:6] if r.get("value") is not None]
        if typografie and vorschlaege and _typografie_erledigt(text, start, start + laenge, vorschlaege[0]):
            continue
        vor = text[max(0, start - 60):start]
        nach = text[start + laenge:start + laenge + 60]
        vor = vor[vor.rfind("\n") + 1:]
        nach = nach.split("\n", 1)[0]
        ergebnis.append({
            "offset": start, "laenge": laenge, "wort": wort, "vor": vor, "nach": nach,
            "meldung": treffer.get("message", ""), "kurz": treffer.get("shortMessage", ""),
            "regel": regel, "art": art, "vorschlaege": vorschlaege,
            "kennung": kennung(regel, wort, vor, nach),
        })
    return ergebnis


def lt_sprache(sprache: str) -> str:
    code = SPRACHEN.get((sprache or "de").lower())
    if not code:
        raise SprachFehler(f"Für die Sprache „{sprache}“ enthält das Sprachpaket keine Prüfung – "
                           "es prüft Deutsch und Englisch.")
    return code


def pruefe(texte: list[dict], sprache: str = "de", streng: bool = False, typografie: bool = True,
           woerter: set[str] | None = None) -> dict:
    """texte: [{"schluessel": ..., "text": ...}] -> {schluessel: [befund, ...]}"""

    code = lt_sprache(sprache)
    woerter = set(woerter or ()) | set(woerterbuch())
    typografie = typografie and code.startswith("de")
    ergebnisse: dict[str, list] = {}
    for eintrag in texte:
        schluessel, text = str(eintrag.get("schluessel", "")), str(eintrag.get("text") or "")
        if not re.search(r"\w", text):
            ergebnisse[schluessel] = []
            continue
        antwort = dienst.anfrage({
            "language": code,
            "data": json.dumps({"annotation": annotation(text)}, ensure_ascii=False),
            "level": "picky" if streng else "default",
            "disabledRules": ",".join(AUS),
        })
        ergebnisse[schluessel] = befunde(text, antwort, woerter, typografie)
    return ergebnisse


# ------------------------------------------------------------------ Woerterbuch

def _woerterbuchdatei() -> Path:
    return speicher.datenordner() / "woerterbuch.txt"


_WORT = re.compile(r"^[^\s]{1,60}$")


def woerterbuch() -> list[str]:
    try:
        zeilen = _woerterbuchdatei().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return sorted({z.strip() for z in zeilen if _WORT.match(z.strip())}, key=str.casefold)


def woerterbuch_aendern(dazu=(), weg=()) -> list[str]:
    woerter = set(woerterbuch())
    for wort in dazu:
        wort = str(wort).strip()
        if not _WORT.match(wort):
            raise ValueError(f"„{wort[:40]}“ ist kein einzelnes Wort.")
        woerter.add(wort)
    woerter -= {str(w).strip() for w in weg}
    if len(woerter) > 20000:
        raise ValueError("Das Wörterbuch ist voll (20 000 Wörter).")
    liste = sorted(woerter, key=str.casefold)
    speicher._schreibe_atomar(_woerterbuchdatei(), ("\n".join(liste) + "\n").encode("utf-8") if liste else b"")
    return liste


def status() -> dict:
    p = paket()
    return {"paket": p, "dienst": dienst.status(), "speicher_mb": SPEICHER_MB + 60,
            "sprachen": sorted({v.split("-")[0] for v in SPRACHEN.values()}), "arten": ARTEN}

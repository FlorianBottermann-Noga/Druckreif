"""Was Windows und Linux unterscheidet - alles an einer Stelle.

Ordner, Meldungen, Browser und Dateiverwaltung, "laeuft schon?" und die
Umgebung fuer fremde Programme. Der Rest von Druckreif ist auf beiden
Systemen derselbe Code.

                  Windows                             Linux
  Einstellungen   %APPDATA%\\Druckreif                 ~/.config/druckreif
  Protokoll u.a.  %LOCALAPPDATA%\\Druckreif            ~/.local/share/druckreif
  Programm        %LOCALAPPDATA%\\Programs\\Druckreif   ~/.local/share/druckreif/programm
  Werke           Dokumente\\Druckreif                 Dokumente/Druckreif

Unter Linux gelten XDG_CONFIG_HOME, XDG_DATA_HOME und der eingestellte
Ordner "Dokumente" (user-dirs.dirs), falls sie gesetzt sind.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

WINDOWS = sys.platform == "win32"
PROGRAMMNAME = "Druckreif"

# Die Umgebung beim Start, bevor Druckreif sie fuer den Satz veraendert.
_ANFANG = dict(os.environ)

protokoll = logging.getLogger("druckreif.system")


def art() -> str:
    return "windows" if WINDOWS else "linux"


# ------------------------------------------------------------------ Ordner

def _windowsordner(name: str, ersatz: str) -> Path:
    return Path(os.environ.get(name) or (Path.home() / ersatz)) / PROGRAMMNAME


def _xdg(name: str, ersatz: str) -> Path:
    """XDG-Grundordner; ein relativer Pfad gilt laut Vorgabe als nicht gesetzt."""

    wert = os.environ.get(name, "")
    return Path(wert) if wert.startswith("/") else Path.home() / ersatz


def einstellungsordner() -> Path:
    if WINDOWS:
        return _windowsordner("APPDATA", "AppData/Roaming")
    return _xdg("XDG_CONFIG_HOME", ".config") / "druckreif"


def lokalordner() -> Path:
    if WINDOWS:
        return _windowsordner("LOCALAPPDATA", "AppData/Local")
    return _xdg("XDG_DATA_HOME", ".local/share") / "druckreif"


def dokumente() -> Path:
    """Der Ordner "Dokumente" - auch wenn er verschoben ist (OneDrive) oder anders heisst."""

    if WINDOWS:
        try:
            import ctypes
            from ctypes import wintypes

            puffer = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, puffer) == 0:  # CSIDL_PERSONAL
                return Path(puffer.value)
        except Exception:  # noqa: BLE001
            pass
        return Path.home() / "Documents"
    try:
        angaben = (_xdg("XDG_CONFIG_HOME", ".config") / "user-dirs.dirs").read_text("utf-8")
        treffer = re.search(r'^\s*XDG_DOCUMENTS_DIR="(.*)"\s*$', angaben, re.M)
        if treffer:
            pfad = re.sub(r"\\(.)", r"\1", treffer.group(1).replace("$HOME", str(Path.home())))
            # Zeigt der Eintrag auf das Benutzerverzeichnis selbst, gibt es keinen eigenen Ordner.
            if pfad.startswith("/") and Path(pfad) != Path.home():
                return Path(pfad)
    except (OSError, UnicodeDecodeError):
        pass
    for name in ("Dokumente", "Documents"):
        if (Path.home() / name).is_dir():
            return Path.home() / name
    return Path.home() / "Documents"


def privat_schreiben(ziel: Path, daten: bytes) -> None:
    """Ganz oder gar nicht schreiben, unter Linux nur fuer dieses Benutzerkonto
    lesbar (0600). Unter Windows schuetzt das Benutzerprofil."""

    ziel.parent.mkdir(parents=True, exist_ok=True)
    temp = ziel.with_name(f".{ziel.name}.tmp")
    temp.unlink(missing_ok=True)
    griff = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(griff, "wb") as datei:
        datei.write(daten)
    os.replace(temp, ziel)


# ------------------------------------------------------------------ Fremde Programme

def fremde_umgebung() -> dict[str, str]:
    """Umgebung fuer Programme, die nicht zu Druckreif gehoeren (Browser,
    Dateiverwaltung, Installer, Java): wie beim Start. Druckreifs eigene
    Bibliotheken und Schriftregeln duerfen dort nicht ankommen - ein Browser
    faende sonst fremde Bibliotheken und nur noch Druckreifs Schriften."""

    umgebung = {k: v for k, v in _ANFANG.items() if not k.startswith("_PYI")}
    if not WINDOWS and getattr(sys, "frozen", False):
        # Der Starter von PyInstaller setzt LD_LIBRARY_PATH und merkt sich den alten Wert.
        vorher = umgebung.pop("LD_LIBRARY_PATH_ORIG", None)
        umgebung.pop("LD_LIBRARY_PATH", None)
        if vorher:
            umgebung["LD_LIBRARY_PATH"] = vorher
    return umgebung


def _starten(befehl: list[str]) -> bool:
    """Startet ein fremdes Programm losgeloest von Druckreif."""

    if not shutil.which(befehl[0], path=fremde_umgebung().get("PATH")):
        return False
    try:
        subprocess.Popen(befehl, env=fremde_umgebung(), start_new_session=True, cwd=str(Path.home()),
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def browser_oeffnen(adresse: str) -> bool:
    if WINDOWS:
        return webbrowser.open(adresse)
    for befehl in (["xdg-open"], ["gio", "open"], ["x-www-browser"], ["firefox"], ["chromium"], ["google-chrome"]):
        if _starten([*befehl, adresse]):
            return True
    protokoll.warning("Kein Browser gefunden. Druckreif läuft unter %s", adresse)
    print(f"Druckreif läuft unter {adresse}")
    return False


def ordner_oeffnen(ordner: Path) -> None:
    if WINDOWS:
        os.startfile(str(ordner))  # noqa: S606
        return
    for befehl in (["xdg-open"], ["gio", "open"]):
        if _starten([*befehl, str(ordner)]):
            return
    raise ValueError(f"Auf diesem Rechner ist keine Dateiverwaltung eingerichtet. Der Ordner liegt hier: {ordner}")


# ------------------------------------------------------------------ Meldungen

def meldung(text: str, titel: str = PROGRAMMNAME, fehler: bool = False) -> None:
    """Ein kleines Fenster, wenn es noch keine Oberflaeche gibt."""

    if WINDOWS:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, titel, 0x10 if fehler else 0x40)
        return
    print(f"{titel}: {text}", file=sys.stderr if fehler else sys.stdout)
    if not (_ANFANG.get("DISPLAY") or _ANFANG.get("WAYLAND_DISPLAY")):
        return
    # --no-markup und einzelne Argumente: Der Text ist nie Auszeichnung oder Befehl.
    for befehl in (["zenity", "--error" if fehler else "--info", "--no-markup", f"--title={titel}", f"--text={text}", "--width=420"],
                   ["kdialog", "--title", titel, "--error" if fehler else "--msgbox", text]):
        if _starten(befehl):
            return
    hinweis(titel, text)


def hinweis(titel: str, text: str) -> None:
    """Linux: Hinweis des Desktops, der von selbst wieder verschwindet."""

    if not WINDOWS:
        _starten(["notify-send", f"--app-name={PROGRAMMNAME}", "--icon=druckreif", "--", titel, text])


# ------------------------------------------------------------------ Laeuft Druckreif schon?

class Einzelinstanz:
    """Nur ein Druckreif je Benutzer. Unter Linux steht in der Sperrdatei die
    Prozessnummer - der Installer beendet darueber das laufende Programm."""

    def __init__(self):
        self.griff = None

    def erwerben(self) -> bool:
        if WINDOWS:
            import ctypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            self.griff = kernel32.CreateMutexW(None, False, "Local\\Druckreif-Programm")
            return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS
        import fcntl

        ordner = lokalordner()
        ordner.mkdir(parents=True, exist_ok=True)
        datei = open(ordner / "druckreif.pid", "a+", encoding="ascii")  # noqa: SIM115 - bleibt bis zum Ende offen
        try:
            fcntl.flock(datei, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            datei.close()
            return False
        datei.seek(0)
        datei.truncate()
        datei.write(f"{os.getpid()}\n")
        datei.flush()
        self.griff = datei
        return True

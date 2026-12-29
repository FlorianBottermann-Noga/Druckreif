"""Ablage der Werke auf der Platte.

Jedes Werk ist ein Ordner unter ``<DATEN>/werke/<kennung>/``:

    werk.json          das Werk (Typ, Titel, Kapitel oder Zeitleiste, Satz)
    bilder/            hochgeladene Bilder, unveraendert
    staende/           fruehere Fassungen von werk.json (Rueckweg): alle der
                       letzten Stunde, je eine pro Stunde der letzten zwei
                       Tage, je eine pro Tag der letzten zwei Monate

Keine Datenbank: Ein Werk laesst sich mit dem Dateimanager sichern,
kopieren und lesen. Geschrieben wird atomar (temporaere Datei, dann
``os.replace``), damit ein Absturz mitten im Speichern kein halbes Werk
hinterlaesst.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
import time
from pathlib import Path

from . import modell

_KENNUNG = re.compile(r"^[a-z0-9]{6,32}$")
_BILDNAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]{0,120}$")   # "_DSC1234.jpg" aus der Kamera

# Pro Werk speichert immer nur einer: Die Oberflaeche speichert beim Tippen
# laufend, und waitress arbeitet mit mehreren Faeden.
_SPERREN: dict[str, threading.Lock] = {}
_SPERREN_SPERRE = threading.Lock()


def _sperre(kennung: str) -> threading.Lock:
    with _SPERREN_SPERRE:
        return _SPERREN.setdefault(kennung, threading.Lock())
BILDENDUNGEN = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".tif", ".tiff"}


class NichtGefunden(Exception):
    pass


class Konflikt(Exception):
    """Das Werk wurde inzwischen an anderer Stelle gespeichert."""


def datenordner() -> Path:
    ordner = Path(os.environ.get("DRUCKREIF_DATEN", Path.cwd() / "daten")).absolute()  # der Satz braucht volle Pfade
    (ordner / "werke").mkdir(parents=True, exist_ok=True)
    return ordner


def _werkordner(kennung: str) -> Path:
    if not _KENNUNG.match(kennung or ""):
        raise NichtGefunden(kennung)
    return datenordner() / "werke" / kennung


def _schreibe_atomar(ziel: Path, inhalt: bytes) -> None:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    temp = ziel.with_name(f".{ziel.name}.{secrets.token_hex(4)}.tmp")
    with open(temp, "wb") as datei:
        datei.write(inhalt)
        datei.flush()
        os.fsync(datei.fileno())
    # Windows: Liest gerade jemand die Zieldatei (Vorschau, Virenscanner,
    # OneDrive), schlaegt os.replace kurz fehl - dann einen Moment warten.
    for versuch in range(20):
        try:
            os.replace(temp, ziel)
            return
        except PermissionError:
            if versuch == 19:
                temp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


_LISTENKOPF: dict[Path, tuple[float, dict]] = {}   # Datei -> (Aenderungszeit, Eintrag)
_WORT = re.compile(r"[^\W_]+")


def _listenkopf(kennung: str, werk: dict) -> dict:
    """Was die Bibliothek fuer Umschlag und Karte braucht - ohne das ganze Werk."""
    teile = werk.get("eintraege" if werk.get("typ") == "chronik" else "teile") or []
    texte = [werk.get(k) or "" for k in ("widmung", "vorbemerkung", "nachwort")]
    texte += [t.get("text") or "" for t in teile if isinstance(t, dict)]
    satz = werk.get("satz") or {}
    return {
        "id": kennung,
        "typ": werk.get("typ"),
        "titel": werk.get("titel") or "Ohne Titel",
        "untertitel": werk.get("untertitel", ""),
        "autor": werk.get("autor", ""),
        "gattung": werk.get("gattung", ""),
        "geaendert": modell._ganzzahl(werk.get("geaendert")),
        "format": satz.get("format", ""),
        "akzent": satz.get("akzentfarbe", ""),
        "titelbild": (werk.get("titelbild") or {}).get("datei", ""),
        "teile": len(teile),
        "woerter": sum(len(_WORT.findall(t)) for t in texte),
    }


def liste() -> list[dict]:
    werke = []
    for ordner in (datenordner() / "werke").iterdir():
        if not _KENNUNG.match(ordner.name):
            continue   # etwa „Kopie von …“ aus dem Explorer: liesse sich nicht oeffnen
        datei = ordner / "werk.json"
        try:
            zeit = datei.stat().st_mtime
        except OSError:
            continue
        gemerkt = _LISTENKOPF.get(datei)
        if not gemerkt or gemerkt[0] != zeit:
            try:
                werk = json.loads(datei.read_text("utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(werk, dict):
                continue
            gemerkt = (zeit, _listenkopf(ordner.name, werk))
            _LISTENKOPF[datei] = gemerkt
        werke.append(dict(gemerkt[1]))
    werke.sort(key=lambda w: w["geaendert"], reverse=True)
    return werke


def existiert(kennung: str) -> bool:
    return (_werkordner(kennung) / "werk.json").is_file()


def lade(kennung: str) -> dict:
    datei = _werkordner(kennung) / "werk.json"
    if not datei.is_file():
        raise NichtGefunden(kennung)
    werk = json.loads(datei.read_text("utf-8"))
    werk["id"] = kennung
    return modell.normalisiere(werk)


def _fassung(datei: Path) -> int:
    try:
        werk = json.loads(datei.read_text("utf-8"))
    except (OSError, ValueError):
        return 0
    return modell._ganzzahl(werk.get("fassung")) if isinstance(werk, dict) else 0


def speichere(werk: dict, basis: int | None = None, ueberschreiben: bool = False) -> dict:
    """Speichert das Werk. ``basis``: die Fassung, auf der die Oberflaeche
    gearbeitet hat - ist das gespeicherte Werk inzwischen weiter, wird nicht
    ueberschrieben (Konflikt); ist es inzwischen geloescht, auch nicht.
    ``ueberschreiben``: nach einem Konflikt bewusst die eigene Fassung - die
    andere bleibt dann als eigener Stand erhalten, den das Ausduennen nie loescht."""

    werk = modell.normalisiere(werk)
    kennung = werk.get("id") or secrets.token_hex(6)
    werk["id"] = kennung
    werk["geaendert"] = int(time.time())
    ordner = _werkordner(kennung)
    with _sperre(kennung):
        datei = ordner / "werk.json"
        vorhanden = datei.is_file()
        if basis is not None and not vorhanden:
            raise NichtGefunden(kennung)
        aktuell = _fassung(datei) if vorhanden else 0
        if basis is not None and basis != aktuell:
            raise Konflikt(kennung)
        werk["fassung"] = aktuell + 1
        inhalt = json.dumps(werk, ensure_ascii=False, indent=2).encode("utf-8")
        ordner.mkdir(parents=True, exist_ok=True)
        if vorhanden:
            _stand_ablegen(ordner, datei, andere_fassung=ueberschreiben)
        _schreibe_atomar(datei, inhalt)
    return werk


def _stand_ablegen(ordner: Path, datei: Path, jetzt: float | None = None, andere_fassung: bool = False) -> None:
    staende = ordner / "staende"
    staende.mkdir(exist_ok=True)
    jetzt = time.time() if jetzt is None else jetzt
    if andere_fassung:
        # Die Fassung, die nach einem Konflikt ueberschrieben wird, bleibt immer erhalten.
        shutil.copy2(datei, staende / f"werk-{time.strftime('%Y%m%d-%H%M%S', time.localtime(jetzt))}-andere-fassung.json")
    # Hoechstens ein Stand je Minute: Tippen speichert oft, der Rueckweg
    # soll aber Fassungen enthalten, nicht Tastenanschlaege.
    name = f"werk-{time.strftime('%Y%m%d-%H%M', time.localtime(jetzt))}.json"
    if not (staende / name).exists():
        shutil.copy2(datei, staende / name)
    _staende_ausduennen(staende, jetzt)


def _staende_ausduennen(staende: Path, jetzt: float) -> None:
    """Die letzte Stunde vollstaendig, dann je Stunde, je Tag; nach 60 Tagen
    je Woche. Behalten wird jeweils die juengste Fassung eines Zeitraums."""

    behalten: dict[tuple, Path] = {}
    for pfad in sorted(staende.glob("werk-*.json")):
        try:
            zeit = time.mktime(time.strptime(pfad.stem[5:], "%Y%m%d-%H%M"))
        except ValueError:
            continue
        alter = jetzt - zeit
        if alter < 3600:
            fach = ("minute", pfad.stem)
        elif alter < 2 * 86400:
            fach = ("stunde", pfad.stem[5:16])
        elif alter < 60 * 86400:
            fach = ("tag", pfad.stem[5:13])
        else:
            fach = ("woche", time.strftime("%G-%V", time.localtime(zeit)))
        if fach in behalten:
            behalten[fach].unlink(missing_ok=True)   # aelter im selben Zeitraum
        behalten[fach] = pfad


def loesche(kennung: str) -> None:
    ordner = _werkordner(kennung)
    if not ordner.is_dir():
        raise NichtGefunden(kennung)
    # Nicht endgueltig: in den Papierkorb des Datenordners.
    korb = datenordner() / "papierkorb"
    korb.mkdir(exist_ok=True)
    with _sperre(kennung):
        shutil.move(str(ordner), str(korb / f"{kennung}-{int(time.time())}"))


# ------------------------------------------------------------------ Bilder

def bildordner(kennung: str, anlegen: bool = False) -> Path:
    ordner = _werkordner(kennung) / "bilder"
    if anlegen:
        ordner.mkdir(parents=True, exist_ok=True)
    return ordner


def sicherer_bildname(name: str) -> str:
    stamm, punkt, endung = (name or "bild").rpartition(".")
    if not punkt:
        stamm, endung = endung, "jpg"
    stamm = re.sub(r"[^A-Za-z0-9_-]+", "-", stamm).strip("-.")[:60] or "bild"
    endung = endung.lower()
    if f".{endung}" not in BILDENDUNGEN:
        raise ValueError("Dieses Dateiformat ist kein Bild, das Druckreif setzen kann.")
    return f"{stamm}.{endung}"


_BILD_SPERRE = threading.Lock()


def bild_ablegen(kennung: str, name: str, daten: bytes) -> str:
    ordner = bildordner(kennung, anlegen=True)
    name = sicherer_bildname(name)
    with _BILD_SPERRE:   # zwei gleichnamige Bilder zugleich: keins ueberschreibt das andere
        ziel = ordner / name
        zaehler = 2
        while ziel.exists():
            stamm, _, endung = name.rpartition(".")
            ziel = ordner / f"{stamm}-{zaehler}.{endung}"
            zaehler += 1
        _schreibe_atomar(ziel, daten)
    return ziel.name


def bildpfad(kennung: str, name: str) -> Path:
    if not _BILDNAME.match(name or "") or ".." in name:
        raise NichtGefunden(name)
    pfad = bildordner(kennung) / name
    if not pfad.is_file():
        raise NichtGefunden(name)
    return pfad


def bilder(kennung: str) -> list[str]:
    ordner = bildordner(kennung)
    if not ordner.is_dir():
        return []
    return sorted(p.name for p in ordner.iterdir()
                  if p.is_file() and p.suffix.lower() in BILDENDUNGEN and _BILDNAME.match(p.name))


def bild_einsetzen(kennung: str, name: str, daten: bytes) -> bool:
    """Legt ein Bild unter genau diesem Namen ab (aus einem Werkpaket: das
    Werk verweist mit diesem Namen darauf). Unzulaessige Namen werden uebergangen."""

    if not _BILDNAME.match(name or "") or ".." in name or Path(name).suffix.lower() not in BILDENDUNGEN:
        return False
    _schreibe_atomar(bildordner(kennung, anlegen=True) / name, daten)
    return True


def bilder_kopieren(von: str, nach: str) -> None:
    quelle = bildordner(von)
    if quelle.is_dir():
        shutil.copytree(quelle, bildordner(nach), dirs_exist_ok=True)

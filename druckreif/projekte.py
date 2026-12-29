"""Projekte: Ordnung der Werke in der Seitenleiste.

Ein Projekt ist ein Name, unter dem Werke stehen - wie Projekte in
Chat-Apps. Die Ordnung gehoert zur Bibliothek, nicht zum Werk: Sie steht in
``<DATEN>/projekte.json`` und nicht in ``werk.json``. So aendert das
Verschieben kein Werk, und ein offenes Werk kann beim Speichern keine
Zuordnung ueberschreiben.

    {"version": 1,
     "projekte": [{"id": "a1b2c3d4", "name": "Flusslandschaften", "angelegt": 1798000000}],
     "zuordnung": {"<werk>": "<projekt>"}}

Ein Werk steht in hoechstens einem Projekt. Wird ein Projekt geloescht,
bleiben seine Werke erhalten und stehen danach ohne Projekt.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
import time

from . import speicher

NAME_LAENGE = 80
HOECHSTZAHL = 500
_KENNUNG = re.compile(r"^[a-z0-9]{6,32}$")
_SPERRE = threading.Lock()


class Fehler(ValueError):
    pass


def _datei():
    return speicher.datenordner() / "projekte.json"


def _lies() -> dict:
    """Liest die Ordnung. Nur eine fehlende Datei heisst „keine Projekte“:
    Ist sie gerade gesperrt (Virenscanner, OneDrive), wird kurz gewartet und
    sonst abgebrochen - nie mit leerer Ordnung weitergeschrieben. Ist sie
    beschaedigt (etwa von Hand bearbeitet), wird sie beiseitegelegt und bleibt so erhalten."""

    datei = _datei()
    daten: object = {}
    for versuch in range(20):
        try:
            daten = json.loads(datei.read_text("utf-8"))
            break
        except FileNotFoundError:
            break
        except ValueError:
            beiseite = datei.with_name(f"projekte.beschaedigt-{time.strftime('%Y%m%d-%H%M%S')}.json")
            try:
                datei.replace(beiseite)
            except OSError:
                raise Fehler("Die Datei projekte.json ist beschädigt und lässt sich nicht beiseitelegen.") from None
            break
        except OSError:
            if versuch == 19:
                raise
            time.sleep(0.1)
    if not isinstance(daten, dict):
        daten = {}
    projekte = [p for p in daten.get("projekte", []) if isinstance(p, dict)
                and _KENNUNG.match(str(p.get("id", ""))) and isinstance(p.get("name"), str)]
    kennungen = {p["id"] for p in projekte}
    zuordnung = {w: p for w, p in (daten.get("zuordnung") or {}).items()
                 if isinstance(w, str) and _KENNUNG.match(w) and p in kennungen}
    return {"version": 1, "projekte": projekte, "zuordnung": zuordnung}


def _schreibe(daten: dict) -> None:
    inhalt = json.dumps(daten, ensure_ascii=False, indent=2).encode("utf-8")
    speicher._schreibe_atomar(_datei(), inhalt)


def _name(name) -> str:
    name = " ".join(str(name or "").split())[:NAME_LAENGE]
    if not name:
        raise Fehler("Das Projekt braucht einen Namen.")
    return name


def _doppelt(daten: dict, name: str, ausser: str | None = None) -> None:
    if any(p["name"].casefold() == name.casefold() and p["id"] != ausser for p in daten["projekte"]):
        raise Fehler(f"Ein Projekt „{name}“ gibt es schon.")


def _finde(daten: dict, kennung: str) -> dict:
    for projekt in daten["projekte"]:
        if projekt["id"] == kennung:
            return projekt
    raise speicher.NichtGefunden(kennung)


def liste() -> list[dict]:
    with _SPERRE:
        daten = _lies()
    return [{"id": p["id"], "name": p["name"]} for p in daten["projekte"]]


def pruefe(kennung) -> str | None:
    """Ein angegebenes Projekt muss es geben - vor dem Anlegen eines Werks pruefen."""
    if not kennung:
        return None
    with _SPERRE:
        _finde(_lies(), str(kennung))
    return str(kennung)


def zuordnung() -> dict[str, str]:
    with _SPERRE:
        return _lies()["zuordnung"]


def anlegen(name) -> dict:
    name = _name(name)
    with _SPERRE:
        daten = _lies()
        if len(daten["projekte"]) >= HOECHSTZAHL:
            raise Fehler("Mehr Projekte gehen nicht.")
        _doppelt(daten, name)
        projekt = {"id": secrets.token_hex(4), "name": name, "angelegt": int(time.time())}
        daten["projekte"].append(projekt)
        _schreibe(daten)
    return {"id": projekt["id"], "name": name}


def umbenennen(kennung: str, name) -> dict:
    name = _name(name)
    with _SPERRE:
        daten = _lies()
        projekt = _finde(daten, kennung)
        _doppelt(daten, name, ausser=kennung)
        projekt["name"] = name
        _schreibe(daten)
    return {"id": kennung, "name": name}


def loeschen(kennung: str) -> None:
    """Loescht das Projekt, nicht seine Werke - die stehen danach ohne Projekt."""
    with _SPERRE:
        daten = _lies()
        _finde(daten, kennung)
        daten["projekte"] = [p for p in daten["projekte"] if p["id"] != kennung]
        daten["zuordnung"] = {w: p for w, p in daten["zuordnung"].items() if p != kennung}
        _schreibe(daten)


def zuordnen(werk: str, projekt: str | None) -> None:
    """Stellt ein Werk in ein Projekt; leer oder None nimmt es heraus."""
    if not speicher.existiert(werk):
        raise speicher.NichtGefunden(werk)
    with _SPERRE:
        daten = _lies()
        if projekt:
            _finde(daten, projekt)
            daten["zuordnung"][werk] = projekt
        else:
            daten["zuordnung"].pop(werk, None)
        _schreibe(daten)


def vergessen(werk: str) -> None:
    """Nach dem Loeschen eines Werks: die Zuordnung entfernen."""
    with _SPERRE:
        daten = _lies()
        if daten["zuordnung"].pop(werk, None) is not None:
            _schreibe(daten)

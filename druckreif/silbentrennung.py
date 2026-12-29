"""Silbentrennung nach Buchregeln.

Deutscher Buchsatz ohne Silbentrennung gibt es nicht. Unsere Woerter sind lang;
ohne Trennung reisst der Flattersatz auf und der Blocksatz bekommt die
beruechtigten Loecher und Giessbaeche.

Warum die Trennung hier und nicht im Browser stattfindet
--------------------------------------------------------
Naheliegend waere `hyphens: auto` im Stylesheet. Das ist eine Falle: Chromium
liefert die Trennmuster ueber den Komponentendienst nach, und ein kopfloses
Chromium - genau das, was das PDF setzt - hat sie nicht. Nachgemessen: dort
trennt `hyphens: auto` ueberhaupt nicht, waehrend das Chrome des Benutzers es
tut. Lese-Webseite und Druck waeren verschieden getrennt: genau die Abweichung,
die Druckreif nicht haben darf.

Deshalb rechnet der Server. Er setzt weiche Trennstriche (U+00AD) in den Text,
und `hyphens: manual` ehrt sie in jeder Engine - im Chrome des Benutzers, im
kopflosen Chromium des PDF-Wegs und selbst in reportlab. Eine einzige
Umsetzung, ueberall dieselben Trennstellen.

Die Regeln sind die des deutschen Buchsatzes:
- erst ab fuenf Buchstaben ueberhaupt trennen,
- mindestens zwei Buchstaben vor und zwei nach dem Trennstrich - so sind die
  Muster gebaut, und so trennt auch TeX im deutschen Satz,
- nie einen einzelnen Buchstaben zwischen zwei Trennstellen stehen lassen
  ("Lind-q-vist"): Wo die Muster das vorschlagen, irren sie fast immer,
- Woerter mit Grossbuchstaben in der Mitte, Ziffern oder Bindestrich bleiben
  unangetastet (Eigennamen, Masse, Zusammensetzungen mit eigenem Strich),
- Internet- und E-Mail-Adressen werden nie getrennt: Ein Trennstrich darin
  saehe aus wie ein Teil der Adresse. Umbrechen duerfen sie trotzdem, ohne
  Strich und nach den ueblichen Regeln (Chicago Manual of Style): nach einem
  Schraegstrich, vor einem Punkt, @, Bindestrich oder Unterstrich - nie nach
  einem Bindestrich, sonst hielte man ihn fuer einen Trennstrich,
- Ueberschriften und alles Gesperrte werden gar nicht erst uebergeben.

Die Trennmuster sind die der Deutschsprachigen Trennmustermannschaft
(dehyphn-x, reformierte Rechtschreibung, MIT-Lizenz), die auch TeX benutzt.
Sie trennen Zusammensetzungen an der Wortfuge ("Grund-stuecks", "Ur-instinkt"),
wo die aelteren LibreOffice-Muster danebenlagen ("Grund-s-tuecks",
"Urin-stinkt"). Sie liegen in statisch/trennmuster; fehlt die Datei, nimmt
Druckreif die Muster aus pyphen.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from html import escape
from html.parser import HTMLParser

WEICH = "­"
UMBRUCH = "\u200b"      # unsichtbare Umbruchstelle (Leerzeichen ohne Breite)
BINDER = "\u2060"       # verbietet den Umbruch an dieser Stelle (Wortverbinder)

# Buchregeln.
MINDESTLAENGE = 5
MINDESTENS_VORNE = 2
MINDESTENS_HINTEN = 2

MUSTER = Path(__file__).resolve().parent.parent / "statisch" / "trennmuster" / "hyph-de-1996.dic"

# Innerhalb dieser Elemente wird nicht getrennt: Auszeichnungen und Code
# sollen zeichengetreu bleiben, Ueberschriften traegt der Satz ungetrennt.
OHNE_TRENNUNG = {"pre", "code", "h1", "h2", "h3", "script", "style"}
LEER = {
    "br", "img", "hr", "input", "meta", "link", "source", "col", "area",
    "base", "embed", "param", "track", "wbr",
}

_WORT = re.compile(r"[A-Za-zÄÖÜäöüßÀ-ÿ]+")
_UNGEEIGNET = re.compile(r"[0-9\-_/\\@]")
# Internet- und E-Mail-Adressen, auch ohne http:// ("www.example.org/a",
# "example.org"), damit kein Teil davon einen Trennstrich bekommt.
_ADRESSE = re.compile(
    r"(?:https?://|www\.)[^\s<>]+"
    r"|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
    r"|\b[\w-]+(?:\.[\w-]+)*\.(?:de|at|ch|eu|org|com|net|info|io)\b(?:/[^\s<>]*)?",
    re.IGNORECASE)


@lru_cache(maxsize=1)
def _woerterbuch():
    try:
        import pyphen
    except ImportError:  # pragma: no cover - ohne pyphen wird nicht getrennt
        return None
    if MUSTER.is_file():
        return pyphen.Pyphen(filename=str(MUSTER), left=MINDESTENS_VORNE, right=MINDESTENS_HINTEN)
    try:  # pragma: no cover - nur ohne mitgelieferte Muster
        return pyphen.Pyphen(lang="de_DE", left=MINDESTENS_VORNE, right=MINDESTENS_HINTEN)
    except (KeyError, OSError):  # pragma: no cover - fehlende Musterdatei
        return None


def verfuegbar() -> bool:
    """Ob ueberhaupt getrennt werden kann."""
    return _woerterbuch() is not None


@lru_cache(maxsize=200_000)
def trennstellen(wort: str) -> tuple[int, ...]:
    """Die erlaubten Trennstellen eines Wortes als Zeichenpositionen.

    Position n bedeutet: der Trennstrich steht zwischen wort[n-1] und wort[n].
    """
    if len(wort) < MINDESTLAENGE:
        return ()
    if _UNGEEIGNET.search(wort):
        return ()
    # Woerter mit Grossbuchstaben in der Mitte sind Eigennamen, Marken oder
    # Abkuerzungen - da liegt jede Trennung daneben.
    if any(zeichen.isupper() for zeichen in wort[1:]):
        return ()
    buch = _woerterbuch()
    if buch is None:
        return ()
    stellen = []
    for links, _rechts in buch.iterate(wort):
        stelle = len(links)
        if stelle >= MINDESTENS_VORNE and len(wort) - stelle >= MINDESTENS_HINTEN:
            stellen.append(stelle)
    stellen.sort()
    # Zwei Trennstellen direkt nebeneinander liessen einen einzelnen
    # Buchstaben allein stehen ("Lind-q-vist"): Beide fallen weg.
    eng = {s for a, b in zip(stellen, stellen[1:]) if b - a == 1 for s in (a, b)}
    return tuple(s for s in stellen if s not in eng)


def trenne_wort(wort: str) -> str:
    """Setzt weiche Trennstriche in ein einzelnes Wort."""
    stellen = trennstellen(wort)
    if not stellen:
        return wort
    teile, vorher = [], 0
    for stelle in stellen:
        teile.append(wort[vorher:stelle])
        vorher = stelle
    teile.append(wort[vorher:])
    return WEICH.join(teile)


def trenne_text(text: str) -> str:
    """Setzt weiche Trennstriche in einen reinen Text."""
    if not text or _woerterbuch() is None:
        return text
    # Wie die weichen Trennstriche werden auch die Umbruchstellen in
    # Adressen jedes Mal neu gesetzt; so bleibt das Ergebnis gleich, wie oft
    # ein Text auch hier durchlaeuft.
    text = text.replace(WEICH, "").replace(UMBRUCH, "").replace(BINDER, "")

    def umbrechbar(adresse):
        # Der Rechnername ("www.example.org") bleibt beisammen, solange er
        # nicht sehr lang ist; umbrochen wird zuerst im Pfad dahinter.
        schema = re.match(r"https?://", adresse)
        anfang = schema.end() if schema else 0
        schnitt = adresse.find("/", anfang)
        schnitt = len(adresse) if schnitt < 0 else schnitt
        name, pfad = adresse[anfang:schnitt], adresse[schnitt:]
        if len(name) > 24:
            name = re.sub(r"(?<=\w)([.@-])(?=\w)", UMBRUCH + r"\1", name)
        else:
            name = re.sub(r"(?<=\w)@(?=\w)", UMBRUCH + "@", name)
        pfad = re.sub(r"/(?=[^/\s])", "/" + UMBRUCH, pfad)
        pfad = re.sub(r"(?<=\w)([._?#&=~-])(?=\w)", UMBRUCH + r"\1", pfad)
        # Nach einem Bindestrich nie: Er saehe aus wie ein Trennstrich.
        adresse = adresse[:anfang] + name + pfad
        return re.sub(r"-(?=\w)", "-" + BINDER, adresse)

    def trennen(stueck):
        return _WORT.sub(lambda treffer: trenne_wort(treffer.group(0)), stueck)

    teile, vorher = [], 0
    for adresse in _ADRESSE.finditer(text):
        teile += [trennen(text[vorher:adresse.start()]), umbrechbar(adresse.group(0))]
        vorher = adresse.end()
    teile.append(trennen(text[vorher:]))
    return "".join(teile)


def entferne(text: str) -> str:
    """Nimmt alle weichen Trennstriche und Umbruchstellen wieder heraus."""
    return text.replace(WEICH, "").replace(UMBRUCH, "").replace(BINDER, "") if text else text


class _Trenner(HTMLParser):
    """Setzt Trennstriche nur in Textknoten - Tags bleiben unberuehrt."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.teile: list[str] = []
        self.stumm = 0

    def handle_starttag(self, tag, attrs):
        self.teile.append(self.get_starttag_text() or f"<{tag}>")
        if tag in OHNE_TRENNUNG and tag not in LEER:
            self.stumm += 1

    def handle_startendtag(self, tag, attrs):
        self.teile.append(self.get_starttag_text() or f"<{tag}/>")

    def handle_endtag(self, tag):
        if tag in OHNE_TRENNUNG and self.stumm:
            self.stumm -= 1
        self.teile.append(f"</{tag}>")

    def handle_data(self, daten):
        # Maskiert zurueck. Der Leser dekodiert Entitaeten
        # (``convert_charrefs=True``), und bis zum 21.09.2026 ging der
        # dekodierte Text unmaskiert wieder hinaus: Aus dem getippten
        # Text "<b>fett</b>" - gespeichert als ``&lt;b&gt;fett&lt;/b&gt;``
        # - wurde ein echtes <b>-Element, und ein Platzhalter wie
        # "<Kunde>" wurde ein unbekanntes Element, das niemand sieht. In
        # jeder getrennten Ausgabe, also Vorschau, PDF, Word und der
        # Webausgabe eines Buches; der Editor geht nicht hier durch und
        # zeigte es richtig. Maskiert wird Text und nicht Attribute:
        # Tags laufen oben unveraendert durch.
        text = daten if self.stumm else trenne_text(daten)
        self.teile.append(escape(text, quote=False))

    def handle_entityref(self, name):  # pragma: no cover - convert_charrefs
        self.teile.append(f"&{name};")

    def handle_charref(self, name):  # pragma: no cover - convert_charrefs
        self.teile.append(f"&#{name};")

    def handle_comment(self, daten):
        self.teile.append(f"<!--{daten}-->")

    def ergebnis(self) -> str:
        return "".join(self.teile)


def trenne_html(html: str) -> str:
    """Setzt weiche Trennstriche in den Text eines HTML-Ausschnitts.

    Idempotent: vorhandene weiche Trennstriche werden zuerst entfernt und
    danach neu gesetzt.
    """
    if not html or _woerterbuch() is None:
        return html
    leser = _Trenner()
    leser.feed(html)
    leser.close()
    return leser.ergebnis()


def stellen_fuer(woerter) -> dict[str, list[int]]:
    """Trennstellen fuer eine Liste von Woertern - fuer den Editor."""
    ergebnis = {}
    for wort in woerter:
        sauber = entferne(str(wort))[:80]
        if not sauber or not _WORT.fullmatch(sauber):
            continue
        stellen = trennstellen(sauber)
        if stellen:
            ergebnis[sauber] = list(stellen)
    return ergebnis

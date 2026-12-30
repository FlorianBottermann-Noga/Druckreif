"""Absatzweiser Zeilenumbruch fuer den Blocksatz (nach Knuth und Plass).

WeasyPrint bricht Zeilen "gierig" um: Es fuellt eine Zeile nach der anderen
und kann nicht vorausschauen. Ein Buchsatzprogramm (TeX, InDesigns
Absatz-Setzer) waegt dagegen alle Umbruchstellen eines Absatzes gegeneinander
ab und waehlt die Folge mit den gleichmaessigsten Wortabstaenden, den
wenigsten Trennungen und ohne Trennleitern.

So arbeitet Druckreif:

1. Nach dem ersten Satzlauf misst ``planen`` jeden Blocksatzabsatz mit
   denselben Schriften und demselben Pango, die WeasyPrint benutzt, und sucht
   die beste Umbruchfolge. Nur wo sie deutlich besser ist als der gierige
   Umbruch, wird sie gesetzt.
   Die Messung muss den gierigen Satz Zeile fuer Zeile wiedergeben, sonst
   bleibt der Absatz, wie er ist.
2. Gesetzt wird sie, indem an allen *anderen* Umbruchstellen des Absatzes der
   Umbruch verboten wird: geschuetztes Leerzeichen statt Leerzeichen (gleich
   breit, dehnt sich im Blocksatz gleich), weiche Trennstriche entfernt, nach
   Strichen ein unsichtbarer Wortverbinder. WeasyPrint bleibt dann nur der
   geplante Umbruch; der Text bleibt, wie er ist.
3. ``pruefen`` bestaetigt am naechsten Satzlauf jeden geplanten Absatz:
   Zeilenzahl und Woerter je Zeile wie geplant, jede Zeile im Blocksatz, keine
   zu lang. Sonst wird der Absatz zurueckgesetzt und gierig umbrochen wie
   zuvor.

Zeilen neben einem Initial oder Bild bleiben, wie WeasyPrint sie setzt (siehe
``_neben_schwebendem``); umbrochen wird der Rest des Absatzes.

Ergebnisse merkt sich ``_GEDAECHTNIS``: Die Vorschau setzt dasselbe Werk beim
Schreiben immer wieder, unveraenderte Absaetze bekommen ihren Umbruch dann
schon vor dem ersten Satzlauf.
"""

from __future__ import annotations

import threading
from collections import OrderedDict

WJ = "\u2060"        # Wortverbinder: hier kein Umbruch
WEICH = "\xad"       # weicher Trennstrich
ZWSP = "\u200b"      # Umbruchstelle ohne Breite (Adressen)
FEST = "\u00a0"      # geschuetztes Leerzeichen: Wortabstand ohne Umbruch

# Inline-Elemente, deren Text der Absatz-Setzer messen kann. Was sonst im
# Absatz steht (Bild, Zeilenumbruch, ...), laesst den Absatz gierig; das
# Initial schwebt neben dem Text und zaehlt nicht mit.
INLINE = {"em", "strong", "i", "b", "span", "a", "small", "abbr", "cite", "q", "mark", "u", "s"}

RAND = 0.75                 # px Luft je Zeile fuer Messungenauigkeit (Kerning ueber Leerzeichen)
DEHNUNG = 0.5               # dehnbarer Anteil eines Wortabstands (wie TeX)
LINIENSTRAFE = 10           # jede Zeile kostet etwas: lieber weniger Zeilen
TRENNSTRAFE = 100           # Silbentrennung: lieber etwas lockerer als eine Trennung mehr
STRICHSTRAFE = 100          # Umbruch nach einem Bindestrich
ZEICHENSTRAFE = 30          # Umbruch nach Gedankenstrich, Schraegstrich, in Adressen
DOPPELTRENNUNG = 10000      # zwei Trennungen untereinander (wie TeX)
LETZTE_TRENNUNG = 10000     # Trennung in der vorletzten Zeile
SPRUNG = 10000              # sehr lockere neben enger Zeile
HOECHSTENS_TRENNUNGEN = 3   # wie satz.TRENNUNGEN_HINTEREINANDER
VERBESSERUNG = 0.8          # gesetzt wird nur, was mindestens 20 % besser ist
REST_LOCKER = 0.3           # Geviert: so locker darf eine Zeile werden, um einen Silbenrest zu vermeiden
UNMOEGLICH = float("inf")

_GEDAECHTNIS: "OrderedDict[str, tuple | None]" = OrderedDict()
_GEDAECHTNIS_GROESSE = 20_000
_SPERRE = threading.Lock()


class _Nicht(Exception):
    """Dieser Absatz bleibt beim gierigen Umbruch."""


# ------------------------------------------------------------------ Text des Absatzes

def _logisch(absatz):
    """Der Text, wie WeasyPrint ihn umbricht (Leerraum zusammengefasst), und je
    Zeichen sein Ort im Dokument: (Element, "text"|"tail", Index, Besitzer)."""

    zeichen: list[str] = []
    orte: list[tuple] = []

    def stueck(element, feld, besitzer):
        for i, z in enumerate(getattr(element, feld) or ""):
            if z in " \t\n\r\f":
                if not zeichen or zeichen[-1] == " ":
                    continue
                z = " "
            zeichen.append(z)
            orte.append((element, feld, i, besitzer))

    def gehen(element):
        stueck(element, "text", element)
        for kind in element:
            if isinstance(kind.tag, str):
                klassen = (kind.get("class") or "").split()
                if "initial" in klassen:
                    if len(kind):
                        raise _Nicht
                    # schwebt neben dem Text und gehoert nicht zur Zeile
                elif kind.tag not in INLINE:
                    raise _Nicht
                else:
                    gehen(kind)
            stueck(kind, "tail", element)

    gehen(absatz)
    while zeichen and zeichen[-1] == " ":
        zeichen.pop()
        orte.pop()
    return "".join(zeichen), orte


def umbruchstellen(text: str, sprache: str = "de") -> list[int]:
    """Stellen i, vor denen Pango umbrechen darf (wie im Satz)."""

    from weasyprint.text.ffi import ffi, pango

    roh = text.encode("utf-8")
    anzahl = len(text) + 1
    attribute = ffi.new("PangoLogAttr[]", anzahl)
    pango.pango_get_log_attrs(roh, len(roh), -1, pango.pango_language_from_string(sprache.encode()), attribute, anzahl)
    return [i for i in range(1, len(text)) if attribute[i].is_line_break]


def _art(text: str, i: int) -> str:
    vor = text[i - 1]
    if vor == " ":
        return "raum"
    if vor == WEICH:
        return "weich"
    if vor == ZWSP:
        return "zwsp"
    return "strich" if vor == "-" else "zeichen"


# ------------------------------------------------------------------ Messen

class _Messung:
    """Breiten von Textstuecken eines Absatzes in den Stilen des Satzes."""

    def __init__(self, text: str, orte: list, stile: dict):
        from weasyprint.formatting_structure.text import transform
        from weasyprint.text.line_break import split_first_line

        self._messen_roh, self._umwandeln = split_first_line, transform
        self.text, self.orte, self.stile = text, orte, stile
        self.besitzer = [o[3] for o in orte]
        for b in set(self.besitzer):
            if stile.get(b) is None:
                raise _Nicht
        self._puffer: dict = {}
        self.woerter = []          # (anfang, ende) ohne Leerzeichen
        anfang = 0
        for i, z in enumerate(text + " "):
            if z == " ":
                if i > anfang:
                    self.woerter.append((anfang, i))
                anfang = i + 1
        self.wort_an = {}          # Zeichenindex -> Wortnummer
        for n, (a, e) in enumerate(self.woerter):
            for i in range(a, e):
                self.wort_an[i] = n
        # Summen: ganze Woerter und die Leerzeichen danach
        self.summe = [0.0]
        for n, (a, e) in enumerate(self.woerter):
            raum = self.raum(e) if e < len(text) else 0.0
            self.summe.append(self.summe[-1] + self.breite(a, e, "", False) + raum)
        haupt = stile[self.besitzer[0]] if self.besitzer else None
        self.dehnbar = DEHNUNG * self._raumbreite(haupt) if haupt is not None else 1.0
        # Groesse der Grundschrift (nicht die einer Auszeichnung am Anfang)
        groessen = [stile[b]["font_size"] for b in self.besitzer]
        self.schriftgroesse = max(set(groessen), key=groessen.count) if groessen else 1.0
        self._korrektur = [0.0] * (len(text) + 2)

    def stellen_setzen(self, roh: list[int], arten: list) -> None:
        """Wie sich die Breite aendert, wenn an einer Stelle nicht umbrochen
        wird: In gesperrtem Text (Kapitaelchen) bekommt jedes eingefuegte
        Wortverbinder-Zeichen die Sperrung, jedes entfernte verliert sie."""

        einzeln = [0.0] * (len(self.text) + 2)
        for i, art in zip(roh, arten):
            stil = self.stile[self.besitzer[i - 1]]
            if art in ("weich", "zwsp"):
                einzeln[i] = -self._sperrung(stil)
            elif self.text[i - 1] == " ":
                einzeln[i] = self._messen(stil, "n" + FEST + "n") - self._messen(stil, "n n")
            else:
                einzeln[i] = self._sperrung(stil)
        summe = [0.0]
        for wert in einzeln:
            summe.append(summe[-1] + wert)
        self._korrektur = summe

    @staticmethod
    def _sperrung(stil) -> float:
        return 0.0 if stil["letter_spacing"] == "normal" else stil["letter_spacing"]

    def _messen(self, stil, text: str) -> float:
        """Breite wie Pango sie setzt - ohne die Sperrung, die WeasyPrint
        einmal am Ende jedes Textstuecks anfuegt (die zaehlt breite())."""

        schluessel = (id(stil), text)
        breite = self._puffer.get(schluessel)
        if breite is None:
            if stil["text_transform"] != "none":     # z. B. Kapitaelchen in Grossbuchstaben
                text = self._umwandeln(stil["text_transform"], text, (stil["lang"] or "").split("-")[0].lower())
            breite = self._messen_roh(text, stil, None, None, 0)[3] - self._sperrung(stil) if text else 0.0
            self._puffer[schluessel] = breite
        return breite

    def _raumbreite(self, stil) -> float:
        return self._messen(stil, "n n") - self._messen(stil, "nn")

    def raum(self, i: int) -> float:
        return self._raumbreite(self.stile[self.besitzer[i]])

    def breite(self, a: int, e: int, zusatz: str = "", zeilenende: bool = True) -> float:
        """Breite von text[a:e] (ohne weiche Trennstriche), Stil fuer Stil.

        Gesperrter Text (Kapitaelchen): Pango sperrt nur zwischen den Zeichen
        eines Stuecks. Im Satz folgt jedem Stueck entweder weiterer Text (ein
        Zwischenraum mehr) oder sein Ende, an das WeasyPrint die Sperrung
        anfuegt - so oder so kommt sie je Stueck einmal hinzu."""

        schluessel = (a, e, zusatz, zeilenende)
        if schluessel in self._puffer:
            return self._puffer[schluessel]
        summe, anfang = 0.0, a
        for i in range(a + 1, e + 1):
            if i == e or self.besitzer[i] is not self.besitzer[anfang]:
                stil = self.stile[self.besitzer[anfang]]
                stueck = self.text[anfang:i]          # weiche Trennstriche wie im Satz (unsichtbar)
                if i == e:
                    stueck += zusatz
                summe += self._messen(stil, stueck) + self._sperrung(stil)
                anfang = i
        self._puffer[schluessel] = summe
        return summe

    def zeile(self, a: int, e: int, art_ende: str | None, geaendert: bool = False) -> tuple[float, int]:
        """(natuerliche Breite, dehnbare Wortabstaende) der Zeile text[a:e] -
        mit geaendert so, wie sie mit verbotenen Umbruchstellen steht."""

        text = self.text
        korrektur = self._korrektur[e] - self._korrektur[a + 1] if geaendert else 0.0
        if art_ende == "raum":
            e -= 1                                    # das Leerzeichen am Zeilenende haengt
        strich = ""
        if art_ende == "weich":
            strich = self.stile[self.besitzer[e - 1]]["hyphenate_character"]
        erstes = self.wort_an.get(a)
        letztes = self.wort_an.get(e - 1)
        if erstes is None or letztes is None:
            raise _Nicht
        if erstes == letztes:
            breite = self.breite(a, e, strich)
        else:
            breite = 0.0
            wa, we = self.woerter[erstes]
            breite += self.breite(a, we, "", False) + self.raum(we)
            breite += self.summe[letztes] - self.summe[erstes + 1]
            la, _ = self.woerter[letztes]
            breite += self.breite(la, e, strich)
        luecken = text.count(" ", a, e) + text.count("\xa0", a, e)
        return breite + korrektur, luecken


# ------------------------------------------------------------------ Umbruch suchen

def _fitness(r: float) -> int:
    return 0 if r < 0.5 else 1 if r < 1 else 2


def _bewerten(messung, stellen, arten, breiten, folge, geaendert):
    """(Demerits, lockerste Zeile, Trennungen) einer Umbruchfolge (Indizes in
    stellen, letzte = Absatzende); geaendert: mit verbotenen Umbruchstellen."""

    summe, vorher, fit_vorher, getrennt, locker, trennungen = 0.0, 0, None, 0, 0.0, 0
    ende = len(stellen) - 1
    for nr, b in enumerate(folge):
        werte = _zeilenwert(messung, stellen, arten, breiten, vorher, b, nr, fit_vorher, getrennt, ende, 0.0, geaendert)
        if werte is None:
            return UNMOEGLICH, UNMOEGLICH, len(folge)
        demerits, fit_vorher, getrennt = werte
        summe += demerits
        if b != ende:
            natur, luecken = messung.zeile(stellen[vorher], stellen[b], arten[b], geaendert)
            breite_max = breiten[min(nr, len(breiten) - 1)]
            locker = max(locker, (breite_max - natur) / luecken if luecken else UNMOEGLICH)
            trennungen += arten[b] in ("weich", "strich")
        vorher = b
    return summe, locker, trennungen


def _zeilenwert(messung, stellen, arten, breiten, a, b, nr, fit_vorher, getrennt, ende, rand=RAND, geaendert=True):
    """(Demerits, Fitness, Trennungen in Folge) der Zeile von Stelle a bis b, oder None."""

    breite_max = breiten[min(nr, len(breiten) - 1)]
    natur, luecken = messung.zeile(stellen[a], stellen[b], arten[b], geaendert)
    if natur > breite_max - rand:
        return None
    if b == ende:                                   # letzte Zeile: darf kurz sein
        demerits = LINIENSTRAFE ** 2 + (LETZTE_TRENNUNG if getrennt else 0)
        return demerits, fit_vorher, 0
    r = (breite_max - natur) / (luecken * messung.dehnbar) if luecken else UNMOEGLICH
    # Nicht gedeckelt: eine sehr lockere Zeile soll nie "so schlecht wie eine
    # lockere" sein, sonst tauscht der Absatz-Setzer sie gegen eine Trennung.
    schlecht = 100 * r ** 3 if r != UNMOEGLICH else 1e9
    art = arten[b]
    strafe = {"weich": TRENNSTRAFE, "strich": STRICHSTRAFE, "zeichen": ZEICHENSTRAFE, "zwsp": ZEICHENSTRAFE}.get(art, 0)
    mit_strich = art in ("weich", "strich")
    folge = getrennt + 1 if mit_strich else 0
    if folge > HOECHSTENS_TRENNUNGEN:
        return None
    demerits = (LINIENSTRAFE + schlecht) ** 2 + strafe ** 2
    if mit_strich and getrennt:
        demerits += DOPPELTRENNUNG
    fit = _fitness(r)
    if fit_vorher is not None and abs(fit - fit_vorher) > 1:
        demerits += SPRUNG
    return demerits, fit, folge


def _gierig(messung, stellen, arten, breiten) -> list[int] | None:
    """Der Umbruch, den WeasyPrint waehlen wuerde (erste Passung von vorn)."""

    folge, a, ende = [], 0, len(stellen) - 1
    while a < ende:
        breite_max = breiten[min(len(folge), len(breiten) - 1)]
        beste = None
        for b in range(a + 1, ende + 1):
            natur, _ = messung.zeile(stellen[a], stellen[b], arten[b])
            if natur <= breite_max:
                beste = b
            elif arten[b] != "weich":
                break
        if beste is None:
            return None
        folge.append(beste)
        a = beste
    return folge


def _trifft(messung, stellen, arten, folge, zeilen) -> bool:
    """Gibt die Messung den gesetzten Absatz Zeile fuer Zeile wieder - gleiche
    Woerter je Zeile, fast gleiche Breite? Nur dann ist ihr zu trauen."""

    if len(folge) != len(zeilen):
        return False
    a = 0
    for b, (zeile, _, _) in zip(folge, zeilen):
        natur, luecken = messung.zeile(stellen[a], stellen[b], arten[b])
        texte = list(_texte(zeile))
        dehnung = max((getattr(t, "justification_spacing", 0) or 0) for t in texte) if texte else 0
        raeume = sum(t.text.count(" ") + t.text.count("\u00a0") for t in texte)
        echt = sum(t.width for t in texte) - dehnung * raeume
        if raeume != luecken or not -0.5 <= natur - echt <= 1.5:
            return False
        a = b
    return True


def _silbenrest(text, stelle, art) -> bool:
    """Steht nach diesem Umbruch nur noch das Ende eines getrennten Worts da
    ("geoeff-/net.")? Als letzte Zeile eines Absatzes sieht das verloren aus."""

    return art == "weich" and not any(z in " \u00a0\u202f" for z in text[stelle:].rstrip())


def _bester(messung, stellen, arten, breiten, fest=(), ohne_rest=False) -> list[int] | None:
    """Knuth-Plass: die Umbruchfolge mit den wenigsten Demerits. Die ersten
    Zeilen enden, wo fest es vorgibt; ohne_rest: die letzte ist kein Silbenrest."""

    ende = len(stellen) - 1
    # Ab dieser Zeile sind alle gleich breit; davor zaehlt die Zeilennummer mit.
    gleich = len(breiten) - 1
    while gleich > 0 and abs(breiten[gleich - 1] - breiten[-1]) < 0.01:
        gleich -= 1
    gleich = max(gleich, len(fest))
    breitest = max(breiten)
    # Zustand: (Stelle, Fitness, Trennungen in Folge, Zeile bis "gleich") -> (Demerits, Zeilen, Herkunft)
    alle: dict = {(0, None, 0, 0): (0.0, 0, None)}
    aktiv = [(0, None, 0, 0)]
    for b in range(1, ende + 1):
        kandidaten: dict = {}
        for zustand in aktiv:
            a, fit, getrennt, _ = zustand
            dem, zeilen, _ = alle[zustand]
            if zeilen < len(fest) and b != fest[zeilen]:
                continue
            if ohne_rest and b == ende and _silbenrest(messung.text, stellen[a], arten[a]):
                continue
            werte = _zeilenwert(messung, stellen, arten, breiten, a, b, zeilen, fit, getrennt, ende)
            if werte is None:
                continue
            zusatz, fit_neu, getrennt_neu = werte
            schluessel = (b, fit_neu, getrennt_neu, min(zeilen + 1, gleich))
            gesamt = dem + zusatz
            if schluessel not in kandidaten or gesamt < kandidaten[schluessel][0]:
                kandidaten[schluessel] = (gesamt, zeilen + 1, zustand)
        alle.update(kandidaten)
        aktiv.extend(kandidaten)
        if b < ende:
            # Von wo keine Zeile mehr bis zur naechsten Stelle passt, geht es
            # auch spaeter nicht weiter (mit Luft fuer den Trennstrich).
            aktiv = [z for z in aktiv
                     if messung.zeile(stellen[z[0]], stellen[b + 1], arten[b + 1])[0] <= breitest + 20]
    ziel = [(wert[0], s) for s, wert in alle.items() if s[0] == ende]
    if not ziel:
        return None
    _, schluessel = min(ziel, key=lambda x: x[0])
    folge = []
    while schluessel is not None and schluessel[0] != 0:
        folge.append(schluessel[0])
        schluessel = alle[schluessel][2]
    return folge[::-1]


# ------------------------------------------------------------------ Am Dokument

def _absatzzeilen(dokument) -> dict:
    """Je Absatz <p> im Blocksatz: [(Zeile, Inhaltsbreite, Inhalts-x)] in Lesereihenfolge."""

    from weasyprint.formatting_structure import boxes

    absaetze: dict = {}
    for seite in dokument.pages:
        for box in seite._page_box.descendants():
            if not isinstance(box, boxes.BlockBox) or box.element is None or box.element_tag != "p":
                continue
            if box.style["text_align_all"] != "justify":
                continue
            for zeile in box.children:
                if isinstance(zeile, boxes.LineBox):
                    absaetze.setdefault(box.element, []).append((zeile, box.width, box.content_box_x()))
    return absaetze


def mindestbreite_berichtigen() -> None:
    """Neben Initial und Bild gilt als Mindestbreite einer Zeile ihr erstes Wort.

    WeasyPrint fragt vor jeder Zeile neben einem schwebenden Element, wie viel
    Platz sie mindestens braucht. Hat das erste Wort keinen weichen Trennstrich,
    der Text dahinter aber welche, misst es bis zum naechsten Trennstrich statt
    bis zum Wortende. Folgen viele kurze Woerter, gilt die Zeile als zu breit und
    rutscht samt dem Rest des Absatzes unter das Initial."""

    from weasyprint.layout import preferred

    if getattr(preferred.split_first_line, "berichtigt", False):
        return
    urspruenglich = preferred.split_first_line

    def erste_zeile(text, style, context, max_width, *args, **optionen):
        if max_width == 0 and optionen.get("minimum") and style["white_space"] in ("normal", "pre-line"):
            wort, raum, rest = text.partition(" ")
            if wort and raum and rest and WEICH not in wort and WEICH in rest:
                layout, laenge, weiter, *masse = urspruenglich(wort, style, context, max_width, *args, **optionen)
                return (layout, laenge, len(wort.encode()) + 1 if weiter is None else weiter, *masse)
        return urspruenglich(text, style, context, max_width, *args, **optionen)

    erste_zeile.berichtigt = True
    preferred.split_first_line = erste_zeile


def _texte(box):
    """Die TextBoxen einer Zeile ohne die schwebender Elemente (Initial, Bild)."""

    from weasyprint.formatting_structure import boxes

    for kind in getattr(box, "children", ()):
        if kind.is_floated() or kind.is_absolutely_positioned():
            continue
        if isinstance(kind, boxes.TextBox):
            yield kind
        else:
            yield from _texte(kind)


def _stile(zeilen) -> dict:
    stile = {}
    for zeile, _, _ in zeilen:
        for box in _texte(zeile):
            if box.element is not None:
                stile.setdefault(box.element, box.style)
    return stile


def _im_blocksatz(zeile, rechts: float) -> bool:
    """Steht die Zeile im Blocksatz bis an ihren rechten Rand?"""

    if any((getattr(b, "justification_spacing", 0) or 0) > 0.001 for b in _texte(zeile)):
        return True
    return abs(zeile.position_x + zeile.width - rechts) < 0.5


def _neben_schwebendem(zeilen) -> int:
    """Wie viele Zeilen von vorn neben einem Initial oder Bild stehen.

    Diese Zeilen bleiben, wie WeasyPrint sie setzt: Neben schwebenden
    Elementen misst es den Platz mit der Mindestbreite des restlichen Absatzes,
    und die reicht ohne weiche Trennstriche bis zur naechsten gewaehlten
    Trennung - die Zeile rutschte unter das Initial."""

    zahl = 0
    for nr, (zeile, breite, links) in enumerate(zeilen):
        if zeile.position_x > links + 0.5 or (nr < len(zeilen) - 1 and zeile.width < breite - 0.5):
            zahl = nr + 1
    return zahl


def _geometrie(zeilen) -> list[float] | None:
    """Verfuegbare Breite je Zeile, wie der gierige Satz sie vorfand (neben
    Initial oder Bild schmaler) - oder None, wenn sie sich nicht sicher
    ablesen laesst."""

    breiten = []
    for nr, (zeile, breite, links) in enumerate(zeilen):
        rechts = links + breite
        if zeile.position_x < links - 0.01 or zeile.position_x + zeile.width > rechts + 0.5:
            return None
        if nr < len(zeilen) - 1:
            if not _im_blocksatz(zeile, rechts) and abs(zeile.position_x + zeile.width - rechts) > 0.5:
                return None
            verfuegbar = zeile.width
        else:
            verfuegbar = rechts - zeile.position_x       # rechts daneben nichts (sonst greift pruefen)
        if nr == 0:
            texte = list(_texte(zeile))
            if not texte:
                return None
            verfuegbar -= texte[0].position_x - zeile.position_x     # Einzug
        breiten.append(verfuegbar)
    return breiten


def _merken(schluessel: str | None, wert) -> None:
    if not schluessel:
        return
    with _SPERRE:
        _GEDAECHTNIS[schluessel] = wert
        _GEDAECHTNIS.move_to_end(schluessel)
        while len(_GEDAECHTNIS) > _GEDAECHTNIS_GROESSE:
            _GEDAECHTNIS.popitem(last=False)


class Absatzsatz:
    """Der Absatz-Setzer fuer einen Satzlauf (ein geparstes Dokument)."""

    def __init__(self, wurzel, locker: float = UNMOEGLICH):
        """locker: lockerste Zeile (Wortluecke ueber der normalen, in Geviert),
        die der Absatz-Setzer stehen laesst. Was er nur lockerer schafft,
        ueberlaesst er dem Zeilenausgleich."""

        self.wurzel = wurzel
        self.locker = locker
        self.urtext: dict = {}          # Absatz -> [(Element, Feld, alter Text)]

    # --- im Dokument setzen und zuruecknehmen
    def _ziel(self, absatz, text, orte, stellen, wahl, ab=0) -> None:
        """Verbietet den Umbruch an allen Stellen ab ab ausser den gewaehlten."""

        aenderungen: dict = {}
        for i in stellen[1:-1]:
            if i in wahl or i <= ab:
                continue
            element, feld, index, _ = orte[i - 1]
            art = "weg" if text[i - 1] in (WEICH, ZWSP) else "fest" if text[i - 1] == " " else "binder"
            aenderungen.setdefault((element, feld), []).append((index, art))
        sicherung = []
        for (element, feld), liste in aenderungen.items():
            alt = getattr(element, feld) or ""
            sicherung.append((element, feld, alt))
            neu = alt
            for index, art in sorted(liste, reverse=True):
                if art == "weg":                    # weicher Trennstrich, Umbruchhilfe: entfernen
                    neu = neu[:index] + neu[index + 1:]
                elif art == "fest":                 # Wortabstand: geschuetztes Leerzeichen
                    neu = neu[:index] + FEST + neu[index + 1:]
                else:                               # nach Strich oder Zeichen: Wortverbinder
                    neu = neu[:index + 1] + WJ + neu[index + 1:]
            setattr(element, feld, neu)
        self.urtext[absatz] = sicherung

    def _setzen(self, absatz, text, orte, stellen, plan, luecken, ab=0) -> None:
        self._ziel(absatz, text, orte, stellen, {stellen[i] for i in plan[:-1]}, ab)
        absatz.set("data-kp", "1")
        absatz.set("data-kp-n", str(len(plan)))
        absatz.set("data-kp-luecken", ",".join(map(str, luecken)))
        if not absatz.get("data-zl-fertig"):
            # Der Zeilenausgleich laesst den Absatz in Ruhe.
            absatz.set("data-zl-fertig", "1")
            absatz.set("data-kp-zl", "1")

    def _zuruecksetzen(self, absatz) -> None:
        for element, feld, alt in self.urtext.pop(absatz, []):
            setattr(element, feld, alt)
        for name in ("data-kp", "data-kp-n", "data-kp-luecken"):
            absatz.attrib.pop(name, None)
        if absatz.attrib.pop("data-kp-zl", None):
            absatz.attrib.pop("data-zl-fertig", None)
        absatz.set("data-kp-aus", "1")

    # --- Ablauf
    def vorbereiten(self) -> int:
        """Setzt vor dem ersten Satzlauf, was das Gedaechtnis schon weiss."""

        zahl = 0
        for absatz in self.wurzel.iter("p"):
            schluessel = absatz.get("data-zl-key")
            if not schluessel or absatz.get("data-zl-alt") is not None:
                continue
            with _SPERRE:
                gemerkt = _GEDAECHTNIS.get(schluessel, False)
                if gemerkt is not False:
                    _GEDAECHTNIS.move_to_end(schluessel)
            if gemerkt is False:
                continue
            if gemerkt is None:
                absatz.set("data-kp-aus", "1")          # schon gemessen: gierig ist hier gut
                continue
            try:
                text, orte = _logisch(absatz)
            except _Nicht:
                continue
            roh_alt, plan, luecken, ab = gemerkt
            roh = umbruchstellen(text)
            if tuple(roh) != roh_alt:
                continue
            self._setzen(absatz, text, orte, [0, *roh, len(text)], plan, luecken, ab)
            zahl += 1
        return zahl

    def planen(self, dokument) -> int:
        """Sucht fuer jeden noch ungeplanten Blocksatzabsatz den besten Umbruch
        und setzt ihn, wo er deutlich besser ist. Liefert die Zahl der Absaetze."""

        gesetzt = 0
        for absatz, zeilen in _absatzzeilen(dokument).items():
            if (len(zeilen) < 2 or absatz.get("data-kp") or absatz.get("data-kp-aus")
                    or absatz.get("data-zl-stil") is not None or absatz.get("data-zl-alt") is not None):
                continue
            schluessel = absatz.get("data-zl-key")
            try:
                geometrie = _geometrie(zeilen)
                if geometrie is None:
                    raise _Nicht                    # Bild oder Initial daneben
                text, orte = _logisch(absatz)
                if not text:
                    raise _Nicht
                roh = umbruchstellen(text)
                stellen = [0, *roh, len(text)]
                arten = [None, *(_art(text, i) for i in roh), None]
                messung = _Messung(text, orte, _stile(zeilen))
                messung.stellen_setzen(roh, arten[1:-1])
                gierig = _gierig(messung, stellen, arten, geometrie)
                if gierig is None or not _trifft(messung, stellen, arten, gierig, zeilen):
                    raise _Nicht                    # die Messung trifft den Satz nicht: lieber nichts tun
            except _Nicht:
                absatz.set("data-kp-aus", "1")
                continue
            fest = gierig[:_neben_schwebendem(zeilen)]
            bester = _bester(messung, stellen, arten, geometrie, fest)
            besser = False
            if bester is not None and bester != gierig and len(bester) <= len(gierig):
                # Sichtbar besser: insgesamt deutlich, keine Zeile lockerer als
                # die lockerste bisher, hoechstens eine Trennung mehr.
                neu = _bewerten(messung, stellen, arten, geometrie, bester, True)
                alt = _bewerten(messung, stellen, arten, geometrie, gierig, False)
                besser = (neu[0] < VERBESSERUNG * alt[0] and neu[1] <= alt[1] + 0.05 and neu[2] <= alt[2] + 1
                          and neu[1] <= self.locker * messung.schriftgroesse)
            plan = bester if besser else gierig
            if len(plan) > 1 and _silbenrest(text, stellen[plan[-2]], arten[plan[-2]]):
                # Nicht mit einer einzelnen Silbe enden, solange dafuer keine
                # Zeile sichtbar lockerer und der Absatz nicht laenger wird.
                ohne = _bester(messung, stellen, arten, geometrie, fest, ohne_rest=True)
                if ohne is not None and len(ohne) <= len(gierig):
                    neu = _bewerten(messung, stellen, arten, geometrie, ohne, True)
                    alt = _bewerten(messung, stellen, arten, geometrie, gierig, False)
                    # 0,02 Geviert mehr als bisher sieht niemand, eine einzelne Silbe jeder.
                    grenze = max(alt[1] / messung.schriftgroesse + 0.02, REST_LOCKER)
                    if neu[1] <= min(grenze, self.locker) * messung.schriftgroesse and neu[2] <= alt[2] + 1:
                        bester, besser = ohne, True
            if not besser:
                absatz.set("data-kp-aus", "1")
                _merken(schluessel, None)
                continue
            luecken = []
            a = 0
            for b in bester:
                luecken.append(messung.zeile(stellen[a], stellen[b], arten[b])[1])
                a = b
            ab = stellen[fest[-1]] if fest else 0
            self._setzen(absatz, text, orte, stellen, bester, luecken, ab)
            _merken(schluessel, (tuple(roh), tuple(bester), tuple(luecken), ab))
            gesetzt += 1
        return gesetzt

    def pruefen(self, dokument) -> int:
        """Bestaetigt jeden gesetzten Absatz am Satz; setzt zurueck, was nicht
        passt. Liefert die Zahl der zurueckgesetzten Absaetze."""

        if not self.urtext:
            return 0
        zurueck = 0
        alle = _absatzzeilen(dokument)
        for absatz in list(self.urtext):
            zeilen = alle.get(absatz)
            ok = bool(zeilen) and len(zeilen) == int(absatz.get("data-kp-n", "0"))
            if ok:
                geplant = absatz.get("data-kp-luecken", "").split(",")
                for nr, (zeile, breite, x) in enumerate(zeilen):
                    rechts = x + breite
                    texte = list(_texte(zeile))
                    raeume = sum(t.text.count(" ") + t.text.count("\u00a0") for t in texte)
                    if nr >= len(geplant) or str(raeume) != geplant[nr]:
                        ok = False                  # anders umbrochen als geplant
                    elif zeile.position_x + zeile.width > rechts + 0.5 or zeile.position_x < x - 0.5:
                        ok = False                  # zu lang
                    elif nr < len(zeilen) - 1 and not _im_blocksatz(zeile, rechts):
                        ok = False                  # nicht im Blocksatz: laeuft unter ein Bild
            if not ok:
                self._zuruecksetzen(absatz)
                _merken(absatz.get("data-zl-key"), None)
                zurueck += 1
        return zurueck

    def alle_zuruecksetzen(self) -> int:
        zahl = len(self.urtext)
        for absatz in list(self.urtext):
            self._zuruecksetzen(absatz)
            _merken(absatz.get("data-zl-key"), None)
        return zahl

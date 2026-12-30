"""Einlesen: was aus dem Digitalen Zwilling (oder anderswo) kommt.

Drei Wege, in dieser Rangfolge:

1. **Buch-HTML** – die Ausgabe der Phase „Buch“ im Zwilling, im Texte-Editor
   markiert und kopiert. Folge von ``<section data-b="…">``-Bausteinen mit
   Rollen ``data-r`` (k=Kicker, l=Untertitel, b=Bildidee, t=Jahr/Nummer,
   s=Zusatz/Gattung, z=Randjahr, g=Gruppe, e=Eintrag, c=Oberthema im
   Inhalt, q=Quelle eines Zitats) und schlichten Absätzen.
   Beim Einfügen liefert der Browser genau dieses HTML mit, samt der
   Seiten des Texte-Editors (an Seitengrenzen geteilte Absätze werden
   wieder zusammengefügt).
2. **JSON** – die Datensicherung des Zwillings (``app: digitaler-zwilling``):
   roh, als gepackte Sicherung der App oder aus Google Drive (auch in
   Teilen), oder ein einzelnes Werk daraus (``genre``, ``data.plan.kapitel``,
   ``kap``). Uebernommen werden die Projekte aus „Schreiben“ (``werke``).
3. **Text** – Fließtext mit Leerzeilen, optional mit ``#``-Überschriften.
   ``# Titel`` ist der Werktitel, ``## …`` beginnt eine neue Geschichte
   bzw. einen neuen Eintrag (in einer Chronik: ``## 1989 – Titel``).

Ergebnis ist immer ein Werk im Format von ``modell.normalisiere``.
"""

from __future__ import annotations

import base64
import gzip
import json
import re
from html.parser import HTMLParser

from . import modell

# --------------------------------------------------------------- Mini-DOM

_LEER = {"br", "img", "hr", "meta", "link", "input", "wbr", "col", "source"}
# Elemente im Fliesstext: sie gehoeren zum Absatz, in dem sie stehen.
_INLINE = {"span", "a", "b", "strong", "i", "em", "u", "s", "strike", "del", "ins", "small", "big", "sup", "sub",
           "font", "code", "mark", "br", "label", "abbr", "cite", "q", "time", "kbd", "var", "samp", "dfn", "bdi",
           "bdo", "wbr", "img"}
_UNSICHTBAR = {"script", "style", "template", "head", "title", "noscript"}


class Knoten:
    def __init__(self, tag: str, attrs: dict | None = None, eltern=None):
        self.tag = tag
        self.attrs = attrs or {}
        self.kinder: list = []
        self.eltern = eltern

    def r(self) -> str:
        return self.attrs.get("data-r", "")

    def b(self) -> str:
        return self.attrs.get("data-b", "")

    def elemente(self):
        return [k for k in self.kinder if isinstance(k, Knoten)]

    def suche(self, bedingung):
        for kind in self.elemente():
            if bedingung(kind):
                yield kind
            yield from kind.suche(bedingung)

    def erstes(self, bedingung):
        return next(self.suche(bedingung), None)


class _Baumleser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.wurzel = Knoten("#wurzel")
        self.aktuell = self.wurzel
        self.versteckt = 0

    def handle_starttag(self, tag, attrs):
        if tag in _UNSICHTBAR:
            self.versteckt += 1
            return
        knoten = Knoten(tag, {k: (v or "") for k, v in attrs}, self.aktuell)
        self.aktuell.kinder.append(knoten)
        if tag not in _LEER:
            self.aktuell = knoten

    def handle_startendtag(self, tag, attrs):
        if tag not in _UNSICHTBAR:
            self.aktuell.kinder.append(Knoten(tag, {k: (v or "") for k, v in attrs}, self.aktuell))

    def handle_endtag(self, tag):
        if tag in _UNSICHTBAR:
            self.versteckt = max(0, self.versteckt - 1)
            return
        knoten = self.aktuell
        while knoten is not self.wurzel and knoten.tag != tag:
            knoten = knoten.eltern
        if knoten is not self.wurzel:
            self.aktuell = knoten.eltern

    def handle_data(self, data):
        if not self.versteckt:
            self.aktuell.kinder.append(data)


def _baum(html: str) -> Knoten:
    leser = _Baumleser()
    leser.feed(html)
    leser.close()
    _geteilte_absaetze_fuegen(leser.wurzel)
    return leser.wurzel


def _geteilte_absaetze_fuegen(wurzel: Knoten) -> None:
    """Der Texte-Editor des Zwillings bricht auf echte A4-Seiten um und teilt
    dabei einen Absatz an der Seitengrenze in zwei Elemente: das erste traegt
    ``data-split``, die Fortsetzung auf der naechsten Seite ``data-cont``.
    Beim Kopieren kommen beide Haelften an. Hier werden sie wieder ein Absatz,
    so wie der Zwilling sie selbst zusammenfuegt (txJoin): die Knoten
    unveraendert aneinander, ohne Zeichen dazwischen."""

    vorher = None
    for knoten in list(wurzel.suche(lambda k: k.tag in ("p", "blockquote"))):
        if ("data-cont" in knoten.attrs and vorher is not None and "data-split" in vorher.attrs
                and vorher.tag == knoten.tag and knoten.eltern is not None):
            for kind in knoten.kinder:
                if isinstance(kind, Knoten):
                    kind.eltern = vorher
                vorher.kinder.append(kind)
            knoten.eltern.kinder.remove(knoten)
            if "data-split" not in knoten.attrs:
                del vorher.attrs["data-split"]
            continue
        vorher = knoten


# Gattungszeile der Titelseite (data-r="s") -> Werkart. Der Zwilling schreibt
# „Kurzgeschichten“ (Band), „Kurzgeschichte“, „Novelle“ (Tagebuchnovelle);
# die Chronik hat stattdessen die Zeitachse.
def _typ_aus_gattung(gattung: str) -> str | None:
    g = gattung.strip().lower()
    if not g:
        return None
    if "novelle" in g or "tagebuch" in g:
        return "tagebuch"
    if "chronik" in g or "chronologie" in g:
        return "chronik"
    if g.startswith("kurzgeschichten") or "erzählungen" in g or "geschichten" == g:
        return "band"
    if g.startswith("kurzgeschichte") or "erzählung" in g:
        return "kurzgeschichte"
    return None


# Laengerer Text vor dem ersten Kapitel ist keine Vorbemerkung, sondern der
# Anfang des Werks (so liest es auch der Weg ueber den reinen Text).
VORBEMERKUNG_HOECHSTENS = 6000

# Platzhalter, den der Zwilling im Tagebuch als Kicker setzt, wenn ein
# Abschnitt keinen Zeitraum hat. Druckreif setzt ihn selbst.
_ABSCHNITT_PLATZHALTER = re.compile(r"^Abschnitt\s+[IVXLCDM]+$")


def _klartext(knoten) -> str:
    if isinstance(knoten, str):
        return knoten
    if knoten.tag == "br":
        return "\n"
    return "".join(_klartext(k) for k in knoten.kinder)


def _zeile(knoten) -> str:
    return re.sub(r"\s+", " ", _klartext(knoten) if knoten is not None else "").strip()


def _markdown(knoten) -> str:
    """Inline-Inhalt eines Absatzes als Druckreif-Auszeichnung."""

    if isinstance(knoten, str):
        return re.sub(r"[ \t\r\n]+", " ", knoten)
    if knoten.tag == "br":
        return "\n"
    innen = "".join(_markdown(k) for k in knoten.kinder)
    if not innen.strip():
        return innen
    marken = {"b": "\x03\x04", "strong": "\x03\x04", "i": "\x01\x02", "em": "\x01\x02"}.get(knoten.tag)
    if not marken:
        return innen
    kern = innen.strip()
    vorn, hinten = innen[: len(innen) - len(innen.lstrip())], innen[len(innen.rstrip()):]
    return f"{vorn}{marken[0]}{kern}{marken[1]}{hinten}"


def _marken_setzen(text: str) -> str:
    """Hervorhebungen als * und ** - aber nur an Wortgrenzen, denn mitten im
    Wort („Haus*tür*“) liest die Auszeichnung sie nicht; dort bleibt das Wort schlicht."""

    for auf, zu, marke in (("\x03", "\x04", "**"), ("\x01", "\x02", "*")):
        def ersetze(treffer, marke=marke):
            vor, innen, nach = treffer.group(1), treffer.group(2), treffer.group(3)
            if vor or nach or not innen.strip():
                return vor + innen + nach
            return marke + innen + marke
        text = re.sub(f"(\\w?){auf}([^{auf}{zu}]*){zu}(\\w?)", ersetze, text)
    return re.sub("[\x01-\x04]", "", text)


def _absatz(knoten) -> str:
    text = _marken_setzen(_markdown(knoten))
    return "\n".join(z.strip() for z in text.split("\n")).strip()


def _rolle(knoten: Knoten, rolle: str):
    return knoten.erstes(lambda k: k.r() == rolle)


# -------------------------------------------------------- 1. Buch-HTML

def aus_html(html: str, typ_vorgabe: str | None = None) -> dict:
    wurzel = _baum(html)
    werk: dict = {"typ": typ_vorgabe, "teile": [], "eintraege": [], "quelle": "Digitaler Zwilling (Buch-HTML)"}
    hinweise_chronik: dict[str, dict] = {}
    gruppe = ""
    aktuell: dict | None = None   # Teil oder Eintrag, in den Absätze laufen
    vorspann: list[str] = []      # Absätze vor dem ersten Kapitel

    def ziel_text(zeile: str):
        if aktuell is None:
            vorspann.append(zeile)
        else:
            aktuell["text"] = (aktuell["text"] + "\n\n" + zeile) if aktuell["text"] else zeile

    def neuer_teil(**felder) -> dict:
        nonlocal aktuell
        teil = {"titel": "", "untertitel": "", "gruppe": gruppe, "text": "", "bild": None}
        teil.update(felder)
        werk["teile"].append(teil)
        aktuell = teil
        return teil

    def neuer_eintrag(**felder) -> dict:
        nonlocal aktuell
        eintrag = {"datum": "", "zusatz": "", "titel": "", "text": "", "bild": None}
        eintrag.update(felder)
        werk["eintraege"].append(eintrag)
        aktuell = eintrag
        return eintrag

    def gehe(knoten: Knoten):
        lauf: list = []   # Text und Fliesstext-Elemente in Folge: ein Absatz

        def lauf_schliessen():
            if lauf:
                absatz = Knoten("p")
                absatz.kinder = list(lauf)
                lauf.clear()
                text = _absatz(absatz)
                if text:
                    ziel_text(text)

        for kind in knoten.kinder:
            if isinstance(kind, str) or (kind.tag in _INLINE and not kind.b()):
                lauf.append(kind)
                continue
            lauf_schliessen()
            baustein = kind.b()
            if baustein:
                baustein_lesen(kind, baustein)
                continue
            tag = kind.tag
            if tag == "p":
                text = _absatz(kind)
                if text:
                    ziel_text(text)
            elif tag == "h1":
                if not werk.get("titel"):
                    werk["titel"] = _zeile(kind)
                else:
                    ziel_text("# " + _zeile(kind))
            elif tag == "h2":
                if werk.get("typ") == "chronik":
                    datum, titel = _datum_und_titel(_zeile(kind))
                    neuer_eintrag(datum=datum, titel=titel)
                else:
                    neuer_teil(titel=_zeile(kind))
            elif tag in ("h3", "h4", "h5", "h6"):
                if _zeile(kind):
                    ziel_text("### " + _zeile(kind))
            elif tag == "pre":
                for block in re.split(r"\n\s*\n", _klartext(kind)):
                    if block.strip():
                        ziel_text(block.strip("\n"))
            elif tag == "blockquote":
                zeilen = [_absatz(p) for p in kind.elemente()] or [_absatz(kind)]
                ziel_text("\n".join("> " + z for z in zeilen if z))
            elif tag in ("ul", "ol"):
                for nummer, li in enumerate(kind.elemente(), start=1):
                    marke = f"{nummer}." if tag == "ol" else "•"
                    ziel_text(f"{marke} {_absatz(li)}")
            elif tag == "table":
                # Tabellen (Baustein „Tabelle“ im Texte-Editor): je Zeile ein Absatz,
                # damit kein Wort verloren geht. Ein Buch setzt sie als Text.
                for zeile in kind.suche(lambda k: k.tag == "tr"):
                    zellen = [_zeile(z) for z in zeile.elemente() if z.tag in ("td", "th")]
                    if any(zellen):
                        ziel_text(" · ".join(z for z in zellen if z))
            elif tag in ("hr",):
                ziel_text("* * *")
            else:
                gehe(kind)   # Wrapper wie .tx-page, div, body, section, figure
        lauf_schliessen()

    def baustein_lesen(sec: Knoten, art: str):
        nonlocal gruppe
        if art == "chtitel":
            werk["autor"] = _zeile(_rolle(sec, "k"))
            werk["titel"] = _zeile(sec.erstes(lambda k: k.tag in ("h1", "h2")))
            werk["untertitel"] = _zeile(_rolle(sec, "l"))
            bildidee = _zeile(_rolle(sec, "b"))
            if bildidee:
                werk["titelbild"] = {"beschreibung": bildidee}
            gattung = _zeile(_rolle(sec, "s"))
            werk["gattung"] = gattung
            if not werk.get("typ"):
                werk["typ"] = _typ_aus_gattung(gattung) or ("chronik" if _rolle(sec, "g") is not None else None)
        elif art == "chinhalt":
            # Das Inhaltsverzeichnis setzt Druckreif selbst; die Einträge
            # tragen aber bei der Chronik die Jahreszeit.
            for e in sec.suche(lambda k: k.r() == "e"):
                titel = _zeile(e.erstes(lambda k: k.tag == "h3"))
                hinweise_chronik[titel] = {"jahr": _zeile(_rolle(e, "t")), "zusatz": _zeile(_rolle(e, "s"))}
        elif art == "chteil":
            gruppe = _zeile(sec.erstes(lambda k: k.tag in ("h2", "h3")))
        elif art in ("chkapitel", "kapitel"):
            titel = _zeile(sec.erstes(lambda k: k.tag in ("h1", "h2")))
            kicker = _zeile(sec.erstes(lambda k: k.r() == "k" and k.eltern is sec) or _rolle(sec, "k"))
            achse = _rolle(sec, "g")
            typ = werk.get("typ")
            if typ == "chronik" or (achse is not None and typ is None):
                werk["typ"] = "chronik"
                jahr = _zeile(_rolle(achse, "t")) if achse is not None else ""
                hinweis = hinweise_chronik.get(titel, {})
                neuer_eintrag(datum=jahr or hinweis.get("jahr", "") or _jahr_aus(kicker), zusatz=kicker, titel=titel)
                leitsatz = _zeile(_rolle(sec, "l"))
                if leitsatz:
                    # Ein Eintrag hat keinen Untertitel: der Leitsatz des Kapitels eroeffnet den Text.
                    ziel_text(f"*{leitsatz}*")
            elif typ == "tagebuch":
                neuer_teil(titel=titel, untertitel="" if _ABSCHNITT_PLATZHALTER.match(kicker) else kicker)
            else:
                if typ is None:
                    typ = werk["typ"] = "band" if kicker else "kurzgeschichte"
                if kicker and art == "chkapitel" and typ == "band":
                    gruppe = kicker
                neuer_teil(titel=titel, gruppe=gruppe if typ == "band" else "",
                           untertitel=_zeile(_rolle(sec, "l")))
        elif art == "chbild":
            bildidee = _zeile(_rolle(sec, "b")) or _zeile(sec)
            if aktuell is not None and bildidee:
                aktuell["bild"] = {"beschreibung": bildidee, "lage": "oben"}
            elif bildidee and not werk.get("titelbild"):
                werk["titelbild"] = {"beschreibung": bildidee}
        elif art == "zeitleiste":
            werk["typ"] = werk.get("typ") or "chronik"
            for e in sec.suche(lambda k: k.r() == "e"):
                absaetze = [a for a in (_absatz(p) for p in e.elemente() if p.tag == "p" and not p.r()) if a]
                datum, titel = _zeile(_rolle(e, "t")), _zeile(e.erstes(lambda k: k.tag == "h3"))
                if werk["typ"] == "chronik":
                    neuer_eintrag(datum=datum, titel=titel, text="\n\n".join(absaetze))
                else:
                    # Eine Zeitleiste mitten in einer Geschichte bleibt Text an ihrer Stelle.
                    kopf = " – ".join(x for x in (datum, titel) if x)
                    for zeile in ([f"## {kopf}"] if kopf else []) + absaetze:
                        ziel_text(zeile)
        elif art == "linie":
            ziel_text("* * *")
        elif art in ("zitat", "info", "notiz"):
            # Die Quelle eines Zitats (data-r="q") steht als letzte Zeile mit Strich.
            zeilen = [("– " if p.r() == "q" else "") + _absatz(p) for p in sec.elemente() if p.tag == "p" and _absatz(p)]
            if zeilen:
                ziel_text("\n".join("> " + z for z in zeilen))
        elif art == "umbruch":
            return
        else:
            gehe(sec)

    gehe(wurzel)
    if vorspann:
        text = "\n\n".join(vorspann)
        if (werk["teile"] or werk["eintraege"]) and len(text) <= VORBEMERKUNG_HOECHSTENS:
            werk["vorbemerkung"] = text
        elif werk.get("typ") == "chronik" and not werk["teile"]:
            werk["eintraege"].insert(0, {"datum": "", "titel": "", "text": text})
        else:
            werk["teile"].insert(0, {"titel": "", "text": text})
    if not werk.get("typ"):
        werk["typ"] = "band" if len(werk["teile"]) > 1 else "kurzgeschichte"
    if werk["typ"] == "chronik" and werk["teile"]:
        # Kapitel, die vor der ersten Zeitleiste standen, werden Eintraege - nichts geht verloren.
        werk["eintraege"] = modell.als_eintraege(werk["teile"]) + werk["eintraege"]
    if werk["typ"] == "chronik":
        werk["teile"] = []
    if wurzel.erstes(lambda k: k.b() in ("chtitel", "chkapitel", "chteil")) is not None:
        # Ein Buch aus der Phase „Buch“ des Zwillings: dort entsteht es mit Claude.
        # Vorbelegt ist nur das Werkzeug; Art der KI-Nutzung und Urheberrecht
        # waehlt man selbst (die Pruefung erinnert daran).
        werk["ki"] = {"werkzeuge": _WERKZEUG_ZWILLING}
    return modell.normalisiere(werk)


# Aus Word, LibreOffice, Google Docs oder dem Netz eingefuegt: Hier gelten
# dieselben Regeln wie fuer Word-Dateien (gliederung.py).

def bloecke_aus_html(wurzel: Knoten) -> list[dict]:
    """HTML ohne Bausteine des Zwillings als Bloecke, wie word.lies sie liefert.
    ``data-w`` setzt die Oberflaeche aus Words Formatvorlagen („MsoTitle“ -> titel)."""

    bloecke: list[dict] = []

    def absatz(knoten, art="absatz", vorn="") -> None:
        text = _absatz(knoten)
        if not text:
            return
        klar = "\n".join(re.sub(r"[ \t\r]+", " ", z).strip() for z in _klartext(knoten).split("\n") if z.strip()) if art == "h" else text
        if art == "absatz" and re.fullmatch(r"[\s*∗#~•·⁂❦–—_-]{1,20}", text):
            bloecke.append({"art": "szene"})
            return
        kinder = [k for k in knoten.kinder if not isinstance(k, str) or k.strip()]
        fett = bool(kinder) and all(isinstance(k, Knoten) and k.tag in ("b", "strong") for k in kinder)
        bloecke.append({"art": art, "text": klar if art in ("h", "titel", "untertitel") else vorn + text,
                        "klar": vorn + re.sub(r"\*+", "", text), "liste": bool(vorn), "groesse": 20, "fett": fett})

    def gehe(knoten: Knoten) -> None:
        lauf: list = []

        def lauf_schliessen():
            if lauf:
                huelle = Knoten("p")
                huelle.kinder = list(lauf)
                lauf.clear()
                absatz(huelle)

        for kind in knoten.kinder:
            if isinstance(kind, str) or kind.tag in _INLINE:
                lauf.append(kind)
                continue
            lauf_schliessen()
            tag, rolle = kind.tag, kind.attrs.get("data-w", "")
            if re.fullmatch(r"h[1-6]", tag):
                if _zeile(kind):
                    zeilen = [re.sub(r"\s+", " ", z).strip() for z in _klartext(kind).split("\n")]
                    # Ein Umbruch im Quelltext ist keiner in der Ueberschrift, nur <br> zaehlt.
                    text = "\n".join(z for z in zeilen if z) if kind.erstes(lambda k: k.tag == "br") is not None else _zeile(kind)
                    bloecke.append({"art": "h", "stufe": int(tag[1]), "text": text, "nummer": ""})
            elif tag == "p" and rolle in ("titel", "untertitel"):
                if _zeile(kind):
                    bloecke.append({"art": rolle, "text": _zeile(kind)})
            elif tag == "p":
                absatz(kind, rolle if rolle in ("zitat", "beschriftung") else "absatz")
            elif tag == "blockquote":
                for k in [k for k in kind.elemente() if k.tag not in _INLINE] or [kind]:
                    absatz(k, "zitat")
            elif tag in ("ul", "ol"):
                for nummer, li in enumerate((k for k in kind.elemente() if k.tag == "li"), start=1):
                    absatz(li, vorn=f"{nummer}. " if tag == "ol" else "• ")
            elif tag == "table":
                zeilen = []
                for tr in kind.suche(lambda k: k.tag == "tr"):
                    zellen = [_absatz(z).replace("\n", " ") for z in tr.elemente() if z.tag in ("td", "th")]
                    zeilen.append([[{"art": "absatz", "text": z, "klar": re.sub(r"\*+", "", z), "fett": False, "groesse": 20}] if z else []
                                   for z in zellen])
                zeilen = [z for z in zeilen if any(z)]
                if zeilen and max(map(len, zeilen)) == 1:
                    bloecke.extend(b for z in zeilen for b in z[0])
                elif zeilen:
                    bloecke.append({"art": "tabelle", "zeilen": zeilen})
            elif tag == "hr":
                bloecke.append({"art": "szene"})
            elif tag == "pre":
                for block in re.split(r"\n\s*\n", _klartext(kind)):
                    if block.strip():
                        text = block.strip("\n")
                        bloecke.append({"art": "absatz", "text": text, "klar": text, "fett": False, "groesse": 20})
            else:
                gehe(kind)
        lauf_schliessen()

    gehe(wurzel)
    return bloecke


def bloecke_aus_markdown(text: str) -> list[dict]:
    """Markdown als Bloecke - fuer Dateien, in denen „# “ die Kapitel sind."""

    from . import auszeichnung

    ergebnis = []
    for b in auszeichnung.bloecke(re.sub(r"(?m)^#{4,}\s", "### ", text)):
        art = b["art"]
        if art == "titel":
            ergebnis.append({"art": "h", "stufe": b["stufe"], "text": b["text"], "nummer": ""})
        elif art == "bild":
            ergebnis.append({"art": "bild", "datei": b["datei"].rsplit("/", 1)[-1], "alt": b["unterschrift"], "unterschrift": ""})
        elif art == "szene":
            ergebnis.append({"art": "szene"})
        else:
            zeilen = "\n".join(b["zeilen"])
            ergebnis.append({"art": art, "text": zeilen, "klar": re.sub(r"\*+", "", zeilen), "fett": False, "groesse": 20,
                             "liste": bool(re.match(r"(?:[•*+-]|\d+\.)\s", zeilen))})
    return ergebnis


# ------------------------------------------------------------- 2. JSON

_GENRE = {"chronik": "chronik", "kurzgeschichten": "band", "tagebuch": "tagebuch", "kurzgeschichte": "kurzgeschichte"}
_WERKZEUG_ZWILLING = "Claude (Anthropic) im Digitalen Zwilling"


def _absaetze_wie_im_buch(text: str) -> str:
    """Wie das Buch des Zwillings Absaetze bildet (P() in wkBookHtml):
    Leerzeilen trennen Absaetze, einfache Zeilenumbrueche werden zu Leerzeichen."""

    absaetze = re.split(r"\n\s*\n+", str(text or "").replace("\r\n", "\n"))
    return "\n\n".join(a for a in (re.sub(r"\s*\n\s*", " ", x).strip() for x in absaetze) if a)


def _werk_aus_zwilling(dok: dict) -> dict:
    daten = dok.get("data") or {}
    idee = daten.get("idee") or {}
    plan = (daten.get("plan") or {}).get("kapitel") or []
    kap = dok.get("kap") or []
    if isinstance(kap, dict):  # tolerant: {"0": {...}} statt Liste
        kap = [kap.get(str(i)) or kap.get(i) for i in range(len(plan))]
    buch = daten.get("buch") or {}
    themen = {t.get("id"): t.get("titel", "") for t in ((daten.get("welt") or {}).get("themen") or [])}
    # Wie wkG im Zwilling: ohne oder mit unbekannter Gattung gilt die Chronik.
    typ = _GENRE.get(dok.get("genre") or "chronik", "chronik")
    mit_bildern = buch.get("bilder", True) is not False
    werk = {
        "typ": typ,
        "titel": idee.get("titel", ""),
        "untertitel": idee.get("untertitel", ""),
        # Ohne Angabe bleibt der Autor leer; die Pruefung erinnert daran.
        "autor": buch.get("autor") or "",
        "gattung": modell.GATTUNG_VORGABE[typ],
        "quelle": "Digitaler Zwilling (Datensicherung)",
        "angaben": {"kurzbeschreibung": str(idee.get("pitch") or idee.get("praemisse") or "").strip()},
        "ki": {"werkzeuge": _WERKZEUG_ZWILLING},
        "teile": [],
        "eintraege": [],
    }
    if mit_bildern:
        werk["titelbild"] = {"beschreibung": buch.get("cover") or "Titelbild: Bleistiftzeichnung"}
    for nummer, kapitel in enumerate(plan):
        inhalt = kap[nummer] if nummer < len(kap) and isinstance(kap[nummer], dict) else {}
        szenen_text = inhalt.get("sz") or {}
        if inhalt.get("text") and not szenen_text:
            text = _absaetze_wie_im_buch(inhalt["text"])
        else:
            # Wie wkEinheiten: Szenen in der Reihenfolge des Plans; im Tagebuch
            # steht ueber jedem Eintrag seine Datumszeile.
            # Zwischen zwei Szenen steht ein Szenenwechsel (* * *) - im
            # Tagebuch trennt die Datumszeile die Eintraege, und nur ein
            # Eintrag ohne Datum bekommt den Szenenwechsel (wie wkTbBookHtml).
            teile = []
            for szene in kapitel.get("szenen") or []:
                eintrag = szenen_text.get(szene.get("id")) or {}
                if eintrag.get("text"):
                    zeit = str(szene.get("zeit") or "").strip()[:120]
                    if typ == "tagebuch" and zeit:
                        teile.append(f"### {zeit}")
                    elif teile:
                        teile.append("* * *")
                    teile.append(_absaetze_wie_im_buch(eintrag["text"]))
            text = "\n\n".join(teile)
        bildidee = str(kapitel.get("bild") or "").strip()
        bild = {"beschreibung": bildidee} if bildidee and mit_bildern else None
        jahreszeit_jahr = " ".join(x for x in (kapitel.get("jahreszeit", ""), str(kapitel.get("jahr") or "")) if x)
        if typ == "chronik":
            zusatz = " · ".join(x for x in (jahreszeit_jahr, kapitel.get("sprung", "")) if x)
            werk["eintraege"].append({"datum": str(kapitel.get("jahr") or ""), "zusatz": zusatz,
                                      "titel": kapitel.get("titel", ""), "text": text, "bild": bild})
        else:
            werk["teile"].append({
                # Die Kurzgeschichte traegt den Titel des Werks (wkKgNorm).
                "titel": (idee.get("titel") or kapitel.get("titel", "")) if typ == "kurzgeschichte" else kapitel.get("titel", ""),
                # Zeitraum eines Tagebuch-Abschnitts wie wkTbZeitraum.
                "untertitel": (str(kapitel.get("sprung") or "").strip()[:120] or jahreszeit_jahr) if typ == "tagebuch" else "",
                "gruppe": themen.get(kapitel.get("teil"), "") if typ == "band" else "",
                "text": text,
                "bild": bild,
            })
    return modell.normalisiere(werk)


def _sicherung_entpacken(teile: list[dict]) -> dict:
    """Die Sicherungen des Zwillings (bkParse): roh (format 2, daten), als
    Datei der App (typ app-sicherung) oder in Google Drive (typ drive-sicherung),
    dort gegebenenfalls in mehreren Teilen. gz ist Base64 von gzip."""

    if any(isinstance(t, dict) and t.get("typ") in ("drive-sicherung", "app-sicherung") for t in teile):
        art = "gz" if teile[0].get("gz") is not None else "raw"
        von = max(int(t.get("von") or 1) for t in teile)
        nach_teil = {int(t.get("teil") or 1): t for t in teile}
        if len(teile) != von or len(nach_teil) != von:
            raise ValueError(f"Diese Sicherung besteht aus {von} Teilen. Bitte alle Teile zusammen auswählen."
                             if von > 1 else "Bitte nur eine Sicherung auf einmal wählen.")
        stuecke = []
        for i in range(1, von + 1):
            if not isinstance(nach_teil.get(i, {}).get(art), str):
                raise ValueError("Die Sicherung ist unvollständig.")
            stuecke.append(nach_teil[i][art])
        try:
            roh = "".join(stuecke)
            text = gzip.decompress(base64.b64decode(roh)).decode("utf-8") if art == "gz" else roh
            ganz = json.loads(text)
        except (ValueError, OSError, EOFError) as fehler:
            raise ValueError("Die Sicherung ist beschädigt oder unvollständig.") from fehler
    elif len(teile) > 1:
        raise ValueError("Bitte nur eine Datei auswählen – oder alle Teile einer Sicherung aus Drive.")
    else:
        ganz = teile[0]
    if isinstance(ganz, dict) and ganz.get("verschluesselt"):
        raise ValueError("Diese Sicherung ist mit einem Passwort verschlüsselt. Bitte die tägliche Sicherung "
                         "aus Google Drive (Ordner „Sicherung“) nehmen oder das Buch aus „Texte“ kopieren.")
    return ganz


def aus_json(roh: str | list[str]) -> list[dict]:
    stuecke = roh if isinstance(roh, list) else [roh]
    try:
        teile = [json.loads(s) for s in stuecke]
    except ValueError as fehler:
        raise ValueError("Die Datei ist kein gültiges JSON.") from fehler
    if any(isinstance(t, dict) and t.get("app") == "digitaler-zwilling" for t in teile):
        daten = _sicherung_entpacken(teile)
        werke = [w for w in ((daten.get("daten") or {}).get("werke") or [])
                 if isinstance(w, dict) and not w.get("deleted")]
        if not werke:
            raise ValueError("In dieser Sicherung steht kein Projekt aus „Schreiben“.")
        # Neueste zuerst, wie die Projektliste des Zwillings.
        werke.sort(key=lambda w: -(w.get("updated") or 0))
        return [_werk_aus_zwilling(w) for w in werke]
    if len(teile) != 1:
        raise ValueError("Bitte nur eine Datei auswählen – oder alle Teile einer Sicherung aus Drive.")
    daten = teile[0]
    if isinstance(daten, dict) and "genre" in daten:
        return [_werk_aus_zwilling(daten)]
    if isinstance(daten, dict) and ("teile" in daten or "eintraege" in daten):
        daten.pop("id", None)
        return [modell.normalisiere(daten)]   # ein Druckreif-Werk
    raise ValueError("Diese JSON-Datei kennt Druckreif nicht.")


# ------------------------------------------------------------- 3. Text

_JAHR = re.compile(r"(\d{1,2}\.\s*\d{1,2}\.\s*\d{2,4}|\d{1,2}\.\s+[A-Za-zÄÖÜäöü]+\s+\d{3,4}|"
                   r"(?:Frühjahr|Frühling|Sommer|Herbst|Winter|Anfang|Mitte|Ende|um|ca\.)?\s*\d{3,4}(?:\s*v\.\s*Chr\.)?)")


def _jahr_aus(text: str) -> str:
    treffer = re.search(r"\b\d{3,4}\b", text or "")
    return treffer.group(0) if treffer else ""


def _datum_und_titel(zeile: str) -> tuple[str, str]:
    from .gliederung import datum_am_anfang

    datum, rest = datum_am_anfang(zeile)
    if datum:
        return datum, rest
    treffer = _JAHR.match(zeile.strip())
    if not treffer or not treffer.group(0).strip():
        return "", zeile
    datum = treffer.group(0).strip()
    rest = zeile.strip()[treffer.end():].strip(" –—-:·|,")
    return datum, rest.strip()


def aus_text(text: str, typ: str = "kurzgeschichte") -> dict:
    typ = modell.TYP_ALIAS.get(typ, typ)
    werk: dict = {"typ": typ, "teile": [], "eintraege": []}
    zeilen = (text or "").replace("\r\n", "\n").split("\n")
    aktuell: dict | None = None
    puffer: list[str] = []

    def schliessen():
        if aktuell is not None:
            aktuell["text"] = "\n".join(puffer).strip()
        elif "\n".join(puffer).strip():
            ziel = werk["eintraege"] if typ == "chronik" else werk["teile"]
            ziel.append({"titel": "", "text": "\n".join(puffer).strip()})
        puffer.clear()

    for zeile in zeilen:
        if re.match(r"^#\s+\S", zeile) and not werk.get("titel") and aktuell is None and not "".join(puffer).strip():
            werk["titel"] = zeile[1:].strip()
            continue
        if re.match(r"^##\s+\S", zeile):
            schliessen()
            kopf = zeile[2:].strip()
            if typ == "chronik":
                datum, titel = _datum_und_titel(kopf)
                aktuell = {"datum": datum, "titel": titel}
                werk["eintraege"].append(aktuell)
            else:
                aktuell = {"titel": kopf}
                werk["teile"].append(aktuell)
            continue
        puffer.append(zeile)
    schliessen()
    if typ == "kurzgeschichte" and not werk.get("titel") and werk["teile"]:
        erster = werk["teile"][0]
        absaetze = erster["text"].split("\n\n", 1)
        if (len(absaetze) == 2 and len(absaetze[0]) < 120 and "\n" not in absaetze[0]
                and not re.search(r"[.!?…:;,\"“”«»‹›'’)-]$", absaetze[0].strip())):
            werk["titel"] = absaetze[0].strip("# ").strip()
            erster["text"] = absaetze[1].strip()
    # Die Kurzgeschichte traegt den Titel des Werks (wie im Zwilling, wkKgNorm).
    if typ == "kurzgeschichte" and len(werk["teile"]) == 1 and not werk["teile"][0].get("titel"):
        werk["teile"][0]["titel"] = werk.get("titel", "")
    # Ein Bild gleich unter der Ueberschrift ist das Bild des Kapitels oder
    # Eintrags - wie ein Bildplatz aus dem Zwilling; der Text in den eckigen
    # Klammern beschreibt es.
    for teil in werk["teile"] + werk["eintraege"]:
        treffer = _BILD_OBEN.match(teil.get("text") or "")
        if treffer and not teil.get("bild"):
            teil["bild"] = {"datei": treffer.group(2).rsplit("/", 1)[-1], "beschreibung": treffer.group(1).strip()}
            teil["text"] = teil["text"][treffer.end():].strip()
    return modell.normalisiere(werk)


_BILD_OBEN = re.compile(r"\s*!\[([^\]\n]*)\]\(([^)\s]+)\)[ \t]*(?:\n|$)")
_DATUMSZEILE = re.compile(r"(?:(?:mo|di|mi|do|fr|sa|so)[a-z]*,?\s*)?\d{1,2}\.\s*(?:\d{1,2}\.|"
                          r"(?:jan|feb|mär|maer|apr|mai|jun|jul|aug|sep|okt|nov|dez)[a-zä]*)", re.I)
_NUR_NUMMER = re.compile(r"(?:[IVXLC]+|\d+)\.?", re.I)


def _typ_aus_text(text: str) -> str:
    """Erkennt die Werkart an der Schreibweise (wie im Handbuch beschrieben):
    lauter ``## Jahr – Titel`` ist eine Chronik, Datumszeilen ``### 12. März``
    ein Tagebuch, mehrere ``## Titel`` ein Band, sonst eine Kurzgeschichte."""

    zeilen = (text or "").replace("\r\n", "\n").split("\n")
    zweite = [z[2:].strip() for z in zeilen if re.match(r"^##\s+\S", z)]
    dritte = [z[3:].strip() for z in zeilen if re.match(r"^###\s+\S", z)]
    if len(zweite) >= 2 and all(re.search(r"\d{3,4}", _datum_und_titel(k)[0]) for k in zweite):
        return "chronik"
    if (len([k for k in dritte if _DATUMSZEILE.match(k)]) >= 2
            or (len(zweite) >= 2 and all(_DATUMSZEILE.match(k) for k in zweite))):
        return "tagebuch"
    if len(zweite) >= 2 and not all(_NUR_NUMMER.fullmatch(k) for k in zweite):
        return "band"
    return "kurzgeschichte"


def _textmenge(werk: dict) -> int:
    """Wie viel Text im Werk angekommen ist (ohne Leerraum)."""

    felder = [werk.get(k) or "" for k in ("titel", "untertitel", "widmung", "vorbemerkung", "nachwort")]
    for teil in (werk.get("teile") or []) + (werk.get("eintraege") or []):
        felder += [str(teil.get(k) or "") for k in ("titel", "untertitel", "datum", "zusatz", "text")]
    return len(re.sub(r"\s+", "", "".join(felder)))


def erkenne_und_lies(inhalt: str, typ: str | None = None, html: str | None = None,
                     dateien: list[str] | None = None, anhaengen: bool = False) -> list[dict]:
    """Nimmt, was eingefügt oder hochgeladen wurde, und liefert Werke.

    ``anhaengen``: Der Text kommt in ein bestehendes Werk - alles muss in
    Kapiteln stehen, auch was sonst Vorbemerkung oder Nachwort wäre.

    ``dateien``: mehrere JSON-Dateien auf einmal - die Teile einer
    Sicherung, die der Zwilling in Google Drive in Stuecken ablegt."""

    if dateien:
        return aus_json([d.strip() for d in dateien])
    from . import gliederung

    if html and "<" in html:
        wurzel = _baum(html)
        if (wurzel.erstes(lambda k: k.b() != "") is None
                and wurzel.erstes(lambda k: re.fullmatch(r"h[1-6]", k.tag) or k.attrs.get("data-w") == "titel") is not None):
            werk = gliederung.baue({"bloecke": bloecke_aus_html(wurzel)}, typ, anhaengen=anhaengen)[0]
        else:
            werk = aus_html(html, typ)
        roh = (inhalt or "").strip()
        if roh and _textmenge(werk) < 0.25 * len(re.sub(r"\s+", "", roh)):
            return [aus_text(roh, typ or _typ_aus_text(roh))]
        return [werk]
    roh = (inhalt or "").strip()
    if roh.startswith("{"):
        return aus_json(roh)
    if roh.startswith("<") and re.search(r"<(section|p|h[1-3]|div)\b", roh[:2000], re.I):
        return erkenne_und_lies("", typ, html=roh, anhaengen=anhaengen)
    if len(re.findall(r"(?m)^#\s+\S", roh)) >= 2:       # „# “ sind hier die Kapitel, nicht nur der Titel
        return [gliederung.baue({"bloecke": bloecke_aus_markdown(roh)}, typ, anhaengen=anhaengen)[0]]
    return [aus_text(roh, typ or _typ_aus_text(roh))]

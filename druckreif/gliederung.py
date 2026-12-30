"""Aus einem gegliederten Dokument ein Werk machen.

``word.lies`` (oder eingefuegtes HTML, Markdown) liefert eine Folge von
Bloecken. Hier wird daraus ein Druckreif-Werk: Titelseite, Kapitelebene,
Werkart, Vor- und Nachwort. Alles nach festen, nachvollziehbaren Regeln -
geraten wird nur, wo dem Dokument Formatvorlagen fehlen, und das steht dann
im Bericht.

Die Regeln in Kuerze:

* **Titel:** Formatvorlage „Titel“; sonst die einzige oberste Ueberschrift, wenn
  sie am Anfang steht; sonst die erste kurze Zeile vor dem ersten Kapitel;
  sonst der Name der Datei.
* **Kapitel:** die oberste Ebene, die uebrig bleibt. Stehen darunter weitere
  Ueberschriften und dazwischen kein Text („Teil I“ › „Die Schleuse“), sind
  die unteren die Kapitel und die oberen ihr Oberthema. Noch tiefere Ebenen
  werden Zwischentitel.
* **Werkart:** Kapitel mit Jahreszahl ergeben eine Chronik, Tagesdaten ein
  Tagebuch, mehrere Kapitel einen Band, sonst ist es eine Kurzgeschichte.
* **Eigene Seiten:** „Vorwort“, „Nachwort“, „Danksagung“, „Widmung“, „Klappentext“,
  „Impressum“ und „Über die Autorin“ kommen an ihren Platz; ein Inhaltsverzeichnis
  entfaellt, denn Druckreif setzt es selbst.

Nichts geht verloren: Was keinen Platz findet, bleibt im Text oder wird in
``hinweise`` genannt.
"""

from __future__ import annotations

import re

from . import modell
from .word import NOTE_AUF, NOTE_ZU

# ------------------------------------------------------------------ Datumsangaben

_MONAT = (r"(?:Januar|Jänner|Februar|Feber|März|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember"
          r"|(?:Jan|Feb|Mär|Apr|Jun|Jul|Aug|Sept|Sep|Okt|Nov|Dez)\b\.?)")
_WOCHENTAG = r"(?:(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonnabend|Sonntag|(?:Mo|Di|Mi|Do|Fr|Sa|So)\b\.?)(?:,|\s)\s*(?:den\s+|der\s+)?)"
_TAG = r"\d{1,2}\."
_JAHR = r"(?<!\d)\d{3,4}(?!\d)"
_BIS = r"\s*(?:[–—-]|bis|und|/)\s*"
_VORSATZ = (r"(?:(?:um|ca\.|circa|etwa|seit|ab|nach|vor|im\s+Jahre?|im|Anfang|Mitte|Ende|Beginn|Frühjahr|Frühling|Sommer|Herbst"
            r"|Winter|Ostern|Pfingsten|Weihnachten|Silvester|Neujahr)\s+)")
_CHR = r"(?:\s*[vn]\.\s?Chr\.)"

_DATUM = re.compile(
    r"(?P<datum>"
    rf"\d{{4}}-\d{{2}}-\d{{2}}"
    rf"|{_WOCHENTAG}?(?:{_TAG}(?:\s*{_MONAT}(?:\s+{_JAHR})?)?{_BIS})?{_TAG}\s*{_MONAT}(?:\s+{_JAHR})?"
    rf"|{_WOCHENTAG}?{_TAG}\s?\d{{1,2}}\.(?:\s?\d{{4}}(?!\d)|\s?\d{{2}}(?!\d))?"
    rf"|{_VORSATZ}*{_MONAT}\s+{_JAHR}{_BIS}{_MONAT}\s+{_JAHR}"
    rf"|{_VORSATZ}*{_MONAT}(?:{_BIS}{_MONAT})?\s+{_JAHR}"
    rf"|{_VORSATZ}*\d{{1,4}}{_CHR}"
    rf"|{_VORSATZ}*{_JAHR}(?:er(?:\s+Jahre)?|{_BIS}(?:{_VORSATZ})?(?:{_MONAT}\s+)?{_JAHR})?{_CHR}?"
    r")(?P<rest>.*)$", re.I | re.S)
_NUR_TAG = re.compile(rf"^{_WOCHENTAG}?(?:(?:{_TAG}{_BIS})?{_TAG}\s*{_MONAT}|{_TAG}\s?\d{{1,2}}\.)", re.I)
_NUR_WOCHENTAG = re.compile(rf"^{_WOCHENTAG}", re.I)
_TRENNER = " \t\n–—-:·|,;"


def datum_am_anfang(zeile: str) -> tuple[str, str]:
    """„9. November 1989 – Die Mauer“ -> („9. November 1989“, „Die Mauer“);
    ohne Datum am Anfang („“, Zeile). Nach dem Datum muss die Zeile enden, ein
    Trennzeichen folgen oder ein Wort gross beginnen („1984 war …“ ist kein Datum)."""

    zeile = (zeile or "").strip()
    treffer = _DATUM.match(zeile)
    if not treffer:
        return "", zeile
    datum, rest = treffer.group("datum").strip(), treffer.group("rest")
    if re.fullmatch(r"\d{3}", datum) and re.match(r"\s+\w", rest):
        return "", zeile                       # „100 Jahre Einsamkeit“; „800 – Kaiserkrönung“ bleibt ein Jahr
    if rest.strip() and not (rest[0] in _TRENNER.strip() + "\n\t" or re.match(r"\s+(?:[–—\-:·|(]|[„“\"»‚]?[A-ZÄÖÜ0-9])", rest)):
        return "", zeile
    return datum, rest.strip(_TRENNER)


def mit_jahr(datum: str) -> bool:
    return bool(re.search(r"(?<!\d)\d{3,4}(?!\d)|Chr\.", datum))


def tagesgenau(datum: str) -> bool:
    return bool(_NUR_TAG.match(datum) or re.match(r"\d{4}-\d{2}-\d{2}", datum))


# ------------------------------------------------------------------ Worte, an denen man etwas erkennt

_NUR_NUMMER = re.compile(r"(?:[IVXLC]+|\d+)\.?", re.I)
_ZAHLWORT = r"(?:erste[rs]?|zweite[rs]?|dritte[rs]?|vierte[rs]?|fünfte[rs]?|sechste[rs]?|siebte[rs]?|achte[rs]?|neunte[rs]?|zehnte[rs]?)"
_KAPITEL = re.compile(rf"^(?:Kapitel|Kap\.|Chapter)(?:\s*\d+|\s+\w+)\b|^{_ZAHLWORT}\s+Kapitel\b", re.I)
_NUMMERIERT = re.compile(r"^(?:\d+|[IVXLC]+)[.:)]?(?:\s|$)")
_KAPITELZEILE = re.compile(rf"^(?:(?:Kapitel|Teil|Chapter)\s+(?:\d+|[IVXLC]+|eins|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn)\b.{{0,60}}"
                           rf"|{_ZAHLWORT}\s+(?:Kapitel|Teil)\b.{{0,60}}|Prolog|Epilog|Vorwort|Nachwort)$", re.I)
_GATTUNG = re.compile(
    r"^(?:(?:ein|eine|kleine?|kurze?|neue|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|\d+)\s+)*"
    r"(?:(?:historischer|biografischer|autobiografischer|fantastischer|dokumentarischer)\s+)?"
    r"(?:roman|kriminalroman|kinderbuch|jugendbuch|jugendroman|krimi|thriller|märchen|novellen?|tagebuchnovelle|tagebuch|tagebücher|tagebuchroman"
    r"|erzählung(?:en)?|kurzgeschichten?|kurzgeschichtenband|geschichten|kurzprosa|chronik|chronologie|zeittafel|familienchronik|essays?|sachbuch"
    r"|erinnerungen|autobiografie|biografie|reisebericht|bericht|gedichte|prosa|fabeln?)$", re.I)
_WIDMUNG = re.compile(r"^(?:(?:für|meiner|meinem|meinen|unserer|unserem|unseren|dem andenken|in erinnerung|in memoriam|in gedenken|gewidmet|zur erinnerung)\b)", re.I)
_VON = re.compile(r"^(?:[Vv]on|VON|[Bb]y|Autor(?:in)?\s*:|Text\s*:|[Vv]erfasst von|[Gg]eschrieben von)\s+"
                  r"([A-ZÄÖÜ][\w.'’-]*(?:\s+(?:von|van|der|den|de|zu|zur|la|le|di|da|und|&|[A-ZÄÖÜ][\w.'’-]*)){0,6})$")
_KEIN_NAME = {"microsoft office user", "microsoft", "user", "admin", "administrator", "windows-benutzer", "windows user", "author", "autor",
              "autorin", "benutzer", "python-docx", "unknown", "unbekannt", "besitzer", "owner", "hp", "lenovo", "acer", "asus", "dell",
              "medion", "privat", "home", "test", "un-named", "unnamed"}
_LEERE_TITEL = re.compile(r"^(?:microsoft word\b.*|dokument\s*\d*|document\s*\d*|word document|unbenannt.*|untitled.*|titel|title|ohne titel)$", re.I)

# Kapitel mit diesen Ueberschriften haben im Buch ihren eigenen Platz.
_NEBENTEXTE = [
    ("verzeichnis", re.compile(r"^(?:inhalt|inhaltsverzeichnis|inhaltsübersicht|contents)$", re.I)),
    ("vorbemerkung", re.compile(r"^(?:vorwort|vorbemerkung(?:en)?|geleitwort|zum geleit|vorab)\b(?!.*\d)", re.I)),
    ("nachwort", re.compile(r"^(?:nachwort|nachbemerkung(?:en)?|danksagung(?:en)?|dank|schlussbemerkung)\b(?!.*\d)", re.I)),
    ("widmung", re.compile(r"^widmung$", re.I)),
    ("klappentext", re.compile(r"^(?:klappentext|rückseitentext|buchrücken)$", re.I)),
    ("impressum", re.compile(r"^impressum$", re.I)),
    ("vita", re.compile(r"^(?:über (?:den autor|die autorin|die autoren|mich)|zum autor|zur autorin|(?:kurz)?vita|autor(?:in)?|zur person)$", re.I)),
]


def _nebentext(text: str) -> str | None:
    zeile = text.replace("\n", " ").strip(" .:")
    return next((art for art, muster in _NEBENTEXTE if muster.match(zeile) and len(zeile) < 60), None)


def _ohne_noten(text: str) -> str:
    return re.sub(f"{NOTE_AUF}[^{NOTE_ZU}]*{NOTE_ZU}", "", text or "")


def _eine_zeile(text: str) -> str:
    return re.sub(r"\s+", " ", _ohne_noten(text)).strip()


def _anteil(werte) -> float:
    werte = list(werte)
    return sum(1 for w in werte if w) / len(werte) if werte else 0.0


def _anzahl(n: int, eins: str, viele: str) -> str:
    return f"{n} {eins if n == 1 else viele}"


# ------------------------------------------------------------------ Vorbereiten

def _ueberschriften_erraten(bloecke: list[dict]) -> bool:
    """Ein Dokument ohne Formatvorlagen: Kurze Zeilen, die fett, groesser oder
    als „Kapitel 3“ geschrieben sind, gelten als Ueberschriften - je groesser,
    desto hoeher. Sind es zu viele, war das Fette nur Schmuck."""

    absaetze = [b for b in bloecke if b["art"] == "absatz"]
    menge: dict[int, int] = {}
    for b in absaetze:
        menge[b["groesse"]] = menge.get(b["groesse"], 0) + len(b["klar"])
    if not menge:
        return False
    grund = max(menge, key=menge.get)
    funde = []
    for b in absaetze:
        zeile = b["klar"].strip()
        if b.get("liste") or not 1 <= len(zeile) <= 90 or zeile.count("\n") > 1 or not re.search(r"\w", zeile):
            continue
        if _VON.match(zeile) or _GATTUNG.match(zeile) or _WIDMUNG.match(zeile):
            continue                                   # gehoert auf die Titelseite
        tag = _NUR_TAG.match(zeile) and tagesgenau(datum_am_anfang(zeile)[0]) and not datum_am_anfang(zeile)[1]
        auffaellig = b["fett"] or b["groesse"] >= grund + 4
        if tag or _KAPITELZEILE.match(zeile) or (auffaellig and not re.search(r"[.,;:]$", zeile)):
            funde.append((b, (b["groesse"] if b["groesse"] >= grund + 2 else grund, b["fett"])))
    lang = [b for b in absaetze if len(b["klar"]) > 90]
    if not funde or (len(funde) > 0.6 * len(absaetze) and len(lang) < len(funde)):
        return False
    formen = sorted({form for _, form in funde}, reverse=True)
    for b, form in funde:
        klar = b["klar"]
        b.clear()
        b.update({"art": "h", "stufe": min(9, formen.index(form) + 1), "text": klar, "nummer": ""})
    return True


def _leerzeilen_deuten(bloecke: list[dict]) -> int:
    """Eine einzelne Leerzeile zwischen zwei Absaetzen ist in einem Manuskript ein
    Szenenwechsel - aber nur, wo sie die Ausnahme ist. Wer jeden Absatz mit
    einer Leerzeile trennt, meint damit nichts."""

    if any(b["art"] == "szene" for b in bloecke):
        return 0                                  # hier gibt es eigene Zeichen dafuer
    anfang = next((i for i, b in enumerate(bloecke) if b["art"] == "absatz" and len(b["klar"]) > 80), len(bloecke))
    uebergaenge, luecken = 0, []
    vorher, leer = None, []
    for i, b in enumerate(bloecke[anfang:], start=anfang):
        if b["art"] == "leer":
            leer.append(i)
            continue
        if vorher == b["art"] == "absatz":
            uebergaenge += 1
            if leer:
                luecken.append(leer[0])
        vorher, leer = b["art"], []
    if not luecken or uebergaenge < 12 or len(luecken) > 0.12 * uebergaenge:
        return 0
    for i in luecken:
        bloecke[i]["art"] = "szene"
    return len(luecken)


def _beschriftungen(bloecke: list[dict]) -> list[dict]:
    """Bild und Unterschrift gehoeren zusammen: Die Beschriftung steht gleich
    nach dem Bild, seltener davor. Eine ohne Bild bleibt ein Absatz."""

    ergebnis: list[dict] = []
    offen = None            # eine Beschriftung, die auf ihr Bild wartet
    for b in bloecke:
        if b["art"] == "beschriftung":
            # Bei einem frei stehenden Bild liegt zwischen beiden noch der Absatz, an dem es haengt.
            bild = next((x for x in reversed(ergebnis[-2:]) if x["art"] == "bild" and not x.get("unterschrift")), None)
            if bild is not None:
                bild["unterschrift"] = b["text"]
                continue
            if offen is not None:
                ergebnis.append({**offen, "art": "absatz"})
            offen = b
            continue
        if offen is not None:
            if b["art"] == "bild":
                b["unterschrift"] = offen["text"]
            else:
                ergebnis.append({**offen, "art": "absatz"})
            offen = None
        ergebnis.append(b)
    if offen is not None:
        ergebnis.append({**offen, "art": "absatz"})
    return ergebnis


# ------------------------------------------------------------------ Text zusammensetzen

class _Text:
    """Setzt Bloecke zu Druckreif-Text zusammen und nummeriert Fussnoten je Kapitel."""

    def __init__(self, noten: dict[str, str]):
        self.noten = noten
        self.verwendet: set[str] = set()

    def tabelle(self, zeilen: list) -> list[str]:
        ergebnis = []
        for zeile in zeilen:
            zellen = [" ".join(b["text"].replace("\n", " ") for b in zelle if b.get("text")) for zelle in zeile]
            if any(zellen):
                ergebnis.append(" · ".join(z for z in zellen if z))
            for zelle in zeile:
                ergebnis += [self.bild(b) for b in zelle if b["art"] == "bild"]
        return ergebnis

    @staticmethod
    def bild(b: dict) -> str:
        unterschrift = _eine_zeile(b.get("unterschrift", "")).replace("[", "(").replace("]", ")")
        return f"![{unterschrift}]({b['datei']})"

    def setze(self, bloecke: list[dict], kopf: str = "") -> str:
        teile: list[str] = []
        zitat = False
        for b in bloecke:
            art, stuecke = b["art"], []
            if art == "zitat":
                zeilen = "\n".join("> " + z for z in b["text"].split("\n"))
                if zitat:
                    teile[-1] += "\n" + zeilen
                    continue
                stuecke = [zeilen]
            elif art == "zwischentitel":
                while teile and teile[-1] == "* * *":
                    teile.pop()
                stuecke = [f"{b['zeichen']} {_ohne_umbruch(b['text'])}"]
            elif art == "szene":
                stuecke = ["* * *"] if teile and teile[-1] != "* * *" and not teile[-1].startswith("#") else []
            elif art == "bild":
                stuecke = [self.bild(b)]
            elif art == "tabelle":
                stuecke = self.tabelle(b["zeilen"])
            elif b.get("text"):
                stuecke = [b["text"]]
            teile += stuecke
            zitat = art == "zitat"
        while teile and teile[-1] == "* * *":
            teile.pop()
        return self._fussnoten("\n\n".join(teile), kopf)

    def _fussnoten(self, text: str, kopf: str) -> str:
        """Marken werden zu hochgestellten Ziffern, der Wortlaut folgt am Ende des Kapitels."""

        from .word import HOCHGESTELLT
        anhang, nummern = [], {}

        def marke(treffer):
            kennung = treffer.group(1)
            if kennung not in self.noten:
                return ""
            if kennung not in nummern:
                nummern[kennung] = str(len(nummern) + 1)
                anhang.append(f"{nummern[kennung].translate(HOCHGESTELLT)} {self.noten[kennung]}")
            return nummern[kennung].translate(HOCHGESTELLT)

        muster = re.compile(f"{NOTE_AUF}([^{NOTE_ZU}]*){NOTE_ZU}")
        zum_titel = [self.noten[k] for k in muster.findall(kopf) if k in self.noten]
        text = muster.sub(marke, text)
        self.verwendet.update(nummern, muster.findall(kopf))
        anhang = [f"Zum Titel: {n}" for n in zum_titel] + anhang
        return "\n\n".join([text, "## Anmerkungen", *anhang]).strip() if anhang else text


def _ohne_umbruch(text: str) -> str:
    return re.sub(r"\s*\n\s*", " – ", text).strip()


# ------------------------------------------------------------------ Werk bauen

class _Bau:
    def __init__(self, dok: dict, typ: str | None, ebene: int | None, dateiname: str, anhaengen: bool):
        self.tabellen = 0
        self.tafel_rest: list[dict] = []
        self.typ_wunsch = modell.TYP_ALIAS.get(typ, typ) if typ else None
        if self.typ_wunsch not in modell.TYPEN:
            self.typ_wunsch = None
        self.ebene, self.dateiname, self.anhaengen = ebene, dateiname, anhaengen
        self.angaben = dok.get("angaben") or {}
        self.gezaehlt = dok.get("gezaehlt") or {}
        self.text = _Text(dok.get("noten") or {})
        self.werk: dict = {"teile": [], "eintraege": [], "bilder": {}, "angaben": {}}
        self.hinweise: list[str] = []
        self.titel = self.untertitel = self.autor = self.gattung = ""
        self.widmung: list[str] = []
        bloecke = [dict(b) for b in dok["bloecke"]]
        self._titelvorlagen(bloecke)
        self.erraten = not any(b["art"] == "h" for b in bloecke) and _ueberschriften_erraten(bloecke)
        self.leerzeilen = _leerzeilen_deuten(bloecke)
        bloecke = _beschriftungen([b for b in bloecke if b["art"] not in ("leer", "seite")])
        self.tabellen = sum(b["art"] == "tabelle" for b in bloecke)
        for b in self._alle(bloecke):
            if b["art"] == "bild" and b.get("alt"):
                self.werk["bilder"][b["datei"]] = {"alttext": b["alt"]}
        self.kopf, self.teile = self._zerlegen(bloecke)

    @staticmethod
    def _alle(bloecke):
        for b in bloecke:
            yield b
            if b["art"] == "tabelle":
                for zeile in b["zeilen"]:
                    for zelle in zeile:
                        yield from zelle

    @staticmethod
    def _titelvorlagen(bloecke: list[dict]) -> None:
        """„Titel“ steht einmal, vor dem ersten Kapitel. Wer die Vorlage oefter
        benutzt, hat damit seine Kapitel gestaltet: Dann ist sie die oberste Ebene."""

        stellen = [i for i, b in enumerate(bloecke) if b["art"] == "titel" and b["text"]]
        gruppen = sum(1 for n, i in enumerate(stellen)
                      if n == 0 or any(b["art"] not in ("leer", "titel") for b in bloecke[stellen[n - 1] + 1:i]))
        davor = any(b["art"] == "h" for b in bloecke[:stellen[0]]) if stellen else False
        if gruppen > 1 or davor:
            for i in stellen:
                bloecke[i].update({"art": "h", "stufe": 0, "nummer": ""})

    @staticmethod
    def _zerlegen(bloecke) -> tuple[list[dict], list[dict]]:
        kopf, teile = [], []
        for b in bloecke:
            if b["art"] == "h":
                text = b["text"]
                if b.get("nummer"):
                    text = f"{b['nummer'].rstrip('.:) ')}\n{text}"
                teile.append({"stufe": b["stufe"], "text": text, "untertitel": "", "bloecke": []})
            elif b["art"] == "untertitel" and teile and not teile[-1]["bloecke"]:
                teile[-1]["untertitel"] = _eine_zeile(b["text"])
            elif teile:
                teile[-1]["bloecke"].append(b if b["art"] not in ("untertitel", "titel") else {**b, "art": "zwischentitel", "zeichen": "##"})
            else:
                kopf.append(b)
        return kopf, teile

    # -------------------------------------------------------- Titelseite

    def _hat_text(self, teil: dict) -> bool:
        return any(b["art"] in ("absatz", "zitat", "tabelle") for b in teil["bloecke"])

    @staticmethod
    def _nur_titelzeilen(teil: dict) -> bool:
        """Steht unter der Ueberschrift hoechstens, was auf eine Titelseite gehoert?"""
        zeilen = [b.get("klar", "") for b in teil["bloecke"] if b["art"] != "bild"]
        return len(zeilen) <= 5 and all(0 < len(z) < 120 and not re.search(r"[.!?…“\"»]$", z.strip()) for z in zeilen)

    def _titel_suchen(self) -> None:
        vorlage = [b for b in self.kopf if b["art"] == "titel"]
        if vorlage:
            self.titel = _eine_zeile(" ".join(b["text"] for b in vorlage))
            stelle = self.kopf.index(vorlage[0])
            davor = [b for b in self.kopf[:stelle] if b["art"] == "absatz"]
            if len(davor) == 1 and len(davor[0]["klar"]) < 80 and not self._zeile_deuten(davor[0]["klar"]):
                self.autor = _eine_zeile(davor[0]["klar"])        # ueber dem Titel steht der Name
                self.kopf.remove(davor[0])
            self.kopf = [b for b in self.kopf if b["art"] != "titel"]
        elif self.teile and not self.anhaengen:
            self._titel_aus_ueberschrift()
        for b in [b for b in self.kopf if b["art"] == "untertitel"]:
            if self.untertitel:
                b["art"], b["klar"] = "absatz", b["text"]
                continue
            self.kopf.remove(b)
            zeile = _eine_zeile(b["text"])
            if not self._zeile_deuten(zeile):
                self.untertitel = zeile

    def _titel_aus_ueberschrift(self) -> None:
        erster = self.teile[0]
        oben = min(t["stufe"] for t in self.teile)
        gleiche = [t for t in self.teile if t["stufe"] == oben]
        if erster["stufe"] != oben or _nebentext(erster["text"]) or (self.ebene is not None and self.ebene <= oben):
            return
        normale = [t for t in self.teile if not _nebentext(t["text"])]
        allein = len([t for t in gleiche if not _nebentext(t["text"])]) == 1
        # Titel und Kapitel in derselben Vorlage: Unter dem Titel steht noch nichts.
        leer_davor = (len(normale) >= 3 and not mit_jahr(datum_am_anfang(erster["text"])[0]) and self.teile[1]["stufe"] == oben
                      and self._nur_titelzeilen(erster)
                      and all(self._hat_text(t) for t in normale[1:] if t["stufe"] == oben) and not _KAPITEL.match(erster["text"]))
        if not (allein or leer_davor):
            return
        if allein and len(normale) == 1 and _KAPITEL.match(erster["text"]):
            return
        self.titel = _eine_zeile(erster["text"].split("\n")[0])
        rest = _eine_zeile(" ".join(erster["text"].split("\n")[1:]))
        self.untertitel = erster["untertitel"] or rest
        self.teile.pop(0)
        self.kopf += erster["bloecke"]

    def _zeile_deuten(self, zeile: str) -> bool:
        """Autor, Gattung oder Widmung auf der Titelseite? Dann ist die Zeile verbraucht."""

        zeile = _eine_zeile(zeile)
        if not zeile or len(zeile) > 200:
            return False
        meta = self.angaben.get("autor", "")
        von = _VON.match(zeile)
        if meta and zeile.lower() == meta.lower() or von and not self.autor and not re.search(r"[.!?]$", zeile):
            self.autor = von.group(1).strip() if von else zeile
        elif not self.autor and (doppelt := re.match(r"(.{4,40}?)\s+(von\s+.*)$", zeile)) and _GATTUNG.match(doppelt[1]) and _VON.match(doppelt[2]):
            self.gattung, self.autor = doppelt[1], _VON.match(doppelt[2])[1].strip()      # „Ein Roman von …“
        elif _GATTUNG.match(zeile) and not self.gattung:
            self.gattung = zeile
        elif _WIDMUNG.match(zeile) and len(zeile.split()) <= (12 if self.teile else 5) and not self.widmung:
            self.widmung.append(zeile)
        else:
            return False
        return True

    def _titelseite(self) -> None:
        """Was vor dem ersten Kapitel steht: Titelseite, Titelbild, Vorbemerkung -
        oder, wenn es keine Kapitel gibt, der Anfang der Geschichte."""

        geschichte = not self.teile
        erste_zeile = next((b for b in self.kopf if b["art"] == "absatz"), None)
        if not self.titel and erste_zeile is not None and not self.anhaengen:
            zeile = erste_zeile["klar"].strip()
            if (len(zeile) < 120 and "\n" not in zeile and not re.search(r"[.!?…:;,\"“”«»‹›'’)-]$", zeile)
                    and not erste_zeile.get("liste") and not datum_am_anfang(zeile)[0]
                    and sum(b["art"] == "absatz" for b in self.kopf) + len(self.teile) > 1
                    and not (_VON.match(zeile) or _GATTUNG.match(zeile) or _WIDMUNG.match(zeile))):
                self.titel = _eine_zeile(zeile)
                self.kopf.remove(erste_zeile)
        rest = []
        for b in self.kopf:
            if b["art"] == "bild" and not self.anhaengen and "titelbild" not in self.werk and not any(x["art"] != "bild" for x in rest):
                self.werk["titelbild"] = {"datei": b["datei"], "beschreibung": b.get("alt", ""),
                                          "unterschrift": _eine_zeile(b.get("unterschrift", ""))}
                continue
            kurz = b["art"] in ("absatz", "zitat") and len(b["klar"]) < 200 and not any(x["art"] == "absatz" for x in rest)
            if kurz and not self.anhaengen and self._zeile_deuten(b["klar"]):
                continue
            if (kurz and not geschichte and b["art"] == "absatz" and self.titel and not self.untertitel and not rest
                    and len(b["klar"]) < 120 and not re.search(r"[.;,:]$", b["klar"].strip())):
                self.untertitel = _eine_zeile(b["klar"])
                continue
            rest.append(b)
        self.kopf = rest
        if not self.titel and not self.anhaengen:
            meta = self.angaben.get("titel", "")
            datei = re.sub(r"\.\w{1,5}$", "", self.dateiname)
            datei = re.sub(r"[_\s]+", " ", datei).strip()
            self.titel = meta if meta and not _LEERE_TITEL.match(meta) else datei if not _LEERE_TITEL.match(datei) else ""
        if not self.autor:
            meta = self.angaben.get("autor", "")
            if meta and meta.lower() not in _KEIN_NAME and " " in meta and "@" not in meta and not re.search(r"\d", meta):
                self.autor = meta

    # -------------------------------------------------------- Kapitel

    def _nebentexte(self) -> None:
        """Vorwort, Nachwort, Widmung usw. aus der Kapitelfolge nehmen."""

        if not self.teile or self.anhaengen:
            return
        oben = min(t["stufe"] for t in self.teile)
        normale = [i for i, t in enumerate(self.teile) if not _nebentext(t["text"])]
        erstes, letztes = (normale[0], normale[-1]) if normale else (len(self.teile), -1)
        bleiben, i = [], 0
        while i < len(self.teile):
            t = self.teile[i]
            art = _nebentext(t["text"])
            ende = i + 1
            while ende < len(self.teile) and self.teile[ende]["stufe"] > t["stufe"]:
                ende += 1
            am_platz = {"vorbemerkung": i < erstes, "nachwort": i > letztes}.get(art, True)
            if not art or not am_platz or t["stufe"] > oben + 1:
                bleiben.append(t)
                i += 1
                continue
            unter = [(x, "##" if x["stufe"] == t["stufe"] + 1 else "###") for x in self.teile[i + 1:ende]]
            self._nebentext_ablegen(art, t, unter)
            i = ende
        self.teile = bleiben

    def _nebentext_ablegen(self, art: str, teil: dict, unter: list) -> None:
        if art == "verzeichnis":
            self.gezaehlt["verzeichnis"] = self.gezaehlt.get("verzeichnis", 0) + 1
            return
        bloecke = list(teil["bloecke"])
        for x, zeichen in unter:
            bloecke += [{"art": "zwischentitel", "zeichen": zeichen, "text": x["text"]}, *x["bloecke"]]
        text = self.text.setze(bloecke, teil["text"])
        name = _eine_zeile(teil["text"])
        if not text:
            return
        if art == "widmung":
            self.widmung.append(text)
        elif art == "vita":
            self.werk["angaben"]["vita"] = text
        elif art in ("klappentext", "impressum"):
            self.werk[art] = "\n\n".join(x for x in (self.werk.get(art), text) if x)
        else:
            # Die Ueberschrift des Autors gilt: „# Vorwort“ in der ersten Zeile statt „Vorbemerkung“.
            vorhanden = self.werk.get(art)
            standard = {"vorbemerkung": "Vorbemerkung", "nachwort": "Nachwort"}[art]
            if vorhanden:
                self.werk[art] = f"{vorhanden}\n\n## {name}\n\n{text}"
            else:
                self.werk[art] = text if name == standard else f"# {name}\n\n{text}"

    def _ordnen(self) -> tuple[list[dict], list[int]]:
        """Kapitel mit Oberthema und Unterkapiteln; dazu die Ebenen im Dokument."""

        ebenen = sorted({t["stufe"] for t in self.teile})
        if not ebenen:
            return [], []
        if self.ebene in ebenen:
            kapitel_ebene = self.ebene
        else:
            kapitel_ebene = self._kapitel_ebene(ebenen)
        kapitel: list[dict] = []
        oberthema = ""
        for t in self.teile:
            if t["stufe"] < kapitel_ebene:
                oberthema = _ohne_umbruch(_ohne_noten(t["text"]))
                # Text unter dem Oberthema, vor dem ersten Kapitel: ein eigenes Kapitel, sonst ginge er verloren.
                if t["bloecke"] or not self._hat_kinder(t, kapitel_ebene):
                    kapitel.append({**t, "gruppe": oberthema, "unter": [], "ist_gruppe": True})
            elif t["stufe"] == kapitel_ebene:
                kapitel.append({**t, "gruppe": oberthema, "unter": []})
            elif kapitel:
                kapitel[-1]["unter"].append(t)
            else:
                kapitel.append({**t, "gruppe": oberthema, "unter": []})
        self.kapitel_ebene = kapitel_ebene
        return kapitel, ebenen

    def _hat_kinder(self, teil: dict, ebene: int) -> bool:
        i = self.teile.index(teil)
        return i + 1 < len(self.teile) and teil["stufe"] < self.teile[i + 1]["stufe"] <= ebene

    def _kapitel_ebene(self, ebenen: list[int]) -> int:
        oben = ebenen[0]
        if len(ebenen) == 1:
            return oben
        eltern, unter, gerade = [], {}, None
        for t in self.teile:
            if t["stufe"] == oben:
                gerade = t
                eltern.append(t)
                unter[id(t)] = []
            elif gerade is not None:
                unter[id(gerade)].append(t)
        if not eltern:
            return oben
        mit = [t for t in eltern if unter[id(t)]]
        kinder = [k for t in mit for k in unter[id(t)]]
        # Tagebuch: Abschnitt › Datum. Die Daten sind Eintraege, der Abschnitt ist das Kapitel.
        if _anteil(tagesgenau(datum_am_anfang(k["text"])[0]) and not mit_jahr(datum_am_anfang(t["text"])[0])
                   for t in mit for k in unter[id(t)]) >= 0.6 and self.typ_wunsch != "chronik":
            return oben
        if _anteil(_KAPITEL.match(_eine_zeile(t["text"])) for t in eltern) >= 0.5:
            return oben                                # „Kapitel 3“ ist selbst das Kapitel
        if _anteil(re.match(r"\d+\.\d", _eine_zeile(k["text"])) for k in kinder) >= 0.5:
            return oben                                # 1.1, 1.2 ... sind Abschnitte eines Kapitels
        if len(mit) * 2 < len(eltern):
            return oben
        ohne_text = [t for t in mit if not self._hat_text(t)]
        return ebenen[1] if len(ohne_text) * 2 >= len(mit) else oben

    def _zusammenziehen(self) -> None:
        """„Kapitel 1“ und gleich darunter „Der Aufbruch“ sind eine Ueberschrift
        in zwei Zeilen, kein Oberthema mit einem einzigen Kapitel."""

        if self.ebene is not None:
            return
        def zaehlung(teil):
            name = _eine_zeile(teil["text"])
            return bool(_KAPITEL.match(name) or _NUR_NUMMER.fullmatch(name) and not mit_jahr(name))

        nur_zahl = [i for i, t in enumerate(self.teile) if zaehlung(t)]
        paare = []
        for i in nur_zahl:
            a, b = self.teile[i], self.teile[i + 1] if i + 1 < len(self.teile) else None
            if b is None or a["bloecke"] or a["untertitel"] or b["stufe"] < a["stufe"] or zaehlung(b):
                continue
            ende = next((j for j in range(i + 1, len(self.teile)) if self.teile[j]["stufe"] <= a["stufe"]), len(self.teile))
            if b["stufe"] == a["stufe"] or sum(t["stufe"] == b["stufe"] for t in self.teile[i + 1:ende]) == 1:
                paare.append((a, b))
        if len(paare) < 2 or len(paare) < 0.8 * len(nur_zahl):
            return
        weg = set()
        for a, b in paare:
            if id(a) in weg:
                continue
            a.update({"text": f"{a['text']}\n{b['text']}", "bloecke": b["bloecke"], "untertitel": b["untertitel"]})
            weg.add(id(b))
        self.teile = [t for t in self.teile if id(t) not in weg]

    # -------------------------------------------------------- Werkart

    def _werkart(self, kapitel: list[dict]) -> str:
        if self.typ_wunsch:
            return self.typ_wunsch
        texte = [_eine_zeile(k["text"]) for k in kapitel if not k.get("ist_gruppe")]
        daten = [datum_am_anfang(t) for t in texte]
        worte = " ".join((self.gattung, self.titel, self.untertitel)).lower()
        jahre, tage = _anteil(mit_jahr(d) for d, _ in daten), _anteil(tagesgenau(d) for d, _ in daten)
        gruppen = list(dict.fromkeys(k["gruppe"] for k in kapitel if k["gruppe"]))
        unter = [_eine_zeile(u["text"]) for k in kapitel for u in k["unter"]]
        unter_tage = [u for u in unter if tagesgenau(datum_am_anfang(u)[0])]
        if len(texte) >= 2 and tage >= 0.8:
            betitelt = _anteil(rest for _, rest in daten) >= 0.5
            wochentage = _anteil(_NUR_WOCHENTAG.match(t) for t in texte) >= 0.5
            chronik = jahre >= 0.8 and betitelt and not wochentage and "tagebuch" not in worte
            return "chronik" if chronik or re.search(r"chroni|chronolog|zeittafel", worte) else "tagebuch"
        if len(unter_tage) >= 2 and len(unter_tage) >= 0.6 * len(unter):
            return "tagebuch"
        if len(texte) >= 2 and (jahre >= 0.8 or (jahre >= 0.5 and re.search(r"chroni|chronolog|zeittafel", worte))):
            return "chronik"
        if (len(texte) >= 2 and re.search(r"chroni|chronolog|zeittafel", worte)
                and _anteil(re.search(r"(?<!\d)\d{4}(?!\d)", t) for t in texte) >= 0.8):
            return "chronik"                             # „Der Bahnhof (1903)“
        if len(gruppen) >= 2 and _anteil(mit_jahr(datum_am_anfang(g)[0]) for g in gruppen) >= 0.8:
            return "chronik"
        if not texte:
            return "chronik" if self._zeittafel() else "kurzgeschichte"
        if len(texte) == 1 or all(_NUR_NUMMER.fullmatch(t) for t in texte):
            return "kurzgeschichte"
        if re.fullmatch(r"(?:eine\s+)?(?:kurzgeschichte|erzählung)", self.gattung.strip(), re.I):
            return "kurzgeschichte"
        return "band"

    def _zeittafel(self) -> list[dict]:
        """Eine Zeittafel ohne Ueberschriften: eine Tabelle mit Daten in der ersten
        Spalte oder Absaetze der Form „1989: Die Mauer faellt.“"""

        eintraege, sonst, vorweg = [], [], []
        for b in self.kopf:
            if b["art"] == "tabelle":
                for nummer, zeile in enumerate(b["zeilen"]):
                    zellen = [[x for x in zelle if x.get("text")] for zelle in zeile]
                    bilder = [x for zelle in zeile for x in zelle if x["art"] == "bild"]
                    kopf = _eine_zeile(" ".join(x["klar"] for x in zellen[0] if x.get("klar"))) if zellen and zellen[0] else ""
                    datum, rest = datum_am_anfang(kopf)
                    if not datum or rest:
                        if nummer == 0 and all(len(" ".join(x["klar"] for x in z if x.get("klar"))) < 40 for z in zellen):
                            continue                                    # Kopfzeile: „Jahr | Ereignis“
                        sonst.append(zeile)
                        (eintraege[-1]["bloecke"] if eintraege else vorweg).append({"art": "tabelle", "zeilen": [zeile]})
                        continue
                    inhalt = [z for z in zellen[1:] if z]
                    titel = ""
                    if inhalt and len(inhalt[0]) == 1 and len(inhalt) > 1 and len(inhalt[0][0].get("klar", "")) < 120:
                        titel = _eine_zeile(inhalt.pop(0)[0]["klar"])       # Datum | Titel | Text
                    elif inhalt and len(inhalt[0]) > 1 and len(inhalt[0][0].get("klar", "")) < 90 and inhalt[0][0].get("fett"):
                        titel = _eine_zeile(inhalt[0].pop(0)["klar"])       # der Titel steht fett ueber dem Text
                    eintraege.append({"datum": datum, "titel": titel, "bloecke": bilder + [x for z in inhalt for x in z]})
            elif b["art"] == "absatz":
                klar = b["klar"].strip()
                datum, rest = datum_am_anfang(klar)
                trenner = klar[len(datum):].lstrip(" ")[:1] if datum else ""
                if datum and rest and trenner and trenner in "–—-:|\t·":
                    text = b["text"]
                    schnitt = text.find(rest[:12])
                    text = text[schnitt:] if schnitt >= 0 else rest
                    if text.count("*") % 2:                # das Datum stand halb in der Auszeichnung
                        text = rest
                    eintraege.append({"datum": datum, "titel": "", "bloecke": [{**b, "text": text, "klar": rest}]})
                elif eintraege and klar:
                    eintraege[-1]["bloecke"].append(b)
                    sonst.append(b)
                elif klar:
                    vorweg.append(b)
            else:
                (eintraege[-1]["bloecke"] if eintraege else vorweg).append(b)
        if len(eintraege) < 3 or len(sonst) > 0.34 * (len(eintraege) + len(sonst)):
            return []
        self.tafel_rest = vorweg
        return eintraege

    # -------------------------------------------------------- Teile

    def _unterteilt(self, kapitel: dict, tagebuch: bool = False) -> list[dict]:
        bloecke = list(kapitel["bloecke"])
        tiefen = sorted({u["stufe"] for u in kapitel["unter"]})
        for u in kapitel["unter"]:
            datum = tagebuch and tagesgenau(datum_am_anfang(_eine_zeile(u["text"]))[0])
            zeichen = "###" if datum or tiefen.index(u["stufe"]) > 0 else "##"
            bloecke += [{"art": "zwischentitel", "zeichen": zeichen, "text": u["text"]}]
            if u["untertitel"]:
                bloecke.append({"art": "absatz", "text": u["untertitel"], "klar": u["untertitel"]})
            bloecke += u["bloecke"]
        return bloecke

    @staticmethod
    def _bild_vorn(bloecke: list[dict]) -> tuple[dict | None, list[dict]]:
        """Ein Bild gleich unter der Ueberschrift ist das Bild des Kapitels."""

        if bloecke and bloecke[0]["art"] == "bild":
            b = bloecke[0]
            return ({"datei": b["datei"], "beschreibung": b.get("alt", ""), "unterschrift": _eine_zeile(b.get("unterschrift", "")),
                     "lage": "oben"}, bloecke[1:])
        return None, bloecke

    def _teil(self, titel: str, bloecke: list[dict], untertitel: str = "", gruppe: str = "") -> dict:
        zeilen = [_eine_zeile(z) for z in titel.split("\n") if _eine_zeile(z)]
        bild, rest = self._bild_vorn(bloecke)
        return {"titel": zeilen[0] if zeilen else "", "untertitel": untertitel or " – ".join(zeilen[1:]), "gruppe": gruppe,
                "bild": bild, "text": self.text.setze(rest, titel)}

    def _eintrag(self, datum: str, titel: str, bloecke: list[dict], zusatz: str = "", kopf: str = "") -> dict:
        bild, rest = self._bild_vorn(bloecke)
        return {"datum": datum, "titel": titel, "zusatz": zusatz, "bild": bild, "text": self.text.setze(rest, kopf)}

    def _chronik(self, kapitel: list[dict]) -> None:
        eintraege = self.werk["eintraege"]
        if not kapitel:
            tafel = self._zeittafel()
            if tafel:
                eintraege += [self._eintrag(e["datum"], e["titel"], e["bloecke"]) for e in tafel]
                self.kopf, self.tabellen = self.tafel_rest, 0
            elif self.kopf:
                eintraege.append(self._eintrag("", self.titel if not self.anhaengen else "", self.kopf))
                self.kopf = []
            return
        for k in kapitel:
            name = _eine_zeile(k["text"])
            datum, titel = datum_am_anfang(name)
            zusatz = k["untertitel"]
            if k["gruppe"] and not k.get("ist_gruppe"):
                jahr, thema = datum_am_anfang(k["gruppe"])
                monat = re.match(rf"({_MONAT})\b\s*(?:[–—:-]\s*(.*))?$", name, re.I) if re.fullmatch(_JAHR, jahr) else None
                if not datum and monat:
                    datum, titel = monat[1], monat[2] or ""         # „1989“ › „Oktober“
                if jahr and not datum:
                    datum = jahr                                    # „1989“ › „Die Mauer“
                elif jahr and not mit_jahr(datum) and re.fullmatch(_JAHR, jahr):
                    datum = f"{datum} {jahr}"                       # „1989“ › „9. November“
                else:
                    thema = k["gruppe"]
                zusatz = " · ".join(x for x in (thema, zusatz) if x)
            if not datum:
                stelle = re.search(r"(?<!\d)\d{4}(?!\d)", name)      # „Die Mauer fällt (1989)“
                datum = stelle.group(0) if stelle else ""
                titel = re.sub(rf"\s*\({datum}\)$", "", name) if datum else name
            eintraege.append(self._eintrag(datum, titel, self._unterteilt(k), zusatz, k["text"]))

    def _tagebuch(self, kapitel: list[dict]) -> None:
        """Abschnitte mit Datumszeilen. Stehen im Dokument nur die Tage, bildet
        Druckreif die Abschnitte nach Monaten - oder einen, wenn es wenige sind."""

        teile = self.werk["teile"]
        tage = [k for k in kapitel if tagesgenau(datum_am_anfang(_eine_zeile(k["text"]))[0])]
        if len(tage) < 2 or len(tage) < 0.6 * len(kapitel):
            teile += [self._teil(k["text"], self._unterteilt(k, tagebuch=True), k["untertitel"]) for k in kapitel]
            return
        gruppen: list[dict] = []
        jahr = ""
        for k in kapitel:
            datum = datum_am_anfang(_eine_zeile(k["text"]))[0]
            _, j, monat, _ = modell.sortierschluessel(datum if mit_jahr(datum) else f"{datum} {jahr or '2000'}")
            jahr = str(j) if mit_jahr(datum) else jahr
            marke = (k["gruppe"], (jahr, int(monat)) if tagesgenau(datum) else (gruppen[-1]["marke"][1] if gruppen else ("", 0)))
            if not gruppen or gruppen[-1]["marke"] != marke:
                gruppen.append({"marke": marke, "kapitel": []})
            gruppen[-1]["kapitel"].append(k)
        if any(k["gruppe"] for k in kapitel):                       # Abschnitte des Dokuments gehen vor
            zusammen: list[dict] = []
            for g in gruppen:
                if zusammen and zusammen[-1]["marke"][0] == g["marke"][0]:
                    zusammen[-1]["kapitel"] += g["kapitel"]
                else:
                    zusammen.append(g)
            gruppen = zusammen
        elif len(kapitel) < 3 * len(gruppen):
            gruppen = [{"marke": ("", gruppen[0]["marke"][1]), "bis": gruppen[-1]["marke"][1], "kapitel": kapitel}]
        eigene = not any(k["gruppe"] for k in kapitel)
        for g in gruppen:
            bloecke = []
            for k in g["kapitel"]:
                bloecke += [{"art": "zwischentitel", "zeichen": "###", "text": " – ".join(x for x in (k["text"], k["untertitel"]) if x)},
                            *self._unterteilt(k)]
            teile.append(self._teil(g["marke"][0] or _zeitraum(g["marke"][1], g.get("bis", g["marke"][1])), bloecke))
        if eigene and len(gruppen) > 1:
            self.hinweise.append("Das Dokument hat keine Abschnitte. Druckreif bildet sie nach Monaten.")

    def _kurzgeschichte(self, kapitel: list[dict]) -> None:
        """Eine Geschichte, ein Text: Alle Ueberschriften darunter sind Zwischentitel."""

        vorn, self.kopf = self.kopf, []
        if len(kapitel) == 1 and not vorn:
            k = kapitel[0]
            self.werk["teile"].append(self._teil(k["text"], self._unterteilt(k), k["untertitel"]))
            return
        ebenen = sorted({t["stufe"] for t in self.teile})
        bloecke = list(vorn)
        for t in self.teile:
            bloecke += [{"art": "zwischentitel", "zeichen": "##" if t["stufe"] == ebenen[0] else "###",
                         "text": " – ".join(x for x in (_ohne_umbruch(t["text"]), t["untertitel"]) if x)}, *t["bloecke"]]
        self.werk["teile"].append(self._teil(self.titel, bloecke))

    # -------------------------------------------------------- Ablauf

    def baue(self) -> tuple[dict, dict]:
        self._titel_suchen()
        self._nebentexte()
        self._zusammenziehen()
        self._titelseite()
        kapitel, ebenen = self._ordnen()
        typ = self._werkart(kapitel)
        if typ == "chronik":
            self._chronik(kapitel)
        elif typ == "tagebuch" and kapitel:
            self._tagebuch(kapitel)
        elif typ == "kurzgeschichte" or not kapitel:
            self._kurzgeschichte(kapitel)
        else:
            self.werk["teile"] += [self._teil(k["text"], self._unterteilt(k), k["untertitel"], k["gruppe"]) for k in kapitel]
        self._kopf_ablegen(typ)
        if self.anhaengen and self.titel and kapitel:
            self.hinweise.append(f"Der Titel des Dokuments („{self.titel}“) entfällt beim Anhängen.")
        self._angaben_setzen(typ, kapitel)
        werk = modell.normalisiere(self.werk)
        return werk, self._bericht(werk, kapitel, ebenen)

    def _kopf_ablegen(self, typ: str) -> None:
        """Text vor dem ersten Kapitel: kurz eine Vorbemerkung, lang ein eigenes Kapitel."""

        from .einlesen import VORBEMERKUNG_HOECHSTENS
        text = self.text.setze(self.kopf) if self.kopf else ""
        if not text:
            return
        if len(text) <= VORBEMERKUNG_HOECHSTENS and not self.anhaengen:
            vorhanden = self.werk.get("vorbemerkung", "")
            self.werk["vorbemerkung"] = f"{text}\n\n{vorhanden}" if vorhanden and not vorhanden.startswith("# ") else (
                f"{vorhanden}\n\n{text}" if vorhanden else text)
            self.hinweise.append("Der Text vor dem ersten Kapitel kommt als Vorbemerkung unter „Widmung, Vor- & Nachwort“.")
        elif typ == "chronik":
            self.werk["eintraege"].insert(0, {"datum": "", "titel": "", "text": text})
        else:
            self.werk["teile"].insert(0, {"titel": "", "text": text})
            if not self.anhaengen:
                self.hinweise.append("Vor der ersten Kapitelüberschrift steht viel Text. Er wird das erste Kapitel, noch ohne Titel.")

    def _angaben_setzen(self, typ: str, kapitel: list[dict]) -> None:
        w = self.werk
        w.update({"typ": typ, "titel": self.titel, "untertitel": self.untertitel, "autor": self.autor,
                  "widmung": "\n\n".join(self.widmung)})
        namen = [_eine_zeile(k["text"]) for k in kapitel]
        if self.gattung:
            w["gattung"] = self.gattung
        elif not self.typ_wunsch or typ == "band" and _anteil(_KAPITEL.match(n) or _NUMMERIERT.match(n) for n in namen) >= 0.5:
            # Ob mehrere Kapitel ein Roman oder Kurzgeschichten sind, sieht Druckreif nicht.
            # Lieber keine Gattung auf der Titelseite als eine falsche.
            worte = f"{self.titel} {self.untertitel}".lower()
            w["gattung"] = "Tagebuch" if typ == "tagebuch" and "tagebuch" not in worte else ""
            if typ in ("band", "kurzgeschichte") and not self.anhaengen:
                self.hinweise.append("Im Dokument steht keine Gattung. Unter „Titel & Angaben“ kannst du zum Beispiel "
                                     f"„{'Roman' if typ == 'band' else 'Erzählung'}“ oder „{'Kurzgeschichten' if typ == 'band' else 'Kurzgeschichte'}“ eintragen.")
        stichwoerter = self.angaben.get("stichwoerter", "")
        if stichwoerter:
            w["angaben"]["schlagwoerter"] = stichwoerter
        # Eine Fussnote am Titel („Erstmals erschienen in …“) hat im Buch ihren Platz im Impressum.
        uebrig = [text for kennung, text in self.text.noten.items() if kennung not in self.text.verwendet]
        if uebrig:
            w["impressum"] = "\n\n".join(x for x in (w.get("impressum"), *uebrig) if x)
            self.hinweise.append("Die Fußnote zum Titel kommt ins Impressum." if len(uebrig) == 1 else
                                 "Die Fußnoten der Titelseite kommen ins Impressum.")
        if typ == "kurzgeschichte" and len(w["teile"]) == 1 and not w["teile"][0].get("titel"):
            w["teile"][0]["titel"] = self.titel          # Die Kurzgeschichte traegt den Titel des Werks

    def _bericht(self, werk: dict, kapitel: list[dict], ebenen: list[int]) -> dict:
        g = self.gezaehlt
        h = self.hinweise
        if self.erraten:
            h.insert(0, "Das Dokument benutzt keine Überschriften-Formatvorlagen. Druckreif hat die Kapitel an Schriftgröße, "
                        "Fettdruck und Wortlaut erkannt. Bitte sieh nach, ob sie stimmen.")
        elif not ebenen and not self.anhaengen and werk["typ"] == "kurzgeschichte":
            h.insert(0, "Das Dokument hat keine Kapitelüberschriften, deshalb wird der ganze Text eine Geschichte. Für mehrere Kapitel "
                        "gib ihnen in Word die Formatvorlage „Überschrift 1“.")
        if self.leerzeilen:
            h.append(f"{_anzahl(self.leerzeilen, 'einzelne Leerzeile zwischen Absätzen wird ein Szenenwechsel', 'einzelne Leerzeilen zwischen Absätzen werden Szenenwechsel')}.")
        noten = len(self.text.verwendet)
        if noten:
            h.append(f"{_anzahl(noten, 'Fußnote kommt ans Ende ihres Kapitels', 'Fußnoten kommen ans Ende ihres Kapitels')}, unter „Anmerkungen“.")
        if self.tabellen:
            h.append("Tabellen setzt Druckreif als Text: je Zeile ein Absatz.")
        if g.get("geaendert"):
            h.append("Das Dokument enthält Änderungen aus „Änderungen nachverfolgen“. Druckreif übernimmt den Text so, als wären alle angenommen.")
        if g.get("unlesbar"):
            h.append(f"{_anzahl(g['unlesbar'], 'Bild ließ', 'Bilder ließen')} sich nicht lesen (etwa WMF oder EMF). "
                     "Speichere es als JPG oder PNG und füge es in Druckreif ein.")
        if g.get("verknuepft"):
            h.append(f"{_anzahl(g['verknuepft'], 'Bild ist', 'Bilder sind')} im Dokument nur verknüpft und "
                     f"{'fehlt' if g['verknuepft'] == 1 else 'fehlen'} deshalb hier.")
        if g.get("diagramme"):
            h.append(f"{_anzahl(g['diagramme'], 'Diagramm oder SmartArt-Grafik fehlt', 'Diagramme oder SmartArt-Grafiken fehlen')}. "
                     "Füge sie als Bild ein.")
        if g.get("eingebettet"):
            h.append("Ein Teil des Dokuments ist als fremde Datei eingebettet und fehlt hier.")
        liste = werk["eintraege"] if werk["typ"] == "chronik" else werk["teile"]

        def kopf(feld, sonst):
            erste = werk[feld].partition("\n")[0]
            return erste[2:].strip() if erste.startswith("# ") else sonst

        beispiele = {}
        for t in self.teile:
            beispiele.setdefault(t["stufe"], []).append(_eine_zeile(t["text"]))
        aufbau = [{"titel": t["titel"], "datum": t.get("datum", ""), "untertitel": t.get("untertitel") or t.get("zusatz") or "",
                   "gruppe": t.get("gruppe", ""), "woerter": len(re.findall(r"[^\W_]+", t["text"])), "bild": bool(t["bild"])}
                  for t in liste]
        return {
            "typ": werk["typ"], "typname": modell.TYPEN[werk["typ"]], "titel": werk["titel"], "untertitel": werk["untertitel"],
            "autor": werk["autor"], "gattung": werk["gattung"], "aufbau": aufbau, "woerter": sum(t["woerter"] for t in aufbau),
            "nebentexte": [name for name, feld in (("Widmung", werk["widmung"]), (kopf("vorbemerkung", "Vorbemerkung"), werk["vorbemerkung"]),
                                                   (kopf("nachwort", "Nachwort"), werk["nachwort"]), ("Klappentext", werk["klappentext"]),
                                                   ("Impressum", werk["impressum"]), ("Kurzvita", werk["angaben"]["vita"])) if feld],
            "ebenen": [{"stufe": s, "anzahl": len(beispiele[s]), "beispiel": beispiele[s][0]} for s in ebenen if s in beispiele],
            "ebene": getattr(self, "kapitel_ebene", None),
            "hinweise": h,
        }


_MONATSNAMEN = ["", "Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


def _zeitraum(von: tuple[str, int], bis: tuple[str, int]) -> str:
    """(„2031“, 3) bis („2031“, 5) -> „März bis Mai 2031“"""

    def name(jahr, monat):
        return " ".join(x for x in (_MONATSNAMEN[monat] if 1 <= monat <= 12 else "", jahr) if x)
    if von == bis:
        return name(*von)
    if von[0] == bis[0]:
        return f"{name('', von[1])} bis {name(*bis)}"
    return f"{name(*von)} bis {name(*bis)}"


def baue(dok: dict, typ: str | None = None, ebene: int | None = None, dateiname: str = "",
         anhaengen: bool = False) -> tuple[dict, dict]:
    """(Werk, Bericht). ``typ`` und ``ebene`` (Ueberschriftenebene der Kapitel)
    gelten vor dem, was Druckreif selbst erkennen wuerde. ``anhaengen``: Die
    Kapitel kommen in ein bestehendes Werk, eine Titelseite gibt es nicht."""

    return _Bau(dok, typ, ebene, dateiname, anhaengen).baue()

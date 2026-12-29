"""
Mikrotypografie fuer deutsche Buchtexte.

Der Editor liefert genau das, was jemand getippt oder eingefuegt hat:
Schreibmaschinenzeichen. Ein gesetztes Buch verlangt deutsche
Anfuehrungszeichen, Gedankenstriche, geschuetzte Abstaende und
Auslassungspunkte. Diese Datei rechnet das eine in das andere um.

Grundsaetze
-----------
* **Idempotent.** ``veredele(veredele(x)) == veredele(x)``. Die Funktion
  laeuft bei jedem Speichern erneut ueber denselben Text; sie darf ihn
  nicht bei jedem Durchgang weiter verbiegen.
* **Nur Textknoten.** Tags, Attributnamen und Attributwerte gehen
  unveraendert durch, ``<pre>`` und ``<code>`` ebenfalls. Gelesen wird mit
  ``html.parser`` - genau wie in ``sicherheit.py`` der ``Reiniger``.
* **Verlustfrei im Sinn.** Im Zweifel bleibt ein Zeichen stehen. Eine
  falsch gesetzte Regel verschiebt die Bedeutung; eine nicht gesetzte
  Regel kostet nur Schoenheit.

Jede Regel laesst sich einzeln abschalten (siehe ``SCHALTER_VORGABE``),
damit die Anwendung sie spaeter je Konto freigeben kann.
"""

import re
from html import escape as _escape
from html.parser import HTMLParser

# --------------------------------------------------------------- Zeichen

ANF_AUF = "„"        # „ oeffnendes deutsches Anfuehrungszeichen
ANF_ZU = "“"         # “ schliessendes deutsches Anfuehrungszeichen
EINF_AUF = "‚"       # ‚ oeffnendes einfaches Anfuehrungszeichen
EINF_ZU = "‘"        # ‘ schliessendes einfaches Anfuehrungszeichen
APOSTROPH = "’"      # ’ Auslassungszeichen im Wort
GEDANKENSTRICH = "–"  # – Halbgeviertstrich
SCHUTZRAUM = "\u00a0"   # geschuetztes Leerzeichen
SCHMALRAUM = "\u202f"   # schmales geschuetztes Leerzeichen
FUGE = "\u200c"         # zero width non-joiner an der Wortfuge
AUSLASSUNG = "…"     # …
MINUS = "−"          # −
MAL = "×"            # ×

# Alles, was als Zwischenraum zwischen zwei Wortteilen auftreten darf.
_RAUM = "[ \u00a0\u202f\u2009]*"
_LEER = " \t\n\r\f\v\u00a0\u202f\u2009"
# Zeichen, nach denen ein Anfuehrungszeichen nur oeffnend gemeint sein kann.
_OEFFNER = "([{<„‚«‹–—/"


# --------------------------------------------------------------- Schalter

SCHALTER_VORGABE = {
    # 1 Anfuehrungszeichen und Apostroph
    "anfuehrungszeichen": True,
    # 2 Gedankenstrich und Zahlenbereiche
    "striche": True,
    # 3 geschuetzte Abstaende in Abkuerzungen, Einheiten, Datumsangaben
    "schutzabstaende": True,
    # 4 Auslassungspunkte
    "auslassungspunkte": True,
    # 5 Minus und Malzeichen
    "rechenzeichen": True,
    # 6 Ligaturen an Morphemgrenzen unterdruecken
    "ligaturfugen": True,
    # 7a mehrfache Leerzeichen, Leerzeichen vor Satzzeichen
    "leerraum": True,
    # 7b (c) (R) (TM)
    "zeichenmarken": True,
    # 7c einfache Brueche
    "brueche": True,
    # Kein Regelschalter, sondern die Wahl des Abstandszeichens: aus macht
    # aus jedem schmalen ein gewoehnliches geschuetztes Leerzeichen. Fuer
    # Ausgabewege, deren Schrift U+202F nicht fuehrt.
    "schmalabstand": True,
}

# Sprachen, fuer die es hier Regeln gibt. Alles andere geht unveraendert
# durch - eine halb passende Regel waere schlimmer als keine.
SPRACHEN = ("de",)


def schalter_vorgabe():
    """Frische Kopie der Vorgaben - zum Anpassen einzelner Regeln."""
    return dict(SCHALTER_VORGABE)


def _regeln(schalter):
    regeln = dict(SCHALTER_VORGABE)
    if schalter:
        for name, wert in dict(schalter).items():
            if name in regeln:
                regeln[name] = bool(wert)
    return regeln


# ------------------------------------------------- 2 Striche

_STRICH_MIT_LUFT = re.compile(
    r"(?<=\S)([ \u00a0\u202f]+)(--?|[–—])(?=[ \u00a0\u202f]|$)"
)
_DOPPELSTRICH = re.compile(r"(?<!-)--(?!-)")
# Zahlenbereich: hoechstens vierstellig, damit weder Fernsprechnummern noch
# ISO-Datumsangaben (2024-08-22) zu Bereichen werden.
_ZAHLBEREICH = re.compile(
    r"(?<![\d\-–])(\d{1,4})-(\d{1,4})(?![\d\-–])"
)


def _striche(text):
    def luft(treffer):
        strich = treffer.group(2)
        if strich in ("-", "--"):
            strich = GEDANKENSTRICH
        return SCHUTZRAUM + strich

    text = _STRICH_MIT_LUFT.sub(luft, text)
    text = _DOPPELSTRICH.sub(GEDANKENSTRICH, text)
    return _ZAHLBEREICH.sub(rf"\1{GEDANKENSTRICH}\2", text)


# ------------------------------------------------- 3 geschuetzte Abstaende

# Mehrteilige Abkuerzungen. Der erste Buchstabe darf gross sein, weil die
# Abkuerzung am Satzanfang stehen kann ("Z. B. gilt das hier.").
_MEHRTEILIG = (
    ("z", "B."),
    ("d", "h."),
    ("d", "i."),
    ("u", "a."),
    ("u", "Ä."),
    ("o", "Ä."),
    ("u", "U."),
    ("s", "o."),
    ("s", "u."),
    ("v", "a."),
    ("z", "T."),
    ("m", "E."),
    ("i", "A."),
    ("u", "v.", "m."),
    ("i", "d.", "R."),
)

# Abkuerzungen, hinter denen eine Zahl steht.
_VOR_ZAHL = ("Nr", "S", "Abb", "Tab", "Kap", "Bd", "Art", "Anm", "Abs", "Aufl",
             "Pos", "Rn", "Zl")
# Titel und Namenszusaetze, hinter denen ein Eigenname steht.
_VOR_NAME = ("Dr", "Prof", "Dipl", "Ing", "St", "Hl")

_MONATE = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember")

# Einheiten hinter einer Zahl. Bewusst ohne die mehrdeutigen Einbuchstaber
# A, V, J und W: "Anhang 1 A" ist haeufiger als ein Ampere.
_EINHEITEN = ("%", "‰", "€", "$", "£", "¥", "°C", "°F", "mm", "cm", "dm", "km",
              "m", "µm", "nm", "mg", "kg", "g", "t", "ml", "cl", "dl", "l",
              "h", "min", "ms", "s", "Hz", "kHz", "MHz", "GHz", "kB", "MB",
              "GB", "TB", "kWh", "kW", "dpi", "px", "pt", "EUR", "CHF")


def _abkuerzung_muster(teile):
    erst = teile[0]
    stuecke = [f"([{erst.lower()}{erst.upper()}])\\."]
    stuecke += [re.escape(teil) for teil in teile[1:]]
    return re.compile(r"(?<![^\W\d_])" + _RAUM.join(stuecke))


_MEHRTEILIG_MUSTER = tuple(
    (_abkuerzung_muster(teile), teile) for teile in _MEHRTEILIG
)
_VOR_ZAHL_MUSTER = re.compile(
    r"(?<![^\W\d_])(" + "|".join(_VOR_ZAHL) + r")\." + _RAUM + r"(?=\d)"
)
_VOR_NAME_MUSTER = re.compile(
    r"(?<![^\W\d_])(" + "|".join(_VOR_NAME) + r")\." + _RAUM + r"(?=[A-ZÄÖÜ])"
)
_DATUM_MUSTER = re.compile(
    r"(?<!\d)(\d{1,2})\." + _RAUM + r"(" + "|".join(_MONATE) + r")"
    r"(?![^\W\d_])"
)
_EINHEIT_MUSTER = re.compile(
    r"(?<=\d)" + _RAUM
    + r"(" + "|".join(
        re.escape(einheit)
        for einheit in sorted(_EINHEITEN, key=len, reverse=True)
    ) + r")(?![^\W\d_])"
)


def _schutzabstaende(text, schmal=True):
    # Schmal wird es nur innerhalb einer Abkuerzung, vor einer Einheit und
    # hinter "Nr." oder "S.". Zwischen ganzen Woertern - "14. Oktober",
    # "Dr. Albrecht" - steht ein voller Wortabstand, nur eben geschuetzt:
    # schmal gesetzt sah das in einer weiten Zeile wie ein fehlendes
    # Leerzeichen aus.
    raum = SCHMALRAUM if schmal else SCHUTZRAUM
    for muster, teile in _MEHRTEILIG_MUSTER:
        text = muster.sub("\\g<1>." + raum + raum.join(teile[1:]), text)
    text = _VOR_ZAHL_MUSTER.sub("\\g<1>." + raum, text)
    text = _VOR_NAME_MUSTER.sub("\\g<1>." + SCHUTZRAUM, text)
    text = _DATUM_MUSTER.sub("\\g<1>." + SCHUTZRAUM + "\\g<2>", text)
    return _EINHEIT_MUSTER.sub(raum + "\\g<1>", text)


# ------------------------------------------------- 4 Auslassungspunkte

_DREI_PUNKTE = re.compile(r"(?<!\.)\.\.\.(?!\.)")
_RAUM_VOR_AUSLASSUNG = re.compile(r"(?<=\S)[ \u00a0\u202f]+" + AUSLASSUNG)


def _auslassungspunkte(text):
    # Nach einem abgebrochenen Wort ("Ich mei...") stehen die Punkte direkt
    # am Wort, nach einem vollstaendigen Wort mit Abstand davor. Beides
    # steht bereits im Text - die Abstaende bleiben, wie sie sind, und
    # werden nur geschuetzt, damit die Punkte nicht in die naechste Zeile
    # rutschen.
    text = _DREI_PUNKTE.sub(AUSLASSUNG, text)
    return _RAUM_VOR_AUSLASSUNG.sub(SCHUTZRAUM + AUSLASSUNG, text)


# ------------------------------------------------- 5 Rechenzeichen

_ZAHL = r"\d+(?:[.,]\d+)?"
_RECHNUNG = re.compile(
    r"(?<![^\W\d_])" + _ZAHL
    + r"(?:[ \u00a0\u202f]*[-+–−×x·:/][ \u00a0\u202f]*"
    + _ZAHL + r")+"
    + r"[ \u00a0\u202f]*=[ \u00a0\u202f]*" + _ZAHL
)
_OPERATOR = re.compile(
    r"([ \u00a0\u202f]*)([-+–−×x·:/=])([ \u00a0\u202f]*)"
)
_MALZEICHEN = re.compile(r"(?<=\d)([ \u00a0\u202f]*)x([ \u00a0\u202f]*)(?=\d)")


def _rechenzeichen(text):
    def rechnung(treffer):
        def operator(stelle):
            zeichen = stelle.group(2)
            if zeichen in ("-", GEDANKENSTRICH):
                zeichen = MINUS
            elif zeichen == "x":
                zeichen = MAL
            luft = SCHUTZRAUM if (stelle.group(1) or stelle.group(3)) else ""
            return luft + zeichen + luft

        return _OPERATOR.sub(operator, treffer.group(0))

    text = _RECHNUNG.sub(rechnung, text)

    def malzeichen(treffer):
        # 0x1F ist eine Hexadezimalzahl und kein Produkt.
        anfang = treffer.start()
        if anfang >= 1 and text[anfang - 1] == "0" and (
            anfang < 2 or not text[anfang - 2].isdigit()
        ):
            return treffer.group(0)
        return treffer.group(1) + MAL + treffer.group(2)

    return _MALZEICHEN.sub(malzeichen, text)


# ------------------------------------------------- 6 Ligaturfugen
#
# Im deutschen Buchsatz darf keine f-Ligatur ueber eine Wortfuge laufen:
# "Auflage" ist auf|lage, nicht au|fla|ge. Eine vollstaendige Kompositazer-
# legung leistet diese Datei NICHT und gibt auch nicht vor, es zu tun.
# Gesetzt wird an drei klar umrissenen Stellen:
#   * Erstglieder, die auf f enden ("auf", "kauf", "dorf", "schilf", ...),
#     wenn der Rest mit f, i, l oder t beginnt - nur diese Paare bilden im
#     Deutschen ueberhaupt Ligaturen.
#   * bekannte Zweitglieder ("-fahrt", "-fest", "-insel", "-leute", ...),
#     wenn unmittelbar davor ein f steht.
#   * eine kurze Ausnahmeliste fuer Woerter, die zwar so aussehen, aber
#     keine Fuge haben ("hoffen", "straffen", "Briefing").
# Die Listen sind bewusst kurz gehalten. Was nicht darin steht, bleibt
# unberuehrt - eine vergessene Fuge faellt kaum auf, eine falsch gesetzte
# zerschneidet ein Wort.

_ERSTGLIEDER = (
    "verkauf", "einkauf", "ankauf", "entwurf", "schilf", "schiff", "kunststoff",
    "werkstoff", "beruf", "brief", "tarif", "kampf", "stoff", "zwölf", "kauf",
    "käuf", "dorf", "golf", "fünf", "hilf", "prüf", "straf", "tief", "reif",
    "wurf", "auf", "hof", "höf", "ruf", "elf",
)
_ZWEITGLIEDER = (
    "fahrzeug", "industrie", "institut", "flasche", "fläche", "fahrer",
    "fahrt", "insel", "index", "inhalt", "leiste", "leute", "leben", "lehre",
    "liste", "lager", "lauf", "lage", "fest", "frei", "form", "träger",
    "tisch", "tafel", "teil", "tag",
)
_F_ZWEITGLIEDER = tuple(z for z in _ZWEITGLIEDER if z.startswith("f"))
# Endungen, die hinter einem erkannten Zweitglied noch stehen duerfen.
_ENDUNGEN = ("", "e", "n", "s", "en", "es", "er", "em", "ern", "in", "innen",
             "chen", "lein")
# Woerter ohne Fuge, die den Regeln oben sonst ins Netz gingen.
# "hoffaehig" ist hof|faehig und muss durch, "Hoffnung" darf nicht.
_KEINE_FUGE = ("hoffn", "hoffe", "hofft", "hofie", "straffe", "strafft",
               "straffh", "briefing")
_WORT = re.compile(r"[^\W\d_]{6,}")


def _fuge_setzen(wort):
    unten = wort.lower()
    if unten.startswith(_KEINE_FUGE):
        return wort
    for erst in _ERSTGLIEDER:
        if not unten.startswith(erst):
            continue
        rest = unten[len(erst):]
        # Auf ein zweites f folgt nur eine Fuge, wenn ein bekanntes
        # Zweitglied beginnt ("Hof|fest", "Schiff|fahrt") - "Hoffmann" hat keine.
        if len(rest) >= 3 and (rest[0] in "ilt" or rest.startswith(_F_ZWEITGLIEDER)):
            return wort[:len(erst)] + FUGE + wort[len(erst):]
    for zweit in _ZWEITGLIEDER:
        stelle = unten.find(zweit, 1)
        while stelle > 0:
            passt = (
                unten[stelle - 1] == "f"
                and unten[stelle + len(zweit):] in _ENDUNGEN
            )
            if passt:
                return wort[:stelle] + FUGE + wort[stelle:]
            stelle = unten.find(zweit, stelle + 1)
    return wort


def _ligaturfugen(text):
    # U+200C ist kein Wortzeichen: ein bereits behandeltes Wort zerfaellt
    # hier in zwei Teile, die fuer sich genommen keine Fuge mehr ergeben.
    # Genau das macht die Regel idempotent.
    return _WORT.sub(lambda treffer: _fuge_setzen(treffer.group(0)), text)


# ------------------------------------------------- 7 Sonstiges

_MEHRRAUM = re.compile(r"[ \t]{2,}")
_RAUM_VOR_SATZZEICHEN = re.compile(r"[ \t]+(?=[,;:.!?])")
_MARKE_C = re.compile(r"\((?:c|C)\)")
_MARKE_R = re.compile(r"\((?:r|R)\)")
_MARKE_TM = re.compile(r"\((?:tm|TM|Tm)\)")
_AUFZAEHLUNG = re.compile(r"\((?:a|b|A|B)\)")
_BRUECHE = ((re.compile(r"(?<![\w/.,])1/2(?![\w/])"), "½"),
            (re.compile(r"(?<![\w/.,])1/4(?![\w/])"), "¼"),
            (re.compile(r"(?<![\w/.,])3/4(?![\w/])"), "¾"))


def _leerraum(text):
    text = _MEHRRAUM.sub(" ", text)
    return _RAUM_VOR_SATZZEICHEN.sub("", text)


def _zeichenmarken(text, am_zeilenanfang):
    # "(c)" ist auch der dritte Punkt einer Aufzaehlung. Am Zeilenanfang und
    # in einem Text, der schon "(a)" oder "(b)" enthaelt, bleibt es stehen.
    aufzaehlung = bool(_AUFZAEHLUNG.search(text))

    def urheberzeichen(treffer):
        anfang = treffer.start()
        if aufzaehlung:
            return treffer.group(0)
        if anfang == 0 and am_zeilenanfang:
            return treffer.group(0)
        if anfang > 0 and treffer.string[anfang - 1] == "\n":
            return treffer.group(0)
        return "©"

    text = _MARKE_C.sub(urheberzeichen, text)
    text = _MARKE_R.sub("®", text)
    return _MARKE_TM.sub("™", text)


def _brueche(text):
    for muster, bruch in _BRUECHE:
        text = muster.sub(bruch, text)
    return text


# ------------------------------------------------- 1 Anfuehrungszeichen

class _Zitatstand:
    """Zaehlt offene Anfuehrungszeichen ueber Tag-Grenzen hinweg.

    ``<p>Er sagte "<em>ja</em>".</p>`` verteilt das oeffnende und das
    schliessende Zeichen auf zwei Textknoten. Ohne gemeinsamen Stand
    wuerde aus dem zweiten ein weiteres oeffnendes Zeichen.
    """

    def __init__(self):
        self.doppelt = 0
        self.einfach = 0

    def doppeltes(self, vor, nach):
        if vor.isdigit() and not self.doppelt:
            return '"'  # Zollangabe: 5"
        oeffnend = (not vor) or vor in _LEER or vor in _OEFFNER
        if oeffnend and (not nach or nach in _LEER) and self.doppelt:
            oeffnend = False
        if oeffnend:
            self.doppelt += 1
            return ANF_AUF
        if self.doppelt:
            self.doppelt -= 1
        return ANF_ZU

    def einfaches(self, vor, nach):
        if vor.isdigit() and not self.einfach:
            return "'"  # Minuten- oder Fussangabe: 12'
        if vor.isalpha() and nach.isalpha():
            return APOSTROPH  # geht's, Ann's
        oeffnend = (not vor) or vor in _LEER or vor in _OEFFNER
        if oeffnend:
            if nach and nach not in _LEER:
                self.einfach += 1
                return EINF_AUF
            return APOSTROPH
        if self.einfach:
            self.einfach -= 1
            return EINF_ZU
        return APOSTROPH  # Wortende: hab'

    def mitzaehlen(self, zeichen):
        """Beruecksichtigt bereits gesetzte typografische Zeichen."""
        if zeichen == ANF_AUF:
            self.doppelt += 1
        elif zeichen == ANF_ZU and self.doppelt:
            self.doppelt -= 1
        elif zeichen == EINF_AUF:
            self.einfach += 1
        elif zeichen == EINF_ZU and self.einfach:
            self.einfach -= 1


def _anfuehrungszeichen(text, stand, letztes):
    aus = []
    for stelle, zeichen in enumerate(text):
        vor = aus[-1] if aus else letztes
        nach = text[stelle + 1] if stelle + 1 < len(text) else ""
        if zeichen == '"':
            aus.append(stand.doppeltes(vor, nach))
        elif zeichen == "'":
            aus.append(stand.einfaches(vor, nach))
        else:
            stand.mitzaehlen(zeichen)
            aus.append(zeichen)
    return "".join(aus)


# ------------------------------------------------------------- Der Leser

# Tags, deren Inhalt woertlich bleibt.
UNBERUEHRT = {"pre", "code", "script", "style", "textarea"}
# Tags, hinter denen ein neuer Textzusammenhang beginnt. Ein
# Anfuehrungszeichen am Anfang eines Absatzes ist immer ein oeffnendes.
BLOCKTAGS = {"p", "div", "br", "li", "ul", "ol", "blockquote", "h1", "h2",
             "h3", "h4", "h5", "h6", "table", "tr", "td", "th", "figure",
             "figcaption", "section", "article", "header", "footer", "hr"}


class Feinsatz(HTMLParser):
    """Veredelt Textknoten und laesst alles andere woertlich stehen."""

    def __init__(self, regeln):
        super().__init__(convert_charrefs=True)
        self.regeln = regeln
        self.teile = []
        self.rohstapel = []
        self.stand = _Zitatstand()
        self.letztes = ""

    # -- Auszeichnung: unveraendert durchreichen ------------------------

    def handle_starttag(self, tag, attrs):
        self.teile.append(self.get_starttag_text() or f"<{tag}>")
        if tag in UNBERUEHRT:
            self.rohstapel.append(tag)
        if tag in BLOCKTAGS:
            self.letztes = ""

    def handle_startendtag(self, tag, attrs):
        # <br/> darf nicht zu <br/></br> werden.
        self.teile.append(self.get_starttag_text() or f"<{tag}/>")
        if tag in BLOCKTAGS:
            self.letztes = ""

    def handle_endtag(self, tag):
        if tag in UNBERUEHRT and tag in self.rohstapel:
            # Auch bei verschraenkten Tags muss der woertliche Bereich
            # zuverlaessig enden - sonst bliebe der halbe Text unberuehrt.
            while self.rohstapel and self.rohstapel.pop() != tag:
                pass
        self.teile.append(f"</{tag}>")
        if tag in BLOCKTAGS:
            self.letztes = ""

    def handle_comment(self, daten):
        self.teile.append(f"<!--{daten}-->")

    def handle_decl(self, daten):
        self.teile.append(f"<!{daten}>")

    def handle_pi(self, daten):
        self.teile.append(f"<?{daten}>")

    def unknown_decl(self, daten):
        self.teile.append(f"<![{daten}]>")

    # -- Text ----------------------------------------------------------

    def handle_data(self, daten):
        if self.rohstapel:
            if self.rohstapel[-1] in ("script", "style"):
                # Rohtextbereiche: hier waere schon das Maskieren ein
                # Eingriff. Sie erreichen den Satz ohnehin nie.
                self.teile.append(daten)
            else:
                self.teile.append(_escape(daten, quote=False))
            return
        text = self.veredeln(daten)
        self.teile.append(_escape(text, quote=False))
        if text:
            self.letztes = text[-1]

    def veredeln(self, text):
        regeln = self.regeln
        if regeln["anfuehrungszeichen"]:
            text = _anfuehrungszeichen(text, self.stand, self.letztes)
        if regeln["striche"]:
            text = _striche(text)
        if regeln["schutzabstaende"]:
            text = _schutzabstaende(text, regeln["schmalabstand"])
        if regeln["auslassungspunkte"]:
            text = _auslassungspunkte(text)
        if regeln["rechenzeichen"]:
            text = _rechenzeichen(text)
        if regeln["ligaturfugen"]:
            text = _ligaturfugen(text)
        if regeln["leerraum"]:
            text = _leerraum(text)
        if regeln["zeichenmarken"]:
            text = _zeichenmarken(text, self.letztes in ("", "\n"))
        if regeln["brueche"]:
            text = _brueche(text)
        return text

    def ergebnis(self):
        return "".join(self.teile)


def veredele(html: str, sprache: str = "de", schalter=None) -> str:
    """Setzt deutsche Mikrotypografie in einem HTML-Fragment.

    ``html``     Auszeichnung des Editors. Tags, Attribute und der Inhalt
                 von ``<pre>``/``<code>`` bleiben unberuehrt.
    ``sprache``  Nur ``de`` (auch ``de-DE``, ``de_AT``) wird behandelt.
                 Jede andere Sprache kommt unveraendert zurueck.
    ``schalter`` Zuordnung Regelname -> an/aus, siehe ``SCHALTER_VORGABE``.
                 Fehlende Namen behalten ihre Vorgabe.

    Das Ergebnis ist stabil: ein zweiter Durchgang aendert nichts mehr.
    """

    if not html:
        return ""
    text = str(html)
    kennung = str(sprache or "de").replace("_", "-").split("-")[0].lower()
    if kennung not in SPRACHEN:
        return text
    leser = Feinsatz(_regeln(schalter))
    leser.feed(text)
    leser.close()
    return leser.ergebnis()

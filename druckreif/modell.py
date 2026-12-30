"""Das Werk als Datenstruktur.

Ein Werk hat einen Typ. Der Typ bestimmt, welche Teile es hat und mit
welcher Vorlage es gesetzt wird:

``kurzgeschichte``  eine Geschichte, ein durchgehender Text, optional mit
                    Zwischentiteln, Szenenwechseln und Bildern.
``band``            Kurzgeschichtenband: Geschichten, gruppiert nach
                    Oberthemen (wie im Digitalen Zwilling).
``chronik``         Chronik / Chronologie: Eintraege auf einer Zeitachse
                    mit Datum (Jahr), Zusatz (Jahreszeit, Kicker), Titel,
                    Text und Bild. Eintraege lassen sich frei hinzufuegen,
                    entfernen und ordnen.
``tagebuch``        Tagebuchnovelle: Abschnitte mit Zeitraum, darin
                    Eintraege, die mit einer Datumszeile beginnen
                    (``### 3. Maerz`` im Text).

Bilder: Der Zwilling kennt Bilder nur als Beschreibung ("Bildidee").
Ein Bild hat deshalb ``beschreibung`` und optional ``datei``. Ein
Bildplatz ohne Datei erscheint in der Pruefung als offene Aufgabe.

Alle Felder werden hier auf feste Typen und Grenzen gebracht. Was aus der
Oberflaeche oder aus einer eingefuegten Datei kommt, geht durch
``normalisiere`` - danach darf der Satz sich auf die Felder verlassen.
"""

from __future__ import annotations

import re
import secrets

TYPEN = {
    "kurzgeschichte": "Kurzgeschichte",
    "band": "Kurzgeschichtenband / Roman",
    "chronik": "Chronik / Chronologie",
    "tagebuch": "Tagebuchnovelle",
}
# Gattungsbezeichnung auf der Titelseite, wie der Digitale Zwilling sie im Buch
# setzt („Kurzgeschichten“, „Novelle“, „Kurzgeschichte“). Die Chronik zeigt
# stattdessen ihre Zeitspanne. Gilt, solange ein Werk keine eigene hat.
GATTUNG_VORGABE = {"kurzgeschichte": "Kurzgeschichte", "band": "Kurzgeschichten", "chronik": "", "tagebuch": "Novelle"}


def werkart(werk: dict) -> str:
    """Wie das Werk gegenueber einem Verlag heisst: seine Gattung („Roman“),
    sonst die Werkart ohne die Auswahl, die in der Oberflaeche daneben steht."""

    gattung = werk["gattung"].strip()
    if gattung and gattung != GATTUNG_VORGABE[werk["typ"]]:
        return gattung
    if werk["typ"] == "band":
        return "Kurzgeschichtenband" if gattung else ""
    return TYPEN[werk["typ"]].split(" / ")[0]


# Alte und fremde Namen, die beim Einlesen auf einen Typ fuehren.
TYP_ALIAS = {"kurzgeschichten": "band", "erzaehlung": "band", "chronologie": "chronik", "sammlung": "band"}

# Breite x Hoehe in Millimetern. Die Buchformate sind die, die
# Druckdienstleister (BoD, epubli, tredition, KDP) ohne Aufpreis anbieten.
FORMATE = {
    "a5": {"name": "A5 (148 × 210 mm)", "breite": 148, "hoehe": 210},
    "12x19": {"name": "Taschenbuch 12 × 19 cm", "breite": 120, "hoehe": 190},
    "13.5x21.5": {"name": "Roman 13,5 × 21,5 cm", "breite": 135, "hoehe": 215},
    "14.8x21": {"name": "Hardcover 14,8 × 21 cm", "breite": 148, "hoehe": 210},
    "17x24": {"name": "Sachbuch 17 × 24 cm", "breite": 170, "hoehe": 240},
    "21x21": {"name": "Quadrat 21 × 21 cm", "breite": 210, "hoehe": 210},
    "a4": {"name": "A4 (210 × 297 mm)", "breite": 210, "hoehe": 297},
}

SCHRIFTEN = {
    "sourceserif": {"name": "Source Serif 4", "familie": "Source Serif", "datei": "SourceSerif",
                    "beschreibung": "Ruhig und robust, gut für lange Strecken und kleine Grade."},
    "ebgaramond": {"name": "EB Garamond", "familie": "EB Garamond", "datei": "EBGaramond",
                   "beschreibung": "Klassische Renaissance-Antiqua für literarische Texte."},
    "cormorant": {"name": "Cormorant Garamond", "familie": "Cormorant", "datei": "Hausschrift",
                  "beschreibung": "Fein und elegant, braucht etwas mehr Schriftgröße."},
    "lora": {"name": "Lora", "familie": "Lora", "datei": "Lora",
             "beschreibung": "Zeitgenössisch, weich, gut am Bildschirm."},
    "alegreya": {"name": "Alegreya", "familie": "Alegreya", "datei": "Alegreya",
                 "beschreibung": "Lebendig und kalligrafisch, für Erzählungen."},
}
AUSZEICHNUNGSSCHRIFT = {"name": "Open Sans", "familie": "Open Sans", "datei": "OpenSans"}

STILE = {
    "klassisch": "Klassisch – Titel in der Mitte, großer Anfangsbuchstabe",
    "modern": "Modern – Titel links, klare serifenlose Akzente",
    "ruhig": "Ruhig – viel Freiraum, ohne Schmuck",
}

SATZ_VORGABE = {
    "format": "12x19",
    "schrift": "sourceserif",
    "stil": "klassisch",
    "grad": 10.5,           # Schriftgroesse in pt
    "durchschuss": 1.42,    # Zeilenabstand als Faktor
    "blocksatz": True,
    "silbentrennung": True,
    "mikrotypografie": True,
    "initial": True,        # Initial am Anfang jedes Kapitels
    "kolumnentitel": True,  # lebende Kolumnentitel
    "seitenzahlen": True,
    "titelei": True,        # Schmutztitel, Titel, Impressum
    "inhaltsverzeichnis": True,
    "kapitel_rechts": True, # Kapitel beginnen auf einer rechten Seite
    "anschnitt": 3,         # mm Beschnittzugabe im Druck-PDF
    "schnittmarken": True,
    "zeitleiste_sortieren": True,
    "zeitleiste_stil": "kapitel",   # kapitel | linie | spalten
    "zeitachse": True,              # Jahresachse ueber jedem Chronik-Kapitel
    "bildplaetze_zeigen": False,    # offene Bildplaetze im Druck als Fläche zeigen
    "akzentfarbe": "#b4623a",
    "ki_bildmarke": "bild",         # bild = an jedem KI-Bild | nachweis = nur im Bildnachweis
    "bildnachweis": True,           # Bildnachweis im Impressum
    "druckvermerk": "",             # Platz freihalten fuer den Vermerk des Druckdienstleisters: "" | unten | oben
}

# Herstellung: fuer welchen Druckdienst, welche Bindung, welches Papier, und
# wie der Umschlag aussieht. Die Vorgaben der Druckdienste stehen in druck.py.
DRUCKDIENSTE = {
    "allgemein": "Eigene Druckerei",
    "bod": "BoD – Books on Demand",
    "kdp": "Amazon KDP",
    "tolino": "tolino media",
    "epubli": "epubli",
}
UMSCHLAG_STILE = {
    "typografisch": "Typografisch",
    "bild": "Titelbild",
    "farbe": "Farbfläche",
}
DRUCK_VORGABE = {
    "dienst": "allgemein",
    "bindung": "softcover",      # softcover | hardcover
    "papier": "creme",           # weiss | creme
    "innen": "sw",               # sw (Schwarz-Weiss) | farbig
    "ruecken_mm": 0.0,           # eigener Wert aus dem Umschlagrechner; 0 = aus der Seitenzahl
    "beschnitt_mm": 0.0,         # Beschnitt des Umschlags; 0 = Vorgabe des Druckdienstes
    "umschlag_stil": "typografisch",
    "ruecken_richtung": "abwaerts",  # abwaerts (ISO 6357, international) | aufwaerts (traditionell deutsch)
    "barcode": "auto",           # auto (wie der Druckdienst) | eigen | dienst (Flaeche frei) | ohne
    "preis_zeigen": True,        # Ladenpreis auf der Rueckseite
    "vita_zeigen": False,        # Kurzvita auf der Rueckseite
}

# ------------------------------------------------- Veroeffentlichung, KI, Rechte
#
# Was neben dem Text in ein veroeffentlichtes Buch gehoert (Impressum,
# Herstellerangaben, Rechte, KI-Kennzeichnung) und was ein Verlag oder
# Vertrieb als Metadaten erwartet. Die Texte, die daraus im Buch werden,
# stehen in rechte.py.

KI_TEXT = {
    "": "Noch nicht angegeben",
    "ohne": "Texte ohne KI",
    "unterstuetzt": "Texte mit KI-Unterstützung",
    "generiert": "Texte vollständig mit KI generiert",
}
URHEBERRECHT = {
    "": "Noch nicht angegeben",
    "eigen": "Eigenes Werk, ohne KI",
    "hilfsmittel": "KI als Hilfsmittel",
    "inspiration": "KI als Inspiration",
    "beides": "KI als Hilfsmittel und als Inspiration",
    "generiert": "Vollständige Textgenerierung durch KI",
}
BILD_HERKUNFT = {
    "": "Noch nicht angegeben",
    "eigen": "Ohne KI – eigenes Foto oder eigene Zeichnung",
    "ki_bearbeitet": "Eigenes Bild, mit KI verändert",
    "ki_generiert": "Mit KI generiert",
    "fremd": "Fremdes Bild (Lizenz, Archiv, Agentur)",
}
FIKTION = {
    "": "Kein Hinweis",
    "fiktion": "Fiktion – Personen und Handlung erfunden",
    "begebenheit": "Nach wahren Begebenheiten, frei gestaltet",
    "eigen": "Eigener Hinweis",
}

ANGABEN_VORGABE = {
    # Impressum und Hersteller
    "klarname": "",        # buergerlicher Name, wenn "autor" ein Pseudonym ist
    "anschrift": "",       # Postanschrift (Impressum, Herstellerangabe)
    "kontakt": "",         # E-Mail oder Website (Herstellerangabe)
    "auflage": "",         # z. B. "1. Auflage"
    "band": "",            # Bandnummer in der Reihe
    "isbn_ebook": "",      # eigene ISBN fuer das E-Book
    "druckerei": "",       # Druck und Bindung
    "lektorat": "",
    "korrektorat": "",
    "umschlag": "",        # Umschlaggestaltung
    "satzvermerk": "",     # Satz (leer = Name des Autors)
    "sprache": "de",
    "dnb_hinweis": True,   # Bibliografische Information der DNB
    "tdm_vorbehalt": True, # Nutzungsvorbehalt Text und Data Mining (§ 44b UrhG)
    "fiktion": "",
    "fiktion_text": "",
    # Verlag und Handel (Exposé, Metadatenblatt)
    "genre": "",
    "thema": "",           # Thema-Klassifikation, z. B. FBA
    "schlagwoerter": "",
    "zielgruppe": "",
    "kurzbeschreibung": "", # Pitch, 1-3 Saetze
    "synopsis": "",        # Inhalt mit Ende, fuer den Verlag
    "vita": "",
    "vergleichstitel": "",
    "preis_druck": "",
    "preis_ebook": "",
    "erscheinungstermin": "",
    "barrierefreiheit": "",  # eigene Zusammenfassung fuer das E-Book
}
KI_VORGABE = {
    "text": "",            # KI_TEXT
    "urheberrecht": "",    # URHEBERRECHT
    "werkzeuge": "",       # z. B. "Claude (Anthropic) im Digitalen Zwilling"
    "erlaeuterung": "",    # eigene Worte, erscheint im Hinweis
}

GRENZEN = {
    "titel": 300,
    "kurz": 2000,
    "text": 2_000_000,
    "teile": 2000,
    "eintraege": 2000,
}

_FARBE = re.compile(r"^#[0-9a-fA-F]{6}$")


def neue_kennung() -> str:
    return secrets.token_hex(4)


def _ganzzahl(wert) -> int:
    try:
        return int(wert or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def _eindeutig(liste: list[dict]) -> list[dict]:
    """Jeder Teil braucht eine eigene Kennung: Die Oberflaeche findet ihn
    daran (Auswahl, Loeschen, Vorschau). Doppelte - etwa nach dem Anhaengen
    einer Sicherung desselben Werks - bekommen eine neue."""

    gesehen: set[str] = set()
    for teil in liste:
        while teil["id"] in gesehen:
            teil["id"] = neue_kennung()
        gesehen.add(teil["id"])
    return liste


def _text(wert, grenze) -> str:
    if wert is None:
        return ""
    return str(wert).replace("\r\n", "\n").replace("\r", "\n")[:grenze]


def _bild(wert) -> dict | None:
    if not isinstance(wert, dict) or not (wert.get("datei") or wert.get("beschreibung")):
        return None
    lage = wert.get("lage") if wert.get("lage") in {"oben", "unten", "seite", "ganzseitig"} else "oben"
    return {
        "datei": _text(wert.get("datei"), 200),
        "beschreibung": _text(wert.get("beschreibung"), GRENZEN["kurz"]),
        "unterschrift": _text(wert.get("unterschrift"), GRENZEN["kurz"]),
        "lage": lage,
    }


def _auswahl(wert, erlaubt: dict, vorgabe: str = "") -> str:
    return wert if isinstance(wert, str) and wert in erlaubt else vorgabe


def _angaben(wert) -> dict:
    wert = wert if isinstance(wert, dict) else {}
    angaben = {}
    for schluessel, vorgabe in ANGABEN_VORGABE.items():
        neu = wert.get(schluessel, vorgabe)
        if isinstance(vorgabe, bool):
            angaben[schluessel] = bool(neu)
        else:
            grenze = GRENZEN["kurz"] * 5 if schluessel in ("synopsis", "vita") else GRENZEN["kurz"]
            angaben[schluessel] = _text(neu, grenze)
    angaben["fiktion"] = _auswahl(angaben["fiktion"], FIKTION)
    if not re.match(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$", angaben["sprache"]):
        angaben["sprache"] = "de"
    return angaben


def _ki(wert) -> dict:
    wert = wert if isinstance(wert, dict) else {}
    return {
        "text": _auswahl(wert.get("text"), KI_TEXT),
        "urheberrecht": _auswahl(wert.get("urheberrecht"), URHEBERRECHT),
        "werkzeuge": _text(wert.get("werkzeuge"), 300),
        "erlaeuterung": _text(wert.get("erlaeuterung"), GRENZEN["kurz"]),
    }


def _sprachpruefung(wert) -> dict:
    """Befunde der Rechtschreibpruefung, die in diesem Werk bewusst so bleiben."""
    wert = wert if isinstance(wert, dict) else {}
    ignoriert = wert.get("ignoriert") if isinstance(wert.get("ignoriert"), list) else []
    return {"ignoriert": list(dict.fromkeys(k for k in ignoriert if isinstance(k, str) and re.fullmatch(r"[0-9a-f]{16}", k)))[-5000:]}


def _bildangaben(wert) -> dict:
    """Herkunft und Rechte je Bilddatei - gilt ueberall, wo die Datei steht."""
    wert = wert if isinstance(wert, dict) else {}
    ergebnis = {}
    for name, angabe in list(wert.items())[:2000]:
        if not isinstance(angabe, dict) or not isinstance(name, str) or not name or len(name) > 200:
            continue
        ergebnis[name] = {
            "herkunft": _auswahl(angabe.get("herkunft"), BILD_HERKUNFT),
            "werkzeug": _text(angabe.get("werkzeug"), 200),
            "urheber": _text(angabe.get("urheber"), 300),
            "lizenz": _text(angabe.get("lizenz"), 300),
            "alttext": _text(angabe.get("alttext"), 600),
        }
    return ergebnis


def _teil(wert) -> dict:
    wert = wert if isinstance(wert, dict) else {}
    return {
        "id": _text(wert.get("id"), 40) or neue_kennung(),
        "titel": _text(wert.get("titel"), GRENZEN["titel"]),
        "untertitel": _text(wert.get("untertitel"), GRENZEN["titel"]),
        "gruppe": _text(wert.get("gruppe"), GRENZEN["titel"]),
        "text": _text(wert.get("text"), GRENZEN["text"]),
        "bild": _bild(wert.get("bild")),
    }


def _eintrag(wert) -> dict:
    wert = wert if isinstance(wert, dict) else {}
    return {
        "id": _text(wert.get("id"), 40) or neue_kennung(),
        "datum": _text(wert.get("datum"), 120),
        "titel": _text(wert.get("titel"), GRENZEN["titel"]),
        "zusatz": _text(wert.get("zusatz") or wert.get("kategorie"), 200),
        "text": _text(wert.get("text"), GRENZEN["text"]),
        "bild": _bild(wert.get("bild")),
        "hervorheben": bool(wert.get("hervorheben")),
    }


def als_eintraege(teile: list[dict]) -> list[dict]:
    """Kapitel -> Zeitleisten-Eintraege (Jahreszahl aus dem Titel, Untertitel
    als Zusatz). Gleiche Regel wie beim Typwechsel in der Oberflaeche."""

    return [{"id": t.get("id"), "datum": (re.search(r"\b\d{3,4}\b", t.get("titel") or "") or [""])[0],
             "zusatz": t.get("untertitel") or "", "titel": t.get("titel") or "", "text": t.get("text") or "",
             "bild": t.get("bild")} for t in teile if (t.get("text") or "").strip() or t.get("titel")]


def als_teile(eintraege: list[dict]) -> list[dict]:
    """Zeitleisten-Eintraege -> Kapitel (Zusatz oder Datum als Untertitel)."""

    return [{"id": e.get("id"), "titel": e.get("titel") or "", "untertitel": e.get("zusatz") or e.get("datum") or "",
             "gruppe": "", "text": e.get("text") or "", "bild": e.get("bild")} for e in eintraege]


def zeitleiste(werk: dict) -> list[dict]:
    """Die Eintraege einer Chronik in Buchreihenfolge (nach Datum, wenn so eingestellt)."""

    eintraege = list(werk["eintraege"])
    if werk["satz"].get("zeitleiste_sortieren"):
        eintraege.sort(key=lambda e: sortierschluessel(e["datum"]))
    return eintraege


def aktive_liste(werk: dict) -> list[dict]:
    """Was gesetzt wird: die Zeitleiste einer Chronik, sonst die Kapitel.
    (Nach einem Typwechsel bleibt die andere Liste als Rueckweg gespeichert.)"""

    return werk["eintraege"] if werk["typ"] == "chronik" else werk["teile"]


def _satz(wert) -> dict:
    wert = wert if isinstance(wert, dict) else {}
    satz = dict(SATZ_VORGABE)
    for schluessel, vorgabe in SATZ_VORGABE.items():
        if schluessel not in wert:
            continue
        neu = wert[schluessel]
        if isinstance(vorgabe, bool):
            satz[schluessel] = bool(neu)
        elif isinstance(vorgabe, float):
            try:
                satz[schluessel] = float(neu)
            except (TypeError, ValueError):
                pass
        elif isinstance(vorgabe, int):
            try:
                satz[schluessel] = int(neu)
            except (TypeError, ValueError):
                pass
        else:
            satz[schluessel] = str(neu)
    if satz["format"] not in FORMATE:
        satz["format"] = SATZ_VORGABE["format"]
    if satz["schrift"] not in SCHRIFTEN:
        satz["schrift"] = SATZ_VORGABE["schrift"]
    if satz["stil"] not in STILE:
        satz["stil"] = SATZ_VORGABE["stil"]
    if satz["zeitleiste_stil"] not in {"kapitel", "linie", "spalten"}:
        satz["zeitleiste_stil"] = "kapitel"
    if satz["ki_bildmarke"] not in {"bild", "nachweis"}:
        satz["ki_bildmarke"] = "bild"
    if satz["druckvermerk"] not in {"", "unten", "oben"}:
        satz["druckvermerk"] = ""
    if not _FARBE.match(satz["akzentfarbe"]):
        satz["akzentfarbe"] = SATZ_VORGABE["akzentfarbe"]
    satz["grad"] = min(16.0, max(7.0, satz["grad"]))
    satz["durchschuss"] = min(2.0, max(1.1, satz["durchschuss"]))
    satz["anschnitt"] = min(5, max(0, satz["anschnitt"]))
    return satz


def _druck(wert) -> dict:
    wert = wert if isinstance(wert, dict) else {}
    druck = dict(DRUCK_VORGABE)
    for schluessel, vorgabe in DRUCK_VORGABE.items():
        if schluessel not in wert:
            continue
        neu = wert[schluessel]
        if isinstance(vorgabe, bool):
            druck[schluessel] = bool(neu)
        elif isinstance(vorgabe, float):
            try:
                druck[schluessel] = float(neu or 0)
            except (TypeError, ValueError):
                pass
        else:
            druck[schluessel] = str(neu)
    erlaubt = {"dienst": DRUCKDIENSTE, "bindung": {"softcover", "hardcover"}, "papier": {"weiss", "creme"},
               "innen": {"sw", "farbig"}, "umschlag_stil": UMSCHLAG_STILE, "barcode": {"auto", "eigen", "dienst", "ohne"},
               "ruecken_richtung": {"abwaerts", "aufwaerts"}}
    for schluessel, werte in erlaubt.items():
        if druck[schluessel] not in werte:
            druck[schluessel] = DRUCK_VORGABE[schluessel]
    druck["ruecken_mm"] = round(min(120.0, max(0.0, druck["ruecken_mm"])), 2)
    druck["beschnitt_mm"] = round(min(25.0, max(0.0, druck["beschnitt_mm"])), 2)
    return druck


def normalisiere(werk: dict) -> dict:
    werk = werk if isinstance(werk, dict) else {}
    typ = TYP_ALIAS.get(werk.get("typ"), werk.get("typ"))
    typ = typ if typ in TYPEN else "kurzgeschichte"
    teile = werk.get("teile") if isinstance(werk.get("teile"), list) else []
    eintraege = werk.get("eintraege") if isinstance(werk.get("eintraege"), list) else []
    ergebnis = {
        "id": werk.get("id"),
        "version": 1,
        "typ": typ,
        "titel": _text(werk.get("titel"), GRENZEN["titel"]),
        "untertitel": _text(werk.get("untertitel"), GRENZEN["titel"]),
        "autor": _text(werk.get("autor"), GRENZEN["titel"]),
        # Fehlt das Feld (aeltere Werke, neues Werk), gilt die Vorgabe des Typs;
        # ein bewusst geleertes Feld bleibt leer.
        "gattung": _text(werk["gattung"], 80) if isinstance(werk.get("gattung"), str) else GATTUNG_VORGABE[typ],
        "reihe": _text(werk.get("reihe"), GRENZEN["titel"]),
        "jahr": _text(werk.get("jahr"), 20),
        "verlag": _text(werk.get("verlag"), GRENZEN["titel"]),
        "isbn": _text(werk.get("isbn"), 40),
        "widmung": _text(werk.get("widmung"), GRENZEN["kurz"]),
        "vorbemerkung": _text(werk.get("vorbemerkung"), 200_000),
        "nachwort": _text(werk.get("nachwort"), 200_000),
        "klappentext": _text(werk.get("klappentext"), GRENZEN["kurz"] * 2),
        "impressum": _text(werk.get("impressum"), GRENZEN["kurz"] * 2),
        "titelbild": _bild(werk.get("titelbild")),
        "angaben": _angaben(werk.get("angaben")),
        "ki": _ki(werk.get("ki")),
        "sprachpruefung": _sprachpruefung(werk.get("sprachpruefung")),
        "bilder": _bildangaben(werk.get("bilder")),
        "quelle": _text(werk.get("quelle"), 200),
        "teile": _eindeutig([_teil(t) for t in teile[: GRENZEN["teile"]]]),
        "eintraege": _eindeutig([_eintrag(e) for e in eintraege[: GRENZEN["eintraege"]]]),
        "satz": _satz(werk.get("satz")),
        "druck": _druck(werk.get("druck")),
        "geaendert": _ganzzahl(werk.get("geaendert")),
        # Zaehlt jedes Speichern: Daran erkennt der Server, dass eine Oberflaeche
        # auf einem veralteten Stand weiterschreiben wuerde (zweites Fenster, Laptop).
        "fassung": _ganzzahl(werk.get("fassung")),
    }
    if typ != "chronik" and not ergebnis["teile"]:
        ergebnis["teile"] = [_teil({"titel": "" if typ == "kurzgeschichte" else "Erste Geschichte"})]
    return ergebnis


def neues_werk(typ: str, titel: str = "") -> dict:
    werk = {"typ": typ, "titel": titel}
    if typ == "chronik":
        werk["eintraege"] = [{"datum": "", "titel": "Erster Eintrag", "text": ""}]
    if typ == "tagebuch":
        werk["teile"] = [{"titel": "Erster Abschnitt", "text": "### Montag, 3. März\n\n"}]
    return normalisiere(werk)


# ------------------------------------------------------------ Datumsordnung

_MONATE = {
    "jan": 1, "januar": 1, "jänner": 1, "feb": 2, "februar": 2, "mär": 3, "maerz": 3, "märz": 3,
    "apr": 4, "april": 4, "mai": 5, "jun": 6, "juni": 6, "jul": 7, "juli": 7, "aug": 8,
    "august": 8, "sep": 9, "sept": 9, "september": 9, "okt": 10, "oktober": 10,
    "nov": 11, "november": 11, "dez": 12, "dezember": 12,
}
# Ungefaehre Zeitangaben innerhalb eines Jahres (als Monat; halbe Monate, damit
# "Herbst" hinter "September" und vor "Oktober" steht).
_ZEITRAEUME = {
    "anfang": 0.5, "beginn": 0.5, "frühjahr": 3.5, "frühling": 3.5, "fruehjahr": 3.5, "fruehling": 3.5,
    "mitte": 6.5, "sommer": 6.5, "herbst": 9.5, "ende": 11.5, "winter": 12.5,
}


def sortierschluessel(datum: str) -> tuple:
    """Ordnet freie Datumsangaben: "1989", "9. November 1989",
    "11.09.2001", "Frühjahr 1945", "300 v. Chr.", "um 1500", "12. Jahrhundert".

    Unbekanntes landet hinten, in der Reihenfolge, in der es steht.
    """

    text = (datum or "").strip().lower()
    if not text:
        return (1, 0, 0, 0)
    vorzeichen = -1 if re.search(r"v\.\s*chr|vor christus|\bbc\b", text) else 1
    tmj = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(-?\d{1,5})", text)
    if tmj:
        return (0, vorzeichen * int(tmj.group(3)), int(tmj.group(2)), int(tmj.group(1)))
    # 1989-11-09 oder 1989-11 - aber nicht der Zeitraum 1914-1918 (Monat 19).
    iso = re.search(r"(?<!\d)(-?\d{3,5})-(0?[1-9]|1[0-2])(?!\d)(?:-(\d{1,2})(?!\d))?", text)
    if iso:
        return (0, int(iso.group(1)), int(iso.group(2)), int(iso.group(3) or 0))
    jahrhundert = re.search(r"(?<!\d)(\d{1,2})\.\s*(?:jahrhundert|jh)", text)
    if jahrhundert:
        n = int(jahrhundert.group(1))
        return (0, -100 * n if vorzeichen < 0 else 100 * (n - 1) + 1, 0, 0)
    # Eine ganze Zahl, die keine Tageszahl ist: in „14. Oktober 1962“ also 1962, nicht die 1 aus „14.“.
    jahr = re.search(r"(?<!\d)(\d{1,5})(?!\d|\s*\.)", text)
    monat = 0
    for wort in re.findall(r"[a-zäöü]+", text):
        if wort in _MONATE:
            monat = _MONATE[wort]
            break
    if not monat:
        monat = next((_ZEITRAEUME[w] for w in re.findall(r"[a-zäöü]+", text) if w in _ZEITRAEUME), 0)
    tag = 0
    tag_treffer = re.search(r"(?<!\d)(\d{1,2})\.", text)
    if tag_treffer and monat:
        tag = int(tag_treffer.group(1))
    if not jahr:
        return (1, 0, monat, tag)          # „1. Mai“ ohne Jahr: hinten, aber in der Folge des Kalenders
    return (0, vorzeichen * int(jahr.group(1)), monat, tag)

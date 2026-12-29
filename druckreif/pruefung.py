"""Die Druckpruefung: was vor der Veroeffentlichung auffallen muss.

Keine KI, nur Regeln, die sich begruenden lassen. Jede Meldung hat eine
Stufe:

``fehler``   so nicht in den Druck (fehlendes Bild, zu grobe Aufloesung)
``warnung``  sehr wahrscheinlich ungewollt (offenes Anfuehrungszeichen,
             doppeltes Wort, Eintrag ohne Datum)
``hinweis``  Information (Umfang, Rueckenbreite, Bogenzahl)

und einen Ort (``teil``/``eintrag`` mit Kennung), damit die Oberflaeche
direkt an die Stelle springen kann.
"""

from __future__ import annotations

import re

from . import auszeichnung, druck, modell, rechte, satz as satzmodul, speicher

MIN_DPI_DRUCK = 300
MIN_DPI_GRENZE = 200

_DOPPELWORT = re.compile(r"\b(\w{2,})\s+\1\b", re.IGNORECASE)
# Im Deutschen richtig doppelt: Relativpronomen und Artikel („die die“,
# „Haben Sie sie gesehen?“), nach Komma oder Praeposition auch „der der“,
# „den den“, „dem dem“ („auf der der Fluss“, „ein Mann, der der Frau half“).
_IMMER_RICHTIG = {"die", "das", "sie", "ha", "na"}
_NACH_KOMMA_RICHTIG = {"der", "den", "dem", "des"}
_PRAEPOSITIONEN = set("""an auf aus bei bis durch für gegen hinter in mit nach neben ohne seit über um unter von vor
    während wegen zu zwischen trotz statt dank laut gegenüber entlang innerhalb außerhalb oberhalb unterhalb
    jenseits diesseits mittels samt nebst""".split())


def _doppelt_richtig(absatz: str, treffer) -> bool:
    wort = treffer.group(1).lower()
    if wort in _IMMER_RICHTIG:
        return True
    if wort not in _NACH_KOMMA_RICHTIG:
        return False
    davor = absatz[:treffer.start()].rstrip()
    return davor.endswith(",") or (davor.split()[-1].lower() in _PRAEPOSITIONEN if davor.split() else False)
_RESTE = re.compile(r"(?<!\*)\*(?!\*)|(?<!_)_(?!_)|\[\s*\]|\{\{|\}\}|\bTODO\b|\bXXX\b|\[Platzhalter|\[\.\.\.\]")
_ENTWURFSMARKER = re.compile(r"\[(?:[A-ZÄÖÜ][^\]]{0,40})\]")
_LEERE_DIALOGE = re.compile(r"„\s*“")


def _meldung(stufe, text, ort=None, art=None, kennung=None):
    return {"stufe": stufe, "text": text, "ort": ort or "Werk", "art": art, "id": kennung}


def _druckmeldung(stufe, text, abschnitt):
    """Befund zu Druck oder Umschlag - fuehrt in der Gestaltung an den passenden Abschnitt."""
    meldung = _meldung(stufe, text, "Gestaltung", "gestaltung")
    meldung["abschnitt"] = abschnitt
    return meldung


def _bildgroesse(werk, datei):
    try:
        pfad = speicher.bildpfad(werk["id"], datei)
    except speicher.NichtGefunden:
        return None
    try:
        return satzmodul.bildgroesse(pfad)
    except Exception:  # noqa: BLE001 - beschaedigte Datei: als fehlend melden
        return None


def _bild_pruefen(werk, bild, ort, art, kennung, breite_mm, meldungen):
    if not bild:
        return
    if not bild.get("datei"):
        text = "Offener Bildplatz"
        if bild.get("beschreibung"):
            text += f": „{bild['beschreibung'][:90]}“"
        meldungen.append(_meldung("warnung", text + " – im Druck erscheint hier nichts.", ort, art, kennung))
        return
    groesse = _bildgroesse(werk, bild["datei"])
    if not groesse:
        meldungen.append(_meldung("fehler", f"Bild {bild['datei']} fehlt oder ist beschädigt.", ort, art, kennung))
        return
    zielbreite = breite_mm * (0.45 if bild.get("lage") == "seite" else 1.0)
    dpi = groesse[0] / (zielbreite / 25.4)
    if dpi < MIN_DPI_GRENZE:
        meldungen.append(_meldung("fehler", f"Bild {bild['datei']} hat im Druck nur {dpi:.0f} dpi "
                                  f"({groesse[0]} × {groesse[1]} px). Für {zielbreite:.0f} mm Breite braucht es "
                                  f"mindestens {int(zielbreite / 25.4 * MIN_DPI_DRUCK)} px.", ort, art, kennung))
    elif dpi < MIN_DPI_DRUCK:
        meldungen.append(_meldung("warnung", f"Bild {bild['datei']}: {dpi:.0f} dpi im Druck – 300 dpi sind "
                                  "der Standard für scharfe Bilder.", ort, art, kennung))


def _text_pruefen(text, ort, art, kennung, werk, meldungen, breite_mm=None):
    if not text.strip():
        meldungen.append(_meldung("warnung", "Kein Text.", ort, art, kennung))
        return
    for block in auszeichnung.bloecke(text):
        if block["art"] == "bild":
            if _bildgroesse(werk, block["datei"]) is None:
                meldungen.append(_meldung("fehler", f"Im Text verwendetes Bild {block['datei']} fehlt.", ort, art, kennung))
            elif breite_mm:
                # Bilder im Text stehen in voller Textbreite: dafuer muss die Aufloesung reichen.
                _bild_pruefen(werk, {"datei": block["datei"]}, ort, art, kennung, breite_mm, meldungen)
            continue
        if block["art"] not in ("absatz", "zitat"):
            continue
        absatz = " ".join(block["zeilen"])
        treffer = next((t for t in _DOPPELWORT.finditer(absatz) if not _doppelt_richtig(absatz, t)), None)
        if treffer:
            meldungen.append(_meldung("warnung", f"Doppeltes Wort: „{treffer.group(0)}“", ort, art, kennung))
        elif treffer:
            meldungen.append(_meldung("hinweis", f"Wiederholung prüfen: „{treffer.group(0)}“", ort, art, kennung))
        gesetzt = auszeichnung.zeile(absatz, {"mikrotypografie": True})
        gesetzt = re.sub(r"<[^>]+>", "", gesetzt)
        auf, zu = gesetzt.count("„"), gesetzt.count("“")
        if auf != zu:
            meldungen.append(_meldung("warnung", f"Anführungszeichen unausgeglichen ({auf}× „ / {zu}× “) in: "
                                      f"„{absatz[:70]}…“", ort, art, kennung))
        if absatz.count("(") != absatz.count(")"):
            meldungen.append(_meldung("warnung", f"Klammer nicht geschlossen in: „{absatz[:70]}…“", ort, art, kennung))
        rest = _RESTE.search(re.sub(r"\*\*.+?\*\*|\*[^*\s][^*]*\*|_[^_\s][^_]*_", "", absatz))
        if rest:
            meldungen.append(_meldung("warnung", f"Übriggebliebenes Zeichen „{rest.group(0)}“ – Rest einer "
                                      "Auszeichnung oder Platzhalter?", ort, art, kennung))
        marker = _ENTWURFSMARKER.search(absatz)
        if marker:
            meldungen.append(_meldung("warnung", f"Entwurfsmarke {marker.group(0)} im Text.", ort, art, kennung))
        if _LEERE_DIALOGE.search(gesetzt):
            meldungen.append(_meldung("warnung", "Leeres Anführungszeichenpaar.", ort, art, kennung))
        if auszeichnung.woerter(absatz) > 350:
            meldungen.append(_meldung("hinweis", f"Sehr langer Absatz ({auszeichnung.woerter(absatz)} Wörter) – "
                                      "im Buch wirkt das wie eine graue Wand.", ort, art, kennung))


def isbn_gueltig(isbn: str) -> bool:
    """Pruefziffer einer ISBN-13 (oder ISBN-10)."""

    ziffern = re.sub(r"[\s-]", "", isbn or "").upper()
    if re.fullmatch(r"97[89]\d{10}", ziffern):
        summe = sum(int(z) * (1 if i % 2 == 0 else 3) for i, z in enumerate(ziffern[:12]))
        return (10 - summe % 10) % 10 == int(ziffern[12])
    if re.fullmatch(r"\d{9}[\dX]", ziffern):
        summe = sum((10 - i) * (10 if z == "X" else int(z)) for i, z in enumerate(ziffern))
        return summe % 11 == 0
    return False


_KI_WIDERSPRUCH = {
    ("ohne", "hilfsmittel"), ("ohne", "inspiration"), ("ohne", "beides"), ("ohne", "generiert"),
    ("unterstuetzt", "eigen"), ("unterstuetzt", "generiert"),
    ("generiert", "eigen"), ("generiert", "hilfsmittel"), ("generiert", "inspiration"), ("generiert", "beides"),
}


def verwendete_bilder(werk: dict) -> list[str]:
    """Alle Bilddateien, die im Werk gesetzt werden, in Lesereihenfolge."""

    return list(_bilder_mit_text(werk))


def _bilder_mit_text(werk: dict) -> dict[str, str]:
    """Bilddatei -> Unterschrift oder Bildbeschreibung (das, was E-Book und
    Webseite ohne eigenen Alternativtext als Alternativtext nehmen)."""

    bilder: dict[str, str] = {}

    def dazu(name, text=""):
        if name:
            bilder[name] = bilder.get(name) or (text or "").strip()

    def aus_text(text):
        for block in auszeichnung.bloecke(text):
            if block["art"] == "bild":
                dazu(block["datei"], block["unterschrift"])

    def aus_bild(bild):
        bild = bild or {}
        dazu(bild.get("datei"), bild.get("unterschrift") or bild.get("beschreibung"))

    aus_bild(werk.get("titelbild"))
    aus_text(werk["widmung"])
    aus_text(werk["vorbemerkung"])
    for teil in werk["eintraege"] if werk["typ"] == "chronik" else werk["teile"]:
        aus_bild(teil.get("bild"))
        aus_text(teil["text"])
    aus_text(werk["nachwort"])
    return bilder


def _veroeffentlichung_pruefen(werk: dict, meldungen: list) -> None:
    """Impressum, Herstellerangaben, ISBN, KI-Kennzeichnung, Bildrechte."""

    bereich = ["impressum"]   # Abschnitt der Ansicht, zu dem die Oberflaeche springt

    def melde(stufe, text):
        meldung = _meldung(stufe, text, "Veröffentlichung", "veroeffentlichung")
        meldung["abschnitt"] = bereich[0]
        meldungen.append(meldung)

    angaben, ki, s = werk["angaben"], werk["ki"], werk["satz"]

    # Impressum und Hersteller
    if not angaben["anschrift"].strip():
        melde("warnung", "Keine Postanschrift. Ein gedrucktes Buch braucht im Impressum Name und Anschrift "
                         "(Landespressegesetze), der Handel eine Herstellerangabe (GPSR).")
    if not angaben["kontakt"].strip():
        melde("hinweis", "Keine E-Mail-Adresse. Für die Herstellerangabe nach GPSR braucht es neben der "
                         "Anschrift eine elektronische Adresse.")
    elif "@" not in angaben["kontakt"]:
        melde("warnung", "Die Kontaktangabe ist keine E-Mail-Adresse – eine Webadresse allein genügt "
                         "für die Herstellerangabe nicht.")
    for name, isbn in (("Druckausgabe", werk["isbn"]), ("E-Book", angaben["isbn_ebook"])):
        if isbn.strip() and not isbn_gueltig(isbn):
            melde("fehler", f"ISBN {name} „{isbn}“ ist ungültig (Prüfziffer oder Länge).")
        elif isbn.strip() and len(re.sub(r"[\s-]", "", isbn)) == 10:
            melde("hinweis", f"ISBN {name} ist zehnstellig – seit 2007 gilt die ISBN-13.")
    if werk["isbn"].strip() and re.sub(r"[\s-]", "", werk["isbn"]) == re.sub(r"[\s-]", "", angaben["isbn_ebook"]):
        melde("fehler", "Druckausgabe und E-Book haben dieselbe ISBN – jede Ausgabe braucht eine eigene.")

    # KI-Kennzeichnung und Urheberrecht
    bereich[0] = "ki"
    if not ki["text"]:
        melde("warnung", "Keine Angabe zur KI-Nutzung. tolino media verlangt sie im Impressum, Verlage fragen "
                         "danach – unter „Veröffentlichung“ auswählen.")
    if not ki["urheberrecht"]:
        melde("hinweis", "Keine Angabe zum Urheberrecht (wie war KI beteiligt?).")
    if (ki["text"], ki["urheberrecht"]) in _KI_WIDERSPRUCH:
        melde("warnung", f"KI-Kennzeichnung „{modell.KI_TEXT[ki['text']]}“ und Urheberrecht "
                         f"„{modell.URHEBERRECHT[ki['urheberrecht']]}“ widersprechen sich.")
    if ki["text"] == "unterstuetzt" and not ki["werkzeuge"].strip():
        melde("hinweis", "Die eingesetzten KI-Werkzeuge sind nicht genannt – tolino media verlangt die Namen.")
    if "generiert" in (ki["text"], ki["urheberrecht"]):
        melde("warnung", "Vollständig KI-generierte Texte: kein Urheberrecht (gemeinfrei). BoD veröffentlicht "
                         "solche Bücher nicht, Amazon KDP verlangt die Angabe „AI-generated“.")

    # Bilder
    bereich[0] = "bilder"
    ki_bilder, ohne_herkunft, ohne_alt = [], [], []
    for datei, bildtext in _bilder_mit_text(werk).items():
        if _bildgroesse(werk, datei) is None:
            continue   # fehlt ganz - das meldet schon die Bildpruefung
        angabe = rechte.bildangabe(werk, datei)
        herkunft = angabe["herkunft"]
        if not angabe["alttext"].strip() and not bildtext:
            ohne_alt.append(datei)
        if not herkunft:
            ohne_herkunft.append(datei)
        elif herkunft == "fremd" and not (angabe["urheber"].strip() and angabe["lizenz"].strip()):
            melde("warnung", f"Bild {datei}: fremdes Bild ohne Urheber oder Lizenz.")
        elif herkunft in rechte.BILD_MARKE:
            ki_bilder.append(datei)
            if not angabe["werkzeug"].strip():
                melde("hinweis", f"Bild {datei}: KI-Werkzeug nicht genannt.")
    # Viele Bilder ohne Angabe: eine Meldung statt einer je Bild.
    if len(ohne_herkunft) == 1:
        melde("warnung", f"Bild {ohne_herkunft[0]}: Herkunft nicht angegeben (ohne KI, mit KI, fremd) – nötig "
                         "für KI-Kennzeichnung und Bildnachweis.")
    elif ohne_herkunft:
        melde("warnung", f"{len(ohne_herkunft)} Bilder ohne Herkunft (ohne KI, mit KI, fremd) – nötig für "
                         f"KI-Kennzeichnung und Bildnachweis: {', '.join(ohne_herkunft)}.")
    if len(ohne_alt) == 1:
        melde("hinweis", f"Bild {ohne_alt[0]}: kein Alternativtext und keine Bildbeschreibung – im E-Book bleibt "
                         "es für Screenreader stumm.")
    elif ohne_alt:
        melde("hinweis", f"{len(ohne_alt)} Bilder ohne Alternativtext und ohne Bildbeschreibung – im E-Book "
                         f"bleiben sie für Screenreader stumm: {', '.join(ohne_alt)}.")
    if ki_bilder and s["ki_bildmarke"] == "nachweis" and werk["typ"] == "chronik":
        melde("warnung", "Chronik mit KI-Bildern, die nur im Bildnachweis gekennzeichnet sind. In Sachtexten "
                         "sollten realistisch wirkende KI-Bilder am Bild selbst gekennzeichnet sein (KI-Verordnung, Art. 50).")
    if ki_bilder and ki["text"] == "ohne":
        melde("hinweis", "Texte ohne KI, aber KI-Bilder im Buch: das BoD-Label „100 % Autor*in · ohne KI“ "
                         "passt dann nicht mehr.")


NORMSEITE = 1800   # 30 Zeilen zu 60 Anschlaegen


def umfang(werk: dict) -> dict:
    """Woerter, Zeichen, Normseiten, Lesezeit - gezaehlt wird, was gesetzt wird."""

    texte = [t["text"] for t in modell.aktive_liste(werk)] + [werk["vorbemerkung"], werk["nachwort"]]
    woerter = sum(auszeichnung.woerter(t) for t in texte)
    zeichen = sum(len(t) for t in texte)
    return {
        "woerter": woerter,
        "zeichen": zeichen,
        "normseiten": max(1, round(zeichen / NORMSEITE)) if zeichen else 0,
        "lesezeit_min": max(1, round(woerter / 230)),
    }


def pruefe(werk: dict, mit_satz: bool = True) -> dict:
    meldungen: list[dict] = []
    s = werk["satz"]
    spiegel = satzmodul.satzspiegel(s)
    breite = spiegel["textbreite"]

    if not werk["titel"].strip():
        meldungen.append(_meldung("fehler", "Das Werk hat keinen Titel."))
    if not werk["autor"].strip():
        meldungen.append(_meldung("warnung", "Kein Autor angegeben – Titelseite und Impressum bleiben leer."))
    _veroeffentlichung_pruefen(werk, meldungen)
    _bild_pruefen(werk, werk.get("titelbild"), "Titelbild", None, None, breite * 0.7, meldungen)

    # Widmung, Vor- und Nachwort: dieselben Pruefungen wie im Hauptteil, nur leer ist hier in Ordnung.
    for schluessel, ort in (("widmung", "Widmung"), ("vorbemerkung", "Vorbemerkung"), ("nachwort", "Nachwort")):
        if (werk.get(schluessel) or "").strip():
            _text_pruefen(werk[schluessel], ort, "texte", None, werk, meldungen, breite)

    for nummer, teil in enumerate([] if werk["typ"] == "chronik" else werk["teile"], start=1):
        ort = teil["titel"] or f"Teil {nummer}"
        if werk["typ"] in ("band", "tagebuch") and not teil["titel"].strip():
            meldungen.append(_meldung("warnung", "Geschichte ohne Titel.", ort, "teil", teil["id"]))
        _text_pruefen(teil["text"], ort, "teil", teil["id"], werk, meldungen, breite)
        _bild_pruefen(werk, teil.get("bild"), ort, "teil", teil["id"], breite, meldungen)

    if werk["typ"] == "chronik":
        gesehen = {}
        vorher = None
        for nummer, eintrag in enumerate(werk["eintraege"], 1):
            ort = " ".join(x for x in (eintrag["datum"], eintrag["titel"]) if x.strip()) or f"Eintrag {nummer}"
            schluessel = modell.sortierschluessel(eintrag["datum"])
            if not eintrag["datum"].strip():
                meldungen.append(_meldung("warnung", "Eintrag ohne Datum – er steht in der Zeitleiste am Ende.",
                                          ort, "eintrag", eintrag["id"]))
            elif schluessel[0]:
                meldungen.append(_meldung("warnung", f"Datum „{eintrag['datum']}“ ist nicht lesbar und wird "
                                          "nicht einsortiert.", ort, "eintrag", eintrag["id"]))
            if eintrag["datum"] and eintrag["datum"] in gesehen:
                meldungen.append(_meldung("hinweis", f"Zwei Einträge mit dem Datum „{eintrag['datum']}“.",
                                          ort, "eintrag", eintrag["id"]))
            gesehen[eintrag["datum"]] = True
            if not s["zeitleiste_sortieren"] and vorher and not schluessel[0] and not vorher[0] and schluessel < vorher:
                meldungen.append(_meldung("warnung", "Eintrag steht vor einem früheren Datum (Sortierung ist aus).",
                                          ort, "eintrag", eintrag["id"]))
            vorher = schluessel
            if not eintrag["titel"].strip():
                meldungen.append(_meldung("hinweis", "Eintrag ohne Titel.", ort, "eintrag", eintrag["id"]))
            if eintrag["text"].strip():
                _text_pruefen(eintrag["text"], ort, "eintrag", eintrag["id"], werk, meldungen, breite)
            elif not (eintrag.get("bild") or {}).get("datei"):
                meldungen.append(_meldung("hinweis", "Eintrag ohne Text und Bild – im Buch steht auf seiner Seite "
                                          "nur die Überschrift.", ort, "eintrag", eintrag["id"]))
            _bild_pruefen(werk, eintrag.get("bild"), ort, "eintrag", eintrag["id"],
                          breite if s["zeitleiste_stil"] != "linie" else breite - 28, meldungen)

    umfang_ = umfang(werk)
    if mit_satz:
        try:
            dokument = satzmodul.seiten(werk, "druck")
            seiten = len(dokument.pages)
            umfang_["seiten"] = seiten
            druck.seiten_merken(werk, seiten)
            einstellung = druck.einstellungen(werk)
            teiler = einstellung["seiten_teiler"]
            rest = (-seiten) % teiler
            umfang_["seiten_bogen"] = seiten + rest
            masse = druck.masse(werk, seiten)
            umfang_["umschlag"] = {"dienst": einstellung["dienst_name"], "ruecken": masse["ruecken"],
                                   "breite": masse["gesamt_b"], "hoehe": masse["gesamt_h"],
                                   "eigener_ruecken": bool(werk["druck"]["ruecken_mm"])}
            if rest and teiler > 2:
                meldungen.append(_druckmeldung(
                    "hinweis", f"{seiten} Seiten. {einstellung['dienst_name']} druckt in Lagen zu {teiler} Seiten: "
                    + ("es kommt 1 Leerseite hinzu." if rest == 1 else f"es kommen {rest} Leerseiten hinzu."), "druck"))
            for befund in druck.pruefen(werk, seiten):
                meldungen.append(_druckmeldung(befund["stufe"], befund["text"], befund.get("abschnitt", "umschlag")))
            orte = {t["id"]: (t["titel"] or f"Teil {n}", "teil") for n, t in enumerate(werk["teile"], start=1)}
            orte.update({e["id"]: (" ".join(x for x in (e["datum"], e["titel"]) if x) or f"Eintrag {n}", "eintrag")
                         for n, e in enumerate(werk["eintraege"], start=1)})
            einheit = {"band": "dieser Geschichte", "kurzgeschichte": "der Geschichte",
                       "tagebuch": "dieses Abschnitts"}.get(werk["typ"], "dieses Kapitels")
            for befund in satzmodul.ausgangsseiten(dokument):
                ort, art = orte.get(befund["kennung"], (None, None))
                zeilen = "1 Zeile" if befund["zeilen"] == 1 else f"{befund['zeilen']} Zeilen"
                meldungen.append(_meldung(
                    "hinweis", f"Auf der letzten Seite {einheit} (S. {befund['seite']}) stehen nur {zeilen}. "
                    "Eine fast leere Seite wirkt im Buch verloren – ein Satz mehr oder weniger im Text behebt das.",
                    ort, art, befund["kennung"] if art else None))
            if seiten < 24 and werk["druck"]["dienst"] == "allgemein":
                meldungen.append(_druckmeldung("hinweis", "Unter 24 Seiten bieten die meisten Buchdienste keine "
                                               "Klebebindung an – als Heft (Rückstichheftung) drucken.", "druck"))
        except Exception as fehler:  # noqa: BLE001 - die Pruefung soll den Satzfehler zeigen, nicht abbrechen
            meldungen.append(_meldung("fehler", f"Der Satz ist fehlgeschlagen: {fehler}"))

    reihenfolge = {"fehler": 0, "warnung": 1, "hinweis": 2}
    meldungen.sort(key=lambda m: reihenfolge[m["stufe"]])
    return {
        "meldungen": meldungen,
        "umfang": umfang_,
        "zaehler": {stufe: sum(1 for m in meldungen if m["stufe"] == stufe) for stufe in reihenfolge},
    }

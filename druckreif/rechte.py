"""Was neben dem Text in ein veroeffentlichtes Buch gehoert.

Impressum, Herstellerangaben, Urheberrechtsvermerk, KI-Kennzeichnung,
Bildnachweis, Nutzungsvorbehalt fuer Text und Data Mining. Alle Vorlagen
(Druck, Bildschirm, E-Book, Lese-Webseite, Exposé) holen ihre Saetze von
hier, damit ein Buch ueberall dasselbe sagt.

Die Saetze liefert dieses Modul als reinen Text. Die Vorlagen escapen ihn
beim Einsetzen.

Rechtsstand und Quellen (Stand Dezember 2026) - fuer die Oberflaeche
und fuer jeden, der hier etwas aendert:

* Impressum im Druckwerk: Landespressegesetze (z. B. § 8 LPresseG BW,
  § 7 PresseG Berlin): Name und Anschrift von Verleger und Drucker,
  im Selbstverlag die des Verfassers.
* Herstellerangaben: Art. 9 VO (EU) 2023/988 (GPSR) - Name, Postanschrift
  und elektronische Adresse (eine Webadresse allein genuegt nicht).
  Druckdienstleister wie BoD oder tolino media setzen ihren eigenen
  Druck- und GPSR-Vermerk in das Impressum.
* KI-Kennzeichnung: Art. 50 VO (EU) 2024/1689 (KI-Verordnung), seit
  2. August 2026. Belletristik und redaktionell verantwortete Texte sind
  von der Text-Kennzeichnung in Art. 50 Abs. 4 in der Regel nicht erfasst.
  Fotorealistische KI-Bilder realer Personen, Orte oder Ereignisse
  ("Deepfakes") muessen erkennbar sein - in erkennbar kuenstlerischen
  Werken genuegt ein Hinweis, der den Genuss nicht stoert; in
  Sachtexten (etwa einer Chronik) gehoert er an das Bild.
  tolino media verlangt jeden KI-Einsatz mit Werkzeugnamen im Impressum
  und je Abbildung; BoD bietet die Label "100% Autor*in · ohne KI" und
  "KI-unterstuetzt" und veroeffentlicht ueberwiegend KI-generierte
  Buecher nicht; Amazon KDP fragt "AI-generated" beim Hochladen ab.
* Urheberrecht: § 2 Abs. 2 und § 7 UrhG (nur persoenliche geistige
  Schoepfungen eines Menschen), EuGH C-5/08 Infopaq und C-683/17
  Cofemel; OLG Frankfurt a. M., Urteil vom 1.10.2026, 11 U 2/26: eine
  menschliche Rohfassung bleibt geschuetzt, auch wenn spaeter KI
  beteiligt war - bei Zweifeln muss der Schaffensprozess dargelegt werden.
* Text und Data Mining: § 44b Abs. 3 UrhG, Formulierung nach
  Boersenverein und BoD; maschinenlesbar nach W3C TDMRep.
"""

from __future__ import annotations

import time


# ------------------------------------------------------------------ Feste Saetze

DNB_UEBERSCHRIFT = "Bibliografische Information der Deutschen Nationalbibliothek"
DNB_TEXT = ("Die Deutsche Nationalbibliothek verzeichnet diese Publikation in der Deutschen "
            "Nationalbibliografie; detaillierte bibliografische Daten sind im Internet über "
            "https://dnb.dnb.de abrufbar.")

TDM_TEXT = ("Die automatisierte Analyse des Werkes, um daraus Informationen insbesondere über "
            "Muster, Trends und Korrelationen gemäß § 44b UrhG („Text und Data Mining“) zu "
            "gewinnen, ist untersagt.")

FIKTION_TEXTE = {
    "fiktion": "Die Handlung und alle Personen dieses Buches sind frei erfunden. Ähnlichkeiten "
               "mit lebenden oder verstorbenen Personen sind zufällig und nicht beabsichtigt.",
    "begebenheit": "Dieses Buch folgt wahren Begebenheiten, gestaltet sie aber frei. Namen, "
                   "Personen und Einzelheiten sind teilweise verändert.",
}

# Kurzmarke an einem Bild und Formulierung im Bildnachweis
BILD_MARKE = {"ki_generiert": "KI-generiert", "ki_bearbeitet": "mit KI bearbeitet"}

# IPTC Digital Source Type - maschinenlesbare Herkunft fuer KI-Bilder
IPTC_QUELLE = {
    "ki_generiert": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia",
    "ki_bearbeitet": "http://cv.iptc.org/newscodes/digitalsourcetype/compositeWithTrainedAlgorithmicMedia",
}

# Kurzfassung auf den Auswahlkarten der Oberflaeche.
KI_TEXT_KURZ = {
    "ohne": "Kein generatives KI-Werkzeug am Text beteiligt.",
    "unterstuetzt": "KI hat geholfen – ausgearbeitet und verantwortet hast du.",
    "generiert": "Die KI hat die Texte geschrieben.",
}
URHEBERRECHT_KURZ = {
    "eigen": "Volle Urheberrechte bei dir.",
    "hilfsmittel": "Korrektur, Vorschläge, Überarbeitung. Volle Urheberrechte bei dir.",
    "inspiration": "Ideen, Anregungen, Fragmente. Volle Urheberrechte bei dir.",
    "beides": "Anregungen und Hilfe beim Überarbeiten. Volle Urheberrechte bei dir.",
    "generiert": "Nur Thema oder Stichworte von dir. Kein Urheberrecht – gemeinfrei.",
}

# Erklaerungen fuer die Oberflaeche: was die Wahl bedeutet und was im Buch steht.
URHEBERRECHT_ERKLAERUNG = {
    "eigen": "Ohne KI geschrieben. Das Werk ist deine persönliche geistige Schöpfung "
             "(§ 2 Abs. 2 UrhG). Volle Urheberrechte bei dir.",
    "hilfsmittel": "KI als Werkzeug, etwa für Rechtschreibung, Formulierungsvorschläge oder "
                   "Überarbeitung. Die schöpferische Leistung kommt von dir; nach OLG Frankfurt "
                   "a. M. (1.10.2026, 11 U 2/26) bleibt auch eine mit KI nachbearbeitete eigene "
                   "Rohfassung geschützt, solange deine Schöpfung prägend bleibt. "
                   "Volle Urheberrechte bei dir.",
    "inspiration": "KI für Ideen, Anregungen oder Textfragmente, aus denen du eigenständig ein "
                   "Werk schaffst. Ideen sind nicht schutzfähig; geschützt ist deine Ausarbeitung. "
                   "Volle Urheberrechte bei dir.",
    "beides": "Beides zusammen: Anregungen aus dem Austausch mit KI, KI-Hilfe beim Überarbeiten – "
              "Ausarbeitung, Umformulierung und Endfassung stammen von dir. "
              "Volle Urheberrechte bei dir.",
    "generiert": "Du gibst nur Thema oder Stichworte vor, die KI schreibt den Text. Es fehlt an "
                 "einer persönlichen geistigen Schöpfung (§ 2 Abs. 2, § 7 UrhG; EuGH C-5/08 "
                 "Infopaq): kein Urheberrecht, der Text ist gemeinfrei. Geschützt bleiben nur "
                 "eigene Bestandteile wie Vorwort, Nachwort oder eigene Bilder.",
}
KI_TEXT_ERKLAERUNG = {
    "ohne": "Im Impressum steht, dass die Texte ohne generative KI entstanden sind "
            "(entspricht dem BoD-Label „100 % Autor*in · ohne KI“, wenn auch die Bilder ohne KI sind).",
    "unterstuetzt": "Im Impressum steht ein kurzer Hinweis zur Entstehung mit den Werkzeugen – "
                    "tolino media verlangt das ausdrücklich, BoD bietet dafür das Label "
                    "„KI-unterstützt“.",
    "generiert": "Im Impressum steht, dass die Texte mit KI generiert wurden. BoD veröffentlicht "
                 "solche Bücher nicht, Amazon KDP fragt die Angabe beim Hochladen ab, tolino "
                 "media kann die Zahl begrenzen.",
}
BILD_HERKUNFT_ERKLAERUNG = {
    "eigen": "Eigenes Foto oder eigene Zeichnung, ohne KI.",
    "ki_bearbeitet": "Eigenes Bild, mit KI verändert – erhält die Marke „mit KI bearbeitet“.",
    "ki_generiert": "Mit KI erzeugt – erhält die Marke „KI-generiert“ und steht mit Werkzeug "
                    "im Bildnachweis.",
    "fremd": "Fremdes Bild – Urheber und Lizenz gehören in den Bildnachweis.",
}

QUELLEN = [
    ("§ 2 UrhG", "https://www.gesetze-im-internet.de/urhg/__2.html"),
    ("§ 44b UrhG", "https://www.gesetze-im-internet.de/urhg/__44b.html"),
    ("OLG Frankfurt a. M., 1.10.2026, 11 U 2/26 (PM 52/2026)",
     "https://ordentliche-gerichtsbarkeit.hessen.de/presse/urheberschutz-fuer-liedtext-trotz-ki-einwands"),
    ("Art. 50 KI-Verordnung – FAQ der EU-Kommission",
     "https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act"),
    ("tolino media: KI im Impressum", "https://www.tolino-media.de/hilfe-faq/faq-ki"),
    ("BoD: KI-Label", "https://www.bod.de/ki-label"),
    ("VLB: Pflichten nach GPSR",
     "https://vlb.de/hilfe/pflichten-f%C3%BCr-verlage-nach-der-verordnung-zur-allgemeinen-produktsicherheit-gpsr"),
    ("DNB: Pflichtablieferung", "https://www.dnb.de/DE/Professionell/Sammeln/sammeln_node.html"),
]


# ------------------------------------------------------------------ Hilfen

def _wer(werk: dict, fall: str = "nominativ") -> str:
    name = werk.get("autor", "").strip()
    if name:
        return name
    return "die Verfasserin bzw. der Verfasser" if fall == "nominativ" else "der Verfasserin bzw. dem Verfasser"


def _klammer(werkzeuge: str) -> str:
    werkzeuge = (werkzeuge or "").strip()
    return f" ({werkzeuge})" if werkzeuge else ""


def jahr(werk: dict) -> str:
    return str(werk.get("jahr") or "").strip() or str(time.localtime().tm_year)


def bildangabe(werk: dict, datei: str) -> dict:
    return (werk.get("bilder") or {}).get(datei) or {
        "herkunft": "", "werkzeug": "", "urheber": "", "lizenz": "", "alttext": ""}


def bild_marke(werk: dict, datei: str) -> str:
    """Die Kurzmarke am Bild ("KI-generiert") - leer, wenn keine noetig ist."""

    if not datei:
        return ""
    return BILD_MARKE.get(bildangabe(werk, datei)["herkunft"], "")


# ------------------------------------------------------------------ Saetze

def text_gemeinfrei(werk: dict) -> bool:
    """Vollstaendig KI-generierter Text ist nicht geschuetzt - ausdruecklich
    gewaehlt oder (ohne Angabe zum Urheberrecht) aus der KI-Angabe folgend."""

    ki = werk.get("ki") or {}
    return ki.get("urheberrecht") == "generiert" or (ki.get("text") == "generiert" and not ki.get("urheberrecht"))


def tdm_vorbehalt(werk: dict) -> bool:
    """Nutzungsvorbehalt fuer Text- und Data-Mining - nur fuer geschuetzten Text."""

    return bool((werk.get("angaben") or {}).get("tdm_vorbehalt")) and not text_gemeinfrei(werk)


def urheberrechtsvermerk(werk: dict) -> list[str]:
    """Copyright-Zeilen. Bei vollstaendig KI-generiertem Text kein © auf den Text."""

    ki = werk.get("ki") or {}
    name = werk.get("autor", "").strip()
    if text_gemeinfrei(werk):
        zeilen = [
            "Der Text dieses Buches wurde vollständig mit KI erzeugt" + _klammer(ki.get("werkzeuge")) + ". "
            "Als maschinelles Erzeugnis ist er urheberrechtlich nicht geschützt und gemeinfrei.",
        ]
        if name:
            zeilen.append(f"© {jahr(werk)} {name} für die eigenen Bestandteile dieser Ausgabe "
                          "(etwa Vorwort, Nachwort und eigene Bilder), soweit schutzfähig.")
        return zeilen
    return [f"© {jahr(werk)} {name}".rstrip(), "Alle Rechte vorbehalten."]


def ki_hinweis(werk: dict) -> str:
    """Der Satz zur Entstehung (KI-Kennzeichnung der Texte) - leer ohne Angabe."""

    ki = werk.get("ki") or {}
    stufe, recht = ki.get("text", ""), ki.get("urheberrecht", "")
    werkzeuge = _klammer(ki.get("werkzeuge"))
    wer, von_wem = _wer(werk), _wer(werk, "dativ")
    if stufe == "ohne":
        satz = "Die Texte dieses Buches sind ohne generative KI entstanden."
    elif stufe == "unterstuetzt":
        if recht == "hilfsmittel":
            satz = (f"Beim Schreiben diente KI{werkzeuge} als Hilfsmittel – etwa für Korrektur, "
                    f"Formulierungsvorschläge und Überarbeitung. Inhalt, Gestaltung und endgültige "
                    f"Fassung stammen von {von_wem}.")
        elif recht == "inspiration":
            satz = (f"Ideen und Anregungen sind teils im Austausch mit KI{werkzeuge} entstanden. "
                    f"Ausgearbeitet und formuliert hat jeden Text {wer}.")
        elif recht == "beides":
            satz = (f"Bei der Entstehung dieses Buches diente KI{werkzeuge} als Inspiration und als "
                    f"Hilfsmittel. Alle Texte hat {wer} selbst ausgearbeitet, umformuliert, geprüft "
                    f"und verantwortet.")
        else:
            satz = (f"Dieses Buch ist mit KI-Unterstützung{werkzeuge} entstanden. Alle Texte hat "
                    f"{wer} geprüft und verantwortet.")
    elif stufe == "generiert":
        satz = f"Die Texte dieses Buches wurden vollständig mit KI{werkzeuge} generiert."
        if werk.get("autor", "").strip():
            satz += f" Auswahl und Herausgabe: {werk['autor'].strip()}."
    else:
        return ""
    erlaeuterung = (ki.get("erlaeuterung") or "").strip()
    return f"{satz} {erlaeuterung}".strip()


def fiktionshinweis(werk: dict) -> str:
    angaben = werk.get("angaben") or {}
    art = angaben.get("fiktion", "")
    if art == "eigen":
        return (angaben.get("fiktion_text") or "").strip()
    return FIKTION_TEXTE.get(art, "")


def mitwirkende(werk: dict) -> list[str]:
    angaben = werk.get("angaben") or {}
    zeilen = []
    for schluessel, rolle in (("lektorat", "Lektorat"), ("korrektorat", "Korrektorat"),
                              ("umschlag", "Umschlaggestaltung"), ("satzvermerk", "Satz")):
        if (angaben.get(schluessel) or "").strip():
            zeilen.append(f"{rolle}: {angaben[schluessel].strip()}")
    return zeilen


def verlagszeilen(werk: dict) -> list[str]:
    """Verlag bzw. Selbstverlag mit Anschrift und Kontakt (Impressum, Herstellerangabe)."""

    angaben = werk.get("angaben") or {}
    name = werk.get("verlag", "").strip()
    person = (angaben.get("klarname") or "").strip() or werk.get("autor", "").strip()
    anschrift = " · ".join(z.strip() for z in (angaben.get("anschrift") or "").splitlines() if z.strip())
    kontakt = (angaben.get("kontakt") or "").strip()
    zeilen = []
    if name and name.lower() not in ("selbstverlag", person.lower()):
        # Ein Verlag ist ein Verlag - auch ohne Autor- oder Klarnamen daneben.
        zeilen.append(f"Verlag: {name}")
        if anschrift:
            zeilen.append(anschrift)
    elif person or name:
        zeilen.append(f"Selbstverlag: {person or name}")
        if anschrift:
            zeilen.append(anschrift)
    elif anschrift:
        zeilen.append(anschrift)
    if kontakt:
        zeilen.append(kontakt)
    return zeilen


def bildnachweis(werk: dict, vorkommen: list[dict]) -> list[dict]:
    """Fasst die Bilder nach Herkunft zusammen.

    ``vorkommen``: in Lesereihenfolge [{"datei", "anker", "ort"}].
    Ergebnis: [{"text": "KI-generiert (Werkzeug)", "orte": [{"anker", "ort"}]}]
    """

    gruppen: dict[tuple, dict] = {}
    for stelle in vorkommen:
        angabe = bildangabe(werk, stelle["datei"])
        herkunft = angabe["herkunft"]
        if not herkunft:
            continue
        urheber = angabe["urheber"].strip()
        werkzeug = angabe["werkzeug"].strip()
        if herkunft == "ki_generiert":
            text = "KI-generiert" + _klammer(werkzeug) + (f", bearbeitet von {urheber}" if urheber else "")
        elif herkunft == "ki_bearbeitet":
            text = f"© {urheber or werk.get('autor', '').strip()}, mit KI bearbeitet{_klammer(werkzeug)}"
        elif herkunft == "eigen":
            text = f"© {urheber or werk.get('autor', '').strip()}"
        else:
            text = f"© {urheber or 'Urheber unbekannt'}" + (f", {angabe['lizenz'].strip()}" if angabe["lizenz"].strip() else "")
        schluessel = (herkunft, text)
        gruppe = gruppen.setdefault(schluessel, {"text": text.strip(), "orte": []})
        gruppe["orte"].append({"anker": stelle["anker"], "ort": stelle["ort"]})
    for gruppe in gruppen.values():
        gesehen = set()
        gruppe["orte_einmal"] = [o for o in gruppe["orte"] if not (o["ort"] in gesehen or gesehen.add(o["ort"]))]
    return list(gruppen.values())


def impressum(werk: dict, vorkommen: list[dict] | None = None) -> dict:
    """Alle Bausteine des Impressums, in der Reihenfolge, in der sie stehen."""

    angaben = werk.get("angaben") or {}
    ausgabe = []
    if (angaben.get("auflage") or "").strip():
        ausgabe.append(f"{angaben['auflage'].strip()} {jahr(werk)}".strip())
    reihe = werk.get("reihe", "").strip()
    if reihe:
        ausgabe.append(reihe + (f", Band {angaben['band'].strip()}" if (angaben.get("band") or "").strip() else ""))
    isbn = []
    if werk.get("isbn", "").strip():
        isbn.append(f"ISBN {werk['isbn'].strip()}" + (" (Druckausgabe)" if (angaben.get("isbn_ebook") or "").strip() else ""))
    if (angaben.get("isbn_ebook") or "").strip():
        isbn.append(f"ISBN {angaben['isbn_ebook'].strip()} (E-Book)")
    return {
        "dnb": angaben.get("dnb_hinweis", False),
        "dnb_ueberschrift": DNB_UEBERSCHRIFT,
        "dnb_text": DNB_TEXT,
        "vermerk": urheberrechtsvermerk(werk),
        "tdm": TDM_TEXT if tdm_vorbehalt(werk) else "",
        "ausgabe": ausgabe,
        "mitwirkende": mitwirkende(werk),
        "verlag": verlagszeilen(werk),
        "druck": (f"Druck und Bindung: {angaben['druckerei'].strip()}" if (angaben.get("druckerei") or "").strip() else ""),
        "isbn": isbn,
        "ki": ki_hinweis(werk),
        "fiktion": fiktionshinweis(werk),
        "bildnachweis": _nachweis(werk, vorkommen or []),
    }


def _nachweis(werk: dict, vorkommen: list[dict]) -> list[dict]:
    """Der Bildnachweis fuer das Impressum.

    Ist er abgeschaltet, bleiben KI-Bilder trotzdem darin, wenn sie am Bild
    selbst keine Marke tragen - irgendwo muss die Kennzeichnung stehen.
    """

    satz = werk.get("satz") or {}
    if satz.get("bildnachweis", True):
        return bildnachweis(werk, vorkommen)
    if satz.get("ki_bildmarke", "bild") == "nachweis":
        ki = [v for v in vorkommen if bildangabe(werk, v["datei"])["herkunft"] in BILD_MARKE]
        return bildnachweis(werk, ki)
    return []


# ------------------------------------------------------------------ Maschinenlesbar

_XMP = ('<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/">'
        '<Iptc4xmpExt:DigitalSourceType>{quelle}</Iptc4xmpExt:DigitalSourceType>'
        '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="r"?>')


def mit_herkunft(daten: bytes, herkunft: str) -> bytes:
    """Schreibt die IPTC-Herkunft (KI-generiert, mit KI bearbeitet) als XMP
    in ein JPEG oder PNG - verlustfrei, die Bildpunkte bleiben unberuehrt.

    So erkennen Plattformen und Leseprogramme die Kennzeichnung auch
    maschinell. Bilder, die schon XMP tragen, und andere Formate bleiben,
    wie sie sind.
    """

    quelle = IPTC_QUELLE.get(herkunft)
    if not quelle or b"http://ns.adobe.com/xap/1.0/" in daten[:65536] or b"XML:com.adobe.xmp" in daten[:65536]:
        return daten
    xmp = _XMP.format(quelle=quelle).encode("utf-8")
    if daten[:2] == b"\xff\xd8":
        nutzlast = b"http://ns.adobe.com/xap/1.0/\x00" + xmp
        segment = b"\xff\xe1" + (len(nutzlast) + 2).to_bytes(2, "big") + nutzlast
        return daten[:2] + segment + daten[2:]
    if daten[:8] == b"\x89PNG\r\n\x1a\n" and daten[12:16] == b"IHDR":
        import zlib
        inhalt = b"XML:com.adobe.xmp\x00\x00\x00\x00\x00" + xmp
        stueck = (len(inhalt).to_bytes(4, "big") + b"iTXt" + inhalt
                  + zlib.crc32(b"iTXt" + inhalt).to_bytes(4, "big"))
        ende_ihdr = 8 + 8 + int.from_bytes(daten[8:12], "big") + 4
        return daten[:ende_ihdr] + stueck + daten[ende_ihdr:]
    return daten

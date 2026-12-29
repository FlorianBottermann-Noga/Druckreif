"""Referenzsatz: derselbe Satz auf jedem Rechner.

Druckreif setzt im Linux-Referenzbild (Dockerfile) und als installiertes
Programm unter Windows und Linux. Alle muessen Seite fuer Seite dasselbe Buch ergeben:
gleiche Seitenzahl, gleiche Zeilen, gleiches Bild jeder Seite. Dieses
Modul

* ``setzen(ordner)``      setzt eine feste Sammlung von Werken, die alles
                          beansprucht, was Satz ausmacht (Blocksatz,
                          Silbentrennung, Initial, Kapitaelchen, Zeitachse,
                          Bilder in allen Lagen, Impressum mit Seitenverweisen,
                          alle Schriften, Stile und Werkarten),
* ``vergleichen(a, b)``   vergleicht zwei solche Ordner und meldet jede
                          Abweichung - mit Bild der Seite.

Aufruf:  python -m druckreif.referenz setzen  <ordner>
         python -m druckreif.referenz vergleichen <referenz> <kandidat> [<bericht>]
Im Programm:  Druckreif.exe (Linux: druckreif) --referenzsatz <ordner>
"""

from __future__ import annotations

import io
import json
import os
import random
import sys
import tempfile
from pathlib import Path

# Pixel, die um mehr als diesen Wert (0-255) abweichen, zaehlen als verschieden.
SCHWELLE = 40
# Hoechstens dieser Anteil abweichender Pixel je Seite (Kantenglaettung).
GRENZE_ANTEIL = 0.0005
AUFLOESUNG = 110


# ------------------------------------------------------------------ Texte

_SAETZE = [
    "Es war der erste Abend, an dem sie \"nicht mehr\" sprachen, und doch blieb jeder am Tisch sitzen.",
    "Der Bahnhofsvorplatz lag still, nur die Anzeigetafel klapperte, als zählte sie die Stunden für sich allein.",
    "Sie las den Brief zweimal, dann ein drittes Mal - langsamer, als könne sich der Sinn der Sätze noch ändern.",
    "Niemand in der Stadtverordnetenversammlung hatte mit diesem Antrag gerechnet, am wenigsten der Bürgermeister selbst.",
    "\"Du hast es versprochen\", sagte er leise. \"Ich weiß\", antwortete sie, \"und ich halte es.\"",
    "Im Herbst 1989 roch die Luft nach Braunkohle und nach etwas Neuem, das noch keinen Namen hatte.",
    "Die Verantwortungsbewusstseinsfrage stellte sich nicht abstrakt, sondern jeden Morgen um sieben an der Haltestelle.",
    "Zwischen den Regalen der Universitätsbibliothek fand er ein Notizbuch mit ihrer Handschrift ...",
    "Später würde man sagen, es habe so kommen müssen; damals aber war nichts zwangsläufig, gar nichts.",
    "Das Licht fiel schräg durch die Jalousien und zeichnete Streifen auf den abgetretenen Dielenboden.",
    "Auf der Rückseite stand nur ein Datum: 3. März 2038, und darunter, kaum lesbar, ein einzelnes Wort.",
    "Wer je eine Nacht im Nachtzug von Hamburg nach Wien verbracht hat, kennt dieses gleichmäßige Rattern.",
    "Ihre Großmutter hatte gesagt, Geduld sei keine Tugend, sondern eine Technik - man müsse sie üben wie Klavier.",
    "Die Kinder rannten über den Schulhof, die Ranzen hüpften, und irgendwo schlug eine Tür zu.",
    "Er rechnete nach: 17 Jahre, 4 Monate und 12 Tage - eine lächerlich genaue Zahl für etwas so Ungenaues.",
    "Draußen begann es zu schneien, erst zögernd, dann so dicht, dass die Laternen verschwammen.",
    "Ob das Donaudampfschifffahrtsgesellschaftsgebäude noch stand? Niemand wusste es, niemand fragte.",
    "Am Ende blieb, was immer bleibt: ein paar Fotografien, ein Geruch, eine Melodie im Treppenhaus.",
]


def _text(zufall: random.Random, absaetze: int, saetze=(3, 7), mit_auszeichnung=True) -> str:
    teile = []
    for nummer in range(absaetze):
        absatz = " ".join(zufall.choice(_SAETZE) for _ in range(zufall.randint(*saetze)))
        if mit_auszeichnung and nummer % 5 == 2:
            woerter = absatz.split(" ")
            stelle = zufall.randint(2, max(3, len(woerter) - 3))
            woerter[stelle] = f"*{woerter[stelle]}*"
            absatz = " ".join(woerter)
        teile.append(absatz)
        if mit_auszeichnung and nummer and nummer % 9 == 0:
            teile.append("* * *")
        if mit_auszeichnung and nummer == 6:
            teile.append("> Liebe M., ich schreibe dir aus dem Zug.\n> Die Felder ziehen vorbei, und ich denke an dich.")
    return "\n\n".join(teile)


def _bild(breite: int, hoehe: int, farbe: tuple, muster: int) -> bytes:
    from PIL import Image, ImageDraw

    bild = Image.new("RGB", (breite, hoehe), farbe)
    zeichnen = ImageDraw.Draw(bild)
    for i in range(0, breite, max(8, breite // 24)):
        ton = tuple(max(0, min(255, c + (i * muster) % 70 - 35)) for c in farbe)
        zeichnen.rectangle([i, 0, i + breite // 48, hoehe], fill=ton)
    zeichnen.ellipse([breite // 4, hoehe // 4, breite * 3 // 4, hoehe * 3 // 4], outline=(250, 245, 235), width=max(4, breite // 200))
    puffer = io.BytesIO()
    bild.save(puffer, "PNG")
    return puffer.getvalue()


def werke() -> list[dict]:
    """Die feste Sammlung: jede Werkart, jede Schrift, jeder Stil."""

    zufall = random.Random(1989)
    angaben = {"anschrift": "Musterweg 1\n12345 Musterstadt", "kontakt": "post@example.org", "auflage": "1. Auflage",
               "isbn_ebook": "978-3-00-000001-0", "lektorat": "A. Beispiel", "fiktion": "fiktion",
               "druckerei": "Books on Demand GmbH, Norderstedt"}
    ki = {"text": "unterstuetzt", "urheberrecht": "beides", "werkzeuge": "Claude im Digitalen Zwilling"}
    sammlung = []

    sammlung.append({
        "id": "referenz00001", "typ": "kurzgeschichte", "titel": "Der Grundstein", "untertitel": "Erzählung",
        "autor": "Ada Beispiel", "jahr": "2026", "verlag": "Selbstverlag", "isbn": "978-3-00-000000-3",
        "widmung": "Für M.", "vorbemerkung": _text(zufall, 2, mit_auszeichnung=False),
        "teile": [{"titel": "", "text": "## Erster Teil\n\n" + _text(zufall, 14) + "\n\n![Am Bahnsteig](bahnsteig.png)\n\n"
                   + "## Zweiter Teil\n\n" + _text(zufall, 12)}],
        "nachwort": _text(zufall, 2, mit_auszeichnung=False),
        "titelbild": {"datei": "titel.png", "beschreibung": "Titel"},
        "angaben": angaben, "ki": ki,
        "bilder": {"titel.png": {"herkunft": "eigen", "alttext": "Ein Kreis auf Streifen"},
                   "bahnsteig.png": {"herkunft": "ki_generiert", "werkzeug": "Stable Diffusion", "alttext": "Bahnsteig"}},
        "satz": {"format": "12x19", "schrift": "sourceserif", "stil": "klassisch", "anschnitt": 3, "schnittmarken": True},
        "druck": {"dienst": "allgemein", "umschlag_stil": "typografisch", "barcode": "eigen"},
        "klappentext": "Ein Sommer, ein Haus am Fluss und eine Frage, die niemand stellen will.\n\n" + _text(zufall, 1, mit_auszeichnung=False),
        "_bilder": {"titel.png": (2400, 1600, (120, 140, 160), 3), "bahnsteig.png": (2000, 1300, (160, 120, 90), 5)},
    })

    eintraege = []
    for nummer, (datum, titel) in enumerate([("Herbst 1989", "Die Wende"), ("1990", "Der erste Sommer"),
                                             ("März 1994", "Der Brief"), ("2001", "Neubau"),
                                             ("Winter 2008", "Zehn Jahre später"), ("2026", "Heute")]):
        eintraege.append({"datum": datum, "titel": titel, "zusatz": "Kapitel " + str(nummer + 1) if nummer % 2 else "",
                          "text": _text(zufall, zufall.randint(4, 9)), "hervorheben": nummer == 3,
                          "bild": ({"datei": "chronik.png", "unterschrift": "Der Platz vor dem Rathaus",
                                    "lage": ["oben", "seite", "unten", "ganzseitig"][nummer % 4]} if nummer in (0, 1, 2, 5) else None)})
    sammlung.append({
        "id": "referenz00002", "typ": "chronik", "titel": "Das Jahr am Wehr", "untertitel": "Chronik einer Stadt",
        "autor": "Ada Beispiel", "jahr": "2026", "verlag": "Verlag am Fluss", "eintraege": eintraege,
        "angaben": angaben, "ki": ki,
        "bilder": {"chronik.png": {"herkunft": "ki_bearbeitet", "werkzeug": "Photoshop", "alttext": "Rathausplatz"}},
        "satz": {"format": "13.5x21.5", "schrift": "alegreya", "stil": "modern", "zeitleiste_stil": "kapitel"},
        "titelbild": {"datei": "chronik.png", "beschreibung": "Rathausplatz"},
        "druck": {"dienst": "kdp", "umschlag_stil": "bild", "papier": "weiss", "innen": "farbig"},
        "klappentext": "Ein Sommer, ein Haus am Fluss und eine Frage, die niemand stellen will.\n\n" + _text(zufall, 1, mit_auszeichnung=False),
        "_bilder": {"chronik.png": (2600, 1700, (90, 110, 80), 7)},
    })

    sammlung.append({
        "id": "referenz00003", "typ": "chronik", "titel": "Zeitleiste", "autor": "Ada Beispiel", "jahr": "2026",
        "eintraege": [{"datum": d, "titel": t, "text": _text(zufall, 2, (2, 4))}
                      for d, t in [("1871", "Gründung"), ("1914", "Krieg"), ("1949", "Neubeginn"), ("1961", "Mauer"),
                                   ("1989", "Öffnung"), ("2001", "Jahrtausend")]],
        "angaben": angaben,
        "satz": {"format": "a5", "schrift": "ebgaramond", "stil": "ruhig", "zeitleiste_stil": "linie"},
        "druck": {"dienst": "epubli"},
    })

    teile = []
    for gruppe in ("Frühe Geschichten", "Späte Geschichten"):
        for nummer in range(3):
            teile.append({"gruppe": gruppe, "titel": f"{gruppe.split()[0]}e Geschichte {nummer + 1}",
                          "text": _text(zufall, zufall.randint(5, 8))})
    sammlung.append({
        "id": "referenz00004", "typ": "band", "titel": "Erzählungen", "untertitel": "Ein Band", "autor": "Ada Beispiel",
        "jahr": "2026", "teile": teile, "angaben": {**angaben, "fiktion": "begebenheit"},
        "ki": {"text": "ohne", "urheberrecht": "eigen"},
        "satz": {"format": "14.8x21", "schrift": "cormorant", "stil": "klassisch", "grad": 11.5},
        "isbn": "978-3-16-148410-0", "verlag": "Edition Wunderlich",
        "druck": {"dienst": "bod", "bindung": "hardcover", "umschlag_stil": "farbe", "ruecken_mm": 14.0},
        "klappentext": "Ein Sommer, ein Haus am Fluss und eine Frage, die niemand stellen will.\n\n" + _text(zufall, 1, mit_auszeichnung=False),
    })

    tage = "\n\n".join(f"### {tag}\n\n" + _text(zufall, zufall.randint(2, 4), (2, 5))
                       for tag in ("Montag, 3. März", "Dienstag, 4. März", "Freitag, 7. März", "Sonntag, 9. März"))
    sammlung.append({
        "id": "referenz00005", "typ": "tagebuch", "titel": "Notizen", "autor": "Ada Beispiel", "jahr": "2026",
        "teile": [{"titel": "März", "untertitel": "Frühjahr 2026", "text": tage}],
        "satz": {"format": "17x24", "schrift": "lora", "stil": "modern", "blocksatz": False},
        "isbn": "3-16-148410-X", "druck": {"dienst": "tolino", "ruecken_richtung": "aufwaerts", "ruecken_mm": 9.0},
    })
    return sammlung


def setzen(ordner: str | Path) -> list[str]:
    """Setzt die Sammlung nach ``ordner`` (Druck- und Bildschirm-PDF und Umschlag je Werk)."""

    ziel = Path(ordner)
    ziel.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as daten:
        os.environ["DRUCKREIF_DATEN"] = daten
        from . import druck, expose, modell, satz, speicher

        dateien = []
        for roh in werke():
            bilder = roh.pop("_bilder", {})
            werk = modell.normalisiere(roh)
            werk["id"] = roh["id"]
            werk = speicher.speichere(werk)
            for name, (breite, hoehe, farbe, muster) in bilder.items():
                speicher.bild_ablegen(werk["id"], name, _bild(breite, hoehe, farbe, muster))
            werk = speicher.lade(werk["id"])
            for modus in ("druck", "bildschirm"):
                name = f"{werk['id']}-{modus}.pdf"
                (ziel / name).write_bytes(satz.pdf(werk, modus))
                dateien.append(name)
            (ziel / f"{werk['id']}-umschlag.pdf").write_bytes(druck.pdf(werk))
            dateien.append(f"{werk['id']}-umschlag.pdf")
            if werk["typ"] == "kurzgeschichte":
                (ziel / f"{werk['id']}-expose.pdf").write_bytes(expose.pdf(werk, "1.1.2026"))
                dateien.append(f"{werk['id']}-expose.pdf")
    (ziel / "inhalt.json").write_text(json.dumps({"dateien": dateien, "plattform": sys.platform}, indent=1))
    return dateien


# ------------------------------------------------------------------ Vergleich

def _seiten(pfad: Path):
    import pypdfium2 as pdfium
    from pypdf import PdfReader

    texte = [seite.extract_text() or "" for seite in PdfReader(str(pfad)).pages]
    dokument = pdfium.PdfDocument(str(pfad))
    try:
        for nummer, text in enumerate(texte):
            bild = dokument[nummer].render(scale=AUFLOESUNG / 72).to_pil().convert("RGB")
            yield text, bild
    finally:
        dokument.close()


def vergleichen(referenz: str | Path, kandidat: str | Path, bericht: str | Path | None = None) -> dict:
    """Vergleicht zwei Referenzsatz-Ordner. Ergebnis: {"gleich": bool, "dateien": [...]}"""

    from PIL import Image, ImageChops

    referenz, kandidat = Path(referenz), Path(kandidat)
    berichtordner = Path(bericht) if bericht else None
    if berichtordner:
        berichtordner.mkdir(parents=True, exist_ok=True)
    inhalt = json.loads((referenz / "inhalt.json").read_text())
    ergebnis = {"gleich": True, "dateien": []}
    for name in inhalt["dateien"]:
        eintrag = {"datei": name, "seiten_referenz": 0, "seiten_kandidat": 0, "abweichungen": [],
                   "bildgleich": 0, "max_anteil": 0.0}
        ergebnis["dateien"].append(eintrag)
        if not (kandidat / name).is_file():
            eintrag["abweichungen"].append({"seite": 0, "art": "Datei fehlt"})
            ergebnis["gleich"] = False
            continue
        a = list(_seiten(referenz / name))
        b = list(_seiten(kandidat / name))
        eintrag["seiten_referenz"], eintrag["seiten_kandidat"] = len(a), len(b)
        if len(a) != len(b):
            eintrag["abweichungen"].append({"seite": 0, "art": f"Seitenzahl {len(b)} statt {len(a)}"})
        for nummer, ((text_a, bild_a), (text_b, bild_b)) in enumerate(zip(a, b), start=1):
            gruende = []
            if text_a.split("\n") != text_b.split("\n"):
                zeilen_a, zeilen_b = text_a.split("\n"), text_b.split("\n")
                erste = next((i for i, (x, y) in enumerate(zip(zeilen_a, zeilen_b)) if x != y), min(len(zeilen_a), len(zeilen_b)))
                gruende.append(f"Zeilenfall ab Zeile {erste + 1}: "
                               f"{(zeilen_a[erste] if erste < len(zeilen_a) else '-')!r} / "
                               f"{(zeilen_b[erste] if erste < len(zeilen_b) else '-')!r}")
            if bild_a.size != bild_b.size:
                gruende.append(f"Seitengröße {bild_a.size} statt {bild_b.size}")
                anteil = 1.0
            else:
                roh = ImageChops.difference(bild_a, bild_b)
                if roh.getbbox() is None:
                    eintrag["bildgleich"] += 1
                unterschied = roh.convert("L").point(lambda w: 255 if w > SCHWELLE else 0)
                anteil = sum(unterschied.histogram()[255:]) / (bild_a.size[0] * bild_a.size[1])
                eintrag["max_anteil"] = max(eintrag["max_anteil"], anteil)
                if anteil > GRENZE_ANTEIL:
                    gruende.append(f"{anteil * 100:.3f} % der Bildpunkte weichen ab")
            if gruende:
                eintrag["abweichungen"].append({"seite": nummer, "art": "; ".join(gruende), "anteil": round(anteil, 6)})
                if berichtordner:
                    nebeneinander = Image.new("RGB", (bild_a.width + bild_b.width + 20, max(bild_a.height, bild_b.height)), "white")
                    nebeneinander.paste(bild_a, (0, 0))
                    nebeneinander.paste(bild_b, (bild_a.width + 20, 0))
                    nebeneinander.save(berichtordner / f"{Path(name).stem}-s{nummer:03d}.png")
        if eintrag["abweichungen"]:
            ergebnis["gleich"] = False
    if berichtordner:
        (berichtordner / "ergebnis.json").write_text(json.dumps(ergebnis, indent=1, ensure_ascii=False))
    return ergebnis


def _zusammenfassung(ergebnis: dict) -> str:
    zeilen = []
    for eintrag in ergebnis["dateien"]:
        status = "gleich" if not eintrag["abweichungen"] else f"{len(eintrag['abweichungen'])} Abweichung(en)"
        zeilen.append(f"{eintrag['datei']}: {eintrag['seiten_referenz']} Seiten, {status} "
                      f"({eintrag.get('bildgleich', 0)} bildpunktgenau identisch, "
                      f"größte Abweichung {eintrag.get('max_anteil', 0) * 100:.4f} %)")
        for abweichung in eintrag["abweichungen"][:5]:
            zeilen.append(f"    Seite {abweichung['seite']}: {abweichung['art']}")
    zeilen.append("ERGEBNIS: " + ("seitengleich" if ergebnis["gleich"] else "NICHT seitengleich"))
    return "\n".join(zeilen)


def main(argumente: list[str]) -> int:
    if len(argumente) >= 2 and argumente[0] == "setzen":
        for name in setzen(argumente[1]):
            print(name)
        return 0
    if len(argumente) >= 3 and argumente[0] == "vergleichen":
        ergebnis = vergleichen(argumente[1], argumente[2], argumente[3] if len(argumente) > 3 else None)
        print(_zusammenfassung(ergebnis))
        return 0 if ergebnis["gleich"] else 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""Word-Dokumente: lesen, Aufbau erkennen, als Werk anlegen und setzen.

Die Dokumente schreibt ``druckreif.muster`` - derselbe Schreiber, der auch die
Muster zum Herunterladen erzeugt. Alle Texte sind erfunden.
"""

from __future__ import annotations

import io
import re
import zipfile

import pytest
from PIL import Image
from pypdf import PdfReader

from druckreif import auszeichnung, einlesen, epub, gliederung, modell, muster, satz, speicher, word

KOPF = {"X-Druckreif": "1"}
SATZ = "Dies ist ein längerer Absatz mit genügend Wörtern, damit er wie echter Fließtext wirkt. "
A = ("absatz", SATZ * 3)


def _bild(farbe="#884422", groesse=(1200, 800)) -> bytes:
    puffer = io.BytesIO()
    Image.new("RGB", groesse, farbe).save(puffer, "PNG")
    return puffer.getvalue()


def _lies(*absaetze, typ=None, ebene=None, anhaengen=False, **angaben):
    return gliederung.baue(word.lies(muster.schreibe(list(absaetze), **angaben)), typ, ebene, "Mein_Entwurf.docx", anhaengen)


def _kurz(werk):
    """Der Aufbau in einer Zeile je Kapitel: Datum | Titel | Oberthema oder Zusatz."""
    if werk["typ"] == "chronik":
        return [" | ".join(x for x in (e["datum"], e["titel"], e["zusatz"]) if x) for e in werk["eintraege"]]
    return [" | ".join(x for x in (t["gruppe"], t["titel"], t["untertitel"]) if x) for t in werk["teile"]]


# ---------------------------------------------------------------- Aufbau erkennen

@pytest.mark.parametrize("absaetze, typ, titel, aufbau", [
    # Romane, Kurzgeschichten, Sachbuecher
    ([("h1", "Mein Buch"), ("h2", "Die Ankunft"), A, ("h2", "Der Abschied"), A, ("h3", "Später"), A], "band", "Mein Buch",
     ["Die Ankunft", "Der Abschied"]),
    ([("h1", "Mein Buch"), ("h1", "Eins"), A, ("h1", "Zwei"), A, ("h1", "Drei"), A], "band", "Mein Buch", ["Eins", "Zwei", "Drei"]),
    ([("titel", "Der Fluss"), ("h1", "Teil I"), ("h2", "Die Schleuse"), A, ("h2", "Das Boot"), A, ("h1", "Teil II"), ("h2", "Das Meer"), A],
     "band", "Der Fluss", ["Teil I | Die Schleuse", "Teil I | Das Boot", "Teil II | Das Meer"]),
    ([("titel", "Der Fluss"), ("h1", "Kapitel 1"), ("h2", "Die Schleuse"), A, ("h1", "Kapitel 2"), ("h2", "Das Boot"), A,
      ("h1", "Kapitel 3"), ("h2", "Das Meer"), A], "band", "Der Fluss", ["Kapitel 1 | Die Schleuse", "Kapitel 2 | Das Boot", "Kapitel 3 | Das Meer"]),
    ([("titel", "Bienen"), ("h1", "1 Grundlagen"), ("h2", "1.1 Körper"), A, ("h2", "1.2 Volk"), A, ("h1", "2 Haltung"), ("h2", "2.1 Kasten"), A],
     "band", "Bienen", ["1 Grundlagen", "2 Haltung"]),
    ([("titel", "Die Schleuse"), ("h1", "1"), A, ("h1", "2"), A, ("h1", "3"), A], "kurzgeschichte", "Die Schleuse", ["Die Schleuse"]),
    ([("absatz", "Die Schleuse"), A, A], "kurzgeschichte", "Die Schleuse", ["Die Schleuse"]),
    ([A, A], "kurzgeschichte", "Mein Entwurf", ["Mein Entwurf"]),          # ohne Titel: der Dateiname
    # Chroniken
    ([("titel", "Lindwerder"), ("h1", "1903 – Der Bahnhof"), A, ("h1", "Oktober 1921: Die Brücke"), A, ("h1", "1961–1964 – Die Straße"), A],
     "chronik", "Lindwerder", ["1903 | Der Bahnhof", "Oktober 1921 | Die Brücke", "1961–1964 | Die Straße"]),
    ([("titel", "Lindwerder"), ("h1", "1903"), ("h2", "Der Bahnhof"), A, ("h2", "Die Schule"), A, ("h1", "1921"), ("h2", "Die Brücke"), A],
     "chronik", "Lindwerder", ["1903 | Der Bahnhof", "1903 | Die Schule", "1921 | Die Brücke"]),
    ([("titel", "Lindwerder"), ("h1", "1903"), ("h2", "3. Mai – Der Bahnhof"), A, ("h2", "Juli"), A, ("h1", "1921"), ("h2", "9. November"), A],
     "chronik", "Lindwerder", ["3. Mai 1903 | Der Bahnhof", "Juli 1903", "9. November 1921"]),
    ([("titel", "Lindwerder"), ("h1", "Die Anfänge"), ("h2", "1903 – Der Bahnhof"), A, ("h2", "1905: Die Schule"), A,
      ("h1", "Zwischenkriegszeit"), ("h2", "Oktober 1921"), A],
     "chronik", "Lindwerder", ["1903 | Der Bahnhof | Die Anfänge", "1905 | Die Schule | Die Anfänge", "Oktober 1921 | Zwischenkriegszeit"]),
    ([("titel", "Zeittafel"), ("tabelle", [["Jahr", "Ereignis"], ["1903", "Der Bahnhof wird eröffnet."], ["1921", "Die Brücke steht."],
                                           ["1948", "Neuer Marktplatz"]])], "chronik", "Zeittafel", ["1903", "1921", "1948"]),
    ([("titel", "Zeittafel"), ("absatz", "**1903:** Der Bahnhof wird eröffnet."), ("absatz", "1921 – Die *Brücke* steht."),
      ("absatz", "9. November 1948\tNeuer Marktplatz")], "chronik", "Zeittafel", ["1903", "1921", "9. November 1948"]),
    # Tagebuecher
    ([("titel", "Winter"), ("h1", "3. März 2031"), A, ("h1", "4. März 2031"), A, ("h1", "9. April 2031"), A], "tagebuch", "Winter",
     ["März bis April 2031"]),
    ([("titel", "Winter"), ("h1", "1943"), ("h2", "3. März"), A, ("h2", "5. März"), A, ("h1", "1944"), ("h2", "1. Mai"), A], "tagebuch", "Winter",
     ["1943", "1944"]),
])
def test_aufbau(absaetze, typ, titel, aufbau):
    werk, bericht = _lies(*absaetze)
    assert (werk["typ"], werk["titel"], _kurz(werk)) == (typ, titel, aufbau)
    text = "\n".join(t["text"] for t in werk["teile"] + werk["eintraege"])
    assert text.count("Dies ist ein längerer Absatz") == 3 * absaetze.count(A)          # nichts verloren, nichts doppelt
    assert bericht["typ"] == typ and len(bericht["aufbau"]) == len(aufbau)


def test_ohne_formatvorlagen():
    """Überschriften nur von Hand fett und groß gesetzt."""

    def fett(text, groesse=32):
        return ("xml", f'<w:p><w:r><w:rPr><w:b/><w:sz w:val="{groesse}"/></w:rPr><w:t>{text}</w:t></w:r></w:p>')
    werk, bericht = _lies(fett("Winter", 48), fett("Die Schleuse"), A, A, fett("Der Kiosk"), A, A)
    assert werk["titel"] == "Winter" and _kurz(werk) == ["Die Schleuse", "Der Kiosk"]
    assert "keine Überschriften-Formatvorlagen" in bericht["hinweise"][0]


def test_werkart_und_ebene_gehen_vor():
    absaetze = [("titel", "Bienen"), ("h1", "Grundlagen"), ("h2", "Körper"), A, ("h2", "Volk"), A, ("h1", "Haltung"), ("h2", "Kasten"), A]
    assert _kurz(_lies(*absaetze, ebene=1)[0]) == ["Grundlagen", "Haltung"]
    assert _kurz(_lies(*absaetze, ebene=2)[0]) == ["Grundlagen | Körper", "Grundlagen | Volk", "Haltung | Kasten"]
    assert _lies(*absaetze, typ="chronik")[0]["typ"] == "chronik"


def test_titelseite_und_nebentexte():
    werk, bericht = _lies(
        ("titel", "Winter"), ("untertitel", "Roman"), ("absatz", "von Elfriede Wunderlich"), ("absatz", "Für Kunigunde"),
        ("h1", "Inhaltsverzeichnis"), ("absatz", "Die Schleuse 3"), ("h1", "Vorwort"), ("absatz", "Vorweg."), ("h1", "Die Schleuse"), A,
        ("h1", "Der Kiosk"), A, ("h1", "Danksagung"), ("absatz", "Dank an alle."), ("h1", "Über die Autorin"),
        ("absatz", "Elfriede Wunderlich lebt in Lindwerder."), ("h1", "Klappentext"), ("absatz", "Ein Winter am Wehr."),
        ("h1", "Impressum"), ("absatz", "Erstausgabe"))
    assert (werk["titel"], werk["gattung"], werk["autor"], werk["widmung"]) == ("Winter", "Roman", "Elfriede Wunderlich", "Für Kunigunde")
    assert _kurz(werk) == ["Die Schleuse", "Der Kiosk"]
    assert werk["vorbemerkung"] == "# Vorwort\n\nVorweg." and werk["nachwort"] == "# Danksagung\n\nDank an alle."
    assert werk["angaben"]["vita"] == "Elfriede Wunderlich lebt in Lindwerder."
    assert werk["klappentext"] == "Ein Winter am Wehr." and werk["impressum"] == "Erstausgabe"
    assert bericht["nebentexte"] == ["Widmung", "Vorwort", "Danksagung", "Klappentext", "Impressum", "Kurzvita"]
    daten = satz.aufbereiten(werk)
    assert (daten["vorbemerkung_titel"], daten["nachwort_titel"]) == ("Vorwort", "Danksagung")


@pytest.mark.parametrize("zeile, datum, rest", [
    ("1903 – Der Bahnhof", "1903", "Der Bahnhof"), ("9. November 1989: Die Mauer", "9. November 1989", "Die Mauer"),
    ("Mai 1945 bis Juni 1946", "Mai 1945 bis Juni 1946", ""), ("um 1500 – Die Furt", "um 1500", "Die Furt"),
    ("44 v. Chr. – Caesar", "44 v. Chr.", "Caesar"), ("100 Jahre Einsamkeit", "", "100 Jahre Einsamkeit"),
    ("Kapitel 1903", "", "Kapitel 1903"),
])
def test_datum_am_anfang(zeile, datum, rest):
    assert gliederung.datum_am_anfang(zeile) == (datum, rest)


# ---------------------------------------------------------------- Dokument lesen

def test_text_auszeichnung_liste_tabelle_szene():
    punkt = '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>Netze flicken</w:t></w:r></w:p>'
    werk, _ = _lies(("titel", "Winter"), ("h1", "Die Schleuse"), ("absatz", "Er *ging* über m\u00b2 und **blieb**."), ("zitat", "Wer nicht will deichen."),
                    ("szene", "* * *"), ("xml", punkt), ("tabelle", [["Tag", "Pegel"], ["Mo", "3 m"]]), A, ("h1", "Der Kiosk"), A)
    text = werk["teile"][0]["text"]
    assert "Er *ging* über m² und **blieb**." in text and "> Wer nicht will deichen." in text
    assert "\n\n* * *\n\n" in text and "Netze flicken" in text and "Mo" in text and "3 m" in text


def test_ueberarbeitung_und_verborgenes():
    """„Änderungen nachverfolgen“: Eingefügtes gilt, Gelöschtes und Verborgenes nicht."""
    absatz = ('<w:p><w:r><w:t xml:space="preserve">Das Wasser </w:t></w:r><w:ins w:id="1" w:author="x"><w:r><w:t>stieg</w:t></w:r></w:ins>'
              '<w:del w:id="2" w:author="x"><w:r><w:delText>fiel</w:delText></w:r></w:del>'
              '<w:r><w:rPr><w:vanish/></w:rPr><w:t>geheim</w:t></w:r><w:r><w:t>.</w:t></w:r></w:p>')
    werk, bericht = _lies(("titel", "Winter"), ("h1", "Die Schleuse"), ("xml", absatz), A, ("h1", "Der Kiosk"), A)
    assert werk["teile"][0]["text"].startswith("Das Wasser stieg.")
    assert any("Änderungen nachverfolgen" in h for h in bericht["hinweise"])


def test_bilder():
    werk, bericht = _lies(("titel", "Winter"), ("bild", _bild("#223344"), "Winterbild"), ("h1", "Die Schleuse"), ("bild", _bild(), "Eine Schleuse"),
                          ("beschriftung", "Die Schleuse 1903"), A, ("bild", _bild("#118833"), "IMG_1234.png"), A, ("h1", "Der Kiosk"), A)
    assert werk["titelbild"]["datei"]
    bild = werk["teile"][0]["bild"]
    assert bild["unterschrift"] == "Die Schleuse 1903" and werk["bilder"][bild["datei"]]["alttext"] == "Eine Schleuse"
    im_text = re.search(r"!\[([^\]]*)\]\(([^)]+)\)", werk["teile"][0]["text"])
    assert im_text and im_text[1] == ""          # ein Dateiname ist keine Bildbeschreibung
    assert len({werk["titelbild"]["datei"], bild["datei"], im_text[2]}) == 3


def test_fussnoten_gesetzt(datenordner):
    werk, bericht = _lies(("titel", "Winter[^Erstmals 2030 erschienen.]"), ("h1", "Die Schleuse"), ("absatz", SATZ * 3 + "Ende.[^Stadtarchiv Lindwerder.]"),
                          ("absatz", SATZ + "[^Ebenda.]"), ("h1", "Der Kiosk"), ("absatz", SATZ + "[^Anderswo.]"))
    text = werk["teile"][0]["text"]
    assert "Ende.¹" in text and text.endswith("## Anmerkungen\n\n¹ Stadtarchiv Lindwerder.\n\n² Ebenda.")
    assert "¹ Anderswo." in werk["teile"][1]["text"] and werk["impressum"] == "Erstmals 2030 erschienen."
    html = auszeichnung.zu_html(text, werk["satz"])
    ziel = re.search(r'href="#([^"]+)"[^>]*role="doc-noteref"', html)
    assert ziel and f'id="{ziel[1]}"' in html and html.count('class="anmerkung"') == 2
    seiten = "".join(s.extract_text() for s in PdfReader(io.BytesIO(satz.pdf(werk, "bildschirm"))).pages)
    assert "Stadtarchiv Lindwerder." in seiten
    werk = speicher.speichere(werk)
    with zipfile.ZipFile(io.BytesIO(epub.baue(werk))) as buch:
        assert any('epub:type="noteref"' in buch.read(n).decode() or "doc-noteref" in buch.read(n).decode() for n in buch.namelist() if n.endswith("xhtml"))


def test_masse_bleiben():
    html = auszeichnung.zu_html("Der Raum hat 30 m² und 80 m³.", modell.normalisiere({})["satz"])
    assert "m²" in html and "m³" in html and "hoch" not in html


@pytest.mark.parametrize("roh, meldung", [
    (b"kein Word", "kein Word-Dokument"), (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600, "Word"), (b"", ""),
])
def test_unlesbare_dateien(roh, meldung):
    with pytest.raises(word.WordFehler, match=meldung):
        word.lies(roh)


def test_leeres_und_beschaedigtes_dokument():
    with pytest.raises(word.WordFehler, match="kein Text"):
        gliederung.baue(word.lies(muster.schreibe([])))
    ganz = muster.schreibe([A])
    with pytest.raises(word.WordFehler):
        word.lies(ganz[: len(ganz) // 2])


# ---------------------------------------------------------------- Muster

@pytest.mark.parametrize("typ", list(modell.TYPEN))
def test_musterdokument(typ):
    name, roh = muster.dokument(typ)
    assert re.fullmatch(r"Muster [A-Z]\w+\.docx", name) and muster.dokument(typ)[1] == roh          # immer dieselbe Datei
    werk, bericht = gliederung.baue(word.lies(roh), dateiname=name)
    assert werk["typ"] == typ and werk["titel"].startswith("Titel ") and werk["autor"] == "Vorname Nachname" and werk["widmung"]
    assert len(werk["teile"] + werk["eintraege"]) == {"kurzgeschichte": 1, "band": 3, "chronik": 4, "tagebuch": 2}[typ]
    assert satz.pdf(werk, "bildschirm").startswith(b"%PDF")


# ---------------------------------------------------------------- HTML und Markdown

def test_fremdes_html_und_markdown():
    html = ("<p data-w='titel'>Der Deich</p><p data-w='untertitel'>Eine Sturmflut</p><h1>Ebbe</h1><p>Das Wasser <i>ging</i>.</p>"
            "<ul><li>Netze</li></ul><p data-w='zitat'>Wer nicht will deichen.</p><h1>Flut</h1><p>Es kam zurück.</p>")
    [werk] = einlesen.erkenne_und_lies("", None, html)
    assert (werk["titel"], werk["untertitel"], _kurz(werk)) == ("Der Deich", "Eine Sturmflut", ["Ebbe", "Flut"])
    assert "*ging*" in werk["teile"][0]["text"] and "• Netze" in werk["teile"][0]["text"] and "> Wer nicht" in werk["teile"][0]["text"]
    [werk] = einlesen.erkenne_und_lies("# Ebbe\n\nDas Wasser ging.\n\n## Morgens\n\nStill.\n\n# Flut\n\nEs kam zurück.\n")
    assert _kurz(werk) == ["Ebbe", "Flut"] and "## Morgens" in werk["teile"][0]["text"]


# ---------------------------------------------------------------- Schnittstelle

def _sende(client, *dateien, **felder):
    return client.post("/api/einlesen/word", headers=KOPF, content_type="multipart/form-data",
                       data={"datei": [(io.BytesIO(roh), name) for name, roh in dateien], **felder})


def test_api_ansehen_anlegen_anhaengen(client):
    roh = muster.schreibe([("titel", "Winter"), ("h1", "Die Schleuse"), ("bild", _bild(), "Schleuse"), A, ("bild", _bild("#118833"), "Wehr"), A,
                           ("h1", "Der Kiosk"), A])
    antwort = _sende(client, ("Winter.docx", roh), ansehen="1")
    [bericht] = antwort.json["berichte"]
    assert antwort.status_code == 200 and (bericht["datei"], bericht["bilder"], bericht["typ"]) == ("Winter.docx", 2, "band")
    assert client.get("/api/werke").json == []                        # nur angesehen, nichts angelegt

    antwort = _sende(client, ("Winter.docx", roh))
    assert antwort.status_code == 201
    kennung = antwort.json["werke"][0]
    werk = client.get(f"/api/werke/{kennung}").json
    bilder = client.get(f"/api/werke/{kennung}/bilder").json
    assert len(bilder) == 2 and werk["teile"][0]["bild"]["datei"] in bilder

    # Dasselbe Dokument anhaengen: Kapitel kommen dazu, gleichnamige Bilder ueberschreiben nichts.
    assert _sende(client, ("Winter.docx", roh), in_werk=kennung).status_code == 200
    werk = client.get(f"/api/werke/{kennung}").json
    bilder = client.get(f"/api/werke/{kennung}/bilder").json
    assert [t["titel"] for t in werk["teile"]] == ["Die Schleuse", "Der Kiosk"] * 2 and werk["titel"] == "Winter" and len(bilder) == 4
    benutzt = [werk["teile"][i]["bild"]["datei"] for i in (0, 2)] + re.findall(r"\]\(([^)]+)\)", werk["teile"][0]["text"] + werk["teile"][2]["text"])
    assert sorted(benutzt) == sorted(bilder) and set(werk["bilder"]) == set(bilder)
    assert client.get(f"/api/werke/{kennung}/export/druck.pdf").data.startswith(b"%PDF")


def test_api_anhaengen_verliert_nichts(client):
    kennung = client.post("/api/werke", json={"typ": "chronik"}, headers=KOPF).json["id"]
    roh = muster.schreibe([("titel", "Lindwerder"), ("absatz", "Ein Wort vorweg."), ("h1", "Vorwort"), ("absatz", "Zum Geleit."),
                           ("h1", "1903 – Der Bahnhof"), A, ("h1", "1921 – Die Brücke"), A])
    assert _sende(client, ("Lindwerder.docx", roh), in_werk=kennung).status_code == 200
    eintraege = client.get(f"/api/werke/{kennung}").json["eintraege"]
    assert [e["datum"] for e in eintraege if e["datum"]] == ["1903", "1921"]
    alles = "\n".join(e["text"] for e in eintraege)
    assert "Ein Wort vorweg." in alles and "Zum Geleit." in alles


def test_api_mehrere_und_fehler(client):
    projekt = client.post("/api/projekte", json={"name": "Neu"}, headers=KOPF).json["id"]
    eins, zwei = (muster.dokument(t) for t in ("chronik", "tagebuch"))
    antwort = _sende(client, eins, zwei, projekt=projekt)
    assert antwort.status_code == 201 and len(antwort.json["werke"]) == 2
    antwort = _sende(client, eins, ("kaputt.docx", b"x"))
    assert antwort.status_code == 400 and antwort.json["fehler"].startswith("kaputt.docx: ")
    assert len(client.get("/api/werke").json) == 2                     # ein kaputtes Dokument: keins angelegt
    assert client.post("/api/einlesen/word", headers=KOPF).status_code == 400


def test_api_muster(client):
    antwort = client.get("/api/muster/band.docx")
    assert antwort.status_code == 200 and "Muster%20Kurzgeschichtenband.docx" in antwort.headers["Content-Disposition"].replace(" ", "%20")
    assert client.get("/api/muster/gibtsnicht.docx").status_code == 404


# ---------------------------------------------------------------- Lange Datumsangaben im Satz

def test_lange_daten_in_inhalt_und_achse():
    daten = ["um 1500", "14. Oktober 1762", "9. November 1948", "1961–1964"]
    werk, _ = _lies(("titel", "Lindwerder"), *[x for d in daten for x in (("h1", f"{d} – Ereignis"), A)])
    assert [e["datum"] for e in werk["eintraege"]] == daten
    aufbereitet = satz.aufbereiten(werk)
    assert aufbereitet["spanne"] == "1500 – 1964"
    kurz = satz.aufbereiten(modell.normalisiere({"typ": "chronik", "eintraege": [{"datum": "1903"}, {"datum": "1921"}]}))
    assert kurz["datumsspalte"]["breite"] == 20 < aufbereitet["datumsspalte"]["breite"]
    # Auf der Achse steht keine Beschriftung ueber einer anderen.
    achse = aufbereitet["zeitleiste"][2]["achse"]["marken"]
    assert [m["text"] for m in achse if m["beschriftet"]] == ["um 1500", "9. November 1948"]
    seite = next(s for s in PdfReader(io.BytesIO(satz.pdf(werk, "bildschirm"))).pages if "INHALT" in s.extract_text().upper())
    assert "9. November 1948" in seite.extract_text().replace("\u202f", " ").replace("\u00a0", " ")

"""Tests fuer Druckreif: Einlesen, Datenmodell, Auszeichnung, Satz, E-Book, Pruefung, Schnittstelle.

Aufruf:  python -m pytest -q tests
"""

from __future__ import annotations

import io
import json
import zipfile

import pytest
from pypdf import PdfReader

from druckreif import auszeichnung, einlesen, epub, expose, modell, pruefung, rechte, satz, speicher


ZWILLING_HTML = """
<section data-b="chtitel"><p data-r="k">K. Ochsenknecht</p><h2>Das Jahr am Wehr</h2>
<p data-r="l">Chronik eines Dorfes</p><p data-r="b">Titelbild: leerer Bahnsteig</p>
<div data-r="g"><p data-r="z">2028</p><p data-r="z">2050</p></div></section>
<section data-b="chkapitel"><div data-r="g"><p data-r="z">2028</p><p data-r="t">2028</p><p data-r="z">2050</p></div>
<p data-r="k">Herbst 2028</p><h2>Der Grundstein</h2></section>
<section data-b="chbild"><p data-r="b">Bleistiftzeichnung: zwei Hände</p></section>
<p>Es war der erste Abend, an dem sie "nicht mehr" sprachen.</p>
<section data-b="chkapitel"><div data-r="g"><p data-r="z">2028</p><p data-r="t">2038</p><p data-r="z">2050</p></div>
<p data-r="k">Winter 2038</p><h2>Der Dammbruch</h2></section>
<p>Zehn Jahre später kam der Brief.</p><section data-b="linie"><p>⁂</p></section><p>Sie las ihn <i>zweimal</i>.</p>
"""


def _bild(breite=1800, hoehe=1200) -> bytes:
    from PIL import Image

    puffer = io.BytesIO()
    Image.new("RGB", (breite, hoehe), (180, 120, 90)).save(puffer, "JPEG")
    return puffer.getvalue()


# ------------------------------------------------------------------ Einlesen

def test_zwilling_buch_html_wird_chronik():
    werk = einlesen.aus_html(ZWILLING_HTML)
    assert werk["typ"] == "chronik"
    assert werk["titel"] == "Das Jahr am Wehr"
    assert werk["autor"] == "K. Ochsenknecht"
    assert [e["datum"] for e in werk["eintraege"]] == ["2028", "2038"]
    assert werk["eintraege"][0]["bild"]["beschreibung"].startswith("Bleistiftzeichnung")
    assert "* * *" in werk["eintraege"][1]["text"]
    assert "*zweimal*" in werk["eintraege"][1]["text"]


def test_text_als_chronik_mit_datum_und_titel():
    werk = einlesen.aus_text("# Werkstatt\n\n## 1952 – Gründung\n\nText.\n\n## Frühjahr 1961 – Auftrag\n\nMehr.", "chronik")
    assert werk["titel"] == "Werkstatt"
    assert [(e["datum"], e["titel"]) for e in werk["eintraege"]] == [("1952", "Gründung"), ("Frühjahr 1961", "Auftrag")]


def test_zwilling_datensicherung():
    sicherung = {"app": "digitaler-zwilling", "format": 2, "daten": {"werke": [{
        "genre": "kurzgeschichten",
        "data": {"idee": {"titel": "Nachtzüge"}, "welt": {"themen": [{"id": "t1", "titel": "Abfahrt"}]},
                 "plan": {"kapitel": [{"titel": "Der letzte Zug", "teil": "t1", "szenen": [{"id": "s1"}]}]},
                 "buch": {"autor": "F. B."}},
        "kap": [{"sz": {"s1": {"text": "Er stieg ein."}}}]}]}}
    [werk] = einlesen.erkenne_und_lies(json.dumps(sicherung))
    assert werk["typ"] == "band" and werk["titel"] == "Nachtzüge" and werk["autor"] == "F. B."
    assert werk["teile"][0]["gruppe"] == "Abfahrt"
    assert werk["teile"][0]["text"] == "Er stieg ein."


# ------------------------------------------------------------------ Modell

@pytest.mark.parametrize("frueher,spaeter", [
    ("44 v. Chr.", "1871"),
    ("1945", "Frühjahr 1961"),
    ("Frühjahr 1961", "Herbst 1961"),
    ("September 1961", "Herbst 1961"),
    ("Herbst 1961", "Winter 1961"),
    ("Winter 1961", "Januar 1962"),
    ("9. November 1989", "11.09.2001"),
    ("2001-09-11", "2002"),
    ("1914-1918", "Dezember 1914"),       # Zeitraum ab 1914, kein Monat 19
    ("1914-1918", "1939-1945"),
    ("300 v. Chr.", "1990 (ABC)"),        # „ABC“ ist kein „bc“
])
def test_sortierschluessel(frueher, spaeter):
    assert modell.sortierschluessel(frueher) < modell.sortierschluessel(spaeter)


def test_normalisiere_fuellt_vorgaben_und_kennungen():
    werk = modell.normalisiere({"typ": "chronologie", "eintraege": [{"datum": "1989"}], "satz": {"grad": 99}})
    assert werk["typ"] == "chronik"
    assert werk["eintraege"][0]["id"]
    assert werk["satz"]["format"] == modell.SATZ_VORGABE["format"]
    assert 7 <= werk["satz"]["grad"] <= 16


# ------------------------------------------------------------------ Auszeichnung

def test_auszeichnung_und_mikrotypografie():
    vorgabe = dict(modell.SATZ_VORGABE)
    html = auszeichnung.zu_html('Er sagte "ja" - und *ging*...\n\n***\n\n<b>kein html</b>', vorgabe)
    assert "„ja“" in html
    assert "<em>ging</em>" in html
    assert "…" in html
    assert 'class="szenenwechsel"' in html
    assert "<b>" not in html and "&lt;b&gt;" in html


# ------------------------------------------------------------------ Satz

def test_druck_pdf_hat_beschnitt_und_seitenzahlen():
    werk = speicher.speichere(einlesen.aus_html(ZWILLING_HTML))
    druck = PdfReader(io.BytesIO(satz.pdf(werk, "druck")))
    bildschirm = PdfReader(io.BytesIO(satz.pdf(werk, "bildschirm")))
    assert len(druck.pages) >= 5
    # 12 x 19 cm plus 3 mm Beschnitt rundum (in Punkt)
    breite_mm = float(druck.pages[0].mediabox.width) / 72 * 25.4
    assert abs(breite_mm - (120 + 2 * 3)) < 1.5 or breite_mm > 126  # Schnittmarken duerfen mehr Rand brauchen
    assert abs(float(bildschirm.pages[0].mediabox.width) / 72 * 25.4 - 120) < 0.5
    text = "".join(seite.extract_text() for seite in druck.pages)
    assert "Der Grundstein" in text and "Der Dammbruch" in text


def test_alle_werkarten_setzen():
    for typ in modell.TYPEN:
        werk = speicher.speichere(modell.neues_werk(typ, "Probe"))
        assert satz.pdf(werk, "vorschau").startswith(b"%PDF")
        assert "<html" in satz.html(werk, "web")


def test_titel_mit_sonderzeichen_und_kolumnentitel():
    werk = modell.neues_werk("kurzgeschichte", 'Müller & Söhne "Bau"')
    werk["autor"] = "A & B"
    werk = speicher.speichere(werk)
    html = satz.html(werk, "druck")
    assert "&amp;amp;" not in html and "Müller &amp; Söhne" in html
    # string-set: Anfuehrungszeichen maskiert, kein HTML-Entity im CSS
    assert 'string-set: werkkopf "Müller & Söhne \\22 Bau\\22 "' in html
    web = satz.html(werk, "web")
    assert "&amp;amp;" not in web


def test_akzentfarbe_bleibt_lesbar():
    def kontrast(a, b):
        la, lb = sorted((satz._leuchtdichte(satz._rgb(a)), satz._leuchtdichte(satz._rgb(b))), reverse=True)
        return (la + 0.05) / (lb + 0.05)
    for farbe in ("#8b2e1f", "#1f3a5f", "#c9a227"):
        for grund in ("#1b1916", "#f3e9d7", "#fbf8f2"):
            assert kontrast(satz.lesbar(farbe, grund), grund) >= 4.5
    assert satz.lesbar("#1f3a5f", "#fbf8f2") == "#1f3a5f"   # schon lesbar: unveraendert


# ------------------------------------------------------------------ E-Book

def test_epub_aufbau():
    werk = einlesen.aus_html(ZWILLING_HTML)
    werk = speicher.speichere(werk)
    name = speicher.bild_ablegen(werk["id"], "bahnsteig.jpg", _bild())
    werk["eintraege"][0]["bild"]["datei"] = name
    werk = speicher.speichere(werk)
    daten = epub.baue(werk)
    with zipfile.ZipFile(io.BytesIO(daten)) as archiv:
        namen = archiv.namelist()
        assert namen[0] == "mimetype"
        assert archiv.getinfo("mimetype").compress_type == zipfile.ZIP_STORED
        assert archiv.read("mimetype") == b"application/epub+zip"
        assert f"OEBPS/bilder/{name}" in namen
        import xml.etree.ElementTree as ET
        for n in namen:
            if n.endswith((".xhtml", ".opf", ".xml")):
                ET.fromstring(archiv.read(n))  # wohlgeformt


# ------------------------------------------------------------------ Pruefung

def test_pruefung_findet_typische_fehler():
    werk = modell.neues_werk("chronik", "Probe")
    werk["eintraege"] = [
        {"datum": "1990", "titel": "A", "text": 'Er sah das Haus Haus „offen.'},
        {"datum": "", "titel": "B", "text": "Text."},
        {"datum": "1990", "titel": "C", "text": "[TODO] noch schreiben"},
    ]
    werk = speicher.speichere(werk)
    ergebnis = pruefung.pruefe(werk, mit_satz=False)
    texte = " ".join(m["text"] for m in ergebnis["meldungen"])
    assert "Doppeltes Wort" in texte
    assert "ohne Datum" in texte
    assert "Kein Autor" in texte
    assert "Anführungszeichen" in texte
    assert "1990" in texte  # doppeltes Datum
    assert "Entwurfsmarke" in texte or "TODO" in texte
    assert ergebnis["zaehler"]["warnung"] >= 3


def test_pruefung_bildaufloesung():
    werk = speicher.speichere(modell.neues_werk("kurzgeschichte", "Probe"))
    name = speicher.bild_ablegen(werk["id"], "klein.jpg", _bild(400, 300))
    werk["teile"][0]["bild"] = {"datei": name}
    werk = speicher.speichere(werk)
    meldungen = pruefung.pruefe(werk, mit_satz=False)["meldungen"]
    assert any(m["stufe"] == "fehler" and "dpi" in m["text"] for m in meldungen)


# ------------------------------------------------------------------ Schnittstelle

KOPF = {"X-Druckreif": "1"}


def test_schnittstelle_ablauf(client, datenordner):
    assert client.get("/gesund").json["ok"] is True
    assert client.post("/api/werke", json={"typ": "chronik"}).status_code == 403  # ohne Schutzkopf

    antwort = client.post("/api/einlesen", json={"html": ZWILLING_HTML}, headers=KOPF)
    assert antwort.status_code == 201
    kennung = antwort.json["werke"][0]

    werk = client.get(f"/api/werke/{kennung}").json
    werk["eintraege"].append({"datum": "2050", "titel": "Die Antwort", "text": "Am Ende."})
    werk["eintraege"] = [e for e in werk["eintraege"] if e["datum"] != "2038"]
    werk = client.put(f"/api/werke/{kennung}", json=werk, headers=KOPF).json
    assert [e["datum"] for e in werk["eintraege"]] == ["2028", "2050"]

    # Anhaengen liest im Typ des Zielwerks
    client.post("/api/einlesen", json={"text": "## 2060 – Nachtrag\n\nSpäter.", "in_werk": kennung}, headers=KOPF)
    assert client.get(f"/api/werke/{kennung}").json["eintraege"][-1]["datum"] == "2060"

    # Bild aus dem Eingangsordner
    (datenordner / "eingang" / "vom-laptop.jpg").write_bytes(_bild())
    assert client.get("/api/eingang").json == ["vom-laptop.jpg"]
    name = client.post(f"/api/werke/{kennung}/bilder/aus-eingang", json={"name": "vom-laptop.jpg"},
                       headers=KOPF).json["bilder"][0]
    assert client.get(f"/api/werke/{kennung}/bilder/{name}/info").json["breite"] == 1800
    assert client.get("/api/eingang/../werk.json").status_code in (400, 404)

    assert client.get(f"/api/werke/{kennung}/vorschau.pdf").data.startswith(b"%PDF")
    for art in ("druck.pdf", "bildschirm.pdf", "web.html", "buch.epub", "expose.pdf", "werk.json"):
        assert client.get(f"/api/werke/{kennung}/export/{art}").status_code == 200, art
    assert client.get(f"/api/werke/{kennung}/pruefung").json["umfang"]["seiten"] > 0
    vorgaben = client.get("/api/vorgaben").json
    assert vorgaben["ki_text"]["unterstuetzt"] == "Texte mit KI-Unterstützung"
    assert "OLG Frankfurt" in vorgaben["erklaerungen"]["urheberrecht"]["hilfsmittel"]
    werk = client.get(f"/api/werke/{kennung}").json
    werk["ki"] = {"text": "unterstuetzt", "urheberrecht": "beides", "werkzeuge": "Claude"}
    client.put(f"/api/werke/{kennung}", json=werk, headers=KOPF)
    texte = client.get(f"/api/werke/{kennung}/rechtstexte").json
    assert "Inspiration und als Hilfsmittel" in texte["ki"] and texte["vermerk"][0].startswith("©")

    assert client.delete(f"/api/werke/{kennung}", headers=KOPF).json["ok"]
    assert client.get(f"/api/werke/{kennung}").status_code == 404


def test_projekte(client, datenordner):
    werk = client.post("/api/werke", json={"typ": "band"}, headers=KOPF).json["id"]
    assert client.get("/api/projekte").json == []
    assert client.post("/api/projekte", json={"name": "  "}, headers=KOPF).status_code == 400
    projekt = client.post("/api/projekte", json={"name": "Fluss  landschaften"}, headers=KOPF).json
    assert projekt["name"] == "Fluss landschaften"
    assert client.post("/api/projekte", json={"name": "fluss landschaften"}, headers=KOPF).status_code == 400

    # Zuordnen, Werkliste nennt das Projekt; Speichern des Werks laesst sie stehen
    client.post(f"/api/werke/{werk}/projekt", json={"projekt": projekt["id"]}, headers=KOPF)
    assert client.get("/api/werke").json[0]["projekt"] == projekt["id"]
    inhalt = client.get(f"/api/werke/{werk}").json
    client.put(f"/api/werke/{werk}", json=inhalt, headers=KOPF)
    assert client.get("/api/werke").json[0]["projekt"] == projekt["id"]

    # Neu, eingelesen und kopiert landet im Projekt; ein unbekanntes legt nichts an
    neu = client.post("/api/werke", json={"typ": "chronik", "projekt": projekt["id"]}, headers=KOPF).json["id"]
    eingelesen = client.post("/api/einlesen", json={"text": "## Eins\n\nText.", "projekt": projekt["id"]},
                             headers=KOPF).json["werke"][0]
    kopie = client.post(f"/api/werke/{werk}/kopie", headers=KOPF).json["id"]
    zahl = len(client.get("/api/werke").json)
    assert client.post("/api/werke", json={"typ": "band", "projekt": "unbekannt1"}, headers=KOPF).status_code == 404
    assert len(client.get("/api/werke").json) == zahl
    im_projekt = {w["id"] for w in client.get("/api/werke").json if w["projekt"] == projekt["id"]}
    assert im_projekt == {werk, neu, eingelesen, kopie}

    # Umbenennen, herausnehmen, Werk loeschen, Projekt loeschen (Werke bleiben)
    assert client.put(f"/api/projekte/{projekt['id']}", json={"name": "Zukunft"}, headers=KOPF).json["name"] == "Zukunft"
    client.post(f"/api/werke/{neu}/projekt", json={"projekt": ""}, headers=KOPF)
    client.delete(f"/api/werke/{kopie}", headers=KOPF)
    assert kopie not in json.loads((datenordner / "daten" / "projekte.json").read_text("utf-8"))["zuordnung"]
    assert client.delete(f"/api/projekte/{projekt['id']}", headers=KOPF).json["ok"]
    assert client.get("/api/projekte").json == []
    assert all(w["projekt"] == "" for w in client.get("/api/werke").json)
    assert len(client.get("/api/werke").json) == zahl - 1
    assert client.delete("/api/projekte/unbekannt1", headers=KOPF).status_code == 404
    assert client.post("/api/werke/abcdef123456/projekt", json={"projekt": ""}, headers=KOPF).status_code == 404


def test_zugangscode(monkeypatch):
    monkeypatch.setenv("DRUCKREIF_ZUGANGSCODE", "geheim")
    from druckreif.app import erzeuge

    client = erzeuge().test_client()
    assert client.get("/api/werke").status_code == 401
    assert client.get("/").status_code == 302
    assert client.post("/anmelden", data={"code": "falsch"}).status_code == 200
    assert client.post("/anmelden", data={"code": "geheim"}).status_code == 302
    assert client.get("/api/werke").status_code == 200


# ------------------------------------------------------- Veroeffentlichung, KI, Rechte

def _veroeffentlichungswerk():
    werk = speicher.speichere(einlesen.aus_html(ZWILLING_HTML))
    titel = speicher.bild_ablegen(werk["id"], "bahnsteig.jpg", _bild())
    ki_bild = speicher.bild_ablegen(werk["id"], "haende.jpg", _bild())
    werk["titelbild"] = {"datei": titel, "beschreibung": "Bahnsteig"}
    werk["eintraege"][0]["bild"] = {"datei": ki_bild, "unterschrift": "Zwei Hände", "lage": "oben"}
    werk["eintraege"][1]["text"] += f"\n\n![Der Brief]({ki_bild})\n\nWeiter."
    werk["jahr"] = "2026"
    werk["isbn"] = "978-3-00-000000-3"
    werk["angaben"] = {"anschrift": "Musterweg 1\n12345 Musterstadt", "kontakt": "post@example.org",
                       "auflage": "1. Auflage", "isbn_ebook": "978-3-00-000001-0", "fiktion": "begebenheit"}
    werk["ki"] = {"text": "unterstuetzt", "urheberrecht": "beides", "werkzeuge": "Claude"}
    werk["bilder"] = {titel: {"herkunft": "eigen", "alttext": "Leerer Bahnsteig"},
                      ki_bild: {"herkunft": "ki_generiert", "werkzeug": "Stable Diffusion", "alttext": "Zwei Hände"}}
    return speicher.speichere(werk)


def test_normalisiere_veroeffentlichungsangaben():
    werk = modell.normalisiere({"ki": {"text": "irgendwas", "urheberrecht": "beides"},
                                "angaben": {"sprache": "<script>", "dnb_hinweis": 0, "fiktion": "quatsch"},
                                "bilder": {"a.jpg": {"herkunft": "ki_generiert"}, "b.jpg": "kaputt"},
                                "satz": {"ki_bildmarke": "nirgends", "druckvermerk": "seitlich"}})
    assert werk["ki"]["text"] == "" and werk["ki"]["urheberrecht"] == "beides"
    assert werk["angaben"]["sprache"] == "de" and werk["angaben"]["dnb_hinweis"] is False
    assert werk["angaben"]["fiktion"] == "" and werk["angaben"]["tdm_vorbehalt"] is True
    assert list(werk["bilder"]) == ["a.jpg"] and werk["bilder"]["a.jpg"]["alttext"] == ""
    assert werk["satz"]["ki_bildmarke"] == "bild" and werk["satz"]["druckvermerk"] == ""


@pytest.mark.parametrize("stufe, recht, erwartet", [
    ("ohne", "eigen", "ohne generative KI"),
    ("unterstuetzt", "hilfsmittel", "als Hilfsmittel"),
    ("unterstuetzt", "inspiration", "Ideen und Anregungen"),
    ("unterstuetzt", "beides", "als Inspiration und als Hilfsmittel"),
    ("generiert", "generiert", "vollständig mit KI"),
    ("", "", ""),
])
def test_ki_hinweis(stufe, recht, erwartet):
    werk = modell.normalisiere({"autor": "A. Autorin", "ki": {"text": stufe, "urheberrecht": recht, "werkzeuge": "Claude"}})
    hinweis = rechte.ki_hinweis(werk)
    assert erwartet in hinweis
    if stufe in ("unterstuetzt", "generiert"):
        assert "(Claude)" in hinweis


def test_urheberrechtsvermerk_bei_ki_generiertem_text():
    eigen = modell.normalisiere({"autor": "A. Autorin", "jahr": "2026", "ki": {"urheberrecht": "beides"}})
    assert rechte.urheberrechtsvermerk(eigen) == ["© 2026 A. Autorin", "Alle Rechte vorbehalten."]
    generiert = modell.normalisiere({"autor": "A. Autorin", "jahr": "2026", "ki": {"text": "generiert", "urheberrecht": "generiert"}})
    vermerk = " ".join(rechte.urheberrechtsvermerk(generiert))
    assert "gemeinfrei" in vermerk and "Alle Rechte vorbehalten" not in vermerk
    assert rechte.impressum(generiert)["tdm"] == ""   # kein Vorbehalt fuer ungeschuetzten Text


def test_impressum_kennzeichnung_und_bildnachweis_im_druck():
    werk = _veroeffentlichungswerk()
    text = " ".join(seite.extract_text() for seite in PdfReader(io.BytesIO(satz.pdf(werk, "druck"))).pages)
    text = " ".join(text.split())
    for erwartet in ("Deutschen Nationalbibliothek", "§ 44b UrhG", "Zur Entstehung", "als Inspiration und als Hilfsmittel",
                     "Musterweg 1 · 12345 Musterstadt", "post@example.org", "ISBN 978-3-00-000001-0 (E-Book)",
                     "wahren Begebenheiten", "Bildnachweis"):
        assert erwartet in text, erwartet
    assert "KI-GENERIERT" in text.upper()                       # Marke am Bild
    assert "KI-generiert (Stable Diffusion): S." in text         # Bildnachweis mit Seitenzahl
    # Nur im Nachweis kennzeichnen: keine Marke am Bild, Nachweis bleibt auch ohne Bildnachweis-Schalter
    werk["satz"].update({"ki_bildmarke": "nachweis", "bildnachweis": False})
    html = satz.html(speicher.speichere(werk), "druck")
    assert 'class="ki-marke"' not in html and "KI-generiert (Stable Diffusion)" in html
    assert "© " + werk["autor"] + ":" not in html                # eigene Bilder entfallen dann


def test_web_und_epub_metadaten():
    werk = _veroeffentlichungswerk()
    web = satz.html(werk, "web")
    assert '<meta name="tdm-reservation" content="1">' in web and "Zur Entstehung" in web
    with zipfile.ZipFile(io.BytesIO(epub.baue(werk))) as archiv:
        opf = archiv.read("OEBPS/inhalt.opf").decode()
        assert 'prefix="tdm: http://www.w3.org/ns/tdmrep#"' in opf and "tdm:reservation" in opf
        assert "schema:accessibilitySummary" in opf and "alternativeText" in opf
        assert "urn:isbn:9783000000010" in opf and "<dc:rights>© 2026" in opf
        impressum = archiv.read("OEBPS/text/impressum.xhtml").decode()
        assert 'href="eintrag-001.xhtml#abb-2"' in impressum
        bild = archiv.read("OEBPS/bilder/haende.jpg")
        assert b"trainedAlgorithmicMedia" in bild[:4096]
        assert b"trainedAlgorithmicMedia" not in archiv.read("OEBPS/bilder/bahnsteig.jpg")[:4096]
        eintrag = archiv.read("OEBPS/text/eintrag-002.xhtml").decode()
        assert 'src="../bilder/haende.jpg"' in eintrag and "ki-marke" in eintrag


def test_herkunft_bleibt_lesbares_bild():
    from PIL import Image

    jpeg = rechte.mit_herkunft(_bild(40, 30), "ki_generiert")
    puffer = io.BytesIO()
    Image.new("RGB", (40, 30)).save(puffer, "PNG")
    png = rechte.mit_herkunft(puffer.getvalue(), "ki_bearbeitet")
    for daten in (jpeg, png):
        with Image.open(io.BytesIO(daten)) as bild:
            bild.load()
            assert bild.size == (40, 30)
    assert b"compositeWithTrainedAlgorithmicMedia" in png
    assert rechte.mit_herkunft(b"kein bild", "ki_generiert") == b"kein bild"


def test_isbn_pruefziffer():
    assert pruefung.isbn_gueltig("978-3-00-000000-3")
    assert pruefung.isbn_gueltig("978 3 16 148410 0")
    assert not pruefung.isbn_gueltig("978-3-00-000000-0")
    assert pruefung.isbn_gueltig("3-16-148410-X") and not pruefung.isbn_gueltig("3-16-148410-0")


def test_pruefung_veroeffentlichung():
    werk = _veroeffentlichungswerk()
    texte = lambda w: " ".join(m["text"] for m in pruefung.pruefe(w, mit_satz=False)["meldungen"])  # noqa: E731
    assert "KI-Nutzung" not in texte(werk) and "Postanschrift" not in texte(werk)

    werk["ki"] = {"text": "ohne", "urheberrecht": "hilfsmittel"}
    werk["angaben"]["anschrift"] = ""
    werk["angaben"]["kontakt"] = "www.example.org"
    werk["angaben"]["isbn_ebook"] = werk["isbn"]
    werk["bilder"]["bahnsteig.jpg"] = {"herkunft": "fremd"}
    werk["satz"]["ki_bildmarke"] = "nachweis"
    meldungen = pruefung.pruefe(speicher.speichere(werk), mit_satz=False)["meldungen"]
    alles = " ".join(m["text"] for m in meldungen)
    for erwartet in ("widersprechen sich", "Keine Postanschrift", "keine E-Mail-Adresse", "dieselbe ISBN",
                     "fremdes Bild ohne Urheber", "am Bild selbst gekennzeichnet", "100 % Autor*in"):
        assert erwartet in alles, erwartet
    assert all(m["art"] == "veroeffentlichung" for m in meldungen if "ISBN" in m["text"])

    werk["ki"] = {"text": "", "urheberrecht": ""}
    assert "Keine Angabe zur KI-Nutzung" in texte(speicher.speichere(werk))


def test_expose():
    werk = _veroeffentlichungswerk()
    werk["angaben"].update({"kurzbeschreibung": "Ein Versprechen über zehn Jahre.", "genre": "Chronik",
                            "synopsis": "Anfang.\n\nEnde.", "vita": "Schreibt seit 2020."})
    werk["eintraege"][0]["text"] = ("Ein Satz, der sich wiederholt. " * 40 + "\n\n") * 60
    werk = speicher.speichere(werk)
    html = expose.html(werk)
    assert "Ein Versprechen über zehn Jahre." in html and "Texte mit KI-Unterstützung" in html
    assert "haende.jpg" in html and "Mit KI generiert" in html
    probe = sum(len(k["html"]) for k in expose._leseprobe(werk))
    assert 0 < probe < 60_000                          # Leseprobe ist gekuerzt
    assert expose.pdf(werk).startswith(b"%PDF")


def test_datumsfolge_und_vorschau_anfang(client):
    folge = client.post("/api/datumsfolge", json={"daten": ["2001", "Herbst 1989", "", "9. November 1989"]}, headers=KOPF)
    assert folge.json == [1, 3, 0, 2]
    assert client.post("/api/datumsfolge", json={"daten": "x"}, headers=KOPF).status_code == 400
    werk = speicher.speichere(einlesen.aus_html(ZWILLING_HTML))
    antwort = client.get(f"/api/werke/{werk['id']}/vorschau.pdf?nur=anfang")
    assert antwort.status_code == 200 and antwort.data.startswith(b"%PDF")
    # Ein einzelnes Kapitel: Die Vorschau nennt die Seite, auf der es beginnt (davor Titel, Oberthema, Leerseiten).
    antwort = client.get(f"/api/werke/{werk['id']}/vorschau.pdf?nur={werk['eintraege'][0]['id']}")
    assert antwort.status_code == 200 and int(antwort.headers["X-Kapitelseite"]) % 2 == 1
    assert int(antwort.headers["X-Kapitelseite"]) > 1


# ------------------------------------------------------- Durchsicht: versteckte Fehler

def test_html_einlesen_verliert_keinen_text():
    # Text in unbekannten Elementen (so kopieren etwa Code-Editoren)
    werk = einlesen.aus_html("<div><div><span>Zeile eins</span></div><div><span>Zeile zwei</span></div></div>")
    assert werk["teile"][0]["text"] == "Zeile eins\n\nZeile zwei"
    werk = einlesen.aus_html("<div>Hallo <a href='#'>Link</a> und <span>mehr</span> Text</div><h4>Ende</h4>")
    assert werk["teile"][0]["text"] == "Hallo Link und mehr Text\n\n### Ende"
    # Hervorhebungen: Leerraum ausserhalb, mitten im Wort ohne Sternchen
    werk = einlesen.aus_html("<p>Er sagte <i>nein </i>und ging. Haus<i>tür</i>.</p>")
    assert werk["teile"][0]["text"] == "Er sagte *nein* und ging. Haustür."
    assert "<em>nein</em> und" in auszeichnung.zeile(werk["teile"][0]["text"], {})
    # Langer Text vor der ersten Ueberschrift bleibt ganz: als erstes Kapitel
    lang = "<p>" + "Ein Satz. " * 9000 + "</p><h2>Nachbemerkung</h2><p>Zum Schluss.</p>"
    werk = einlesen.aus_html(lang)
    assert werk["vorbemerkung"] == "" and len(werk["teile"]) == 2
    assert len(werk["teile"][0]["text"]) > 80000
    # Kapitel vor einer Zeitleiste werden Eintraege
    werk = einlesen.aus_html('<h2>Einleitung</h2><p>Vorweg.</p><section data-b="zeitleiste"><div data-r="e">'
                             '<p data-r="t">1989</p><h3>Mauerfall</h3><p>Text.</p></div></section>')
    assert werk["typ"] == "chronik" and [e["titel"] for e in werk["eintraege"]] == ["Einleitung", "Mauerfall"]
    # Liefert das HTML (fast) nichts, gilt der mitgeschickte Text
    werk = einlesen.erkenne_und_lies("Erster Absatz.\n\nZweiter Absatz. " * 50, html="<div><img src='x'></div>")[0]
    assert "Zweiter Absatz" in werk["teile"][0]["text"]
    # Ein kurzer Ausruf am Anfang ist kein Titel
    assert einlesen.aus_text("Lauf!\n\nSie rannte los.")["titel"] == ""


def test_projektdatei_beschaedigt_bleibt_erhalten(datenordner):
    from druckreif import projekte

    projekte.anlegen("Erstes")
    datei = datenordner / "daten" / "projekte.json"
    datei.write_text('{"projekte": [', "utf-8")
    projekte.anlegen("Neu")
    beiseite = list((datenordner / "daten").glob("projekte.beschaedigt-*.json"))
    assert len(beiseite) == 1 and beiseite[0].read_text("utf-8") == '{"projekte": ['


def test_konflikt_beim_speichern(client):
    kennung = client.post("/api/werke", json={"typ": "kurzgeschichte"}, headers=KOPF).json["id"]
    fenster_a = client.get(f"/api/werke/{kennung}").json
    fenster_b = client.get(f"/api/werke/{kennung}").json
    fenster_a["titel"] = "Aus Fenster A"
    gespeichert = client.put(f"/api/werke/{kennung}", json=fenster_a, headers=KOPF).json
    assert gespeichert["fassung"] == fenster_a["fassung"] + 1
    fenster_b["titel"] = "Aus Fenster B"
    antwort = client.put(f"/api/werke/{kennung}", json=fenster_b, headers=KOPF)
    assert antwort.status_code == 409 and antwort.json["konflikt"] is True
    assert client.get(f"/api/werke/{kennung}").json["titel"] == "Aus Fenster A"
    # Bewusst ueberschreiben: die andere Fassung bleibt als eigener Stand erhalten
    assert client.put(f"/api/werke/{kennung}", json={**fenster_b, "ueberschreiben": True}, headers=KOPF).status_code == 200
    andere = list((speicher._werkordner(kennung) / "staende").glob("*-andere-fassung.json"))
    assert len(andere) == 1 and json.loads(andere[0].read_text("utf-8"))["titel"] == "Aus Fenster A"
    assert "ueberschreiben" not in client.get(f"/api/werke/{kennung}").json
    fenster_b.pop("fassung")
    assert client.put(f"/api/werke/{kennung}", json=fenster_b, headers=KOPF).status_code == 200
    # Umbenennen aendert nur den Titel
    neu = client.put(f"/api/werke/{kennung}/titel", json={"titel": "Neuer Titel"}, headers=KOPF).json
    assert neu["titel"] == "Neuer Titel" and neu["teile"] == fenster_b["teile"]
    # Ein Koerper, der kein Objekt ist, ist ein Fehler der Anfrage, kein Absturz
    assert client.put(f"/api/werke/{kennung}", json=[1, 2], headers=KOPF).status_code == 400
    assert client.post("/api/werke", json=[1], headers=KOPF).status_code == 400


def test_geloeschtes_werk_kommt_nicht_zurueck(client):
    kennung = client.post("/api/werke", json={"typ": "kurzgeschichte"}, headers=KOPF).json["id"]
    offen = client.get(f"/api/werke/{kennung}").json
    assert client.delete(f"/api/werke/{kennung}", headers=KOPF).status_code == 200
    # Ein spaetes Speichern aus einem anderen Fenster legt das Werk nicht wieder an
    assert client.put(f"/api/werke/{kennung}", json=offen, headers=KOPF).status_code == 404
    with pytest.raises(speicher.NichtGefunden):
        speicher.speichere(offen, basis=offen["fassung"])
    assert not speicher.existiert(kennung) and not speicher._werkordner(kennung).exists()


def test_doppelte_kennungen_werden_ersetzt():
    werk = modell.normalisiere({"typ": "band", "teile": [{"id": "abcd1234", "titel": "A"}, {"id": "abcd1234", "titel": "B"}]})
    assert len({t["id"] for t in werk["teile"]}) == 2


def test_werkpaket_mit_bildern(client):
    kennung = client.post("/api/werke", json={"typ": "kurzgeschichte", "titel": "Mit Bild"}, headers=KOPF).json["id"]
    name = speicher.bild_ablegen(kennung, "umschlag.jpg", _bild())
    werk = client.get(f"/api/werke/{kennung}").json
    werk["titelbild"] = {"datei": name}
    werk["teile"][0]["text"] = f"Anfang.\n\n![Bild]({name})"
    client.put(f"/api/werke/{kennung}", json=werk, headers=KOPF)
    paket = client.get(f"/api/werke/{kennung}/export/werk.zip").data
    with zipfile.ZipFile(io.BytesIO(paket)) as archiv:
        assert sorted(archiv.namelist()) == ["bilder/umschlag.jpg", "werk.json"]
    antwort = client.post("/api/einlesen/paket", data={"paket": (io.BytesIO(paket), "mit-bild.druckreif.zip")},
                          headers=KOPF, content_type="multipart/form-data")
    assert antwort.status_code == 201
    neu = antwort.json["werke"][0]
    assert neu != kennung and speicher.bilder(neu) == ["umschlag.jpg"]
    assert client.get(f"/api/werke/{neu}").json["titelbild"]["datei"] == "umschlag.jpg"
    kaputt = client.post("/api/einlesen/paket", data={"paket": (io.BytesIO(b"kein zip"), "x.zip")},
                         headers=KOPF, content_type="multipart/form-data")
    assert kaputt.status_code == 400


def test_zip_mit_werkpaketen_darin(client):
    """Ein gepackter Ordner um das Werkpaket herum laesst sich direkt oeffnen."""

    def huelle(inhalt: dict) -> bytes:
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w") as archiv:
            for name, daten in inhalt.items():
                archiv.writestr(name, daten)
        return puffer.getvalue()

    def hoch(daten: bytes):
        return client.post("/api/einlesen/paket", data={"paket": (io.BytesIO(daten), "Muster.zip")},
                           headers=KOPF, content_type="multipart/form-data")

    pakete = []
    for titel in ("Erstes", "Zweites"):
        kennung = client.post("/api/werke", json={"typ": "kurzgeschichte", "titel": titel}, headers=KOPF).json["id"]
        speicher.bild_ablegen(kennung, "bild.jpg", _bild())
        pakete.append(client.get(f"/api/werke/{kennung}/export/werk.zip").data)
    antwort = hoch(huelle({"Muster/LIESMICH.txt": "Hallo", "Muster/a.druckreif.zip": pakete[0],
                           "Muster/b.druckreif.zip": pakete[1], "__MACOSX/Muster/._a.druckreif.zip": b"x"}))
    assert antwort.status_code == 201
    assert [client.get(f"/api/werke/{k}").json["titel"] for k in antwort.json["werke"]] == ["Erstes", "Zweites"]
    assert all(speicher.bilder(k) == ["bild.jpg"] for k in antwort.json["werke"])
    # Ist eines beschaedigt, entsteht gar kein Werk statt eines halben Stapels.
    vorher = len(client.get("/api/werke").json)
    assert hoch(huelle({"a.druckreif.zip": pakete[0], "b.druckreif.zip": b"kaputt"})).status_code == 400
    assert len(client.get("/api/werke").json) == vorher
    # Mehrere ZIP-Dateien auf einmal; eine Meldung nennt die Datei, die nicht passt.
    def zusammen(*dateien):
        return client.post("/api/einlesen/paket", headers=KOPF, content_type="multipart/form-data",
                           data={"paket": [(io.BytesIO(d), f"{i}.zip") for i, d in enumerate(dateien, 1)]})

    beide = zusammen(huelle({"a.druckreif.zip": pakete[0]}), pakete[1])
    assert beide.status_code == 201 and len(beide.json["werke"]) == 2
    falsch = zusammen(pakete[0], huelle({"text.md": "x"}))
    assert falsch.status_code == 400 and falsch.json["fehler"].startswith("2.zip: ")
    ohne = hoch(huelle({"Muster/text.md": "# Titel"}))
    assert ohne.status_code == 400 and "kein Werkpaket" in ohne.json["fehler"]


def test_handyfoto_wird_aufgerichtet(datenordner):
    from PIL import Image

    werk = speicher.speichere(modell.neues_werk("kurzgeschichte"))
    puffer = io.BytesIO()
    exif = Image.Exif()
    exif[0x0112] = 6   # um 90 Grad zu drehen
    Image.new("RGB", (3000, 2000), (90, 120, 180)).save(puffer, "JPEG", exif=exif)
    name = speicher.bild_ablegen(werk["id"], "handy.jpg", puffer.getvalue())
    pfad = speicher.bildpfad(werk["id"], name)
    assert satz.bildgroesse(pfad) == (2000, 3000)
    with Image.open(io.BytesIO(satz.bild_fuer_bildschirm(pfad))) as bild:
        assert bild.size[1] > bild.size[0]   # hochkant, wie fotografiert


def test_epub_namen_und_inhaltsverzeichnis(datenordner):
    from PIL import Image

    werk = speicher.speichere(modell.neues_werk("chronik"))
    puffer = io.BytesIO()
    Image.new("RGB", (800, 600), (10, 10, 10)).save(puffer, "TIFF")
    tif = speicher.bild_ablegen(werk["id"], "foto.tif", puffer.getvalue())
    png = speicher.bild_ablegen(werk["id"], "foto.png", _bild())
    werk["eintraege"] = [{"datum": "", "titel": "", "text": f"![]({tif})"},
                         {"datum": "1990", "titel": "Zwei", "text": f"![]({png})"}]
    werk = speicher.speichere(werk)
    with zipfile.ZipFile(io.BytesIO(epub.baue(werk))) as archiv:
        namen = archiv.namelist()
        assert len(namen) == len(set(namen))
        assert "OEBPS/bilder/foto-tif.png" in namen and "OEBPS/bilder/foto.png" in namen
        assert "></a>" not in archiv.read("OEBPS/nav.xhtml").decode("utf-8")


def test_zeitraum_auf_der_titelseite():
    werk = modell.normalisiere({"typ": "chronik", "eintraege": [
        {"datum": "1945", "titel": "A"}, {"datum": "1961", "titel": "B"}, {"datum": "", "titel": "Epilog"}]})
    werk["id"] = "abcdef12"
    assert satz.aufbereiten(werk)["spanne"] == "1945 – 1961"


def test_pruefung_auch_in_vor_und_nachwort():
    werk = speicher.speichere(modell.normalisiere({"typ": "kurzgeschichte", "nachwort": "![](fehlt.jpg)",
                                                   "teile": [{"titel": "", "text": "Ein Text."}]}))
    meldungen = pruefung.pruefe(werk, mit_satz=False)["meldungen"]
    assert any(m["art"] == "texte" and "fehlt.jpg" in m["text"] for m in meldungen)


def test_expose_ohne_bildzeilen_mitten_im_absatz():
    werk = _veroeffentlichungswerk()
    werk["eintraege"][0]["text"] = "Erste Zeile.\n![Bild](haende.jpg)\nZweite Zeile."
    html = expose.html(speicher.speichere(werk))
    assert "Bild fehlt" not in html and "![" not in html


def test_beschaedigtes_werk_bricht_die_bibliothek_nicht(client, datenordner):
    client.post("/api/werke", json={"typ": "kurzgeschichte", "titel": "Heil"}, headers=KOPF)
    werke = datenordner / "daten" / "werke"
    (werke / "abcdef99").mkdir()
    (werke / "abcdef99" / "werk.json").write_text("[1, 2]", "utf-8")
    (werke / "abcdef98").mkdir()
    (werke / "abcdef98" / "werk.json").write_text('{"titel": "Null", "geaendert": null}', "utf-8")
    (werke / "Kopie von abcdef98").mkdir()
    (werke / "Kopie von abcdef98" / "werk.json").write_text('{"titel": "Kopie"}', "utf-8")
    titel = sorted(w["titel"] for w in client.get("/api/werke").json)
    assert titel == ["Heil", "Null"]


def test_anmeldung_mit_umlaut(monkeypatch):
    monkeypatch.setenv("DRUCKREIF_ZUGANGSCODE", "geheim")
    from druckreif.app import erzeuge

    client = erzeuge().test_client()
    assert client.post("/anmelden", data={"code": "gähn"}).status_code == 200
    client.set_cookie("druckreif", "ä")
    assert client.get("/api/werke").status_code == 401


def test_verlag_ohne_autor_ist_kein_selbstverlag():
    werk = _veroeffentlichungswerk()
    werk.update({"verlag": "Musterverlag GmbH", "autor": ""})
    werk["angaben"]["klarname"] = ""
    assert "Verlag: Musterverlag GmbH" in rechte.impressum(werk)["verlag"]

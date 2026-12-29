"""Druckdaten: PDF/X fuer Innenteil und Umschlag, Druckdienste, Strichcode, Farben."""

from __future__ import annotations

import io
import re

import pytest
from PIL import Image
from pypdf import PdfReader

from druckreif import druck, modell, pruefung, satz, speicher

MM = 72 / 25.4


def _bild(breite=1600, hoehe=1100, farbe=(180, 110, 70), art="JPEG") -> bytes:
    puffer = io.BytesIO()
    Image.new("RGB", (breite, hoehe), farbe).save(puffer, art)
    return puffer.getvalue()


def _werk(typ="kurzgeschichte", **druckwahl) -> dict:
    werk = modell.neues_werk(typ, "Das Haus am Fluss")
    werk["autor"] = "Kunigunde Ochsenknecht"
    werk["verlag"] = "Edition Wunderlich"
    werk["isbn"] = "978-3-16-148410-0"
    werk["klappentext"] = "Ein Sommer, ein Haus und eine Frage.\n\nElfriede Wunderlich kehrt zurück."
    werk["teile"][0]["text"] = "## Anfang\n\n" + "Es war einmal ein langer Satz, der nicht enden wollte. " * 120
    werk["druck"] = {**werk.get("druck", {}), **druckwahl}
    werk = speicher.speichere(modell.normalisiere(werk))
    speicher.bild_ablegen(werk["id"], "titel.jpg", _bild())
    werk = speicher.lade(werk["id"])
    werk["titelbild"] = {"datei": "titel.jpg", "beschreibung": "Ein Fluss"}
    return speicher.speichere(werk)


def _kasten(seite, name):
    wert = seite.get(name)
    return [float(x) for x in wert] if wert is not None else None


def _inhalt(leser) -> str:
    """Alle Inhaltsstroeme der Seiten und Formulare als Text."""
    teile = []
    for seite in leser.pages:
        teile.append(seite.get_contents().get_data().decode("latin-1"))
        for x in (seite["/Resources"].get("/XObject") or {}).values():
            x = x.get_object()
            if x.get("/Subtype") == "/Form":
                teile.append(x.get_data().decode("latin-1"))
    return "\n".join(teile)


def _pruefe_pdfx(daten: bytes, version: str) -> PdfReader:
    """Die Pflichten von PDF/X, die sich am Dokument ablesen lassen."""
    leser = PdfReader(io.BytesIO(daten))
    info = leser.metadata
    assert leser.pdf_header == "%PDF-1.4"
    assert info["/GTS_PDFXVersion"] == version
    assert info.get("/Title") and info.get("/Trapped") == "/False"
    assert leser.trailer.get("/ID")
    absicht = leser.trailer["/Root"]["/OutputIntents"][0].get_object()
    assert absicht["/S"] == "/GTS_PDFX" and absicht["/OutputConditionIdentifier"] == "FOGRA39"
    assert absicht["/DestOutputProfile"].get_object()["/N"] == 4
    for seite in leser.pages:
        medien, beschnitt, schnitt = _kasten(seite, "/MediaBox"), _kasten(seite, "/BleedBox"), _kasten(seite, "/TrimBox")
        assert schnitt and beschnitt
        assert medien[0] <= beschnitt[0] <= schnitt[0] and medien[1] <= beschnitt[1] <= schnitt[1]
        assert schnitt[2] <= beschnitt[2] <= medien[2] and schnitt[3] <= beschnitt[3] <= medien[3]
        assert not seite.get("/Annots")
        for gs in (seite["/Resources"].get("/ExtGState") or {}).values():
            gs = gs.get_object()
            assert float(gs.get("/ca", 1)) == 1 and float(gs.get("/CA", 1)) == 1 and gs.get("/SMask") in (None, "/None")
        for x in (seite["/Resources"].get("/XObject") or {}).values():
            x = x.get_object()
            assert not x.get("/Group") and not x.get("/SMask")
            if x.get("/Subtype") == "/Image":
                assert x["/ColorSpace"] in ("/DeviceCMYK", "/DeviceGray")
        for schrift in seite["/Resources"]["/Font"].values():
            nachfahre = schrift.get_object()["/DescendantFonts"][0].get_object()
            assert "/FontFile2" in nachfahre["/FontDescriptor"].get_object()
    inhalt = _inhalt(leser)
    assert not re.search(r"\s(rg|RG)\s", inhalt), "RGB-Farben im Druck-PDF"
    return leser


# ------------------------------------------------------------- Strichcode

def test_isbn13_und_pruefziffer():
    assert druck.isbn13("978-3-16-148410-0") == "9783161484100"
    assert druck.isbn13("3-16-148410-X") == "9783161484100"     # ISBN-10 wird umgerechnet
    assert druck.isbn13("978-3-16-148410-1") is None
    assert druck.isbn13("3-16-148410-1") is None
    assert druck.isbn13("977-3-16-148410-0") is None
    assert druck.isbn13("") is None


def test_ean13_laesst_sich_zuruecklesen():
    ziffern = "9783161484100"
    module = druck.ean13_module(ziffern)
    assert len(module) == 95
    assert module[:3] == "101" and module[45:50] == "01010" and module[92:] == "101"
    links = [module[3 + 7 * i: 10 + 7 * i] for i in range(6)]
    rechts = [module[50 + 7 * i: 57 + 7 * i] for i in range(6)]
    gelesen, paritaet = "", ""
    for code in links:
        if code in druck._EAN_L:
            gelesen += str(druck._EAN_L.index(code)); paritaet += "L"
        else:
            gelesen += str(druck._EAN_G.index(code)); paritaet += "G"
    gelesen += "".join(str(druck._EAN_R.index(code)) for code in rechts)
    assert str(druck._EAN_PARITAET.index(paritaet)) + gelesen == ziffern


# ------------------------------------------------------------------ Farben

def test_farben_fuer_den_druck():
    farbig, sw, probe = druck.Farben("druck-farbig"), druck.Farben("druck-sw"), druck.Farben("probe-sw")
    assert farbig("#1f1b17", "text") == "device-cmyk(0 0 0 1)"          # Text in reinem Schwarz
    assert farbig("#ffffff") == "device-cmyk(0 0 0 0)"
    c, m, y, k = map(float, re.findall(r"[\d.]+", farbig("#b85c38")))
    assert m > 0.4 and y > 0.4 and c < 0.3                              # Kupfer bleibt warm
    assert sw("#b85c38").startswith("device-cmyk(0 0 0 ")              # Schwarz-Weiss: nur K
    assert re.fullmatch(r"#([0-9a-f]{2})\1\1", probe("#b85c38"))        # Vorschau in Grau
    assert druck.Farben("bildschirm")("#b85c38") == "#b85c38"
    werte = [druck.schwarzanteil(l) for l in range(0, 101, 5)]
    assert werte == sorted(werte, reverse=True) and werte[0] == pytest.approx(1, abs=0.02) and werte[-1] == 0


def test_bilder_fuer_den_druck(datenordner):
    pfad = datenordner / "probe.png"
    pfad.write_bytes(_bild(art="PNG"))
    grau = druck.bild_fuer_druck(pfad, "grau")
    cmyk = druck.bild_fuer_druck(pfad, "cmyk")
    with Image.open(grau) as b:
        assert b.mode == "L"
    with Image.open(cmyk) as b:
        assert b.mode == "CMYK" and b.format == "JPEG"
    assert druck.bild_fuer_druck(pfad, "grau") == grau                  # aus dem Zwischenspeicher


# ---------------------------------------------------------- Druckdienste

def test_ruecken_und_umschlagmasse_je_dienst():
    werk = _werk(dienst="kdp", papier="creme")
    assert druck.ruecken_mm(werk, 240) == pytest.approx(240 * 0.0635, abs=0.01)
    m = druck.masse(werk, 240)
    assert m["beschnitt"] == pytest.approx(3.2)
    assert m["gesamt_b"] == pytest.approx(2 * 120 + m["ruecken"] + 2 * 3.2, abs=0.05)

    werk["druck"]["dienst"] = "bod"
    assert druck.ruecken_mm(werk, 238) == pytest.approx(240 * 0.0675 + 0.6, abs=0.01)   # Lagen zu 4 Seiten
    assert druck.masse(werk, 238)["beschnitt"] == pytest.approx(5)

    werk["druck"]["ruecken_mm"] = 17.5                                     # Wert aus dem Umschlagrechner
    assert druck.ruecken_mm(werk, 238) == 17.5

    werk["druck"].update(bindung="hardcover", ruecken_mm=0.0, dienst="allgemein")
    m = druck.masse(werk, 240)
    assert m["hardcover"] and m["beschnitt"] == pytest.approx(15) and m["falz"] > 0
    assert m["u1"]["b"] > 120                                             # Deckel steht ueber den Buchblock


def test_innenteil_ist_pdfx():
    werk = _werk()
    leser = _pruefe_pdfx(satz.pdf(werk, "druck"), "PDF/X-3:2003")
    seite = leser.pages[0]
    schnitt, beschnitt = _kasten(seite, "/TrimBox"), _kasten(seite, "/BleedBox")
    assert (schnitt[2] - schnitt[0]) / MM == pytest.approx(120, abs=0.1)
    assert (schnitt[0] - beschnitt[0]) / MM == pytest.approx(werk["satz"]["anschnitt"], abs=0.05)

    werk["druck"]["dienst"] = "kdp"                                       # KDP: X-1a, ohne Beschnitt und Marken
    leser = _pruefe_pdfx(satz.pdf(werk, "druck"), "PDF/X-1a:2003")
    seite = leser.pages[0]
    assert _kasten(seite, "/MediaBox") == _kasten(seite, "/TrimBox") == _kasten(seite, "/BleedBox")


def test_schnittmarken_ausserhalb_des_beschnitts():
    werk = _werk()
    werk["satz"].update(anschnitt=3, schnittmarken=True)
    leser = _pruefe_pdfx(satz.pdf(werk, "druck"), "PDF/X-3:2003")
    seite = leser.pages[0]
    medien, beschnitt = _kasten(seite, "/MediaBox"), _kasten(seite, "/BleedBox")
    assert (beschnitt[0] - medien[0]) / MM == pytest.approx(druck.MARKEN_PLATZ, abs=0.05)
    assert "1 1 1 1 K" in seite.get_contents().get_data().decode("latin-1")   # Passerfarbe


def test_schwarzweiss_innenteil_rechnet_bilder_in_grau():
    werk = _werk()
    werk["teile"][0]["text"] += "\n\n![Ein Bild](titel.jpg)\n\n" + "Weiter im Text. " * 20
    leser = PdfReader(io.BytesIO(satz.pdf(werk, "druck")))
    raeume = {str(x.get_object()["/ColorSpace"]) for s in leser.pages
              for x in (s["/Resources"].get("/XObject") or {}).values() if x.get_object().get("/Subtype") == "/Image"}
    assert raeume == {"/DeviceGray"}
    werk["druck"]["innen"] = "farbig"
    leser = PdfReader(io.BytesIO(satz.pdf(werk, "druck")))
    raeume = {str(x.get_object()["/ColorSpace"]) for s in leser.pages
              for x in (s["/Resources"].get("/XObject") or {}).values() if x.get_object().get("/Subtype") == "/Image"}
    assert raeume == {"/DeviceCMYK"}


# ----------------------------------------------------------------- Umschlag

@pytest.mark.parametrize("dienst,stil,bindung", [("allgemein", "typografisch", "softcover"), ("kdp", "bild", "softcover"),
                                                  ("bod", "farbe", "hardcover"), ("tolino", "typografisch", "softcover")])
def test_umschlag_ist_pdfx(dienst, stil, bindung):
    werk = _werk(dienst=dienst, umschlag_stil=stil, bindung=bindung)
    daten = druck.pdf(werk, 200)
    leser = _pruefe_pdfx(daten, "PDF/X-1a:2003" if dienst == "kdp" else "PDF/X-3:2003")
    assert len(leser.pages) == 1
    m = druck.masse(werk, 200)
    schnitt = _kasten(leser.pages[0], "/TrimBox")
    assert (schnitt[2] - schnitt[0]) / MM == pytest.approx(m["breite"], abs=0.1)
    assert (schnitt[3] - schnitt[1]) / MM == pytest.approx(m["hoehe"], abs=0.1)
    text = leser.pages[0].extract_text()
    assert "Das Haus am Fluss" in text and "OCHSENKNECHT" in text.upper()
    eigener_code = druck.einstellungen(werk)["barcode"] == "eigen"
    assert ("978-3-16-148410-0" in text) == eigener_code                # BoD und KDP setzen den Code selbst


def test_rueckenschrift_erst_ab_genug_seiten():
    werk = _werk(dienst="bod")
    assert druck._ruecken_schrift(werk, druck.masse(werk, 60)) == 0          # BoD: erst ab 80 Seiten
    assert druck._ruecken_schrift(werk, druck.masse(werk, 240)) >= druck.RUECKEN_SCHRIFT_MIN_PT
    werk["druck"]["dienst"] = "allgemein"
    assert druck._ruecken_schrift(werk, druck.masse(werk, 40)) == 0          # Rücken zu schmal
    text = PdfReader(io.BytesIO(druck.pdf(werk, 300))).pages[0].extract_text()
    assert re.sub(r"\s+", " ", text).count("Das Haus am Fluss") == 2           # Vorderseite und Rücken


def test_umschlag_befunde():
    werk = _werk(dienst="tolino")
    befunde = druck.pruefen(werk, 12)
    assert any(b["stufe"] == "fehler" and b["abschnitt"] == "druck" and "24" in b["text"] for b in befunde)
    werk["klappentext"] = "\n\n".join(["Elfriede Wunderlich kehrt nach zwanzig Jahren in das Dorf zurück, "
                                       "und nichts ist mehr, wie es war."] * 16)
    assert any("Klappentext" in b["text"] for b in druck.pruefen(werk, 120))
    werk["isbn"] = "978-3-16-148410-1"
    assert any("gültige ISBN" in b["text"] for b in druck.pruefen(werk, 120))


def test_druckpruefung_nennt_umschlag_und_lagen():
    werk = _werk(dienst="bod")
    ergebnis = pruefung.pruefe(werk)
    umschlag = ergebnis["umfang"]["umschlag"]
    assert umschlag["dienst"].startswith("BoD") and umschlag["ruecken"] > 0 and umschlag["breite"] > 240
    seiten = ergebnis["umfang"]["seiten"]
    if seiten % 4:
        assert any("Lagen zu 4" in m["text"] and m["abschnitt"] == "druck" for m in ergebnis["meldungen"])
    assert druck.seitenzahl(werk) == seiten                                  # die Prüfung merkt sich die Seitenzahl


KOPF = {"X-Druckreif": "1"}


def test_umschlag_ueber_die_schnittstelle(client):
    antwort = client.post("/api/werke", json={"typ": "kurzgeschichte", "titel": "Probe"}, headers=KOPF)
    kennung = antwort.get_json()["id"]
    werk = client.get(f"/api/werke/{kennung}").get_json()
    werk["druck"]["dienst"] = "epubli"
    assert client.put(f"/api/werke/{kennung}", json=werk, headers=KOPF).status_code == 200
    masse = client.get(f"/api/werke/{kennung}/umschlag").get_json()
    assert masse["beschnitt"] == 3 and masse["breite"] > 240 and masse["seiten"] > 0
    vorschau = client.get(f"/api/werke/{kennung}/umschlag-vorschau.pdf")
    assert vorschau.status_code == 200 and vorschau.data.startswith(b"%PDF")
    assert b"GTS_PDFXVersion" not in vorschau.data                         # Ansicht mit Hilfslinien, kein PDF/X
    export = client.get(f"/api/werke/{kennung}/export/umschlag.pdf")
    assert export.status_code == 200 and b"GTS_PDFXVersion" in export.data
    vorgaben = client.get("/api/vorgaben").get_json()
    assert set(vorgaben["druckdienste"]) == set(druck.DIENSTE) and vorgaben["druck_vorgabe"]["dienst"] == "allgemein"

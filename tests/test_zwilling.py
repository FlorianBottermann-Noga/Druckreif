"""Anschluss an den Digitalen Zwilling: jede Buchvorlage, jeder Weg.

Die Muster in ``tests/zwilling`` erzeugen die echten Buch-Generatoren des
Zwillings (``werkzeuge/zwilling_muster.js``). Aendert sich dort eine Vorlage,
werden die Muster neu erzeugt - diese Tests zeigen dann, ob Druckreif sie
noch vollstaendig und richtig uebernimmt.

Wege: das Buch-HTML (Phase „Buch“, unter „Texte“ kopiert oder als Datei),
dasselbe so, wie es aus dem seitenweise umbrechenden Texte-Editor kopiert
ankommt, und die Datensicherung (roh, aus Google Drive, in Teilen).
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from pathlib import Path

import pytest
from pypdf import PdfReader

from druckreif import einlesen, epub, satz, speicher

MUSTER = Path(__file__).parent / "zwilling"
VORLAGEN = ["chronik", "kurzgeschichten", "tagebuch", "kurzgeschichte"]

# Was im Buch des Zwillings steht und in Druckreif ankommen muss.
ERWARTET = {
    "chronik": {
        "typ": "chronik", "titel": "Die Mühle am Wehr", "untertitel": "Chronik eines Dorfes",
        "gattung": "", "titelbild": "Bleistiftzeichnung: eine Wassermühle mit offenem Tor",
        "liste": [("2026", "Herbst 2026", "Der Grundstein", "Ein Mühlrad im Herbstlaub", 3),
                  ("2031", "Winter 2031 · Fünf Jahre später", "Das Hochwasser", None, 3),
                  ("2050", "Frühjahr 2050 · Neunzehn Jahre später", "Das Dorffest", "Ein Festzelt, leer", 2)],
    },
    "kurzgeschichten": {
        "typ": "band", "titel": "Nachbarn", "untertitel": "Geschichten", "gattung": "Kurzgeschichten",
        "titelbild": "Titelbild: Bleistiftzeichnung",
        "liste": [("Oberlauf", "", "Die Schleuse", "Eine Schleuse im Nebel", 2),
                  ("Oberlauf", "", "Fünf Uhr", None, 1),
                  ("Unterlauf", "", "Der Kahn", None, 2)],
    },
    "tagebuch": {
        "typ": "tagebuch", "titel": "Notizen aus dem Gärtnerhaus", "untertitel": "", "gattung": "Novelle",
        "titelbild": "Titelbild: Bleistiftzeichnung",
        "liste": [("", "März bis Mai", "Anreise", None, 3),
                  ("", "", "Der Riss", None, 2)],
    },
    "kurzgeschichte": {
        "typ": "kurzgeschichte", "titel": "Seegang", "untertitel": "", "gattung": "Kurzgeschichte",
        "titelbild": "Ein Ruderboot am Steg",
        "liste": [("", "", "Seegang", "Ein Tau auf einem Steg", 4)],
    },
}


def _absaetze(text: str) -> int:
    return len([a for a in re.split(r"\n\s*\n", text)
                if a.strip() and not a.startswith("### ") and a.strip() != "* * *"])


def _zusammenfassung(werk: dict) -> dict:
    if werk["typ"] == "chronik":
        liste = [(e["datum"], e["zusatz"], e["titel"], (e["bild"] or {}).get("beschreibung"), _absaetze(e["text"]))
                 for e in werk["eintraege"]]
    else:
        liste = [(t["gruppe"], t["untertitel"], t["titel"], (t["bild"] or {}).get("beschreibung"), _absaetze(t["text"]))
                 for t in werk["teile"]]
    return {"typ": werk["typ"], "titel": werk["titel"], "untertitel": werk["untertitel"], "gattung": werk["gattung"],
            "titelbild": (werk["titelbild"] or {}).get("beschreibung"), "liste": liste}


def _wie_aus_texte_kopiert(html: str) -> str:
    """So kommt das Buch an, wenn man es im Texte-Editor des Zwillings markiert
    und kopiert: in Seiten (div.tx-page), ein Absatz an der Seitengrenze geteilt."""

    treffer = max(re.finditer(r"<p>([^<]{120,})</p>", html), key=lambda m: len(m.group(1)))
    text = treffer.group(1)
    mitte = text.index(" ", len(text) // 2)
    geteilt = (f'<p data-split="1">{text[:mitte]}</p></div><div class="tx-page">'
               f'<p data-cont="1">{text[mitte:]}</p>')
    return '<div class="tx-page">' + html[:treffer.start()] + geteilt + html[treffer.end():] + "</div>"


@pytest.mark.parametrize("vorlage", VORLAGEN)
def test_buch_html_jeder_vorlage(vorlage):
    werk = einlesen.aus_html((MUSTER / f"{vorlage}.html").read_text(encoding="utf-8"))
    assert _zusammenfassung(werk) == ERWARTET[vorlage]
    assert werk["ki"]["werkzeuge"] == "Claude (Anthropic) im Digitalen Zwilling"
    # Die rechtlichen Angaben trifft man selbst; nichts ist vorausgewaehlt.
    assert werk["ki"]["text"] == "" and werk["ki"]["urheberrecht"] == ""


@pytest.mark.parametrize("vorlage", VORLAGEN)
def test_aus_texte_kopiert_mit_seitenumbruch(vorlage):
    html = _wie_aus_texte_kopiert((MUSTER / f"{vorlage}.html").read_text(encoding="utf-8"))
    assert 'data-cont="1"' in html
    werk = einlesen.aus_html(html)
    assert _zusammenfassung(werk) == ERWARTET[vorlage]
    # Die Haelften sind wieder ein Absatz - ohne Leerzeichen dazwischen zu verlieren oder zu verdoppeln.
    alles = "\n\n".join(x["text"] for x in werk["eintraege"] + werk["teile"])
    assert "  " not in alles and "Laternen bis zur Ecke" in alles


def _datei(name: str) -> str:
    return (MUSTER / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("dateien", [
    ["sicherung-roh.json"],
    ["Zwilling-Sicherung 2026-12-22.json"],
    ["Zwilling-Sicherung 2026-12-22 (2 von 2).json", "Zwilling-Sicherung 2026-12-22 (1 von 2).json"],
])
def test_datensicherung_jede_form(dateien):
    inhalte = [_datei(d) for d in dateien]
    werke = (einlesen.erkenne_und_lies(inhalte[0]) if len(inhalte) == 1
             else einlesen.erkenne_und_lies("", dateien=inhalte))
    assert {w["titel"]: _zusammenfassung(w) for w in werke} == {e["titel"]: e for e in ERWARTET.values()}
    band = next(w for w in werke if w["typ"] == "band")
    assert band["angaben"]["kurzbeschreibung"] == "Geschichten von der anderen Flussseite."
    # Wie im Buch des Zwillings: ein einfacher Zeilenumbruch im Speicher ist kein neuer Absatz.
    chronik = next(w for w in werke if w["typ"] == "chronik")
    assert "Eine Zeile mit Umbruch im Speicher." in chronik["eintraege"][1]["text"]


def test_datensicherung_unvollstaendig_oder_verschluesselt():
    with pytest.raises(ValueError, match="aus 2 Teilen"):
        einlesen.erkenne_und_lies(_datei("Zwilling-Sicherung 2026-12-22 (1 von 2).json"))
    with pytest.raises(ValueError, match="verschlüsselt"):
        einlesen.erkenne_und_lies(json.dumps({"app": "digitaler-zwilling", "verschluesselt": True, "daten": "x"}))
    kaputt = json.loads(_datei("Zwilling-Sicherung 2026-12-22.json"))
    kaputt["gz"] = kaputt["gz"][:40]
    with pytest.raises(ValueError, match="beschädigt"):
        einlesen.erkenne_und_lies(json.dumps(kaputt))


def test_einlesen_ueber_die_schnittstelle(client):
    teile = [_datei("Zwilling-Sicherung 2026-12-22 (1 von 2).json"), _datei("Zwilling-Sicherung 2026-12-22 (2 von 2).json")]
    antwort = client.post("/api/einlesen", json={"dateien": teile}, headers={"X-Druckreif": "1"})
    assert antwort.status_code == 201, antwort.get_json()
    assert len(antwort.get_json()["werke"]) == 4
    antwort = client.post("/api/einlesen", json={"dateien": teile[:1] * 2}, headers={"X-Druckreif": "1"})
    assert antwort.status_code == 400 and "Teilen" in antwort.get_json()["fehler"]


def test_gattung_und_kopfzeilen_wie_im_zwilling():
    """Titelseite und Kapitelkoepfe zeigen, was der Zwilling dort setzt."""

    def lies(name):
        werk = einlesen.aus_html(_datei(name))
        werk["satz"]["zeitachse"] = False
        return speicher.speichere(werk)

    band, tagebuch, chronik, kg = map(lies, ("kurzgeschichten.html", "tagebuch.html", "chronik.html", "kurzgeschichte.html"))
    d = {w["typ"]: satz.aufbereiten(w, "druck") for w in (band, tagebuch, chronik, kg)}
    assert [t["kicker"] for t in d["band"]["teile"]] == ["Oberlauf", "Oberlauf", "Unterlauf"]
    assert [t["kicker"] for t in d["tagebuch"]["teile"]] == ["März bis Mai", "Abschnitt II"]
    # Ohne Zeitachse kein doppeltes Jahr: „Winter 2031 · Fünf Jahre später“, nicht „2031 · Winter 2031 · …“.
    assert [e["kicker"] for e in d["chronik"]["zeitleiste"]] == [
        "Herbst 2026", "Winter 2031 · Fünf Jahre später", "Frühjahr 2050 · Neunzehn Jahre später"]
    assert [e["kategorie"] for e in d["chronik"]["zeitleiste"]] == [
        "Herbst", "Winter · Fünf Jahre später", "Frühjahr · Neunzehn Jahre später"]
    assert d["kurzgeschichte"]["teile"][0]["kicker"] == ""

    for werk, gattung in ((band, "KURZGESCHICHTEN"), (tagebuch, "NOVELLE"), (kg, "KURZGESCHICHTE")):
        seiten = [s.extract_text() for s in PdfReader(io.BytesIO(satz.pdf(werk, "bildschirm"))).pages]
        # Haupttitel: die Seite mit dem Untertitel bzw. die erste nach dem Schmutztitel.
        titelei = re.sub(r"\s", "", " ".join(seiten[:3])).upper()
        assert gattung in titelei, (werk["typ"], seiten[:3])
    buch = zipfile.ZipFile(io.BytesIO(epub.baue(band)))
    assert b"Kurzgeschichten" in buch.read("OEBPS/text/titel.xhtml")


def test_gattung_folgt_der_werkart_und_bleibt_wenn_geleert():
    from druckreif import modell

    assert modell.normalisiere({"typ": "band"})["gattung"] == "Kurzgeschichten"
    assert modell.normalisiere({"typ": "chronik"})["gattung"] == ""
    assert modell.normalisiere({"typ": "tagebuch", "gattung": ""})["gattung"] == ""
    assert modell.normalisiere({"typ": "tagebuch", "gattung": "Roman in Briefen"})["gattung"] == "Roman in Briefen"


@pytest.mark.parametrize("vorlage", ["kurzgeschichte", "chronik"])
def test_kein_baustein_des_texte_editors_geht_verloren(vorlage):
    """Fuegt man im Zwilling unter „Texte“ weitere Bausteine in das Buch ein
    (Zitat, Kennzahlen, Zeitleiste, Tabelle ...), kommt jedes Wort in Druckreif an."""

    bausteine = _datei("bausteine.html")
    buch = _datei(f"{vorlage}.html")
    stelle = buch.index("</p>", buch.index("<p>Absatz 1")) + 4
    werk = einlesen.aus_html(buch[:stelle] + bausteine + buch[stelle:])
    assert werk["typ"] == ERWARTET[vorlage]["typ"]
    felder = [werk["vorbemerkung"]] + [x[k] for x in werk["teile"] + werk["eintraege"]
                                        for k in ("titel", "untertitel", "datum", "zusatz", "text") if k in x]
    angekommen = " ".join(felder)
    for name, html in re.findall(r"<!-- (\w+) -->\n(.*)", bausteine):
        if name == "umbruch":
            continue   # Seitenumbruch des Editors; den Umbruch setzt Druckreif selbst
        for wort in re.findall(r"\w{3,}", re.sub(r"<[^>]+>", " ", html)):
            assert wort in angekommen, (name, wort)


def _sicherung(genre: str, szenen: list[tuple[str, str, str]]) -> str:
    """Eine kleine Datensicherung: ein Kapitel mit den Szenen (id, zeit, text)."""

    kapitel = {"id": "k1", "titel": "Die Wand", "jahr": 2031,
               "szenen": [{"id": i, "zeit": zeit} for i, zeit, _ in szenen]}
    werk = {"id": "w1", "genre": genre,
            "data": {"idee": {"titel": "Hinterhof"}, "buch": {"autor": "Kunigunde Ochsenknecht"},
                     "plan": {"kapitel": [kapitel]}},
            "kap": [{"sz": {i: {"text": text} for i, _, text in szenen}}]}
    return json.dumps({"app": "digitaler-zwilling", "format": 2, "daten": {"werke": [werk]}})


@pytest.mark.parametrize("genre", ["chronik", "kurzgeschichten", "kurzgeschichte"])
def test_szenenwechsel_aus_der_datensicherung(genre):
    """Zwischen zwei Szenen eines Kapitels steht im Buch ein Szenenwechsel."""

    szenen = [("s1", "", "Erste Szene."), ("s2", "", "Zweite Szene."), ("s3", "", "Dritte Szene.")]
    werk = einlesen.erkenne_und_lies(_sicherung(genre, szenen))[0]
    teil = (werk["eintraege"] or werk["teile"])[0]
    assert teil["text"] == "Erste Szene.\n\n* * *\n\nZweite Szene.\n\n* * *\n\nDritte Szene."


@pytest.mark.parametrize("vorlage", ["kurzgeschichte", "tagebuch"])
def test_szenenwechsel_aus_dem_buch_html(vorlage):
    """Im Buch-HTML des Zwillings steht zwischen zwei Szenen die Trennlinie; Druckreif setzt dort den Szenenwechsel -
    genau wie aus der Datensicherung."""

    html = (MUSTER / f"{vorlage}.html").read_text(encoding="utf-8")
    assert html.count('data-b="linie"') == 1
    aus_html = einlesen.erkenne_und_lies(html)[0]
    text = "\n\n".join(t["text"] for t in aus_html["teile"])
    assert text.count("* * *") == 1
    sicherung = json.loads((MUSTER / "sicherung-roh.json").read_text(encoding="utf-8"))
    genre = {"kurzgeschichte": "kurzgeschichte", "tagebuch": "tagebuch"}[vorlage]
    werk = next(w for w in sicherung["daten"]["werke"] if w["genre"] == genre)
    aus_sicherung = einlesen.erkenne_und_lies(json.dumps({**sicherung, "daten": {"werke": [werk]}}))[0]
    assert "\n\n".join(t["text"] for t in aus_sicherung["teile"]).count("* * *") == 1


def test_tagebuch_trennt_eintraege_mit_der_datumszeile():
    szenen = [("s1", "3. Mai", "Morgens Regen."), ("s2", "4. Mai", "Abends Sturm.")]
    werk = einlesen.erkenne_und_lies(_sicherung("tagebuch", szenen))[0]
    assert werk["teile"][0]["text"] == "### 3. Mai\n\nMorgens Regen.\n\n### 4. Mai\n\nAbends Sturm."


@pytest.mark.parametrize(("text", "typ"), [
    ("# Werk\n\n## 2031 – Die Wand\n\nText.\n\n## 2040 – Das Tor\n\nText.", "chronik"),
    ("# Werk\n\n## Anreise\n\n### 3. Mai\n\nText.\n\n### Dienstag, 4. Mai\n\nText.", "tagebuch"),
    ("# Werk\n\n## Die Schleuse\n\nText.\n\n## Der Kahn\n\nText.", "band"),
    ("# Werk\n\nNur Text.\n\n* * *\n\nNoch mehr Text.", "kurzgeschichte"),
])
def test_markdown_erkennt_die_werkart(text, typ):
    werk = einlesen.erkenne_und_lies(text)[0]
    assert werk["typ"] == typ


def test_markdown_bild_unter_der_ueberschrift_wird_bildplatz():
    text = ("# Hinterhof\n\n## Die Schleuse\n\n![Ein Bohrer auf der Fensterbank](bilder/01-bohrer.jpg)\n\nErster Absatz.\n\n"
            "![Ein Bild mitten im Text](02-mitte.jpg)\n\nZweiter Absatz.\n\n## Der Kahn\n\nText.")
    werk = einlesen.erkenne_und_lies(text)[0]
    erster = werk["teile"][0]
    assert erster["bild"]["datei"] == "01-bohrer.jpg" and erster["bild"]["beschreibung"] == "Ein Bohrer auf der Fensterbank"
    assert erster["text"].startswith("Erster Absatz.")
    assert "![Ein Bild mitten im Text](02-mitte.jpg)" in erster["text"]   # bleibt im Text
    # Eine einzelne Geschichte traegt den Titel des Werks.
    kurz = einlesen.erkenne_und_lies("# Hinterhof\n\nEin Absatz.\n\nNoch einer.")[0]
    assert kurz["typ"] == "kurzgeschichte" and kurz["teile"][0]["titel"] == "Hinterhof"

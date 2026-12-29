"""Rechtschreib- und Grammatikpruefung: Annotation, Filter, Woerterbuch, API,
Sprachpaket. LanguageTool selbst wird hier nachgestellt; liegt ein echtes
Sprachpaket bereit (DRUCKREIF_SPRACHPAKET), prueft der letzte Test damit."""

import hashlib
import http.server
import io
import json
import os
import threading
import zipfile
from pathlib import Path

import pytest

from druckreif import aktualisierung, modell, sprache, system

KOPF = {"X-Druckreif": "1"}


def _treffer(text, wort, regel="GERMAN_SPELLER_RULE", typ="misspelling", kategorie="TYPOS", vorschlaege=(), start=0):
    stelle = text.index(wort, start)
    return {"offset": stelle, "length": len(wort), "message": "Möglicher Tippfehler gefunden.", "shortMessage": "",
            "replacements": [{"value": v} for v in vorschlaege],
            "rule": {"id": regel, "issueType": typ, "category": {"id": kategorie}}}


# ------------------------------------------------------------------ Annotation

@pytest.mark.parametrize("text", [
    "Ein Satz.",
    "## Ankunft\n\nSie kam **nach Hause** und *blieb*.\n\n* * *\n\n> Ein Zitat\n\n![Der Bahnhof](bild:a.jpg)\n\nEnde",
    "\n\nLeerzeilen am Anfang und Ende\n\n",
    "Zeile ohne Ende\n",
    "",
])
def test_annotation_ergibt_genau_den_text(text):
    teile = sprache.annotation(text)
    assert "".join(t.get("text", t.get("markup", "")) for t in teile) == text


def test_annotation_blendet_auszeichnung_aus():
    teile = sprache.annotation("## Titel\n\nSie kam **nach Hause**.\n\n* * *\n\n![Bahnhof bei Regen](bild:a.jpg)")
    geprueft = "".join(t["text"] for t in teile if "text" in t)
    ausgeblendet = "".join(t["markup"] for t in teile if "markup" in t)
    assert "**" not in geprueft and "##" not in geprueft and "* * *" not in geprueft
    assert "Titel" in geprueft and "nach Hause" in geprueft
    assert "Bahnhof bei Regen" in geprueft          # die Bildunterschrift wird geprueft ...
    assert "bild:a.jpg" in ausgeblendet             # ... die Bildadresse nicht


# ------------------------------------------------------------------ Befunde

def test_befunde_mit_position_umgebung_und_kennung():
    text = "Ihr Koffer war schwerr als gedacht."
    [b] = sprache.befunde(text, {"matches": [_treffer(text, "schwerr", vorschlaege=["schwerer", "schwer"])]}, set(), True)
    assert (b["offset"], b["laenge"], b["wort"]) == (15, 7, "schwerr")
    assert b["vor"] == "Ihr Koffer war " and b["nach"] == " als gedacht."
    assert b["art"] == "rechtschreibung" and b["vorschlaege"] == ["schwerer", "schwer"]
    assert len(b["kennung"]) == 16


def test_kennung_bleibt_wenn_sich_weiter_vorn_etwas_aendert():
    a = "Erster Absatz.\n\nIhr Koffer war schwerr als gedacht."
    b = "Ein ganz anderer, viel längerer erster Absatz.\n\nIhr Koffer war schwerr als gedacht."
    ka = sprache.befunde(a, {"matches": [_treffer(a, "schwerr")]}, set(), True)[0]["kennung"]
    kb = sprache.befunde(b, {"matches": [_treffer(b, "schwerr")]}, set(), True)[0]["kennung"]
    assert ka == kb


def test_woerterbuch_filtert_nur_rechtschreibung():
    text = "Lindwerder liegt am Fluss. Lindwerder Lindwerder."
    antwort = {"matches": [_treffer(text, "Lindwerder"),
                           _treffer(text, "Lindwerder Lindwerder", regel="GERMAN_WORD_REPEAT_RULE", typ="duplication",
                                    kategorie="MISC", vorschlaege=["Lindwerder"])]}
    befunde = sprache.befunde(text, antwort, {"lindwerder"}, True)
    assert [b["regel"] for b in befunde] == ["GERMAN_WORD_REPEAT_RULE"]


@pytest.mark.parametrize("text, wort, vorschlag, erledigt", [
    ('Sie schrieb: "Komm bald".', '"', "„", True),       # Anfuehrungszeichen setzt Druckreif
    ("Ich habe das Haus gesehen - es steht.", "-", "–", True),   # Gedankenstrich ebenso
    ("Sie ging , ohne sich umzusehen.", " ,", ",", True),  # Leerzeichen vor Komma ebenso
    ("Als die Glocken läuteten,lief sie.", ",lief", ", lief", False),   # fehlendes Leerzeichen nicht
])
def test_typografie_die_druckreif_setzt_wird_nicht_gemeldet(text, wort, vorschlag, erledigt):
    treffer = _treffer(text, wort, regel="X", typ="typographical", kategorie="TYPOGRAPHY", vorschlaege=[vorschlag])
    assert (sprache.befunde(text, {"matches": [treffer]}, set(), True) == []) is erledigt
    assert len(sprache.befunde(text, {"matches": [treffer]}, set(), False)) == 1   # ohne Feinsatz: melden


def test_unsinnige_positionen_werden_verworfen():
    text = "Kurz."
    antwort = {"matches": [{"offset": 3, "length": 10, "rule": {"id": "X"}}, {"offset": -1, "length": 2, "rule": {"id": "Y"}}]}
    assert sprache.befunde(text, antwort, set(), True) == []


def test_sprache_des_werks():
    assert sprache.lt_sprache("de") == "de-DE" and sprache.lt_sprache("de-CH") == "de-CH"
    assert sprache.lt_sprache("en") == "en-US"
    with pytest.raises(sprache.SprachFehler, match="Deutsch und Englisch"):
        sprache.lt_sprache("fr")


# ------------------------------------------------------------------ Woerterbuch und Werk

def test_woerterbuch_speichern_und_entfernen():
    assert sprache.woerterbuch() == []
    assert sprache.woerterbuch_aendern(dazu=["Ochsenknecht", "lindwerder", "Ochsenknecht"]) == ["lindwerder", "Ochsenknecht"]
    assert sprache.woerterbuch_aendern(weg=["lindwerder"]) == ["Ochsenknecht"]
    with pytest.raises(ValueError):
        sprache.woerterbuch_aendern(dazu=["zwei Wörter"])
    assert sprache.woerterbuch() == ["Ochsenknecht"]


def test_ignorierte_stellen_im_werk():
    werk = modell.neues_werk("kurzgeschichte")
    werk["sprachpruefung"] = {"ignoriert": ["0123456789abcdef", "0123456789abcdef", "kein-gueltiger-wert", 7]}
    assert modell.normalisiere(werk)["sprachpruefung"] == {"ignoriert": ["0123456789abcdef"]}
    assert modell.normalisiere(modell.neues_werk("band"))["sprachpruefung"] == {"ignoriert": []}


# ------------------------------------------------------------------ API

def test_api_pruefen_mit_nachgestelltem_languagetool(client, monkeypatch):
    anfragen = []

    def anfrage(daten, zeitlimit=600):
        anfragen.append(daten)
        text = "".join(t.get("text", t.get("markup", "")) for t in json.loads(daten["data"])["annotation"])
        if "schwerr" not in text:
            return {"matches": []}
        return {"matches": [_treffer(text, "schwerr", vorschlaege=["schwerer"]), _treffer(text, "Ochsenknecht")]}

    monkeypatch.setattr(sprache.dienst, "anfrage", anfrage)
    client.post("/api/woerterbuch", json={"dazu": ["Ochsenknecht"]}, headers=KOPF)
    antwort = client.post("/api/sprache/pruefen", headers=KOPF, json={
        "sprache": "de", "streng": True,
        "texte": [{"schluessel": "teil:1:text", "text": "Kunigunde Ochsenknecht trug schwerr."},
                  {"schluessel": "titel", "text": "Ohne Fehler"}, {"schluessel": "leer", "text": "   "}]})
    assert antwort.status_code == 200
    ergebnisse = antwort.get_json()["ergebnisse"]
    assert [b["wort"] for b in ergebnisse["teil:1:text"]] == ["schwerr"]
    assert ergebnisse["titel"] == [] and ergebnisse["leer"] == []
    assert len(anfragen) == 2 and anfragen[0]["level"] == "picky" and anfragen[0]["language"] == "de-DE"
    assert "DE_UNPAIRED_QUOTES" in anfragen[0]["disabledRules"]


def test_api_pruefen_ohne_sprachpaket(client, monkeypatch, tmp_path):
    monkeypatch.setenv("DRUCKREIF_SPRACHPAKET", str(tmp_path / "fehlt"))
    antwort = client.post("/api/sprache/pruefen", headers=KOPF, json={"texte": [{"schluessel": "a", "text": "Ein Satz."}]})
    assert antwort.status_code == 409 and "Sprachpaket" in antwort.get_json()["fehler"]
    stand = client.get("/api/sprache").get_json()
    assert stand["paket"] is None and stand["kann_laden"] is False and set(stand["arten"]) >= {"rechtschreibung", "grammatik"}


def test_api_grenzen_und_woerterbuch(client):
    assert client.post("/api/sprache/pruefen", headers=KOPF, json={"texte": "kein Feld"}).status_code == 400
    zu_viel = [{"schluessel": str(i), "text": "x"} for i in range(401)]
    assert client.post("/api/sprache/pruefen", headers=KOPF, json={"texte": zu_viel}).status_code == 400
    assert client.post("/api/woerterbuch", headers=KOPF, json={"dazu": ["zwei Wörter"]}).status_code == 400
    assert client.post("/api/woerterbuch", json={"dazu": ["Ohne"]}).status_code in (400, 403)   # Schutz gegen fremde Seiten
    assert client.post("/api/woerterbuch", headers=KOPF, json={"dazu": ["Lindwerder"]}).get_json() == {"woerter": ["Lindwerder"]}
    assert client.get("/api/woerterbuch").get_json() == {"woerter": ["Lindwerder"]}


# ------------------------------------------------------------------ Sprachpaket

def _paket_zip(pfad: Path, eintraege: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(pfad, "w") as archiv:
        for name, inhalt in eintraege.items():
            info = zipfile.ZipInfo(name)
            if name.endswith("/java"):
                info.external_attr = 0o755 << 16
            archiv.writestr(info, inhalt)
    return pfad


def test_paket_entpacken_tauschen_und_entfernen(tmp_path, monkeypatch):
    monkeypatch.setenv("DRUCKREIF_SPRACHPAKET", str(tmp_path / "sp"))
    eintraege = {"paket.json": b'{"version": "1", "languagetool": "6.8"}', "libs/languagetool-server-6.8.jar": b"x",
                 "laufzeit/bin/java": b"#!/bin/sh\n"}
    sprache.entpacken(_paket_zip(tmp_path / "a.zip", eintraege))
    assert sprache.paket()["languagetool"] == "6.8"
    if os.name != "nt":
        assert os.access(tmp_path / "sp" / "laufzeit" / "bin" / "java", os.X_OK)
    eintraege["paket.json"] = b'{"version": "2", "languagetool": "6.9"}'
    sprache.entpacken(_paket_zip(tmp_path / "b.zip", eintraege))
    assert sprache.paket()["version"] == "2"
    assert not (tmp_path / "sp.neu").exists() and not (tmp_path / "sp.alt").exists()
    sprache.entfernen()
    assert sprache.paket() is None and not (tmp_path / "sp").exists()


@pytest.mark.parametrize("name", ["../boese.jar", "/absolut.jar", "libs/../../boese.jar", "C:/windows.jar"])
def test_paket_mit_ungueltigem_pfad_wird_abgelehnt(tmp_path, monkeypatch, name):
    monkeypatch.setenv("DRUCKREIF_SPRACHPAKET", str(tmp_path / "sp"))
    with pytest.raises(sprache.SprachFehler, match="ungültigen Pfad"):
        sprache.entpacken(_paket_zip(tmp_path / "p.zip", {name: b"x", "libs/languagetool-server-6.8.jar": b"x"}))
    assert not (tmp_path / "sp").exists() and not (tmp_path / "sp.neu").exists()


def test_paket_ohne_languagetool_oder_kaputt(tmp_path, monkeypatch):
    monkeypatch.setenv("DRUCKREIF_SPRACHPAKET", str(tmp_path / "sp"))
    with pytest.raises(sprache.SprachFehler, match="fehlt LanguageTool"):
        sprache.entpacken(_paket_zip(tmp_path / "p.zip", {"paket.json": b"{}"}))
    (tmp_path / "kaputt.zip").write_bytes(b"kein zip")
    with pytest.raises(sprache.SprachFehler, match="beschädigt"):
        sprache.entpacken(tmp_path / "kaputt.zip")


class _Datei(http.server.BaseHTTPRequestHandler):
    inhalt = b""

    def do_GET(self):  # noqa: N802
        if self.path == "/umleitung":
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/datei")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(self.inhalt)))
        self.end_headers()
        self.wfile.write(self.inhalt)

    def log_message(self, *args):
        pass


def test_herunterladen_folgt_der_umleitung_und_meldet_fortschritt(tmp_path):
    _Datei.inhalt = os.urandom(3 * 1024 * 1024 + 17)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Datei)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        stand = []
        summe = aktualisierung.herunterladen(f"http://127.0.0.1:{server.server_port}/umleitung",
                                             tmp_path / "paket.zip", fortschritt=lambda g, s: stand.append((g, s)))
    finally:
        server.shutdown()
    assert summe == hashlib.sha256(_Datei.inhalt).hexdigest()
    assert (tmp_path / "paket.zip").read_bytes() == _Datei.inhalt
    assert stand[-1] == (len(_Datei.inhalt), len(_Datei.inhalt)) and len(stand) >= 4


def test_laden_prueft_die_pruefsumme(tmp_path, monkeypatch):
    monkeypatch.setenv("DRUCKREIF_SPRACHPAKET", str(tmp_path / "sp"))
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as archiv:
        archiv.writestr("libs/languagetool-server-6.8.jar", b"x")
        archiv.writestr("paket.json", b'{"version": "t", "languagetool": "6.8"}')
    daten = puffer.getvalue()

    def herunterladen(url, ziel, fortschritt=None, zeitlimit=60):
        Path(ziel).write_bytes(daten)
        return hashlib.sha256(daten).hexdigest()

    monkeypatch.setattr(aktualisierung, "herunterladen", herunterladen)
    monkeypatch.setattr(sprache, "beschreibung_laden", lambda: {"url": "u", "sha256": "0" * 64})
    with pytest.raises(sprache.SprachFehler, match="Prüfsumme"):
        sprache.laden()
    assert sprache.paket() is None
    monkeypatch.setattr(sprache, "beschreibung_laden",
                        lambda: {"url": "u", "sha256": hashlib.sha256(daten).hexdigest()})
    assert sprache.laden()["version"] == "t"
    assert not list(tmp_path.glob("*.zip"))


# ------------------------------------------------------------------ mit echtem LanguageTool

@pytest.mark.skipif(not os.environ.get("DRUCKREIF_SPRACHPAKET"), reason="kein Sprachpaket (DRUCKREIF_SPRACHPAKET)")
def test_mit_echtem_languagetool():
    if not sprache.paket():
        pytest.skip("Sprachpaket unvollständig")
    sprache.woerterbuch_aendern(dazu=["Lindwerder"])
    try:
        text = ('## Die Rükkehr\n\nKunigunde kam in Lindwerder an und ging **nach hause** , ohne sich umzusehen. '
                'Ihr Koffer war schwerr. Sie schrieb: "Komm bald" - und ging,ohne Gruß.')
        befunde = sprache.pruefe([{"schluessel": "t", "text": text}])["t"]
        woerter = {b["wort"] for b in befunde}
        assert {"Rükkehr", "schwerr"} <= woerter
        assert "hause" in woerter or "nach hause" in woerter
        assert "Lindwerder" not in woerter                       # Woerterbuch
        assert not any(w.strip() in {'"', "-", ","} for w in woerter)   # setzt Druckreif
        for b in befunde:
            assert text[b["offset"]:b["offset"] + b["laenge"]] == b["wort"]
        englisch = sprache.pruefe([{"schluessel": "e", "text": "This is an sentence with a mistake."}], sprache="en")["e"]
        assert englisch
    finally:
        sprache.dienst.stoppen()


@pytest.mark.parametrize("windows", [True, False])
def test_jedes_system_laedt_sein_paket(monkeypatch, windows):
    monkeypatch.setattr(system, "WINDOWS", windows)
    monkeypatch.setattr(sprache, "PAKETDATEI", "Druckreif-Sprachpaket.zip" if windows else "Druckreif-Sprachpaket-Linux.zip")
    angaben = {"version": "6.8-3", "sha256": "a" * 64, "linux": {"version": "6.8-3", "sha256": "b" * 64}}
    monkeypatch.setattr(aktualisierung, "_holen", lambda url, zeitlimit=20.0: json.dumps(angaben).encode())
    neu = sprache.beschreibung_laden()
    assert (neu["url"].rsplit("/", 1)[1], neu["sha256"][0]) == (
        ("Druckreif-Sprachpaket.zip", "a") if windows else ("Druckreif-Sprachpaket-Linux.zip", "b"))
    # Die bisherige Beschreibung kennt nur Windows.
    del angaben["linux"]
    if windows:
        assert sprache.beschreibung_laden()["sha256"] == "a" * 64
    else:
        with pytest.raises(sprache.SprachFehler):
            sprache.beschreibung_laden()

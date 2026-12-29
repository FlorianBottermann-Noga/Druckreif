"""Buchsatzregeln: Trennung, Adressen, Kapitelanfang mit Bild, Trennleitern,
Ausgangsseiten, Bildlagen. Alle Texte sind erfunden."""

from __future__ import annotations

import io
import re

import pytest

from druckreif import mikrotypografie, modell, pruefung, satz, silbentrennung, speicher

SAETZE = [
    "Der Morgen roch nach Eisen und nassem Laub, und niemand im Haus sprach über das, was gestern geschehen war.",
    "Auf dem Formular stand ein Wort, das sie zweimal lesen musste: Grundstücksverkehrsgenehmigung.",
    "Die Briefe der Krankenkassenzusatzversicherung legte er ungeöffnet in die oberste Schublade.",
    "Draußen fuhr die Straßenbahn vorbei, pünktlich wie an jedem Werktag seit dreißig Jahren.",
    "Im Treppenhaus hing seit Wochen ein Zettel der Hausverwaltung, den niemand abnahm.",
    "Die Kinder rannten über den Schulhof, und irgendwo schlug eine Tür zu.",
]
KOMPOSITA = ("Bezirksverwaltungsstelle Straßenbahnhaltestelle Zusatzversicherung Bibliotheksausweis "
             "Wartebereichsordnung Sprechzeitenregelung Hausverwaltungsbüro Schließanlagenwartung ")


def _text(absaetze: int, saat: int = 0) -> str:
    return "\n\n".join(" ".join(SAETZE[(saat + i + k) % len(SAETZE)] for k in range(4)) for i in range(absaetze))


def _bild(breite: int, hoehe: int) -> bytes:
    from PIL import Image

    puffer = io.BytesIO()
    Image.new("RGB", (breite, hoehe), (110, 140, 170)).save(puffer, "JPEG")
    return puffer.getvalue()


def _mit_bild(werk: dict, eintrag: dict, lage: str, breite=1800, hoehe=3000) -> dict:
    datei = speicher.bild_ablegen(werk["id"], f"bild-{lage}.jpg", _bild(breite, hoehe))
    eintrag["bild"] = {"datei": datei, "lage": lage, "beschreibung": "", "unterschrift": "Eine Halle am Morgen"}
    werk["bilder"][datei] = {"herkunft": "eigen", "werkzeug": "", "urheber": "", "lizenz": "", "alttext": "Halle"}
    return werk


def _zeilen(seite):
    from weasyprint.formatting_structure import boxes

    return [b for b in seite._page_box.descendants()
            if isinstance(b, boxes.LineBox) and b.element is not None and b.element.tag == "p"]


# ----------------------------------------------------------- Silbentrennung

def test_trennmuster_trennen_an_der_wortfuge():
    weich = silbentrennung.WEICH
    assert silbentrennung.MUSTER.is_file()
    assert silbentrennung.trenne_wort("Grundstücksverkehr").split(weich)[0] == "Grund"
    assert silbentrennung.trenne_wort("Urinstinkt").startswith("Ur" + weich)
    # Nie ein einzelner Buchstabe zwischen zwei Trennstellen
    for wort in ("Lindqvist", "Staubecken", "Theater", "Grundstücksverkehrsgenehmigung"):
        teile = silbentrennung.trenne_wort(wort).split(weich)
        assert all(len(teil) > 1 for teil in teile), teile
    # Buchregeln: ab fuenf Buchstaben, mindestens zwei vorn und hinten
    assert silbentrennung.trenne_wort("Tage") == "Tage"
    assert all(len(t) >= 2 for t in silbentrennung.trenne_wort("Ideenreichtum").split(weich))


def test_adressen_ohne_trennstrich_aber_umbrechbar():
    roh = ("Siehe www.example.org/bekanntmachungen/neuordnung-der-wartebereiche "
           "und kunigunde.ochsenknecht@example.org, bitte.")
    text = silbentrennung.trenne_text(roh)
    adresse, mail = text.split()[1], text.split()[3]
    assert silbentrennung.WEICH not in adresse + mail
    assert "/" + silbentrennung.UMBRUCH in adresse          # nach dem Schraegstrich
    assert "www.example.org/" in adresse                     # der Rechnername bleibt beisammen
    assert "-" + silbentrennung.BINDER in adresse            # nie nach dem Bindestrich
    assert silbentrennung.UMBRUCH + "@" in mail
    assert silbentrennung.trenne_text(text) == text          # gleich, wie oft es durchlaeuft
    assert silbentrennung.entferne(text) == roh


def test_keine_ligaturfuge_in_namen():
    fuge = mikrotypografie.FUGE
    assert fuge not in mikrotypografie._fuge_setzen("Hoffmann")
    assert fuge in mikrotypografie._fuge_setzen("Schifffahrt")
    assert fuge in mikrotypografie._fuge_setzen("Auflage")


# ---------------------------------------------------- Kapitelanfang mit Bild

@pytest.mark.parametrize("stil", ["klassisch", "ruhig"])
def test_kapitelanfang_mit_hohem_bild_bleibt_beisammen(stil):
    werk = modell.neues_werk("chronik", "Die Mühle am Wehr")
    werk["eintraege"] = [
        {"datum": "Herbst 2026", "titel": "Der Grundstein", "text": _text(14)},
        {"datum": "Winter 2031", "zusatz": "Winter 2031 · Drei Jahre später",
         "titel": "Das Jahr, in dem die Briefkästen aus den Hausfluren verschwanden", "text": _text(14, 2)},
    ]
    werk["satz"]["stil"] = stil
    werk = speicher.speichere(modell.normalisiere(werk))
    werk = speicher.speichere(_mit_bild(werk, werk["eintraege"][1], "oben"))
    dokument = satz.seiten(werk, "druck")
    from weasyprint.formatting_structure import boxes

    kopf = bild = None
    zeilen = {}
    for nummer, seite in enumerate(dokument.pages):
        for box in seite._page_box.descendants():
            if isinstance(box, boxes.BlockBox) and box.element_tag == "section" and box.element.get("id") == "eintrag-2":
                for kind in box.children:
                    if "kapitel-kopf" in satz._klassen(kind) and kopf is None:
                        kopf = nummer
                    if "kopfbild" in satz._klassen(kind) and bild is None:
                        bild = nummer
                zeilen[nummer] = sum(1 for b in box.descendants() if isinstance(b, boxes.LineBox)
                                     and b.element is not None and b.element.tag == "p")
    assert kopf is not None and bild == kopf                  # Kopf und Bild auf derselben Seite
    assert zeilen[kopf] >= 3                                  # und darunter schon Text


def test_hoechstens_drei_trennstriche_untereinander(monkeypatch):
    werk = modell.neues_werk("kurzgeschichte", "Lange Wörter")
    werk["teile"][0]["text"] = "\n\n".join(KOMPOSITA * 4 + SAETZE[i % 6] for i in range(8))
    werk["satz"]["format"] = "a5"
    werk = speicher.speichere(modell.normalisiere(werk))

    def laengste_leiter(dokument):
        from weasyprint.formatting_structure import boxes

        laengste, folge = 0, 0
        for seite in dokument.pages:
            for zeile in _zeilen(seite):
                texte = [b for b in zeile.descendants() if isinstance(b, boxes.TextBox)]
                strich = texte[-1].style["hyphenate_character"] if texte else "-"
                folge = folge + 1 if "".join(b.text for b in texte).endswith(silbentrennung.WEICH + strich) else 0
                laengste = max(laengste, folge)
        return laengste

    assert laengste_leiter(satz.seiten(werk, "druck")) <= satz.TRENNUNGEN_HINTEREINANDER
    monkeypatch.setattr(satz, "TRENNUNGEN_HINTEREINANDER", 99)
    assert laengste_leiter(satz.seiten(werk, "druck")) > 3      # ohne die Regel gaebe es Leitern


# ------------------------------------------------------------ Zeitleisten

def test_inhaltsverzeichnis_der_chronik_mit_datumsspalte():
    werk = modell.neues_werk("chronik", "Inhalt")
    werk["eintraege"] = [{"datum": f"{2026 + i}", "titel": "Ein sehr langer Titel, der im Inhaltsverzeichnis "
                          "bestimmt umbrechen muss", "text": "Text."} for i in range(3)]
    html = satz.html(modell.normalisiere(werk), "druck")
    assert html.count('class="mit-datum') == 3 and '<span class="toc-datum"><span>2026</span></span>' in html


# ---------------------------------------------------------------- Bildlagen

def test_bild_neben_dem_text_steht_vor_dem_text_und_ganzseitig_ohne_kolumne():
    werk = modell.neues_werk("band", "Bilder")
    werk["teile"] = [{"titel": "Eins", "text": _text(6)}, {"titel": "Zwei", "text": _text(6, 1)}]
    werk = speicher.speichere(modell.normalisiere(werk))
    werk = _mit_bild(werk, werk["teile"][0], "seite")
    werk = speicher.speichere(_mit_bild(werk, werk["teile"][1], "ganzseitig", 3000, 2000))
    html = satz.html(werk, "druck")
    eins = html[html.index('id="teil-1"'):html.index('id="teil-2"')]
    assert eins.index("lage-seite") < eins.index('class="text')
    assert "page: bildseite" in html and "@page bildseite" in html
    dokument = satz.seiten(werk, "druck")
    from weasyprint.formatting_structure import boxes
    for seite in dokument.pages:
        bilder = [b for b in seite._page_box.descendants() if isinstance(b, (boxes.InlineReplacedBox, boxes.BlockReplacedBox))]
        if bilder and not _zeilen(seite):          # die Bildseite
            raender = [b for b in seite._page_box.descendants() if isinstance(b, boxes.MarginBox)
                       and any(isinstance(t, boxes.TextBox) and t.text.strip() for t in b.descendants())]
            assert not raender                     # ohne Kolumnentitel und Seitenzahl
            break
    else:
        pytest.fail("keine ganzseitige Bildseite gefunden")


def test_pruefung_meldet_leeren_eintrag():
    werk = modell.neues_werk("chronik", "Leer")
    werk["eintraege"] = [{"datum": "2026", "titel": "Mit Text", "text": "Ein Satz."},
                         {"datum": "2027", "titel": "Nur Überschrift", "text": ""}]
    werk = modell.normalisiere(werk)
    meldungen = pruefung.pruefe(werk, mit_satz=False)["meldungen"]
    assert [m["ort"] for m in meldungen if "ohne Text und Bild" in m["text"]] == ["2027 Nur Überschrift"]


# ------------------------------------------------------------ Ausgangsseite

def test_pruefung_meldet_fast_leere_ausgangsseite():
    werk = modell.neues_werk("band", "Ausgang")
    werk["teile"] = [{"titel": "Eins", "text": _text(10)}, {"titel": "Zwei", "text": _text(3)}]
    werk = speicher.speichere(modell.normalisiere(werk))
    # So lange Saetze anfuegen, bis die erste Geschichte mit ein, zwei Zeilen auf
    # einer neuen Seite endet.
    for _ in range(40):
        befunde = satz.ausgangsseiten(satz.seiten(werk, "druck"))
        if any(b["kennung"] == werk["teile"][0]["id"] for b in befunde):
            break
        werk["teile"][0]["text"] += " " + SAETZE[_ % len(SAETZE)]
    else:
        pytest.fail("keine fast leere Ausgangsseite erzeugt")
    meldungen = pruefung.pruefe(werk)["meldungen"]
    treffer = [m for m in meldungen if "letzten Seite dieser Geschichte" in m["text"]]
    assert treffer and treffer[0]["ort"] == "Eins" and treffer[0]["id"] == werk["teile"][0]["id"]


# ------------------------------------------------- fortlaufende Zeitleisten

def _eintragsbeginn(dokument, anker):
    """Seite, auf der ein Eintrag beginnt, und wie viel auf der Seite davor frei bleibt (Anteil)."""
    from weasyprint.formatting_structure import boxes

    unterkante = {}
    for nummer, seite in enumerate(dokument.pages):
        box = seite._page_box
        for b in box.descendants():
            if isinstance(b, boxes.BlockBox) and b.element_tag == "section" and "zeitleiste" in satz._klassen(b):
                letzte = b.children[-1]
                unterkante[nummer] = (box.content_box_y() + box.height - letzte.position_y - letzte.margin_height()) / box.height
            if isinstance(b, boxes.BlockBox) and b.element_tag == "article" and b.element.get("id") == anker:
                return nummer, unterkante.get(nummer - 1, 0)
    raise AssertionError(anker)


@pytest.mark.parametrize("stil", ["linie", "spalten"])
def test_bilder_in_fortlaufender_zeitleiste(stil):
    werk = modell.neues_werk("chronik", "Fortlaufend")
    werk["eintraege"] = [{"datum": f"{2026 + i}", "zusatz": f"Frühjahr {2026 + i}", "titel": f"Eintrag {i}",
                          "text": _text(8, i)} for i in range(4)]
    werk["satz"]["zeitleiste_stil"] = stil
    werk = speicher.speichere(modell.normalisiere(werk))
    for eintrag, lage in zip(werk["eintraege"], ("oben", "seite", "ganzseitig", "unten")):
        werk = _mit_bild(werk, eintrag, lage, *((3000, 2000) if lage == "ganzseitig" else (1800, 2700)))
    werk = speicher.speichere(werk)
    html = satz.html(werk, "druck")
    # Das ganzseitige Bild steht ausserhalb des Eintrags (keine Linie daneben)
    figur = html.index('class="bild lage-ganzseitig')
    assert figur > html.index("</article>", html.index('id="eintrag-3"'))
    dokument = satz.seiten(werk, "druck")
    from weasyprint.formatting_structure import boxes

    gezeichnet = [nummer for nummer, seite in enumerate(dokument.pages) for b in seite._page_box.descendants()
                  if isinstance(b, (boxes.InlineReplacedBox, boxes.BlockReplacedBox)) and b.height > 20]
    assert len(gezeichnet) == 4                                   # jedes Bild ist zu sehen
    ganz = [n for n, seite in enumerate(dokument.pages) for b in seite._page_box.descendants()
            if isinstance(b, boxes.ParentBox) and "lage-ganzseitig" in satz._klassen(b) and b.element_tag == "figure"]
    assert len(set(ganz)) == 1 and not _zeilen(dokument.pages[ganz[0]])
    raender = [t.text for b in dokument.pages[ganz[0]]._page_box.descendants() if isinstance(b, boxes.MarginBox)
               for t in b.descendants() if isinstance(t, boxes.TextBox) and t.text.strip()]
    assert not raender                                             # ohne Kolumnentitel und Seitenzahl


def _bildseite(dokument, klasse):
    """Seite einer Abbildung und ob sie oben auf der Seite beginnt."""
    from weasyprint.formatting_structure import boxes

    for nummer, seite in enumerate(dokument.pages):
        for b in seite._page_box.descendants():
            if isinstance(b, boxes.BlockBox) and b.element_tag == "figure" and klasse in satz._klassen(b):
                return nummer, b.position_y <= seite._page_box.content_box_y() + 1
    raise AssertionError(klasse)


def _frei(seite):
    """Wie viel vom Satzspiegel einer Seite unter dem Inhalt frei bleibt (Anteil)."""
    from weasyprint.formatting_structure import boxes

    box = seite._page_box
    unten = max(b.position_y + b.height for k in box.children if not isinstance(k, boxes.MarginBox)
                for b in k.descendants() if isinstance(b, (boxes.LineBox, boxes.InlineReplacedBox)))
    return (box.content_box_y() + box.height - unten) / box.height


def test_bild_am_ende_bleibt_auf_der_seite(monkeypatch):
    werk = modell.neues_werk("band", "Ende")
    werk["teile"] = [{"titel": "Eins", "text": ""}, {"titel": "Zwei", "text": _text(2)}]
    werk = speicher.speichere(modell.normalisiere(werk))
    werk = speicher.speichere(_mit_bild(werk, werk["teile"][0], "unten", 1800, 1500))
    monkeypatch.setattr(satz, "ENDBILD_MINDESTENS", 2.0)        # Einpassen aus
    for saetze in range(60):
        werk["teile"][0]["text"] = _text(2) + " " + " ".join(SAETZE[k % len(SAETZE)] for k in range(saetze))
        dokument = satz.seiten(werk, "druck")
        seite, oben = _bildseite(dokument, "lage-unten")
        if oben and _frei(dokument.pages[seite - 1]) > 0.3:
            break
    else:
        pytest.fail("Bild rutschte nie allein auf die naechste Seite")
    monkeypatch.setattr(satz, "ENDBILD_MINDESTENS", 0.5)
    neu, oben = _bildseite(satz.seiten(werk, "druck"), "lage-unten")
    assert neu == seite - 1 and not oben


def test_eintragsbild_wird_eingepasst_statt_luecke(monkeypatch):
    werk = modell.neues_werk("chronik", "Lücke")
    werk["satz"]["zeitleiste_stil"] = "linie"
    werk["eintraege"] = [{"datum": "2026", "titel": "Vorher", "text": ""},
                         {"datum": "2027", "zusatz": "Herbst 2027", "titel": "Mit hohem Bild", "text": _text(4, 3)}]
    werk = speicher.speichere(modell.normalisiere(werk))
    werk = speicher.speichere(_mit_bild(werk, werk["eintraege"][1], "oben", 1800, 3000))
    # Den ersten Eintrag so lang machen, dass der zweite ohne Einpassen samt
    # Kopf auf die naechste Seite rutscht und eine grosse Luecke laesst.
    monkeypatch.setattr(satz, "EINTRAGSBILD_LUECKE", 2.0)
    for saetze in range(40):
        werk["eintraege"][0]["text"] = _text(3) + " " + " ".join(SAETZE[k % len(SAETZE)] for k in range(saetze))
        seite, frei = _eintragsbeginn(satz.seiten(werk, "druck"), "eintrag-2")
        if frei > 0.55:
            break
    else:
        pytest.fail("keine Luecke erzeugt")
    monkeypatch.setattr(satz, "EINTRAGSBILD_LUECKE", 0.25)
    neu, _ = _eintragsbeginn(satz.seiten(werk, "druck"), "eintrag-2")
    assert neu == seite - 1                                        # Kopf und Bild bleiben auf der Seite davor


# ------------------------------------------------------------ Zeilenausgleich

def _lockere_absaetze(dokument) -> tuple[int, dict]:
    absaetze = satz._absatzzeilen(dokument)
    return sum(1 for zeilen, locker in absaetze.values() if locker > satz.LOCKER), absaetze


def test_zeilenausgleich_entspannt_lockere_zeilen(monkeypatch):
    """Absaetze mit sehr lockeren Zeilen werden unmerklich enger gesetzt - und
    das Ergebnis haengt nicht davon ab, ob der Satz frisch ist oder aus dem
    Gedaechtnis kommt."""

    werk = modell.neues_werk("kurzgeschichte", "Ausgleich")
    werk["teile"][0]["text"] = "\n\n".join(
        " ".join(SAETZE[(i + k) % 6] for k in range(2)) + " " + KOMPOSITA.split()[i % 8] + " " + SAETZE[(i + 3) % 6]
        for i in range(14))
    werk = speicher.speichere(modell.normalisiere(werk))

    satz._GEDAECHTNIS.clear()
    monkeypatch.setattr(satz, "LOCKER", 99)
    natuerlich = satz._absatzzeilen(satz.seiten(werk, "druck"))      # ohne Ausgleich
    monkeypatch.undo()
    satz._GEDAECHTNIS.clear()
    mit, ausgeglichen = _lockere_absaetze(satz.seiten(werk, "druck"))
    ohne = sum(1 for zeilen, locker in natuerlich.values() if locker > satz.LOCKER)
    assert ohne >= 3 and mit < ohne
    # Kein Absatz wird dadurch laenger.
    nach_text = lambda a: sorted((("".join(p.itertext())), n) for p, (n, _) in a.items())  # noqa: E731
    for (text, vorher), (_, nachher) in zip(nach_text(natuerlich), nach_text(ausgeglichen)):
        assert nachher <= vorher, text[:40]
    assert satz._GEDAECHTNIS
    # Zweiter Satz aus dem Gedaechtnis: dasselbe Ergebnis.
    wieder, erneut = _lockere_absaetze(satz.seiten(werk, "druck"))
    assert wieder == mit and nach_text(erneut) == nach_text(ausgeglichen)


# --------------------------------------------------- Pruefung: Fehlalarme

def test_doppeltes_wort_nur_wo_es_falsch_ist():
    werk = modell.neues_werk("kurzgeschichte", "Doppelt")
    meldungen = lambda text: [m for m in pruefung.pruefe(dict(werk, teile=[dict(werk["teile"][0], text=text)]),  # noqa: E731
                                                          mit_satz=False)["meldungen"] if "Doppeltes Wort" in m["text"]]
    assert not meldungen("Sie ging zur Brücke, auf der der Fluss am breitesten war.")
    assert not meldungen("Er kannte die Frau, der der Laden gehörte. Sie sagte, dass das das Ende sei.")
    assert meldungen("Der Zug ist ist pünktlich.")
    assert meldungen("Der der Zug kam nicht.")            # am Satzanfang ist es ein Fehler


def test_bildangaben_gesammelt_und_bildbeschreibung_als_alternativtext():
    werk = speicher.speichere(modell.neues_werk("band", "Bilder"))
    werk["teile"] = [{"titel": f"Teil {i}", "text": "Ein Satz."} for i in range(3)]
    for i, teil in enumerate(werk["teile"]):
        datei = speicher.bild_ablegen(werk["id"], f"bild-{i}.jpg", _bild(2400, 1600))
        teil["bild"] = {"datei": datei, "beschreibung": f"Bildidee {i}" if i else "", "unterschrift": ""}
    werk = speicher.speichere(modell.normalisiere(werk))
    texte = [m["text"] for m in pruefung.pruefe(werk, mit_satz=False)["meldungen"]]
    herkunft = [t for t in texte if "Herkunft" in t]
    assert len(herkunft) == 1 and herkunft[0].startswith("3 Bilder ohne Herkunft")
    # Zwei Bilder haben eine Bildidee - die dient im E-Book als Alternativtext.
    alt = [t for t in texte if "Alternativtext" in t]
    assert len(alt) == 1 and "bild-0.jpg" in alt[0]


@pytest.mark.parametrize(("text", "kapitaelchen"), [
    ("Am 14. Oktober 2029 übernahm Hanna", "m 14.\u00a0Oktober 2029"),       # Datum bleibt ganz
    ("Um 2:17 Uhr klopfte jemand", "m 2:17 Uhr"),                             # Uhrzeit auch
    ("Rund 2.000 Stück lagen da", "und 2.000 Stück"),
    ("Als Dr. Wunderlich kam, war es still", "ls Dr.\u00a0Wunderlich kam"),
    ("Fünf Jahre später, im März", "ünf Jahre später"),                       # wie bisher: drei Woerter
    ("Ja, sagte sie", "a"),                                                   # wie bisher: bis zum Satzzeichen
    ("Nord- und Südseite lagen im Nebel", "ord- und Südseite"),
])
def test_kapitaelchen_am_kapitelanfang_trennen_nichts_zusammengehoeriges(text, kapitaelchen):
    html = satz.mit_initial(mikrotypografie.veredele(f'<p class="erster">{text}</p>'))
    gefunden = re.search(r'<span class="kapitaelchen">([^<]*)</span>', html).group(1)
    assert gefunden.replace("\u00ad", "") == kapitaelchen


def test_datum_und_titel_mit_vollem_geschuetztem_abstand():
    gesetzt = mikrotypografie.veredele("<p>Am 14. Oktober kam Dr. Wunderlich, z. B. um 6 km zu gehen.</p>")
    assert "14.\u00a0Oktober" in gesetzt and "Dr.\u00a0Wunderlich" in gesetzt
    assert "z.\u202fB." in gesetzt and "6\u202fkm" in gesetzt

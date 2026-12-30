"""Absatz-Setzer: Zeilenumbruch ueber den ganzen Absatz. Alle Texte sind erfunden."""

from __future__ import annotations

import pytest

from druckreif import modell, satz, speicher, umbruch

SAETZE = [
    "Kunigunde Ochsenknecht stellte den Koffer neben die Tür und zählte die Schlüssel zweimal.",
    "Im Bezirksamt von Lindwerder roch es nach Bohnerwachs, Papier und kaltem Kaffee.",
    "Elfriede Wunderlich hatte die Grundstücksverkehrsgenehmigung in einer Klarsichthülle dabei.",
    "Draußen fuhr die Straßenbahn vorbei, pünktlich wie an jedem Werktag seit dreißig Jahren.",
    "Niemand im Wartebereich sprach, nur die Uhr über der Sprechzeitenregelung tickte laut.",
    "Als die Nummer endlich aufleuchtete, stand sie auf und strich den Mantel glatt.",
    "Die Sachbearbeiterin sah lange auf das Formular und dann auf die Bibliotheksausweisnummer.",
]


def _werk(absaetze: int = 12, initial: bool = False) -> dict:
    werk = modell.neues_werk("kurzgeschichte", "Der Absatz")
    werk["teile"][0]["text"] = "\n\n".join(
        " ".join(SAETZE[(i + k) % len(SAETZE)] for k in range(3 + i % 3)) for i in range(absaetze))
    werk["satz"]["initial"] = initial
    return speicher.speichere(modell.normalisiere(werk))


def _ohne_absatzsatz(monkeypatch):
    monkeypatch.setattr(umbruch.Absatzsatz, "planen", lambda self, dokument: 0)
    monkeypatch.setattr(umbruch.Absatzsatz, "vorbereiten", lambda self: 0)


def _rein(text: str) -> str:
    for zeichen in (umbruch.WJ, umbruch.WEICH, umbruch.ZWSP):
        text = text.replace(zeichen, "")
    return text.replace(umbruch.FEST, " ")


def _absaetze(dokument) -> list:
    """Je Blocksatzabsatz: (Text, [(Zeilentext, Zeile, Breite, x)])."""

    ergebnis = []
    for absatz, zeilen in umbruch._absatzzeilen(dokument).items():
        ergebnis.append((_rein("".join(absatz.itertext())), [
            (_rein("".join(t.text for t in umbruch._texte(z))), z, breite, x) for z, breite, x in zeilen]))
    return ergebnis


def _locker(zeile) -> float:
    texte = list(umbruch._texte(zeile))
    return max((getattr(t, "justification_spacing", 0) or 0) for t in texte) / texte[0].style["font_size"]


@pytest.fixture(autouse=True)
def _frisch():
    umbruch._GEDAECHTNIS.clear()
    satz._GEDAECHTNIS.clear()
    yield
    umbruch._GEDAECHTNIS.clear()
    satz._GEDAECHTNIS.clear()


def test_absatzsatz_setzt_gleichmaessiger_ohne_zu_verlaengern(monkeypatch):
    werk = _werk()
    with monkeypatch.context() as m:
        _ohne_absatzsatz(m)
        gierig_dok = satz.seiten(werk, "druck")
    gierig = _absaetze(gierig_dok)
    umbruch._GEDAECHTNIS.clear()
    satz._GEDAECHTNIS.clear()
    absatz_dok = satz.seiten(werk, "druck")
    neu = _absaetze(absatz_dok)

    assert len(absatz_dok.pages) <= len(gierig_dok.pages)
    assert [t for t, _ in neu] == [t for t, _ in gierig]          # derselbe Text
    geplant = [a for a in umbruch._absatzzeilen(absatz_dok) if a.get("data-kp") == "1"]
    assert geplant, "kein Absatz wurde neu umbrochen"
    vorher = nachher = 0.0
    for (text, alt), (_, jetzt) in zip(gierig, neu):
        assert len(jetzt) <= len(alt), text[:40]
        alt_locker = [_locker(z) for _, z, _, _ in alt[:-1]]
        neu_locker = [_locker(z) for _, z, _, _ in jetzt[:-1]]
        if neu_locker:
            # keine Zeile lockerer als die lockerste bisher; nur um einen
            # Silbenrest am Absatzende zu vermeiden, bis zu REST_LOCKER
            grenze = max(alt_locker)
            if alt[-2][0].endswith("-") and " " not in alt[-1][0].strip():
                grenze = max(grenze + 0.02, umbruch.REST_LOCKER)
            assert max(neu_locker) <= grenze + 0.02, text[:40]
        vorher += sum(w * w for w in alt_locker)
        nachher += sum(w * w for w in neu_locker)
        for _, zeile, breite, x in jetzt:                          # nichts ragt hinaus
            assert zeile.position_x + zeile.width <= x + breite + 0.5
    assert nachher < vorher


def test_zeilen_neben_dem_initial_bleiben(monkeypatch):
    werk = _werk(6, initial=True)
    with monkeypatch.context() as m:
        _ohne_absatzsatz(m)
        gierig = _absaetze(satz.seiten(werk, "druck"))
    umbruch._GEDAECHTNIS.clear()
    satz._GEDAECHTNIS.clear()
    neu = _absaetze(satz.seiten(werk, "druck"))
    # Der erste Absatz traegt das Initial: Seine ersten Zeilen stehen daneben
    # (eingerueckt) und enden wie im gierigen Satz.
    _, alt = gierig[0]
    _, jetzt = neu[0]
    daneben = [i for i, (_, z, _, x) in enumerate(alt) if z.position_x > x + 0.5]
    assert daneben, "das Initial fehlt"
    for i in daneben:
        assert jetzt[i][1].position_x > jetzt[i][3] + 0.5       # nicht unter das Initial gerutscht
        assert jetzt[i][0] == alt[i][0]


def test_zweiter_satz_aus_dem_gedaechtnis_ist_gleich(monkeypatch):
    werk = _werk()
    erst = _absaetze(satz.seiten(werk, "druck"))
    assert any(wert for wert in umbruch._GEDAECHTNIS.values())
    gerufen = []
    original = umbruch.Absatzsatz.vorbereiten
    monkeypatch.setattr(umbruch.Absatzsatz, "vorbereiten",
                        lambda self: gerufen.append(original(self)) or gerufen[-1])
    wieder = _absaetze(satz.seiten(werk, "druck"))
    assert gerufen and gerufen[0] > 0
    assert [[t for t, *_ in zeilen] for _, zeilen in wieder] == [[t for t, *_ in zeilen] for _, zeilen in erst]


def test_falsche_messung_wird_zurueckgesetzt(monkeypatch):
    """Misst der Absatz-Setzer zu knapp, passt sein Plan nicht in die Zeile.
    Die Pruefung am Satz erkennt das und setzt den Absatz wie zuvor."""

    werk = _werk()
    with monkeypatch.context() as m:
        _ohne_absatzsatz(m)
        gierig = _absaetze(satz.seiten(werk, "druck"))
    umbruch._GEDAECHTNIS.clear()
    satz._GEDAECHTNIS.clear()

    echt_zeile = umbruch._Messung.zeile

    def zu_knapp(self, a, e, art_ende, geaendert=False):
        breite, luecken = echt_zeile(self, a, e, art_ende, geaendert)
        return (breite * 0.93 if geaendert else breite), luecken

    monkeypatch.setattr(umbruch._Messung, "zeile", zu_knapp)
    dokument = satz.seiten(werk, "druck")
    neu = _absaetze(dokument)
    assert not [a for a in umbruch._absatzzeilen(dokument) if a.get("data-kp") == "1"]
    assert [[t for t, *_ in z] for _, z in neu] == [[t for t, *_ in z] for _, z in gierig]


class _Messung:
    """Feste Breiten: jedes Stueck zwischen zwei Stellen ist 1 breit."""

    dehnbar = 1.0

    def zeile(self, a, e, art_ende, geaendert=False):
        return float(e - a), 1


def test_hoechstens_drei_trennungen_untereinander():
    stellen = list(range(7))
    arten = [None, "weich", "weich", "weich", "weich", "weich", None]
    breiten = [1.9]
    # Die vierte Trennung in Folge ist verboten.
    assert umbruch._zeilenwert(_Messung(), stellen, arten, breiten, 3, 4, 3, None, 2, 6, 0.0) is not None
    assert umbruch._zeilenwert(_Messung(), stellen, arten, breiten, 3, 4, 3, None, 3, 6, 0.0) is None
    # Passt nur ein Stueck je Zeile, ginge es nur mit fuenf Trennungen in Folge: kein Plan.
    assert umbruch._bester(_Messung(), stellen, arten, breiten) is None
    arten[3] = "raum"
    folge = umbruch._bester(_Messung(), stellen, arten, breiten)
    assert folge == [1, 2, 3, 4, 5, 6]


def test_absatz_endet_moeglichst_nicht_mit_einer_silbe():
    # "... geoeff-|net." gegen "... nicht|geoeffnet.": beides passt in die Zeilen.
    text = "aa bb nicht geöff\u00adnet."
    messung = _Messung()
    messung.text = text
    stellen = [0, 3, 6, 12, text.index("\u00ad") + 1, len(text)]
    arten = [None, "raum", "raum", "raum", "weich", None]
    assert umbruch._silbenrest(text, stellen[4], "weich")
    assert not umbruch._silbenrest(text, stellen[3], "raum")            # ganzes Wort
    assert not umbruch._silbenrest("geöff\u00adnet war", 6, "weich")     # da steht noch etwas
    frei = umbruch._bester(messung, stellen, arten, [19.0])
    ohne = umbruch._bester(messung, stellen, arten, [19.0], ohne_rest=True)
    assert stellen[frei[-2]] == stellen[4] and stellen[ohne[-2]] != stellen[4]
    assert len(ohne) == len(frei)


def test_trennregel_wie_im_uebrigen_satz():
    assert umbruch.HOECHSTENS_TRENNUNGEN == satz.TRENNUNGEN_HINTEREINANDER


# ---------------------------------------------------------------- Initial

def _initialzeilen(anfang: str, schrift: str = "sourceserif") -> tuple[float, list[float], int]:
    """(Grundlinienabstand, Einzug der ersten vier Zeilen, Zahl der Zeilen) des ersten Absatzes."""

    werk = modell.neues_werk("kurzgeschichte", "Das Initial")
    werk["teile"][0]["text"] = anfang + " ".join(SAETZE)
    werk["satz"].update(initial=True, schrift=schrift)
    zeilen = next(iter(umbruch._absatzzeilen(satz.seiten(speicher.speichere(modell.normalisiere(werk)), "druck")).values()))
    abstaende = {round(b[0].position_y - a[0].position_y, 1) for a, b in zip(zeilen[:5], zeilen[1:5])}
    assert len(abstaende) == 1, f"ungleiche Zeilenabstände neben dem Initial: {abstaende}"
    return abstaende.pop(), [round(z.position_x - x, 1) for z, _, x in zeilen[:4]], len(zeilen)


@pytest.mark.parametrize("schrift", list(modell.SCHRIFTEN))
def test_initial_zwei_zeilen(schrift):
    """Neben dem Initial stehen genau zwei Zeilen, bei Buchstaben mit Unterlänge drei."""

    _, einzug, _ = _initialzeilen("Am Morgen stand das Wasser still. ", schrift)
    assert einzug[0] == einzug[1] > 10 and einzug[2:] == [0, 0]
    _, einzug, _ = _initialzeilen("Quer über den Hof lief eine Spur. ", schrift)
    assert einzug[0] == einzug[1] == einzug[2] > 10 and einzug[3] == 0


def test_initial_viele_kurze_woerter():
    """Ohne Trennstelle in Reichweite rutschte der Text unter das Initial (Leerraum daneben)."""

    _, einzug, _ = _initialzeilen("Der Wind kam von Westen und trug den Geruch von Tang über den Deich, bis in die Küche der alten Mühle. ")
    assert einzug[0] == einzug[1] > 10 and einzug[2] == 0
    _, einzug, _ = _initialzeilen("Er war da und sie war da und wir alle, wie wir da so am Rand vom Moor im Gras und im Wind und am Bach und in der "
                                  "Nacht und so nah am Tor und am Zaun, wir sah'n es. ")
    assert einzug[0] == einzug[1] > 10 and einzug[2] == 0


def test_initial_auf_der_grundlinie():
    """Oben mit den Kapitälchen bündig, unten auf der Grundlinie der zweiten Zeile."""

    for schrift in modell.SCHRIFTEN:
        satzwerte = {**modell.SATZ_VORGABE, "schrift": schrift}
        masse, (ober, unter, versal) = satz.initialmasse(satzwerte), satz._schriftmasse(schrift)
        grad, zeile = satzwerte["grad"], satzwerte["grad"] * satzwerte["durchschuss"]

        def grundlinie(kasten, groesse):
            return kasten / 2 + (ober - unter) / 2 * groesse
        unten = masse["oben"] + grundlinie(masse["zeile"], masse["groesse"])
        assert unten == pytest.approx(zeile + grundlinie(zeile, grad), abs=0.02)
        assert unten - versal * masse["groesse"] == pytest.approx(grundlinie(zeile, grad) - versal * satz.KAPITAELCHEN * grad, abs=0.02)

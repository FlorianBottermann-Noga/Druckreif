"""Der Satz: Werk -> HTML mit CSS Paged Media -> PDF.

Ein einziges HTML-Dokument traegt alle Ausgaben:

``druck``      Druck-PDF: gespiegelte Raender, Beschnittzugabe,
               Schnittmarken, Kapitel auf rechten Seiten, leere Seiten
               ohne Kolumnentitel.
``bildschirm`` Bildschirm-PDF: gleicher Satz, ohne Beschnitt und ohne
               erzwungene Leerseiten, mit anklickbarem Inhaltsverzeichnis.
``vorschau``   wie ``druck``, aber ohne Schnittmarken - fuer die Ansicht
               im Browser.

Gesetzt wird mit WeasyPrint. Die Engine braucht keinen Browser, rechnet
Seitenzahlen, Verweise ("Seite 17"), Kolumnentitel und Lesezeichen selbst
und bettet die Schriften als Teilmenge ein.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import threading
import time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import auszeichnung, druck, modell, rechte, speicher, umbruch

WURZEL = Path(__file__).resolve().parent.parent
SCHRIFTORDNER = WURZEL / "statisch" / "schriften"
VORLAGEN = WURZEL / "vorlagen" / "satz"

_umgebung = Environment(
    loader=FileSystemLoader(str(VORLAGEN)),
    autoescape=select_autoescape(["html", "j2"]),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _css_text(wert) -> Markup:
    """Text als CSS-Zeichenkette (fuer string-set): Anfuehrungszeichen und
    Rueckstriche maskiert, kein '<', das den Stilblock beenden koennte."""

    text = " ".join(str(wert or "").split())
    text = text.replace("\\", "\\5c ").replace('"', "\\22 ").replace("<", "\\3c ")
    return Markup('"' + text + '"')


_umgebung.filters["css_text"] = _css_text


def _leuchtdichte(rgb) -> float:
    def kanal(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (kanal(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _rgb(farbe: str):
    farbe = farbe.lstrip("#")
    if len(farbe) == 3:
        farbe = "".join(c * 2 for c in farbe)
    return tuple(int(farbe[i:i + 2], 16) for i in (0, 2, 4))


def lesbar(farbe: str, grund: str, kontrast: float = 4.5) -> str:
    """Die Akzentfarbe, so weit zu Weiss oder Schwarz hin gemischt, dass sie
    auf dem Grund lesbar ist (WCAG-Kontrast). Unveraendert, wenn sie es schon ist."""

    try:
        f, g = _rgb(farbe), _rgb(grund)
    except (ValueError, IndexError):
        return farbe
    lg = _leuchtdichte(g)
    ziel = (255, 255, 255) if lg < 0.18 else (0, 0, 0)
    for schritt in range(0, 101, 4):
        t = schritt / 100
        m = tuple(round(a + (b - a) * t) for a, b in zip(f, ziel))
        hell, dunkel = sorted((_leuchtdichte(m), lg), reverse=True)
        if (hell + 0.05) / (dunkel + 0.05) >= kontrast:
            return "#%02x%02x%02x" % m
    return "#%02x%02x%02x" % ziel


_umgebung.filters["lesbar"] = lesbar


def satzspiegel(satz: dict) -> dict:
    """Raender in mm. Proportional zum Format, Bund innen schmaler als
    aussen, Fuss am groessten - eine an den Neunerteiler angelehnte,
    fuer kleine Buchformate etwas grosszuegigere Teilung."""

    fmt = modell.FORMATE[satz["format"]]
    breite, hoehe = fmt["breite"], fmt["hoehe"]
    return {
        "breite": breite,
        "hoehe": hoehe,
        "bund": round(breite * 0.125, 1),
        "aussen": round(breite * 0.155, 1),
        "kopf": round(hoehe * 0.085, 1),
        "fuss": round(hoehe * 0.125, 1),
        "textbreite": round(breite * (1 - 0.125 - 0.155), 1),
    }


def _schriften(satz: dict) -> list[dict]:
    haupt = modell.SCHRIFTEN[satz["schrift"]]
    eintraege = []
    for eintrag in (haupt, modell.AUSZEICHNUNGSSCHRIFT):
        for schnitt, gewicht, stil in (("400", 400, "normal"), ("400i", 400, "italic"),
                                        ("600", 600, "normal"), ("700", 700, "normal")):
            datei = SCHRIFTORDNER / f"{eintrag['datei']}-{schnitt}.ttf"
            if datei.is_file():
                eintraege.append({
                    "familie": eintrag["familie"],
                    "datei": datei,
                    "url": datei.as_uri(),
                    "gewicht": gewicht,
                    "stil": stil,
                })
    return eintraege


_MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".gif": "image/gif", ".tif": "image/tiff", ".tiff": "image/tiff", ".ttf": "font/ttf"}


# Fuer Bildschirm (Lese-Webseite, E-Book): lange Kante hoechstens so, dass
# es auch auf hochaufloesenden Displays scharf bleibt - aber kein 40-MB-Foto
# in einer HTML-Datei. Der Druck bekommt immer das Original.
BILDSCHIRM_KANTE = 2400
_NICHT_IM_BROWSER = {".tif", ".tiff"}   # weder Browser noch EPUB-Leser zeigen TIFF


def bildschirm_name(name: str) -> str:
    # „foto.tif“ wird „foto-tif.png“: ein echtes „foto.png“ im selben Werk bleibt unberuehrt.
    stamm, _, endung = name.rpartition(".")
    return f"{stamm}-{endung.lower()}.png" if f".{endung.lower()}" in _NICHT_IM_BROWSER else name


_GEDREHT = {5, 6, 7, 8}   # EXIF-Ausrichtungen, bei denen Breite und Hoehe tauschen


def ausrichtung(bild) -> int:
    """EXIF-Ausrichtung (1 = aufrecht). Handyfotos speichern das Bild quer und
    vermerken nur, wie es zu drehen ist."""
    try:
        return int(bild.getexif().get(0x0112, 1) or 1)
    except Exception:  # noqa: BLE001
        return 1


def bildgroesse(pfad: Path) -> tuple[int, int]:
    """Breite und Hoehe, wie das Bild erscheint (Ausrichtung beachtet)."""
    from PIL import Image
    with Image.open(pfad) as bild:
        breite, hoehe = bild.size
        return (hoehe, breite) if ausrichtung(bild) in _GEDREHT else (breite, hoehe)


def bild_fuer_bildschirm(pfad: Path) -> bytes:
    """Bilddaten fuer Webseite und E-Book: TIFF als PNG, sehr grosse Bilder
    verkleinert (Farbprofil bleibt), alles andere unveraendert."""

    zeit = pfad.stat().st_mtime_ns
    gemerkt = _BILDSCHIRM_CACHE.get(pfad)
    if gemerkt and gemerkt[0] == zeit:
        _merken(pfad, gemerkt)   # nach hinten: zuletzt gebraucht
        return gemerkt[1]
    roh = pfad.read_bytes()
    daten = roh
    tiff = pfad.suffix.lower() in _NICHT_IM_BROWSER
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(roh)) as bild:
            gross = max(bild.size) > BILDSCHIRM_KANTE
            # Gedrehte Fotos aufrichten: Beim Neukodieren ginge der EXIF-Vermerk
            # verloren, und nicht jeder E-Book-Leser beachtet ihn.
            gedreht = ausrichtung(bild) != 1 and bild.format in ("JPEG", "PNG", "WEBP", "TIFF")
            if tiff or gedreht or (gross and bild.format in ("JPEG", "PNG", "WEBP")):
                format_ = "PNG" if tiff else bild.format or "JPEG"
                profil = bild.info.get("icc_profile")
                if gedreht:
                    bild = ImageOps.exif_transpose(bild)
                if gross:
                    bild.thumbnail((BILDSCHIRM_KANTE, BILDSCHIRM_KANTE), Image.LANCZOS)
                if tiff and bild.mode not in ("RGB", "RGBA", "L", "LA"):
                    bild, profil = _nach_rgb(bild, profil)
                puffer = io.BytesIO()
                extra = {"quality": 90, "subsampling": 0} if format_ in ("JPEG", "WEBP") else {"optimize": True}
                if profil:
                    extra["icc_profile"] = profil
                bild.save(puffer, format_, **extra)
                daten = puffer.getvalue()
    except Exception:  # noqa: BLE001 - lieber das Original als gar kein Bild
        daten = roh
    _merken(pfad, (zeit, daten))
    return daten


def _nach_rgb(bild, profil):
    """CMYK und andere Farbmodelle nach RGB - mit dem Farbprofil umgerechnet,
    denn ein CMYK-Profil an einem RGB-Bild verfaelscht die Farben."""

    from PIL import ImageCms
    if profil and bild.mode == "CMYK":
        try:
            quelle = ImageCms.ImageCmsProfile(io.BytesIO(profil))
            ziel = ImageCms.createProfile("sRGB")
            return ImageCms.profileToProfile(bild, quelle, ziel, outputMode="RGB"), None
        except Exception:  # noqa: BLE001 - dann einfach umrechnen
            pass
    return bild.convert("RGBA" if "A" in bild.getbands() else "RGB"), None


# Bilder fuer Webseite und E-Book, nach Datei gemerkt - mit Obergrenze, denn
# das Programm laeuft wochenlang und jede Datei waere sonst fuer immer im Speicher.
_BILDSCHIRM_CACHE: dict[Path, tuple[int, bytes]] = {}
_CACHE_HOECHSTENS = 400 * 1024 * 1024


def _merken(pfad: Path, eintrag: tuple[int, bytes]) -> None:
    _BILDSCHIRM_CACHE.pop(pfad, None)
    _BILDSCHIRM_CACHE[pfad] = eintrag
    while sum(len(d) for _, d in _BILDSCHIRM_CACHE.values()) > _CACHE_HOECHSTENS and len(_BILDSCHIRM_CACHE) > 1:
        del _BILDSCHIRM_CACHE[next(iter(_BILDSCHIRM_CACHE))]   # das am laengsten nicht gebrauchte


def _daten_uri(pfad: Path, herkunft: str = "") -> str:
    import base64
    art = _MIME.get(Path(bildschirm_name(pfad.name)).suffix.lower(), "application/octet-stream")
    daten = bild_fuer_bildschirm(pfad)
    daten = rechte.mit_herkunft(daten, herkunft) if herkunft else daten
    return f"data:{art};base64," + base64.b64encode(daten).decode("ascii")


def druckziel(werk: dict, modus: str) -> str | None:
    """Wie Bilder fuer diese Ausgabe umgerechnet werden: ``grau`` (Schwarz-
    Weiss-Druck, auch in dessen Vorschau), ``cmyk`` (Farbdruck) oder gar nicht."""

    farbig = werk["druck"]["innen"] == "farbig"
    if modus == "druck":
        return "cmyk" if farbig else "grau"
    if modus == "vorschau" and not farbig:
        return "grau"
    return None


def farben(werk: dict, modus: str) -> druck.Farben:
    farbig = werk["druck"]["innen"] == "farbig"
    if modus == "druck":
        return druck.Farben("druck-farbig" if farbig else "druck-sw")
    if modus == "vorschau" and not farbig:
        return druck.Farben("probe-sw")
    return druck.Farben("bildschirm")


def _bildquelle(werk: dict, modus: str):
    ziel = druckziel(werk, modus)

    def aufloesen(datei: str) -> str | None:
        try:
            pfad = speicher.bildpfad(werk["id"], datei)
        except speicher.NichtGefunden:
            return None
        if modus == "epub":
            return f"../bilder/{bildschirm_name(pfad.name)}"
        if modus == "web":
            return _daten_uri(pfad, rechte.bildangabe(werk, datei)["herkunft"])
        if ziel:
            try:
                return druck.bild_fuer_druck(pfad, ziel).as_uri()
            except Exception:  # noqa: BLE001 - unlesbares Bild: das Original zeigt den Fehler
                return pfad.as_uri()
        return pfad.as_uri()
    return aufloesen


_ROEMISCH = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
             (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def roemisch(zahl: int) -> str:
    ergebnis = ""
    for wert, zeichen in _ROEMISCH:
        while zahl >= wert:
            ergebnis += zeichen
            zahl -= wert
    return ergebnis


def _kicker(eintrag: dict, datum: str, zusatz: str) -> str:
    """Kopfzeile eines Chronik-Kapitels ohne Zeitachse: Datum und Zusatz.
    Steht das Datum schon im Zusatz (aus dem Zwilling: „Herbst 2031 ·
    Drei Jahre spaeter“), erscheint es nicht zweimal."""

    if not zusatz:
        return datum
    if not datum or (eintrag["datum"].strip() and eintrag["datum"].strip() in eintrag["zusatz"]):
        return zusatz
    return f"{datum} · {zusatz}"


def _ohne_datum(zusatz: str, datum: str) -> str:
    """Zusatz neben der Datumsspalte (Zeitleiste als Liste): das Datum steht
    dort schon. „Winter 2031 · Fuenf Jahre spaeter“ wird „Winter · Fuenf Jahre spaeter“."""

    datum = (datum or "").strip()
    if not datum or datum not in zusatz:
        return zusatz
    ohne = re.sub(r"\s*(?<!\w)" + re.escape(datum) + r"(?!\w)", "", zusatz)
    ohne = re.sub(r"(\s*·\s*)+", " · ", ohne)
    return re.sub(r"\s{2,}", " ", ohne).strip(" ·")


def _spanne(eintraege: list[dict]) -> str:
    """Zeitraum der Chronik fuer die Titelseite: erstes bis letztes lesbares
    Datum - ein Epilog ohne Datum am Ende ergibt kein „1961 – “."""

    lesbar = [e["datum"].strip() for e in eintraege
              if e["datum"].strip() and not modell.sortierschluessel(e["datum"])[0]]
    if len(lesbar) < 2:
        return ""
    if len(set(lesbar)) > 1 and any(re.search(r"\d\.?\s*[–—-]\s*\d|\bbis\b", d) for d in (lesbar[0], lesbar[-1])):
        # Ein Eintrag ist selbst ein Zeitraum: „1903“ bis „1961–1964“ ergibt „1903 – 1964“.
        von, bis = re.findall(r"(?<!\d)\d{3,4}(?!\d)", lesbar[0]), re.findall(r"(?<!\d)\d{3,4}(?!\d)", lesbar[-1])
        if von and bis and "chr" not in "".join(lesbar).lower():
            return f"{von[0]} – {bis[-1]}"
    return lesbar[0] if lesbar[0] == lesbar[-1] else f"{lesbar[0]} – {lesbar[-1]}"


def _achsenwerte(eintraege: list[dict]) -> list[float] | None:
    """Lage jedes Eintrags auf der Jahresachse - einmal fuer alle Kapitel."""

    jahre = [modell.sortierschluessel(e["datum"]) for e in eintraege]
    if len(eintraege) < 2 or any(j[0] for j in jahre):
        return None
    return [j[1] + (j[2] or 0) / 13 for j in jahre]


@lru_cache(maxsize=8)
def _zeichenbreiten(schnitt: str) -> tuple[dict, int]:
    from fontTools.ttLib import TTFont

    with TTFont(SCHRIFTORDNER / f"{modell.AUSZEICHNUNGSSCHRIFT['datei']}-{schnitt}.ttf") as schrift:
        breiten = schrift["hmtx"].metrics
        return {zeichen: breiten[name][0] for zeichen, name in schrift.getBestCmap().items()}, schrift["head"].unitsPerEm


def _datumsbreite(text: str, grad: float, schnitt: str = "600") -> float:
    """Breite einer Datumsangabe in mm, gesetzt in der Auszeichnungsschrift mit ``grad`` Punkt."""

    breiten, geviert = _zeichenbreiten(schnitt)
    return sum(breiten.get(ord(z), geviert * 0.6) for z in text) / geviert * grad * 25.4 / 72


def _datumsspalte(eintraege: list[dict], satz: dict, textbreite: float) -> dict:
    """Spalte der Daten im Inhaltsverzeichnis: 20 mm fuer Jahreszahlen, breiter
    fuer „9. November 1948“. Was laenger ist als die halbe Zeile, bricht um und
    bekommt die Zeilen, die es braucht."""

    breiten = [_datumsbreite(e["datum"], satz["grad"] * 0.78) for e in eintraege]
    spalte = min(max([20.0, *(round(b + 1.5, 1) for b in breiten)]), round(textbreite * 0.45, 1))
    return {"breite": spalte, "zeilen": [1 if b <= spalte else int(b / (spalte * 0.8)) + 1 for b in breiten]}


def _zeitachse(eintraege: list[dict], werte: list[float], index: int, grad: float, breite: float) -> dict | None:
    """Jahresachse fuer ein Chronik-Kapitel: alle Eintraege als Marken,
    proportional nach Jahr, beschriftet sind Anfang, dieser und Ende.
    ``breite`` ist die Laenge der Achse in mm."""

    klein, gross = min(werte), max(werte)
    spanne = (gross - klein) or 1
    marken = []
    for i, (eintrag, wert) in enumerate(zip(eintraege, werte)):
        marken.append({
            "lage": round((wert - klein) / spanne * 100, 2),
            "aktuell": i == index,
            "beschriftet": i in (0, len(eintraege) - 1, index),
            "text": eintrag["datum"],
        })

    def platz(marke):
        """Anfang und Ende der Beschriftung in Prozent der Achse; am Rand steht sie buendig zur Marke."""
        weite = _datumsbreite(marke["text"], grad * (0.8 if marke["aktuell"] else 0.68), "600" if marke["aktuell"] else "400") / breite * 100
        rand = 400 / breite                              # 4 mm Luft neben der Achse
        lage = marke["lage"]
        marke["seite"] = ("rechts" if lage > 85 or lage + weite / 2 > 100 + rand else
                          "links" if lage < 15 or lage - weite / 2 < -rand else "")
        return {"rechts": (lage - weite, lage), "links": (lage, lage + weite)}.get(marke["seite"], (lage - weite / 2, lage + weite / 2))

    # Beschriftungen, die einander zu nahe kommen, entfallen (die aktuelle bleibt).
    aktuell = marken[index]
    von, bis = platz(aktuell)
    for marke in marken:
        if marke["beschriftet"] and not marke["aktuell"]:
            links, rechts = platz(marke)
            if abs(marke["lage"] - aktuell["lage"]) < 14 or (links < bis + 2 and rechts > von - 2):
                marke["beschriftet"] = False
    return {"marken": marken}


_ERSTER_ABSATZ = re.compile(r'^(\s*<p class="erster">)((?:[„‚»«"\'(\[]|&quot;|&#x27;)*)(\w)([^<]*)', re.S)


# Ein Wort der Kapitaelchen am Kapitelanfang. Uhrzeiten und Zahlen (2:17,
# 3,5, 2.000) bleiben ganz, ebenso alles, was ein geschuetzter Abstand
# zusammenhaelt: "14. Oktober", "Dr. Albrecht", "z. B." zaehlen als eines.
_WORT = r"[\w\u00ad]+(?:[-.:,’][\w\u00ad]+)*(?:\.(?=[\u00a0\u202f]\w)|-(?=\s))?"
_WORTGRUPPE = rf"{_WORT}(?:[\u00a0\u202f]{_WORT})*"
_KAPITAELCHEN = re.compile(rf"{_WORTGRUPPE}(?:\s+{_WORTGRUPPE}){{0,2}}")


KAPITAELCHEN = 0.8           # Groesse der Kapitaelchen neben dem Initial, in Geviert


@lru_cache(maxsize=8)
def _schriftmasse(schrift: str) -> tuple[float, float, float]:
    """Oberlaenge, Unterlaenge (Zeilenmasse) und Versalhoehe einer Buchschrift, je Geviert."""

    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont

    with TTFont(SCHRIFTORDNER / f"{modell.SCHRIFTEN[schrift]['datei']}-400.ttf") as datei:
        geviert, glyphen = datei["head"].unitsPerEm, datei.getGlyphSet()
        stift = BoundsPen(glyphen)
        glyphen[datei.getBestCmap()[ord("H")]].draw(stift)
        return datei["hhea"].ascent / geviert, -datei["hhea"].descent / geviert, stift.bounds[3] / geviert


def initialmasse(satz: dict) -> dict:
    """Groesse und Raender des Initials in pt. Es reicht ueber zwei Zeilen: oben
    buendig mit den Kapitaelchen, unten auf der Grundlinie der zweiten Zeile."""

    ober, unter, versal = _schriftmasse(satz["schrift"])
    grad, zeile = satz["grad"], satz["grad"] * satz["durchschuss"]
    groesse = zeile / versal + KAPITAELCHEN * grad
    oben = zeile / 2 - (ober - unter) / 2 * (groesse - grad)
    # Der Kasten ist zwei Zeilen hoch. Knapp darunter bleibt die dritte Zeile frei, knapp darueber rueckt sie mit ein (J, Q).
    return {"groesse": round(groesse, 2), "zeile": round(zeile * 2, 2), "oben": round(oben, 2),
            "unten": round(-0.15 * zeile - oben, 2), "unten_tief": round(0.1 * zeile - oben, 2),
            "kapitaelchen": KAPITAELCHEN}


def mit_initial(html: str, schrift: str = "") -> str:
    """Setzt Initial und Kapitaelchen in den ersten Absatz eines Kapitels.

    Das Initial wird als eigenes Element gesetzt statt ueber
    ``::first-letter``: so umfliesst der Text es in jeder Engine gleich.
    Die ersten Woerter (bis zu drei, hoechstens bis zum ersten Satzzeichen)
    erscheinen in Kapitaelchen - der klassische Uebergang vom Initial in
    den Text.

    Das Initial reicht ueber zwei Zeilen. Buchstaben mit Unterlaenge (J, Q)
    ragen in die dritte, dort bleibt auch sie eingerueckt.
    """

    tief = "QÇ" if schrift == "lora" else "JQÇ"             # in Lora steht das J auf der Zeile

    def ersetzen(treffer):
        anfang, vorzeichen, buchstabe, rest = treffer.groups()
        woerter = _KAPITAELCHEN.match(rest)
        kapitael = woerter.group() if woerter else ""
        hinten = rest[len(kapitael):]
        art = "initial tief" if buchstabe in tief else "initial"
        return (f'{anfang}<span class="{art}">{vorzeichen}{buchstabe}</span>'
                f'<span class="kapitaelchen">{kapitael}</span>{hinten}')

    return _ERSTER_ABSATZ.sub(ersetzen, html, count=1)


def _impressum_abstand(imp: dict, frei_html: str, satz: dict, nachweis_am_ende: bool) -> float:
    """Abstand in mm ueber dem Impressum, damit es unten auf der Seite steht.

    Geschaetzt aus der Zeichenzahl - lieber etwas zu wenig Abstand als
    ein Impressum, das auf die naechste Seite rutscht.
    """

    spiegel = satzspiegel(satz)
    grad_mm = satz["grad"] * 0.8 * 0.3528
    zeichen_je_zeile = max(20, int(spiegel["textbreite"] / (grad_mm * 0.52)))
    zeile_mm = grad_mm * 1.4
    absaetze = [*imp["vermerk"], imp["tdm"], imp["ki"], imp["fiktion"], imp["druck"],
                " · ".join(imp["ausgabe"]), " · ".join(imp["mitwirkende"]), " · ".join(imp["verlag"]),
                " · ".join(imp["isbn"]), re.sub(r"<[^>]+>", "", frei_html), "Gesetzt aus der Source Serif."]
    if imp["dnb"]:
        absaetze += [imp["dnb_ueberschrift"], imp["dnb_text"]]
    if nachweis_am_ende:
        absaetze.append("Bildnachweis: Seite 000")
    else:
        absaetze += [g["text"] + ": S. 000" * len(g["orte"]) for g in imp["bildnachweis"]]
    zeilen = sum(-(-len(a) // zeichen_je_zeile) for a in absaetze if a and a.strip())
    belegt = sum(1 for a in absaetze if a and a.strip())
    hoehe = zeilen * zeile_mm + belegt * grad_mm * 0.6 + 6
    frei = spiegel["hoehe"] - spiegel["kopf"] - spiegel["fuss"] - hoehe
    if satz.get("druckvermerk") == "unten":
        frei -= 30
    abstand = max(0.0, frei)
    if satz.get("druckvermerk") == "oben":
        abstand = max(abstand, 32.0)
    return round(abstand, 1)


def aufbereiten(werk: dict, modus: str = "druck") -> dict:
    """Bringt das Werk in die Form, die die Vorlage liest."""

    satz = werk["satz"]
    if modus == "druck":
        # Beschnitt und Schnittmarken gibt der Druckdienst vor.
        einstellung = druck.einstellungen(werk)
        satz = {**satz, "anschnitt": einstellung["innen_beschnitt"], "schnittmarken": einstellung["schnittmarken"]}
    if not str(werk.get("jahr") or "").strip():
        werk = {**werk, "jahr": str(time.localtime().tm_year)}
    quelle = _bildquelle(werk, modus)
    bildplaetze = modus == "vorschau" or satz.get("bildplaetze_zeigen")

    def initial(html_text):
        return mit_initial(html_text, satz["schrift"]) if satz.get("initial") else html_text

    # Jede gesetzte Abbildung bekommt in Lesereihenfolge einen Anker
    # (abb-1, abb-2, ...). Der Bildnachweis verweist darauf - im Druck mit
    # Seitenzahl, im E-Book und auf der Webseite als Link.
    vorkommen: list[dict] = []
    marken_am_bild = satz.get("ki_bildmarke", "bild") == "bild"

    def anmelden(datei, ort, unterschrift=""):
        anker = f"abb-{len(vorkommen) + 1}"
        vorkommen.append({"datei": datei, "anker": anker, "ort": ort})
        angabe = rechte.bildangabe(werk, datei)
        return {
            "anker": anker,
            "marke": rechte.bild_marke(werk, datei) if marken_am_bild else "",
            "alt": angabe["alttext"] or unterschrift,
        }

    def figur_fuer(ort):
        return lambda datei, unterschrift: anmelden(datei, ort, unterschrift)

    def bild(eintrag, ort):
        if not eintrag:
            return None
        url = quelle(eintrag["datei"]) if eintrag.get("datei") else None
        if not url and not bildplaetze:
            return None
        ergebnis = {
            "url": url,
            "datei": eintrag.get("datei", ""),
            "beschreibung": auszeichnung.zeile(eintrag.get("beschreibung", ""), satz),
            "unterschrift": auszeichnung.zeile(eintrag.get("unterschrift", ""), satz),
            "lage": eintrag.get("lage", "oben"),
            "anker": "", "marke": "", "alt": "",
        }
        if url:
            ergebnis.update(anmelden(eintrag["datei"], ort,
                                     eintrag.get("unterschrift", "") or eintrag.get("beschreibung", "")))
        return ergebnis

    def frei(text, ort):
        return (auszeichnung.zu_html(text, satz, quelle, figur=figur_fuer(ort))
                if text and text.strip() else "")

    def mit_kopf(text, name):
        """Vorbemerkung und Nachwort heissen, wie der Autor sie nennt: Steht in der
        ersten Zeile „# Danksagung“, ist das ihre Ueberschrift."""
        eigener = re.match(r"\s*#\s+([^\n]+?)\s*\n\s*(?=\S)", text or "")
        return (frei(text[eigener.end():] if eigener else text, name),
                Markup(auszeichnung.zeile(eigener.group(1) if eigener else name, satz)))

    def mit_bild(eintrag, ort, text_setzen):
        """Bild und Text in der Reihenfolge anmelden, in der sie gesetzt werden."""
        # "Neben dem Text" steht vor dem Text, damit er das Bild umfliesst.
        if eintrag.get("bild") and eintrag["bild"].get("lage", "oben") in ("oben", "seite"):
            b = bild(eintrag.get("bild"), ort)
            return b, text_setzen()
        text_html = text_setzen()
        return bild(eintrag.get("bild"), ort), text_html

    titelbild = (bild(werk.get("titelbild"), "Titel")
                 if modus in ("web", "epub") or satz.get("titelei") else None)
    widmung = frei(werk["widmung"], "Widmung")
    vorbemerkung, vorbemerkung_titel = mit_kopf(werk["vorbemerkung"], "Vorbemerkung")

    teile = []
    ist_chronik = werk["typ"] == "chronik"
    # Gesetzt wird nur die Liste des Werktyps; nach einem Typwechsel bleibt
    # die andere als Rueckweg gespeichert, erscheint aber nirgends.
    # Vorschau eines einzelnen Kapitels: Nummer und Oberthema wie im ganzen Buch.
    erste_nummer = int(werk.get("_erste_nummer") or 1)
    gruppen = int(werk.get("_gruppen_vorher") or 0)
    gruppe_vorher = werk.get("_gruppe_vorher")
    for nummer, teil in enumerate([] if ist_chronik else werk["teile"], start=erste_nummer):
        neue_gruppe = None
        if werk["typ"] == "band" and teil.get("gruppe") and teil["gruppe"] != gruppe_vorher:
            gruppen += 1
            neue_gruppe = {"nummer": roemisch(gruppen), "titel": auszeichnung.zeile(teil["gruppe"], satz),
                           "anker": f"gruppe-{gruppen}"}
        gruppe_vorher = teil.get("gruppe") or gruppe_vorher
        ort = teil["titel"] or f"Kapitel {nummer}"
        figur = figur_fuer(ort)
        teil_bild, teil_html = mit_bild(
            teil, ort, lambda: initial(auszeichnung.zu_html(teil["text"], satz, quelle, figur=figur)))
        untertitel = auszeichnung.zeile(teil["untertitel"], satz)
        gruppe = auszeichnung.zeile(teil.get("gruppe", ""), satz)
        teile.append({
            "anker": f"teil-{nummer}",
            "kennung": teil.get("id", ""),
            "titel": auszeichnung.zeile(teil["titel"], satz),
            "titel_roh": teil["titel"],
            "untertitel": untertitel,
            "gruppe": gruppe,
            # Zeile ueber dem Titel, wie im Buch des Zwillings: im Band das
            # Oberthema, im Tagebuch der Zeitraum (sonst „Abschnitt II“).
            "kicker": (gruppe if werk["typ"] == "band" else
                       (untertitel or f"Abschnitt {roemisch(nummer)}") if werk["typ"] == "tagebuch" else ""),
            "neue_gruppe": neue_gruppe,
            "html": teil_html,
            "bild": teil_bild,
        })

    eintraege = modell.zeitleiste(werk) if ist_chronik else []
    # Die Vorschau setzt nur die ersten Eintraege - Zeitraum und Jahresachse
    # kommen trotzdem aus der ganzen Zeitleiste.
    alle = werk.get("_zeitleiste_ganz") or eintraege
    achsenwerte = _achsenwerte(alle) if satz.get("zeitachse") else None
    zeitleiste = []
    for nummer, eintrag in enumerate(eintraege, start=1):
        ort = " ".join(x for x in (eintrag["datum"], eintrag["titel"]) if x) or f"Eintrag {nummer}"
        figur = figur_fuer(ort)
        if satz["zeitleiste_stil"] == "kapitel":
            setzen = lambda: initial(auszeichnung.zu_html(eintrag["text"], satz, quelle, figur=figur))  # noqa: E731
        else:
            setzen = lambda: auszeichnung.zu_html(eintrag["text"], satz, quelle, "erster-eintrag", figur=figur)  # noqa: E731
        eintrag_bild, eintrag_html = mit_bild(eintrag, ort, setzen)
        datum = auszeichnung.zeile(eintrag["datum"], satz)
        zusatz = auszeichnung.zeile(eintrag["zusatz"], satz)
        zeitleiste.append({
            "anker": f"eintrag-{nummer}",
            "kennung": eintrag.get("id", ""),
            "datum": datum,
            "titel": auszeichnung.zeile(eintrag["titel"], satz),
            "titel_roh": eintrag["titel"] or eintrag["datum"],
            "zusatz": zusatz,
            "kicker": _kicker(eintrag, datum, zusatz),
            "kategorie": auszeichnung.zeile(_ohne_datum(eintrag["zusatz"], eintrag["datum"]), satz),
            "html": eintrag_html,
            "bild": eintrag_bild,
            "hervorheben": eintrag.get("hervorheben", False),
            "achse": _zeitachse(alle, achsenwerte, nummer - 1, satz["grad"], satzspiegel(satz)["textbreite"] - 8) if achsenwerte else None,
        })

    nachwort, nachwort_titel = mit_kopf(werk["nachwort"], "Nachwort")
    impressum_frei = frei(werk["impressum"], "Impressum")
    impressum = rechte.impressum(werk, vorkommen)
    # Ein kurzer Bildnachweis steht im Impressum, ein langer am Ende des Buches.
    nachweis_am_ende = (modus not in ("web", "epub") and sum(len(g["orte"]) for g in impressum["bildnachweis"]) > 8)

    return {
        "werk": werk,
        "modus": modus,
        "satz": satz,
        "spiegel": satzspiegel(satz),
        "initial": initialmasse(satz),
        "schriften": _schriften(satz),
        "hauptschrift": modell.SCHRIFTEN[satz["schrift"]]["familie"],
        "auszeichnungsschrift": modell.AUSZEICHNUNGSSCHRIFT["familie"],
        # zeile() liefert fertiges, maskiertes HTML.
        "titel": Markup(auszeichnung.zeile(werk["titel"] or "Ohne Titel", satz)),
        "titel_roh": werk["titel"] or "Ohne Titel",
        "untertitel": Markup(auszeichnung.zeile(werk["untertitel"], satz)),
        "autor": Markup(auszeichnung.zeile(werk["autor"], satz)),
        "gattung": Markup(auszeichnung.zeile(werk["gattung"], satz)),
        "widmung": widmung,
        "vorbemerkung": vorbemerkung,
        "vorbemerkung_titel": vorbemerkung_titel,
        "nachwort": nachwort,
        "nachwort_titel": nachwort_titel,
        "impressum": impressum_frei,
        "imp": impressum,
        "nachweis_am_ende": nachweis_am_ende,
        "impressum_abstand": _impressum_abstand(impressum, impressum_frei, satz, nachweis_am_ende),
        "titelbild": titelbild,
        "teile": teile,
        "zeitleiste": zeitleiste,
        "datumsspalte": _datumsspalte(eintraege, satz, satzspiegel(satz)["textbreite"]),
        "spanne": _spanne(alle) if ist_chronik else "",
        "mehrteilig": werk["typ"] in ("band", "tagebuch") or len(teile) > 1 or (ist_chronik and satz["zeitleiste_stil"] == "kapitel"),
        "ist_chronologie": ist_chronik,
        "typ": werk["typ"],
        "typname": modell.TYPEN[werk["typ"]],
        "ki_text_name": modell.KI_TEXT.get((werk.get("ki") or {}).get("text"), ""),
        # Druckfarben: im Druck-PDF CMYK bzw. nur Schwarz, sonst unveraendert.
        "farbe": farben(werk, modus),
        "pdfx": modus == "druck",
        "farbprofil": druck.farbprofil_css() if modus == "druck" else "",
        "marken_platz": druck.MARKEN_PLATZ,
    }


def html(werk: dict, modus: str = "druck") -> str:
    daten = aufbereiten(werk, modus)
    if modus == "web":
        for schrift in daten["schriften"]:
            if schrift["familie"] == daten["hauptschrift"]:
                schrift["daten_uri"] = _daten_uri(schrift["datei"])
    vorlage = "web.html.j2" if modus in ("web", "epub") else "druck.html.j2"
    return _umgebung.get_template(vorlage).render(**daten)


# Hoechstens zwei Satzauftraege zugleich, gleich von wo (Vorschau, Export,
# Pruefung, ein zweites Geraet im Heimnetz): Jeder braucht viel Speicher und Rechenzeit.
SATZ_PLAETZE = threading.BoundedSemaphore(2)


# ------------------------------------------------- Nachsetzen
#
# Zwei Regeln des Buchsatzes kann WeasyPrint nicht von sich aus einhalten.
# Druckreif setzt deshalb einmal, misst nach und setzt - nur wo noetig - ein
# zweites oder drittes Mal. Passt schon alles, bleibt es bei einem Satzlauf.
#
# 1. Kapitelanfang mit Bild: Kopf (Zeitachse, Zwischenzeile, Titel) und ein
#    Bild darunter muessen samt einigen Textzeilen auf die erste Seite des
#    Kapitels passen. Ein hohes Hochformat tat das nicht immer: Dann blieb
#    der Kopf allein am Seitenende, Titel und Bild rutschten auf die naechste
#    Seite. Das Bild wird auf genau den Platz begrenzt, der bleibt.
# 2. Hoechstens drei Trennstriche untereinander: Eine laengere "Trennleiter"
#    am rechten Rand stoert das Satzbild. Das Wort am Ende der vierten Zeile
#    verliert seine Trennstellen und rueckt ganz in die naechste Zeile.

KOPFBILD_ZEILEN = 4          # so viele Textzeilen stehen mindestens unter dem Bild
KOPFBILD_MINDESTENS_MM = 25  # kleiner wird ein Bild am Kapitelanfang nie
TRENNUNGEN_HINTEREINANDER = 3
NACHSETZEN = 4               # hoechstens so viele weitere Satzlaeufe
_PX_MM = 25.4 / 96
_WEICH = "\xad"


def _klassen(box) -> list[str]:
    element = getattr(box, "element", None)
    return (element.get("class") or "").split() if element is not None else []


def _kopfbilder_einpassen(dokument, satz: dict) -> int:
    """Begrenzt Bilder an Kapitelanfaengen, die nicht passen. Liefert die Anzahl."""

    from weasyprint.formatting_structure import boxes

    zeile = round(satz["grad"] * satz["durchschuss"], 2) / 0.75   # in px

    def rand(box, seite):          # Aussenabstand laut Stil, auch wo er am Seitenkopf entfaellt
        wert = box.style[f"margin_{seite}"]
        return wert.value if getattr(wert, "unit", "") == "px" else 0

    kapitel: dict[str, dict] = {}
    for nummer, seite in enumerate(dokument.pages):
        seitenbox = seite._page_box
        unten = seitenbox.content_box_y() + seitenbox.height
        for box in seitenbox.descendants():
            if (not isinstance(box, boxes.BlockBox) or box.element_tag != "section"
                    or "kapitel" not in _klassen(box)):
                continue
            # Der Abschnitt beginnt dort, wo sein Kopf stehen soll: Der obere
            # Abstand des Kopfes reicht durch den leeren Seitenanker hindurch.
            eintrag = kapitel.setdefault(box.element.get("id") or "",
                                         {"start": (nummer, box.border_box_y(), unten), "koepfe": [], "seiten": set()})
            eintrag["seiten"].add(nummer)
            for kind in box.children:
                klassen = _klassen(kind)
                if "kapitel-kopf" in klassen:
                    eintrag["koepfe"].append((nummer, kind))
                elif "kopfbild" in klassen and "figur" not in eintrag:
                    eintrag["figur"] = kind
    angepasst = 0
    for eintrag in kapitel.values():
        if not eintrag["koepfe"] or "figur" not in eintrag or len(eintrag["seiten"]) == 1:
            continue        # ohne Kopfbild, oder das ganze Kapitel steht auf einer Seite
        figur = eintrag["figur"]
        bild = next((b for b in figur.descendants()
                     if isinstance(b, (boxes.InlineReplacedBox, boxes.BlockReplacedBox))), None)
        if bild is None:
            continue
        start_seite, start_oben, unten = eintrag["start"]
        erste_seite, kopf = eintrag["koepfe"][0]
        # Rutschte der Kopf mit dem Bild auf die Folgeseite, gilt trotzdem die
        # Seite, auf der das Kapitel beginnt.
        kopf_oben = kopf.border_box_y() if erste_seite == start_seite else start_oben
        kopf_unten = kopf_oben + sum(k.border_height() for _, k in eintrag["koepfe"])
        rest = figur.border_height() - bild.height          # Bildunterschrift, Zeilenrest
        frei = (unten - kopf_unten - max(rand(kopf, "bottom"), rand(figur, "top")) - rest
                - rand(figur, "bottom") - KOPFBILD_ZEILEN * zeile - 1 / _PX_MM)
        if bild.height > frei + 0.5:
            hoehe = round(max(frei * _PX_MM, KOPFBILD_MINDESTENS_MM), 1)
            bild.element.set("style", f"max-height: {hoehe}mm")
            angepasst += 1
    return angepasst


EINTRAGSBILD_LUECKE = 0.25   # ab diesem Anteil leerer Seite wird ein Eintragsbild verkleinert
EINTRAGSBILD_ZEILEN = 2      # so viele Textzeilen stehen danach noch auf der Seite


def _eintragsbilder_einpassen(dokument, satz: dict) -> int:
    """Fortlaufende Zeitleiste: Passt ein Bild nach der Ueberschrift eines
    Eintrags nicht mehr auf die Seite, rutscht der ganze Eintragskopf mit und
    hinterlaesst eine grosse Luecke. Dann wird das Bild so weit verkleinert,
    dass Kopf, Bild und zwei Zeilen auf die Seite davor passen - wenn es dabei
    nicht kleiner als 25 mm und nicht kleiner als gut ein Drittel wird."""

    from weasyprint.formatting_structure import boxes

    zeile = round(satz["grad"] * satz["durchschuss"], 2) / 0.75   # in px

    def rand(box, seite):
        wert = box.style[f"margin_{seite}"]
        return wert.value if getattr(wert, "unit", "") == "px" else 0

    ende: dict[int, tuple] = {}       # Seite -> (Unterkante des Inhalts, Unterkante des Satzspiegels, Hoehe)
    erste: dict[int, tuple] = {}      # Eintrag -> (Seite, erstes Stueck)
    for nummer, seite in enumerate(dokument.pages):
        seitenbox = seite._page_box
        for box in seitenbox.descendants():
            if not (isinstance(box, boxes.BlockBox) and box.element_tag == "section"
                    and "zeitleiste" in _klassen(box) and box.children):
                continue
            letzte = box.children[-1]
            ende[nummer] = (letzte.position_y + letzte.margin_height(),
                            seitenbox.content_box_y() + seitenbox.height, seitenbox.height)
            for kind in box.children:
                if kind.element_tag == "article" and id(kind.element) not in erste:
                    erste[id(kind.element)] = (nummer, kind)
    angepasst = 0
    for nummer, eintrag in erste.values():
        if nummer - 1 not in ende or nummer not in ende:
            continue
        if eintrag.position_y > ende[nummer][1] - ende[nummer][2] + 1:
            continue                          # beginnt nicht oben auf der Seite: nichts gerutscht
        koerper = next((k for k in eintrag.children if "eintrag-koerper" in _klassen(k)), None)
        figur = next((k for k in (koerper.children if koerper else []) if "bild" in _klassen(k)
                      and "lage-unten" not in _klassen(k) and k.style["float"] == "none"), None)
        if figur is None or "lage-ganzseitig" in _klassen(figur):
            continue
        bild = next((b for b in figur.descendants()
                     if isinstance(b, (boxes.InlineReplacedBox, boxes.BlockReplacedBox))), None)
        if bild is None:
            continue
        inhalt_unten, unten, hoehe = ende[nummer - 1]
        frei = unten - inhalt_unten
        if frei < EINTRAGSBILD_LUECKE * hoehe:
            continue
        vorne = eintrag.children[0]
        kopf = figur.position_y - eintrag.position_y + rand(vorne, "top")   # am Seitenkopf entfiel der Abstand
        rest = figur.border_height() - bild.height
        platz = (frei - kopf - rand(figur, "top") - rest - rand(figur, "bottom")
                 - EINTRAGSBILD_ZEILEN * zeile - 1 / _PX_MM)
        if platz < bild.height and platz >= max(KOPFBILD_MINDESTENS_MM / _PX_MM, 0.35 * bild.height):
            bild.element.set("style", f"max-height: {round(platz * _PX_MM, 1)}mm")
            angepasst += 1
    return angepasst


def _eintragskoepfe_halten(dokument) -> int:
    """Steht der Kopf eines Eintrags (Zusatz, Titel) als letzte Zeile auf der
    Seite - etwa weil das Bild daneben nicht mehr passte -, beginnt der Eintrag
    auf der naechsten Seite."""

    from weasyprint.formatting_structure import boxes

    kopf = {"eintrag-titel", "eintrag-kategorie", "eintrag-datum"}
    angepasst = 0
    for seite in dokument.pages[:-1]:
        unterste = None
        for wurzel in seite._page_box.children:
            if isinstance(wurzel, boxes.MarginBox):
                continue
            stapel = [(wurzel, None)]
            while stapel:
                box, artikel = stapel.pop()
                if isinstance(box, boxes.BlockBox) and box.element_tag == "article":
                    artikel = box
                if isinstance(box, boxes.LineBox) and box.element is not None:
                    unten = box.position_y + box.height
                    if unterste is None or unten > unterste[0] + 0.5:
                        unterste = (unten, box, artikel)
                if isinstance(box, boxes.ParentBox):
                    stapel.extend((kind, artikel) for kind in box.children)
        if unterste is None or unterste[2] is None:
            continue
        _, zeile, artikel = unterste
        element = artikel.element
        if (kopf & set(_klassen(zeile)) and artikel.position_y > seite._page_box.content_box_y() + 1
                and "break-before" not in (element.get("style") or "")):
            element.set("style", ((element.get("style") or "") + "; break-before: page").lstrip("; "))
            angepasst += 1
    return angepasst


ENDBILD_MINDESTENS = 0.5     # so weit darf ein Bild am Ende eines Abschnitts schrumpfen


def _endbilder_einpassen(dokument) -> int:
    """Ein Bild unter dem Text, das nicht mehr auf die Seite passt, stuende allein
    auf der naechsten und liesse eine Luecke zurueck. Reicht der Platz fuer das
    Bild in etwas kleinerer Groesse, bleibt es auf der Seite."""

    from weasyprint.formatting_structure import boxes

    def rand(box, seite):
        wert = box.style[f"margin_{seite}"]
        return wert.value if getattr(wert, "unit", "") == "px" else 0

    angepasst = 0
    vorher = None                                  # (Unterkante des Inhalts, des Satzspiegels, Hoehe)
    for seite in dokument.pages:
        seitenbox = seite._page_box
        oben = seitenbox.content_box_y()
        inhalt = [b for k in seitenbox.children if not isinstance(k, boxes.MarginBox) for b in k.descendants()]
        gesehen = set()
        for figur in inhalt:
            # Nur die aeussere Box der Abbildung (innere, namenlose Boxen tragen dasselbe Element)
            if id(getattr(figur, "element", None)) in gesehen:
                continue
            gesehen.add(id(getattr(figur, "element", None)))
            if not (isinstance(figur, boxes.BlockBox) and "lage-unten" in _klassen(figur)
                    and figur.style["float"] == "none" and figur.position_y <= oben + 1 and vorher):
                continue
            bild = next((b for b in figur.descendants()
                         if isinstance(b, (boxes.InlineReplacedBox, boxes.BlockReplacedBox))), None)
            if bild is None or "max-height" in (bild.element.get("style") or ""):
                continue
            inhalt_unten, unten, hoehe = vorher
            if unten - inhalt_unten < EINTRAGSBILD_LUECKE * hoehe:
                continue
            # Was mit dem Bild endet (Eintrag, Abschnitt), bringt seinen unteren
            # Innenabstand mit: Auch der muss auf die Seite davor passen.
            figur_unten = figur.position_y + figur.margin_height()
            ende = max([figur_unten] + [b.position_y + b.margin_height() for b in inhalt
                        if isinstance(b, boxes.BlockBox) and b is not figur
                        and b.position_y <= figur.position_y
                        and 0 <= b.position_y + b.margin_height() - figur_unten < 3 * figur.style["font_size"]
                        and any(k is figur for k in b.descendants())])
            noetig = ende - figur.position_y + rand(figur, "top") - bild.height
            platz = unten - inhalt_unten - noetig - 1 / _PX_MM
            if bild.height > platz >= max(KOPFBILD_MINDESTENS_MM / _PX_MM, ENDBILD_MINDESTENS * bild.height):
                bild.element.set("style", f"max-height: {round(platz * _PX_MM, 1)}mm")
                angepasst += 1
        sichtbar = [b.position_y + b.height for b in inhalt
                    if isinstance(b, (boxes.LineBox, boxes.InlineReplacedBox, boxes.BlockReplacedBox))]
        vorher = (max(sichtbar), oben + seitenbox.height, seitenbox.height) if sichtbar else None
    return angepasst


def _textknoten(element):
    """Die Textstuecke eines Absatzes in Lesereihenfolge (auch in <em> usw.)."""
    yield element, "text"
    for kind in element:
        yield from _textknoten(kind)
        yield kind, "tail"


def _wort_ohne_trennung(absatz, wortanfang: str, vorher: int, hoechstens: int) -> bool:
    """Nimmt die weichen Trennstriche aus einem Wort eines Absatzes.

    ``wortanfang`` ist der Teil vor dem Zeilenende (mit seinen weichen
    Trennstrichen), ``vorher`` wie oft er im Absatz schon zuvor vorkam.
    Ein Wort mit mehr als ``hoechstens`` Zeichen bleibt, wie es ist: Ohne
    Trennstellen passte es in keine Zeile mehr.
    """

    for besitzer, feld in _textknoten(absatz):
        text = getattr(besitzer, feld) or ""
        stelle = text.find(wortanfang)
        while stelle >= 0:
            if vorher == 0:
                ende = stelle + len(wortanfang)
                while ende < len(text) and not text[ende].isspace():
                    ende += 1
                wort = text[stelle:ende].replace(_WEICH, "")
                if len(wort) > hoechstens:
                    return False
                setattr(besitzer, feld, text[:stelle] + wort + text[ende:])
                return True
            vorher -= 1
            stelle = text.find(wortanfang, stelle + 1)
    return False


def _trennleitern_kuerzen(dokument) -> int:
    """Hoechstens drei Trennstriche untereinander. Liefert die Zahl der Eingriffe."""

    from weasyprint.formatting_structure import boxes

    eingriffe = 0
    folge, absatz, gesehen, erledigt = 0, None, "", None
    for seite in dokument.pages:
        for zeile in seite._page_box.descendants():
            if not isinstance(zeile, boxes.LineBox) or zeile.element is erledigt:
                continue
            if zeile.element is not None and zeile.element.get("data-kp"):
                continue        # der Absatz-Setzer laesst hoechstens drei Trennungen untereinander zu
            texte = [b for b in zeile.descendants() if isinstance(b, boxes.TextBox)]
            if not texte:
                continue
            if zeile.element is not absatz:
                folge, absatz, gesehen = 0, zeile.element, ""
            strich = texte[-1].style["hyphenate_character"]
            zeilentext = "".join(b.text for b in texte)
            getrennt = zeilentext.endswith(_WEICH + strich)
            if getrennt:
                zeilentext = zeilentext[:-len(strich)]
            gesehen += zeilentext
            if not getrennt:
                folge = 0
                continue
            folge += 1
            if folge > TRENNUNGEN_HINTEREINANDER and zeilentext.split():
                wortanfang = zeilentext.split()[-1]
                # Wie viele Zeichen in eine Zeile passen, geschaetzt an dieser
                # Zeile; mit Luft, damit das ganze Wort sicher Platz findet.
                sichtbar = len(zeilentext.replace(_WEICH, "")) or 1
                hoechstens = int(0.8 * sichtbar)
                if _wort_ohne_trennung(absatz, wortanfang, gesehen.count(wortanfang) - 1, hoechstens):
                    eingriffe += 1
                    # Neuer Text, neuer Zeilenfall: der Zeilenausgleich beginnt
                    # dort von vorn, sobald der neue Satz vorliegt - eine Stufe
                    # aus dem Gedaechtnis wurde schon fuer genau diesen Text
                    # gefunden und wird nur bestaetigt.
                    if absatz.get("data-zl-alt") is None:
                        _ausgleich_vergessen(absatz)
                    absatz.set("data-zl-neu", "1")
                    # Der Rest des Absatzes ordnet sich im naechsten Satzlauf neu.
                    folge, absatz, erledigt = 0, None, absatz
    return eingriffe


# Zeilenausgleich: Der Zeilenfall von WeasyPrint ist "gierig" - er fuellt
# Zeile fuer Zeile und kann nicht vorausschauen. Passt die erste Silbe der
# naechsten Zeile knapp nicht mehr, bleibt eine Blocksatzzeile mit grossen
# Wortluecken stehen. Im Buchsatz gleicht man das im Absatz aus: etwas
# engere Wortabstaende, notfalls eine Spur Laufweite (InDesign erlaubt
# dafuer standardmaessig Wortabstaende ab 80 %). Druckreif probiert diese
# Stufen der Reihe nach am betroffenen Absatz und behaelt die erste, mit
# der keine Zeile mehr locker ist und der Absatz nicht laenger wird.
LOCKER = 0.5          # Wortluecke ueber der normalen um mehr als 1/2 Geviert
AUSGLEICH = (
    "word-spacing:-0.04em",
    "word-spacing:-0.04em;letter-spacing:-0.01em",
    "letter-spacing:0.01em",
)


def _absatzzeilen(dokument) -> dict:
    """Je Absatz im Blocksatz: Zeilenzahl und die lockerste Zeile (in Geviert)."""

    from weasyprint.formatting_structure import boxes

    absaetze: dict = {}
    for seite in dokument.pages:
        for zeile in seite._page_box.descendants():
            if not isinstance(zeile, boxes.LineBox) or zeile.element is None or zeile.element.tag != "p":
                continue
            texte = [b for b in zeile.descendants() if isinstance(b, boxes.TextBox)]
            if not texte:
                continue
            eintrag = absaetze.setdefault(zeile.element, [0, 0.0])
            eintrag[0] += 1
            luecke = max(getattr(b, "justification_spacing", 0) or 0 for b in texte)
            if luecke:
                eintrag[1] = max(eintrag[1], luecke / texte[0].style["font_size"])
    return absaetze


def _zeilen_ausgleichen(dokument, neue_versuche: bool = True) -> int:
    """Beseitigt sehr lockere Blocksatzzeilen. Liefert die Zahl der Eingriffe.

    Am Absatz stehen dafuer: die Zeilenzahl ohne Ausgleich (data-zl-n),
    die gerade gesetzte Stufe (data-zl-i), die beste bisher (data-zl-best,
    "Stufe:Wert", -1 = ohne Ausgleich) und data-zl-fertig. Eine Stufe aus
    dem Gedaechtnis (data-zl-alt) wird nur bestaetigt oder verworfen.
    """

    eingriffe = 0
    for absatz, (zeilen, locker) in _absatzzeilen(dokument).items():
        if absatz.attrib.pop("data-zl-neu", None) or absatz.get("data-zl-fertig"):
            continue
        alt = absatz.attrib.pop("data-zl-alt", None)
        if alt is not None:
            # Gemerkt ist die Stufe und ob sie ganz half ("+") oder nur das
            # Beste war, was ging ("-"): dann bleibt es dabei.
            if locker <= LOCKER or alt.endswith("-"):
                absatz.set("data-zl-fertig", "1")
            else:
                # Hier traegt die gemerkte Stufe nicht mehr (andere Umgebung):
                # neu beginnen, sobald der Satz ohne sie vorliegt.
                _ausgleich_vergessen(absatz)
                absatz.set("data-zl-neu", "1")
                eingriffe += 1
            continue
        stufe = absatz.get("data-zl-i")
        if stufe is None:
            if locker <= LOCKER or not neue_versuche:
                continue
            absatz.set("data-zl-n", str(zeilen))
            absatz.set("data-zl-best", f"-1:{locker:.3f}")
            stufe = -1
        else:
            stufe = int(stufe)
            if zeilen <= int(absatz.get("data-zl-n")):
                if locker <= LOCKER:
                    _ausgleich_fertig(absatz, stufe, True)       # behalten
                    continue
                if locker < float(absatz.get("data-zl-best").split(":")[1]):
                    absatz.set("data-zl-best", f"{stufe}:{locker:.3f}")
        weiter = stufe + 1
        if weiter >= len(AUSGLEICH) or not neue_versuche:
            # Keine Stufe half ganz: die beste behalten (oder keine).
            beste = int(absatz.get("data-zl-best").split(":")[0])
            _ausgleich_fertig(absatz, beste, False)
            if beste != stufe:
                _ausgleich_setzen(absatz, beste)
                eingriffe += 1
            continue
        absatz.set("data-zl-i", str(weiter))
        _ausgleich_setzen(absatz, weiter)
        eingriffe += 1
    return eingriffe


def _ausgleich_vergessen(absatz) -> None:
    if absatz.get("data-zl-stil") is not None:
        _ausgleich_setzen(absatz, -1)
    for name in ("data-zl-i", "data-zl-n", "data-zl-best", "data-zl-fertig", "data-zl-stil", "data-zl-alt"):
        absatz.attrib.pop(name, None)


def _ausgleich_setzen(absatz, stufe: int) -> None:
    if absatz.get("data-zl-stil") is None:
        absatz.set("data-zl-stil", absatz.get("style") or "")
    stil = ";".join(x for x in (absatz.get("data-zl-stil"), AUSGLEICH[stufe] if stufe >= 0 else "") if x)
    if stil:
        absatz.set("style", stil)
    elif "style" in absatz.attrib:
        del absatz.attrib["style"]


# Gedaechtnis fuer den Zeilenausgleich: Die Vorschau setzt dasselbe Werk beim
# Schreiben immer wieder. Fuer einen unveraenderten Absatz in derselben
# Umgebung und Gestaltung steht die passende Stufe dann schon im ersten
# Satzlauf; probiert wird nur, wo sich etwas geaendert hat. Bestaetigt wird
# jede gemerkte Stufe trotzdem am fertigen Satz.
_GEDAECHTNIS: "OrderedDict[str, tuple[int, bool]]" = OrderedDict()
_GEDAECHTNIS_GROESSE = 20_000
_GEDAECHTNIS_SPERRE = threading.Lock()


def _inhalt(element) -> str:
    teile = [element.tag, repr(sorted(element.attrib.items())), element.text or ""]
    for kind in element:
        teile += [_inhalt(kind), kind.tail or ""]
    return "\x1f".join(teile)


def _ausgleich_vorbereiten(wurzel, signatur: str) -> None:
    """Gibt jedem Absatz seinen Schluessel (Gestaltung, Umgebung, Inhalt) und
    setzt, was das Gedaechtnis schon weiss."""

    def gehen(element, pfad):
        for kind in element:
            if not isinstance(kind.tag, str):
                continue
            if kind.tag == "p":
                schluessel = hashlib.sha1("\x1e".join((signatur, pfad, _inhalt(kind))).encode()).hexdigest()
                kind.set("data-zl-key", schluessel)
                with _GEDAECHTNIS_SPERRE:
                    gemerkt = _GEDAECHTNIS.get(schluessel)
                    if gemerkt is not None:
                        _GEDAECHTNIS.move_to_end(schluessel)
                if gemerkt is not None:
                    stufe, ganz = gemerkt
                    kind.set("data-zl-alt", f"{stufe}{'+' if ganz else '-'}")
                    if stufe >= 0:
                        _ausgleich_setzen(kind, stufe)
            else:
                gehen(kind, f"{pfad}/{kind.tag}.{kind.get('class') or ''}")

    gehen(wurzel, "")


def _ausgleich_fertig(absatz, stufe: int, ganz: bool) -> None:
    absatz.set("data-zl-fertig", "1")
    schluessel = absatz.get("data-zl-key")
    if schluessel:
        with _GEDAECHTNIS_SPERRE:
            _GEDAECHTNIS[schluessel] = (stufe, ganz)
            _GEDAECHTNIS.move_to_end(schluessel)
            while len(_GEDAECHTNIS) > _GEDAECHTNIS_GROESSE:
                _GEDAECHTNIS.popitem(last=False)


AUSGANGSZEILEN = 5   # weniger Zeilen auf der letzten Seite eines Kapitels wirken verloren


def ausgangsseiten(dokument) -> list[dict]:
    """Kapitel, deren letzte Seite nur ein paar Zeilen traegt.

    Eine solche Ausgangsseite ist im Buchsatz unschoen, laesst sich aber nur
    im Text beheben - die Druckpruefung weist darauf hin.
    """

    from weasyprint.formatting_structure import boxes

    kapitel: dict[str, dict] = {}
    for nummer, seite in enumerate(dokument.pages, start=1):
        for box in seite._page_box.descendants():
            if (not isinstance(box, boxes.BlockBox) or box.element_tag != "section"
                    or "kapitel" not in _klassen(box) or not box.element.get("data-kennung")):
                continue
            eintrag = kapitel.setdefault(box.element.get("data-kennung"), {"seiten": {}})
            zeilen = sum(1 for b in box.descendants() if isinstance(b, boxes.LineBox)
                         and b.element is not None and b.element.tag == "p")
            bild = any(isinstance(b, (boxes.InlineReplacedBox, boxes.BlockReplacedBox)) for b in box.descendants())
            eintrag["seiten"][nummer] = (zeilen, bild)
    befunde = []
    for kennung, eintrag in kapitel.items():
        if len(eintrag["seiten"]) < 2:
            continue
        letzte = max(eintrag["seiten"])
        zeilen, bild = eintrag["seiten"][letzte]
        if 0 < zeilen < AUSGANGSZEILEN and not bild:
            befunde.append({"kennung": kennung, "seite": letzte, "zeilen": zeilen})
    return befunde


def _setzen(werk: dict, modus: str, **optionen):
    """Setzt das Werk und haelt die Regeln oben ein."""

    from weasyprint import HTML  # spaet laden: braucht Pango

    umbruch.mindestbreite_berichtigen()
    quelle = HTML(string=html(werk, modus), base_url=str(WURZEL))
    ausgleichen = werk["satz"].get("blocksatz", True)
    absatzsatz = umbruch.Absatzsatz(quelle.etree_element, LOCKER) if ausgleichen else None
    if ausgleichen:
        _ausgleich_vorbereiten(quelle.etree_element, f"{modus}|{json.dumps(werk['satz'], sort_keys=True)}")
        absatzsatz.vorbereiten()
    dokument = quelle.render(**optionen)
    for runde in range(NACHSETZEN):
        geaendert = 0
        if absatzsatz:
            # Erst bestaetigen, was gesetzt ist; neue Umbrueche nur im ersten
            # Durchgang, damit jeder noch am Satz geprueft wird.
            geaendert += absatzsatz.pruefen(dokument)
            if runde == 0:
                geaendert += absatzsatz.planen(dokument)
        geaendert += _kopfbilder_einpassen(dokument, werk["satz"]) + _trennleitern_kuerzen(dokument)
        if ausgleichen:
            # In der letzten Runde nichts Neues mehr anfangen, was danach
            # niemand mehr pruefen koennte.
            geaendert += _zeilen_ausgleichen(dokument, neue_versuche=runde < NACHSETZEN - 1)
        if werk["typ"] == "chronik" and werk["satz"]["zeitleiste_stil"] != "kapitel":
            geaendert += _eintragsbilder_einpassen(dokument, werk["satz"]) + _eintragskoepfe_halten(dokument)
        geaendert += _endbilder_einpassen(dokument)
        if not geaendert:
            break
        # Die Eingriffe stehen im geparsten Dokument selbst; der naechste
        # Satzlauf liest es neu.
        dokument = quelle.render(**optionen)
    else:
        # Ein zerrissener Kapitelanfang wiegt schwerer als eine Trennleiter:
        # notfalls noch Laeufe nur fuer die Kopfbilder.
        for _ in range(2):
            if not _kopfbilder_einpassen(dokument, werk["satz"]):
                break
            dokument = quelle.render(**optionen)
    if absatzsatz:
        # Jeder gesetzte Absatz muss im fertigen Satz stimmen - sonst gierig.
        for _ in range(2):
            if not absatzsatz.pruefen(dokument):
                break
            dokument = quelle.render(**optionen)
        else:
            if absatzsatz.pruefen(dokument):
                absatzsatz.alle_zuruecksetzen()
                dokument = quelle.render(**optionen)
    return dokument


def pdf(werk: dict, modus: str = "druck") -> bytes:
    return _als_pdf(werk, modus)[0]


def vorschau(werk: dict) -> tuple[bytes, int]:
    """Das Vorschau-PDF und die Seite, auf der das erste Kapitel (der erste Eintrag) beginnt."""

    daten, dokument = _als_pdf(werk, "vorschau")
    seite = next((nummer for nummer, blatt in enumerate(dokument.pages, 1)
                  if any(anker.startswith(("teil-", "eintrag-")) for anker in blatt.anchors)), 1)
    return daten, seite


def _als_pdf(werk: dict, modus: str):
    puffer = io.BytesIO()
    optionen = {"custom_metadata": True}
    schreiben = {}
    if modus == "vorschau":
        # Die Vorschau entsteht beim Tippen immer wieder neu: Bilder in
        # Bildschirmaufloesung statt der Druckdaten. Druck und Digital-PDF
        # behalten die Originale.
        optionen.update(dpi=150, jpeg_quality=85)
    elif modus == "druck":
        # Das Druck-PDF ist ein PDF/X: CMYK bzw. Graustufen nach FOGRA39,
        # Endformat und Beschnitt in jeder Seite, keine Links.
        einstellung = druck.einstellungen(werk)
        schreiben = {"pdf_variant": einstellung["pdfx"],
                     "finisher": druck.pdfx_abschluss(einstellung["innen_beschnitt"], einstellung["schnittmarken"])}
    with SATZ_PLAETZE:
        dokument = _setzen(werk, modus, **optionen)
        if modus == "druck":
            druck.seiten_merken(werk, len(dokument.pages))
        dokument.write_pdf(puffer, **optionen, **schreiben)
    return puffer.getvalue(), dokument


def seiten(werk: dict, modus: str = "druck"):
    """Setzt das Werk und liefert das WeasyPrint-Dokument (fuer die
    Pruefung: Seitenzahl, Seiten mit sehr wenig Text)."""

    with SATZ_PLAETZE:
        return _setzen(werk, modus)

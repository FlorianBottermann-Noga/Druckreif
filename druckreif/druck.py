"""Druckvorstufe: Druckdienste, Druckfarben, PDF/X und der Umschlag.

Ein Buch geht als zwei Dateien in den Druck: der Innenteil und der
Umschlag. Beide liefert Druckreif als PDF/X - die Norm, die Druckereien und
Druckdienste erwarten:

* alle Farben in CMYK oder Graustufen, umgerechnet mit dem Profil
  FOGRA39 (Offsetdruck, entspricht „ISO Coated v2“, 300 % Farbauftrag),
  das als Ausgabebedingung in der Datei steht;
* Text in reinem Schwarz (nur K), Grautoene nur aus Schwarz;
* keine Transparenz, alle Schriften eingebettet, keine Links;
* Endformat (TrimBox) und Beschnitt (BleedBox) in jeder Seite.

Was die einzelnen Druckdienste verlangen (Beschnitt, Papierstaerken fuer
die Rueckenbreite, wer den Strichcode setzt, freizuhaltende Flaechen),
steht in DIENSTE. Quellen: die Druckdaten-Hinweise von BoD, Amazon KDP,
tolino media und epubli (Stand 2026). Weichen die Werte im
Umschlagrechner eines Dienstes ab, gelten dessen Werte: Rueckenbreite und
Beschnitt lassen sich im Werk ueberschreiben.
"""

from __future__ import annotations

import functools
import hashlib
import io
import json
import os
import re
import threading
from collections import OrderedDict
from pathlib import Path

from markupsafe import Markup

from . import modell, speicher

WURZEL = Path(__file__).resolve().parent.parent
FARBPROFIL = WURZEL / "statisch" / "farbprofile" / "FOGRA39L_coated.icc"

# ------------------------------------------------------------ Druckdienste
#
# Masse in Millimetern. "papier": Staerke je Seite (nicht je Blatt).

_HARDCOVER = {"einschlag": 15.0, "falz": 8.0, "kante": 3.0, "ruecken_zuschlag": 6.0}

DIENSTE = {
    "allgemein": {
        "name": "Eigene Druckerei",
        "kurz": "Werte nach eigener Absprache – Beschnitt und Schnittmarken stellst du selbst ein.",
        "innen_beschnitt": None,      # None: Einstellung im Werk
        "schnittmarken": None,
        "umschlag_beschnitt": 3.0,
        "pdfx": "pdf/x-3",
        "papier": {"weiss": 0.050, "creme": 0.0575, "farbe": 0.050},
        "ruecken_zuschlag": 0.0,
        "ruecken_text_ab": 0,
        "barcode": "eigen",
        "barcode_feld": None,
        "barcode_abstand": 6.0,
        "sicher": 5.0,
        "datenfeld": None,
        "seiten_min": 4,
        "seiten_max": None,
        "seiten_teiler": 2,
        "hardcover": _HARDCOVER,
    },
    "bod": {
        "name": "BoD – Books on Demand",
        "kurz": "Strichcode setzt BoD selbst; die Fläche unten rechts bleibt frei.",
        "innen_beschnitt": 0.0,
        "schnittmarken": False,
        "umschlag_beschnitt": 5.0,
        "pdfx": "pdf/x-3",
        "papier": {"weiss": 0.0575, "creme": 0.0675, "farbe": 0.0575},
        "ruecken_zuschlag": 0.6,
        "ruecken_text_ab": 80,
        "barcode": "dienst",
        "barcode_feld": (40.0, 30.0),
        "barcode_abstand": 6.0,
        "sicher": 5.0,
        "datenfeld": None,
        "seiten_min": 24,
        "seiten_max": None,
        "seiten_teiler": 4,
        "hardcover": {"einschlag": 15.0, "falz": 10.0, "kante": 3.0, "ruecken_zuschlag": 6.0},
    },
    "kdp": {
        "name": "Amazon KDP",
        "kurz": "Strichcode setzt Amazon selbst; beim Hochladen des Innenteils „ohne Beschnitt“ wählen.",
        "innen_beschnitt": 0.0,
        "schnittmarken": False,
        "umschlag_beschnitt": 3.2,
        "pdfx": "pdf/x-1a",
        "papier": {"weiss": 0.0572, "creme": 0.0635, "farbe": 0.0596},
        "ruecken_zuschlag": 0.0,
        "ruecken_text_ab": 80,
        "barcode": "dienst",
        "barcode_feld": (50.8, 30.5),
        "barcode_abstand": 6.4,
        "sicher": 3.2,
        "datenfeld": None,
        "seiten_min": 24,
        "seiten_max": 828,
        "seiten_teiler": 2,
        "hardcover": {"einschlag": 15.0, "falz": 10.0, "kante": 3.2, "ruecken_zuschlag": 4.8,
                      "seiten_min": 75, "seiten_max": 550},
    },
    "tolino": {
        "name": "tolino media",
        "kurz": "Unten links druckt tolino ein Datenfeld – die Fläche bleibt frei.",
        "innen_beschnitt": 3.0,
        "schnittmarken": False,
        "umschlag_beschnitt": 3.0,
        "pdfx": "pdf/x-3",
        "papier": {"weiss": 0.050, "creme": 0.0575, "farbe": 0.050},
        "ruecken_zuschlag": 0.0,
        "ruecken_text_ab": 0,
        "barcode": "eigen",
        "barcode_feld": None,
        "barcode_abstand": 15.0,
        "sicher": 5.0,
        "datenfeld": (55.0, 15.0),
        "seiten_min": 24,
        "seiten_max": None,
        "seiten_teiler": 2,
        "hardcover": {"einschlag": 17.0, "falz": 8.0, "kante": 3.0, "ruecken_zuschlag": 6.0},
    },
    "epubli": {
        "name": "epubli",
        "kurz": "Maße mit dem Umschlagrechner von epubli vergleichen.",
        "innen_beschnitt": 3.0,
        "schnittmarken": False,
        "umschlag_beschnitt": 3.0,
        "pdfx": "pdf/x-3",
        "papier": {"weiss": 0.050, "creme": 0.0575, "farbe": 0.050},
        "ruecken_zuschlag": 0.0,
        "ruecken_text_ab": 0,
        "barcode": "eigen",
        "barcode_feld": None,
        "barcode_abstand": 6.0,
        "sicher": 5.0,
        "datenfeld": None,
        "seiten_min": 24,
        "seiten_max": None,
        "seiten_teiler": 2,
        "hardcover": _HARDCOVER,
    },
}

RUECKEN_SCHRIFT_MIN_PT = 7.0     # kleiner wird keine Schrift auf dem Umschlag
RUECKEN_RAND = 1.6               # mm Abstand der Rueckenschrift von den Falzen
EAN_MODUL = 0.33 * 0.85          # mm: Strichcode in 85 % der Nenngroesse


def einstellungen(werk: dict) -> dict:
    """Was fuer den Druck dieses Werks gilt: die Wahl im Werk, ergaenzt um
    die Vorgaben des Druckdienstes."""

    d = werk["druck"]
    dienst = DIENSTE[d["dienst"]]
    satz = werk["satz"]
    hardcover = d["bindung"] == "hardcover"
    hc = dienst["hardcover"]
    innen_beschnitt = satz["anschnitt"] if dienst["innen_beschnitt"] is None else dienst["innen_beschnitt"]
    marken = satz["schnittmarken"] if dienst["schnittmarken"] is None else dienst["schnittmarken"]
    barcode = d["barcode"] if d["barcode"] != "auto" else dienst["barcode"]
    papier = "farbe" if d["innen"] == "farbig" and d["dienst"] == "kdp" else d["papier"]
    return {
        "dienst": d["dienst"],
        "dienst_name": dienst["name"],
        "hardcover": hardcover,
        "farbig": d["innen"] == "farbig",
        "innen_beschnitt": float(innen_beschnitt),
        "schnittmarken": bool(marken),
        "umschlag_beschnitt": d["beschnitt_mm"] or (hc["einschlag"] if hardcover else dienst["umschlag_beschnitt"]),
        "pdfx": dienst["pdfx"],
        "staerke": dienst["papier"][papier],
        "ruecken_zuschlag": hc["ruecken_zuschlag"] if hardcover else dienst["ruecken_zuschlag"],
        "ruecken_text_ab": dienst["ruecken_text_ab"],
        "barcode": barcode,
        "barcode_feld": dienst["barcode_feld"],
        "barcode_abstand": dienst["barcode_abstand"],
        "sicher": dienst["sicher"],
        "datenfeld": dienst["datenfeld"],
        "seiten_min": hc.get("seiten_min", dienst["seiten_min"]) if hardcover else dienst["seiten_min"],
        "seiten_max": hc.get("seiten_max", dienst["seiten_max"]) if hardcover else dienst["seiten_max"],
        "seiten_teiler": dienst["seiten_teiler"],
        "falz": hc["falz"] if hardcover else 0.0,
        "kante": hc["kante"] if hardcover else 0.0,
    }


def ruecken_mm(werk: dict, seiten: int) -> float:
    """Rueckenbreite in mm - eigener Wert aus dem Umschlagrechner oder aus
    Seitenzahl und Papierstaerke."""

    if werk["druck"]["ruecken_mm"]:
        return round(float(werk["druck"]["ruecken_mm"]), 2)
    e = einstellungen(werk)
    teiler = e["seiten_teiler"]
    seiten = seiten + (-seiten) % teiler
    return round(seiten * e["staerke"] + e["ruecken_zuschlag"], 2)


# ------------------------------------------------------------- Druckfarben
#
# Profilgerechte Umrechnung mit LittleCMS (in Pillow enthalten). Grautoene
# werden aus reinem Schwarz gebildet: Die Schwarzkurve des Profils sagt, wie
# hell jeder Schwarzanteil gedruckt erscheint; daraus folgt fuer jede
# Helligkeit der richtige Anteil - mit Tonwertzuwachs und Tiefenkompensation,
# so dass Bilder im Druck weder absaufen noch flau werden.

_TIEF = 216 / 24389


def _y_aus_l(l_stern: float) -> float:
    return ((l_stern + 16) / 116) ** 3 if l_stern > 8 else l_stern / (24389 / 27)


def _l_aus_y(y: float) -> float:
    return 116 * y ** (1 / 3) - 16 if y > _TIEF else (24389 / 27) * y


def _hex_rgb(farbe: str) -> tuple[int, int, int]:
    farbe = farbe.strip().lstrip("#")
    if len(farbe) == 3:
        farbe = "".join(c * 2 for c in farbe)
    return tuple(int(farbe[i:i + 2], 16) for i in (0, 2, 4))


def _lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    """sRGB -> CIE-Lab (D65) - fuer die Frage, ob eine Farbe ein Grau ist."""

    def linear(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (linear(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > _TIEF else (24389 / 27 * t + 16) / 116

    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


_CMS_SPERRE = threading.Lock()


@functools.lru_cache(maxsize=1)
def _profil():
    from PIL import ImageCms
    return ImageCms.getOpenProfile(str(FARBPROFIL))


@functools.lru_cache(maxsize=8)
def _umrechnung(von: str, nach: str, absicht: int):
    """LittleCMS-Umrechnung zwischen sRGB, Lab und dem Druckprofil."""

    from PIL import ImageCms
    profile = {"RGB": ImageCms.createProfile("sRGB"), "LAB": ImageCms.createProfile("LAB"), "CMYK": _profil()}
    return ImageCms.buildTransform(profile[von], profile[nach], von, nach, renderingIntent=absicht,
                                   flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)


@functools.lru_cache(maxsize=1)
def _schwarzkurve() -> tuple[float, ...]:
    """L* jedes reinen Schwarztons K = 0..255 im Druckprofil (faellt monoton)."""

    from PIL import Image, ImageCms
    bild = Image.new("CMYK", (256, 1))
    bild.putdata([(0, 0, 0, k) for k in range(256)])
    with _CMS_SPERRE:
        lab = ImageCms.applyTransform(bild, _umrechnung("CMYK", "LAB", ImageCms.Intent.RELATIVE_COLORIMETRIC))
    werte = [lab.getpixel((k, 0))[0] / 2.55 for k in range(256)]
    # Messrauschen glaetten: die Kurve muss streng fallen.
    for k in range(1, 256):
        werte[k] = min(werte[k], werte[k - 1] - 1e-6)
    return tuple(werte)


def schwarzanteil(l_stern: float) -> float:
    """Anteil Schwarz (0..1), der eine Helligkeit L* (0..100) im Druck ergibt -
    mit Tiefenkompensation: Bildschirmschwarz wird Vollton-Schwarz."""

    kurve = _schwarzkurve()
    y_tief = _y_aus_l(kurve[-1])
    ziel = _l_aus_y(y_tief + (1 - y_tief) * _y_aus_l(max(0.0, min(100.0, l_stern))))
    if ziel >= kurve[0]:
        return 0.0
    if ziel <= kurve[-1]:
        return 1.0
    for k in range(1, 256):
        if kurve[k] <= ziel:
            a, b = kurve[k - 1], kurve[k]
            return (k - 1 + (a - ziel) / (a - b)) / 255
    return 1.0


@functools.lru_cache(maxsize=1)
def _grautabelle() -> tuple[int, ...]:
    """L* (als Byte 0..255) -> Grauwert fuer DeviceGray (255 = Papier)."""

    return tuple(round(255 * (1 - schwarzanteil(v / 2.55))) for v in range(256))


@functools.lru_cache(maxsize=1)
def _grau_aus_grau() -> tuple[int, ...]:
    """Grauwert eines Graustufenbilds (wie sRGB-Grau) -> Grauwert fuer den Druck."""

    tabelle = _grautabelle()
    return tuple(tabelle[min(255, round(_lab((v, v, v))[0] * 2.55))] for v in range(256))


@functools.lru_cache(maxsize=512)
def _cmyk_aus_rgb(rgb: tuple[int, int, int]) -> tuple[float, float, float, float]:
    from PIL import Image, ImageCms
    with _CMS_SPERRE:
        punkt = ImageCms.applyTransform(Image.new("RGB", (1, 1), rgb),
                                        _umrechnung("RGB", "CMYK", ImageCms.Intent.RELATIVE_COLORIMETRIC))
    return tuple(c / 255 for c in punkt.getpixel((0, 0)))


def _zahl(wert: float) -> str:
    text = f"{wert:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def _cmyk_css(c: float, m: float, y: float, k: float) -> str:
    return f"device-cmyk({_zahl(c)} {_zahl(m)} {_zahl(y)} {_zahl(k)})"


class Farben:
    """Uebersetzt die Farben der Vorlagen fuer die jeweilige Ausgabe.

    ``bildschirm``  unveraendert (Bildschirm-PDF, Webseite, E-Book)
    ``probe-sw``    Vorschau eines Schwarz-Weiss-Drucks: jede Farbe als Grau
                    gleicher Helligkeit
    ``druck-sw``    Druck in Schwarz: alles nur aus K, Text 100 % K
    ``druck-farbig`` Vierfarbdruck: Text 100 % K, Grautoene nur aus K,
                    Buntfarben profilgerecht in CMYK
    """

    def __init__(self, art: str = "bildschirm"):
        self.art = art
        self.druck = art.startswith("druck")

    def __call__(self, farbe: str, rolle: str = "") -> str:
        if self.art == "bildschirm":
            return farbe
        try:
            rgb = (255, 255, 255) if farbe.strip().lower() == "white" else _hex_rgb(farbe)
        except (ValueError, IndexError):
            return farbe
        l_stern, a, b = _lab(rgb)
        if self.art == "probe-sw":
            if rolle == "text" and l_stern < 35:
                return "#000000"
            # Grau gleicher Helligkeit (sRGB)
            y = _y_aus_l(l_stern)
            v = 12.92 * y if y <= 0.0031308 else 1.055 * y ** (1 / 2.4) - 0.055
            wert = max(0, min(255, round(v * 255)))
            return f"#{wert:02x}{wert:02x}{wert:02x}"
        if (rolle == "text" and l_stern < 35) or l_stern < 12:
            return _cmyk_css(0, 0, 0, 1)
        if rgb == (255, 255, 255):
            return _cmyk_css(0, 0, 0, 0)
        grau = (a * a + b * b) ** 0.5 < 6
        if self.art == "druck-sw" or grau:
            return _cmyk_css(0, 0, 0, round(schwarzanteil(l_stern), 4))
        return _cmyk_css(*(round(x, 4) for x in _cmyk_aus_rgb(rgb)))


def farbprofil_css() -> Markup:
    """Bindet das Druckprofil ein: Ausgabebedingung des PDF/X."""

    return Markup('@color-profile device-cmyk { src: url("%s"); components: c, m, y, k; }' % FARBPROFIL.as_uri())


# ---------------------------------------------------------- Druckbilder
#
# Fuer den Druck wird jedes Bild einmal umgerechnet und im Zwischenspeicher
# abgelegt: Graustufen fuer den Schwarz-Weiss-Druck, CMYK fuer Farbdruck und
# Umschlag. Transparenz kommt auf Papierweiss, gedrehte Fotos werden
# aufgerichtet; Pixelmasse bleiben gleich, der Satz also auch.

DRUCKBILD_STAND = 1            # erhoehen, wenn sich die Umrechnung aendert
ZWISCHENSPEICHER_HOECHSTENS = 3 * 1024 ** 3
_BILD_SPERREN: dict[str, threading.Lock] = {}
_BILD_SPERREN_SPERRE = threading.Lock()


def _zwischenspeicher() -> Path:
    ordner = speicher.datenordner() / ".zwischenspeicher" / "druckbilder"
    ordner.mkdir(parents=True, exist_ok=True)
    return ordner


def _aufraeumen(ordner: Path) -> None:
    dateien = sorted((p for p in ordner.iterdir() if p.is_file()), key=lambda p: p.stat().st_mtime, reverse=True)
    summe = 0
    for datei in dateien:
        summe += datei.stat().st_size
        if summe > ZWISCHENSPEICHER_HOECHSTENS:
            try:
                datei.unlink()
            except OSError:
                pass


def bild_fuer_druck(pfad: Path, ziel: str) -> Path:
    """ziel: ``grau`` oder ``cmyk``. Liefert die umgerechnete Datei."""

    stat = pfad.stat()
    schluessel = hashlib.sha1(f"{DRUCKBILD_STAND}|{pfad.resolve()}|{stat.st_mtime_ns}|{stat.st_size}|{ziel}"
                              .encode("utf-8")).hexdigest()
    ordner = _zwischenspeicher()
    with _BILD_SPERREN_SPERRE:
        sperre = _BILD_SPERREN.setdefault(schluessel, threading.Lock())
    with sperre:
        for endung in (".jpg", ".png"):
            fertig = ordner / f"{schluessel}{endung}"
            if fertig.is_file():
                try:
                    os.utime(fertig)
                except OSError:
                    pass
                return fertig
        daten, endung = _umrechnen(pfad, ziel)
        fertig = ordner / f"{schluessel}{endung}"
        zwischen = fertig.with_suffix(endung + ".teil")
        zwischen.write_bytes(daten)
        os.replace(zwischen, fertig)
    with _BILD_SPERREN_SPERRE:
        _BILD_SPERREN.pop(schluessel, None)
    _aufraeumen(ordner)
    return fertig


def _umrechnen(pfad: Path, ziel: str) -> tuple[bytes, str]:
    from PIL import Image, ImageCms, ImageOps

    with Image.open(pfad) as roh:
        roh.load()
        format_ = roh.format
        profil = roh.info.get("icc_profile")
        bild = ImageOps.exif_transpose(roh)
    if bild.mode in ("RGBA", "LA", "PA") or (bild.mode == "P" and "transparency" in bild.info):
        bild = bild.convert("RGBA")
        grund = Image.new("RGBA", bild.size, (255, 255, 255, 255))
        grund.alpha_composite(bild)
        bild = grund.convert("RGB")
    elif bild.mode not in ("RGB", "L", "CMYK"):
        bild = bild.convert("L" if bild.mode in ("1", "I", "I;16", "F") else "RGB")

    quelle = None
    if profil:
        try:
            quelle = ImageCms.ImageCmsProfile(io.BytesIO(profil))
        except Exception:  # noqa: BLE001 - kaputtes Profil: wie ohne Profil
            quelle = None

    def mit(von_profil, von, nach, absicht):
        """Mit dem eingebetteten Profil des Bildes, sonst mit sRGB bzw. dem Druckprofil."""
        with _CMS_SPERRE:
            if von_profil is not None:
                try:
                    ziel_profil = {"CMYK": _profil(), "LAB": ImageCms.createProfile("LAB")}[nach]
                    umrechnung = ImageCms.buildTransform(von_profil, ziel_profil, von, nach, renderingIntent=absicht,
                                                         flags=ImageCms.Flags.BLACKPOINTCOMPENSATION)
                    return ImageCms.applyTransform(bild, umrechnung)
                except Exception:  # noqa: BLE001 - Profil passt nicht zum Bild
                    pass
            return ImageCms.applyTransform(bild, _umrechnung(von, nach, absicht))

    wahrnehmung = ImageCms.Intent.PERCEPTUAL
    relativ = ImageCms.Intent.RELATIVE_COLORIMETRIC
    if bild.mode == "L":
        ergebnis = bild.point(list(_grau_aus_grau()))
    elif ziel == "cmyk" and bild.mode == "CMYK":
        ergebnis = mit(quelle, "CMYK", "CMYK", relativ) if quelle else bild
    elif ziel == "cmyk":
        ergebnis = mit(quelle, "RGB", "CMYK", wahrnehmung)
    else:
        ergebnis = mit(quelle, bild.mode, "LAB", relativ).getchannel(0).point(list(_grautabelle()))
    puffer = io.BytesIO()
    if ergebnis.mode == "CMYK" or format_ in ("JPEG", "MPO", "WEBP"):
        ergebnis.save(puffer, "JPEG", quality=95, subsampling=0)
        return puffer.getvalue(), ".jpg"
    ergebnis.save(puffer, "PNG")
    return puffer.getvalue(), ".png"


# ------------------------------------------------------------------ PDF/X

AUSGABEBEDINGUNG = {
    "OutputConditionIdentifier": "FOGRA39",
    "OutputCondition": "Offsetdruck nach ISO 12647-2:2004/Amd 1, gestrichenes Papier (FOGRA39L)",
    "RegistryName": "http://www.color.org",
    "Info": "Coated FOGRA39 (ISO 12647-2:2004)",
}


MARKEN_PLATZ = 6.0       # mm ausserhalb des Beschnitts fuer die Schnittmarken
_MARKE_LAENGE = 5.0      # mm
_MARKE_ABSTAND = 3.0     # mm vom Endformat, mindestens


def _schnittmarken(x0: float, y0: float, x1: float, y1: float, beschnitt: float) -> bytes:
    """Schnittmarken in Passerfarbe (100 % aller vier Farben), 0,25 pt stark,
    ausserhalb des Beschnitts. Endformat in pt im PDF-Grundkoordinatensystem
    (y nach oben), Beschnitt in mm."""

    pt = 72 / 25.4
    a = max(beschnitt, _MARKE_ABSTAND) * pt
    lang = _MARKE_LAENGE * pt
    striche = []
    for x, rx in ((x0, -1), (x1, 1)):
        for y, ry in ((y0, -1), (y1, 1)):
            striche.append(f"{x + rx * a:.3f} {y:.3f} m {x + rx * (a + lang):.3f} {y:.3f} l")
            striche.append(f"{x:.3f} {y + ry * a:.3f} m {x:.3f} {y + ry * (a + lang):.3f} l")
    return ("q 1 1 1 1 K 0.25 w 0 J [] 0 d " + " ".join(striche) + " S Q").encode("ascii")


def pdfx_abschluss(beschnitt_mm: float, marken: bool = False):
    """Letzter Schliff an der PDF-Datei vor dem Schreiben (WeasyPrint-finisher):
    Ausgabebedingung benennen, Beschnittrahmen auf den ganzen Beschnitt, keine
    Links im Druckbereich, keine ungenutzten Farbraeume - und auf Wunsch
    Schnittmarken ausserhalb des Beschnitts."""

    import pydyf

    rand = beschnitt_mm * 72 / 25.4

    def abschluss(dokument, pdf):  # noqa: ARG001 - Signatur von WeasyPrint
        absichten = pdf.catalog.get("OutputIntents")
        if absichten:
            absicht = absichten[0]
            for schluessel, wert in AUSGABEBEDINGUNG.items():
                absicht[schluessel] = pydyf.String(wert)
        for objekt in list(pdf.objects):
            if not isinstance(objekt, pydyf.Dictionary) or objekt.get("Type") != "/Page":
                continue
            objekt.pop("Annots", None)
            medien, schnitt = objekt["MediaBox"], objekt["TrimBox"]
            objekt["BleedBox"] = pydyf.Array([
                max(medien[0], schnitt[0] - rand), max(medien[1], schnitt[1] - rand),
                min(medien[2], schnitt[2] + rand), min(medien[3], schnitt[3] + rand)])
            if marken:
                inhalt = pdf.objects[int(bytes(objekt["Contents"]).split()[0])]
                inhalt.stream.insert(0, _schnittmarken(*schnitt, beschnitt_mm))
        teile = []
        for objekt in pdf.objects:
            if isinstance(objekt, pydyf.Stream):
                for teil in getattr(objekt, "stream", None) or []:
                    teile.append(teil if isinstance(teil, bytes) else str(teil).encode("latin-1", "replace"))
        inhalt = b"\n".join(teile)
        for objekt in pdf.objects:
            raeume = objekt.get("ColorSpace") if isinstance(objekt, pydyf.Dictionary) else None
            if isinstance(raeume, pydyf.Dictionary):
                for name in list(raeume):
                    if f"/{name} ".encode() not in inhalt and f"/{name}\n".encode() not in inhalt:
                        del raeume[name]
                if not raeume:
                    del objekt["ColorSpace"]

    return abschluss


# --------------------------------------------------------------- Seitenzahl
#
# Fuer die Rueckenbreite braucht der Umschlag die Seitenzahl des Innenteils.
# Das Buch zu setzen dauert; gemerkt wird sie, solange sich nichts aendert,
# was den Innenteil betrifft.

_SEITEN: OrderedDict[str, int] = OrderedDict()
_SEITEN_SPERRE = threading.Lock()
_NUR_UMSCHLAG = {"druck", "klappentext", "geaendert", "fassung"}


def _innenteil_schluessel(werk: dict) -> str:
    teil = {k: v for k, v in werk.items() if k not in _NUR_UMSCHLAG}
    teil["_bilder"] = [(name, speicher.bildpfad(werk["id"], name).stat().st_mtime_ns)
                       for name in speicher.bilder(werk["id"])] if werk.get("id") else []
    return hashlib.sha1(json.dumps(teil, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def seiten_merken(werk: dict, seiten: int) -> None:
    with _SEITEN_SPERRE:
        _SEITEN[_innenteil_schluessel(werk)] = seiten
        while len(_SEITEN) > 200:
            _SEITEN.popitem(last=False)


def seitenzahl(werk: dict) -> int:
    schluessel = _innenteil_schluessel(werk)
    with _SEITEN_SPERRE:
        if schluessel in _SEITEN:
            return _SEITEN[schluessel]
    from . import satz
    seiten = len(satz.seiten(werk, "druck").pages)
    seiten_merken(werk, seiten)
    return seiten


# ------------------------------------------------------------- Strichcode

_EAN_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
_EAN_G = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
_EAN_R = ["1110010", "1100110", "1101100", "1000010", "1011100", "1001110", "1010000", "1000100", "1001000", "1110100"]
_EAN_PARITAET = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def isbn13(isbn: str) -> str | None:
    """Die ISBN als 13 Ziffern mit gueltiger Pruefziffer, sonst None.
    Eine ISBN-10 wird zur ISBN-13 (978 …)."""

    roh = re.sub(r"[^0-9Xx]", "", isbn or "").upper()
    if len(roh) == 10:
        if not roh[:9].isdigit():
            return None
        summe = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(roh))
        if summe % 11:
            return None
        roh = "978" + roh[:9]
        roh += str((10 - sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(roh)) % 10) % 10)
    if len(roh) != 13 or not roh.isdigit() or not roh.startswith(("978", "979")):
        return None
    pruef = (10 - sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(roh[:12])) % 10) % 10
    return roh if pruef == int(roh[12]) else None


def isbn_mit_strichen(isbn: str, eingabe: str) -> str:
    """Die ISBN zum Lesen - mit den Bindestrichen der Eingabe, wenn sie passen."""

    if re.sub(r"[^0-9]", "", eingabe or "") == isbn and "-" in (eingabe or ""):
        return re.sub(r"\s+", "", eingabe).replace("ISBN", "").strip(":")
    return isbn


def ean13_module(ziffern: str) -> str:
    """Die 95 Module eines EAN-13 als Folge von 1 (Strich) und 0 (Luecke)."""

    paritaet = _EAN_PARITAET[int(ziffern[0])]
    links = "".join((_EAN_L if p == "L" else _EAN_G)[int(z)] for p, z in zip(paritaet, ziffern[1:7]))
    rechts = "".join(_EAN_R[int(z)] for z in ziffern[7:13])
    return "101" + links + "01010" + rechts + "101"


def strichcode_html(ziffern: str, farben: Farben) -> tuple[Markup, float, float]:
    """EAN-13 in Massen nach GS1 (85 %): Striche als Vektorgrafik in 100 %
    Schwarz auf Weiss, Ruhezonen links 11 und rechts 7 Module, die Ziffern
    darunter als Text. Liefert HTML, Breite und Hoehe in mm."""

    module = ean13_module(ziffern)
    x = EAN_MODUL
    hoehe = 22.85 * 0.85                  # Strichhoehe der Nenngroesse, verkleinert
    begrenzer = 5 * x                      # Randzeichen reichen tiefer
    breite = (11 + 95 + 7) * x
    gesamt = hoehe + begrenzer + 0.9
    schwarz = farben("#000000", "text")
    lang = set(range(0, 3)) | set(range(45, 50)) | set(range(92, 95))
    striche = []
    i = 0
    while i < 95:
        if module[i] == "1":
            j = i
            while j < 95 and module[j] == "1":
                j += 1
            tief = any(k in lang for k in range(i, j))
            striche.append(f'<rect x="{(11 + i) * x:.4f}" y="0" width="{(j - i) * x:.4f}" '
                           f'height="{hoehe + (begrenzer if tief else 0):.4f}" fill="{schwarz}"/>')
            i = j
        else:
            i += 1
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite:.4f}mm" height="{hoehe + begrenzer:.4f}mm" '
           f'viewBox="0 0 {breite:.4f} {hoehe + begrenzer:.4f}">{"".join(striche)}</svg>')
    # Ziffern: die erste in der linken Ruhezone, dann je sechs unter den Haelften
    stellen = [(ziffern[0], 0, 10 * x)]
    stellen += [(z, (11 + 3 + 7 * n) * x, 7 * x) for n, z in enumerate(ziffern[1:7])]
    stellen += [(z, (11 + 50 + 7 * n) * x, 7 * x) for n, z in enumerate(ziffern[7:13])]
    zahlen = "".join(f'<span style="left: {links:.3f}mm; width: {b:.3f}mm">{z}</span>' for z, links, b in stellen)
    html = (f'<div class="ean" style="width: {breite:.3f}mm; height: {gesamt:.3f}mm">{svg}'
            f'<div class="ean-ziffern" style="top: {hoehe + 0.15:.3f}mm">{zahlen}</div></div>')
    return Markup(html), breite, gesamt


# ----------------------------------------------------------------- Umschlag

def masse(werk: dict, seiten: int) -> dict:
    """Alle Masse des Umschlags in mm. Koordinaten: links oben im Endformat,
    der Beschnitt (beim Hardcover: der Einschlag) liegt aussen herum."""

    e = einstellungen(werk)
    fmt = modell.FORMATE[werk["satz"]["format"]]
    b, h = fmt["breite"], fmt["hoehe"]
    ruecken = ruecken_mm(werk, seiten)
    if e["hardcover"]:
        deckel_b, deckel_h = b + e["kante"], h + 2 * e["kante"]
        falz = e["falz"]
    else:
        deckel_b, deckel_h, falz = b, h, 0.0
    breite = 2 * deckel_b + 2 * falz + ruecken
    u4 = {"x": 0.0, "b": deckel_b}
    ruecken_x = deckel_b + falz
    u1 = {"x": ruecken_x + ruecken + falz, "b": deckel_b}
    return {
        "breite": round(breite, 2),
        "hoehe": round(deckel_h, 2),
        "beschnitt": float(e["umschlag_beschnitt"]),
        "ruecken": ruecken,
        "ruecken_x": round(ruecken_x, 2),
        "falz": falz,
        "u4": u4,
        "u1": u1,
        "sicher": e["sicher"],
        "gesamt_b": round(breite + 2 * e["umschlag_beschnitt"], 2),
        "gesamt_h": round(deckel_h + 2 * e["umschlag_beschnitt"], 2),
        "seiten": seiten,
        "hardcover": e["hardcover"],
    }


def _ruecken_schrift(werk: dict, m: dict) -> float:
    """Schriftgroesse der Rueckenschrift in pt - 0, wenn keine Platz hat."""

    e = einstellungen(werk)
    if m["seiten"] < e["ruecken_text_ab"]:
        return 0.0
    pt = (m["ruecken"] - 2 * RUECKEN_RAND) / 0.78 / 0.3528
    pt = min(pt, 12.0)
    return round(pt, 2) if pt >= RUECKEN_SCHRIFT_MIN_PT else 0.0


def _titelgroesse(titel: str, massstab: float) -> float:
    """Titelgroesse in pt: gross bei kurzen Titeln, kleiner bei langen; das
    laengste Wort muss in die Zeile passen (Titel werden nicht getrennt)."""

    zeichen = max(len(titel.strip()), 1)
    laengstes = max((len(w) for w in titel.split()), default=1)
    groesse = 30.0
    if zeichen > 16:
        groesse *= max(0.58, (16 / zeichen) ** 0.42)
    # Satzbreite der Vorderseite bei 120 mm: 76 %; ein Zeichen ~0,52 em.
    groesse = min(groesse, 120 * 0.76 / (0.52 * laengstes * 0.3528))
    return round(max(14.0, groesse) * massstab ** 0.85, 2)


def _absaetze(text: str) -> list[str]:
    return [" ".join(a.split()) for a in re.split(r"\n\s*\n", (text or "").strip()) if a.strip()]


def daten(werk: dict, seiten: int, hilfslinien: bool = False) -> dict:
    """Alles, was die Vorlage umschlag.html.j2 braucht."""

    from . import auszeichnung, satz as satzmodul

    e = einstellungen(werk)
    m = masse(werk, seiten)
    s = werk["satz"]
    d = werk["druck"]
    stil = d["umschlag_stil"]
    farben = Farben("bildschirm" if hilfslinien else "druck-farbig")
    akzent = s["akzentfarbe"]
    titelbild = None
    if werk.get("titelbild") and werk["titelbild"].get("datei"):
        try:
            pfad = speicher.bildpfad(werk["id"], werk["titelbild"]["datei"])
            titelbild = (pfad if hilfslinien else bild_fuer_druck(pfad, "cmyk")).as_uri()
        except speicher.NichtGefunden:
            titelbild = None
    if stil == "bild" and not titelbild:
        stil = "typografisch"
    grund = akzent if stil == "farbe" else "#ffffff"
    tinte = satzmodul.lesbar("#1f1b17", grund) if stil != "farbe" else (
        "#ffffff" if _lab(_hex_rgb(akzent))[0] < 62 else "#1f1b17")
    leise = "#6b635a" if stil != "farbe" else tinte
    akzent_text = satzmodul.lesbar(akzent, "#ffffff", 3.0) if stil != "farbe" else tinte
    massstab = m["u1"]["b"] / 120
    isbn = isbn13(werk.get("isbn", ""))
    barcode = None
    if e["barcode"] == "eigen" and isbn:
        code, code_b, code_h = strichcode_html(isbn, farben)
        barcode = {"html": code, "isbn": "ISBN " + isbn_mit_strichen(isbn, werk.get("isbn", "")),
                   "b": round(code_b + 2, 2), "h": round(code_h + 3.6 + 2, 2)}
    # Rueckseite: Raender, Strichcodefeld (unten am Ruecken), Fusszeile
    # (Verlag, Preis) unten aussen, darueber der Klappentext.
    rand = max(m["sicher"] + 4, round(m["u4"]["b"] * 0.12, 1))
    feld = (barcode["b"], barcode["h"]) if barcode else (
        e["barcode_feld"] if e["barcode"] == "dienst" and e["barcode_feld"] else None)
    unten = m["hoehe"] - rand
    feld_x = feld_y = None
    if feld:
        abstand = max(e["barcode_abstand"], m["sicher"])
        feld_x = round(m["u4"]["b"] - abstand - feld[0], 2)
        feld_y = round(m["hoehe"] - max(abstand, 19.0 if e["hardcover"] else 0.0) - feld[1], 2)
    preis = (werk["angaben"].get("preis_druck") or "").strip() if d["preis_zeigen"] else ""
    if preis and not re.search(r"€|EUR", preis, re.I):
        preis = f"{preis} €"
    if preis and not re.search(r"\(D\)|\[D\]", preis):
        preis = f"{preis} (D)"
    fuss = bool(werk.get("verlag") or preis)
    fuss_unten = unten
    if e["datenfeld"]:
        fuss_unten = min(fuss_unten, m["hoehe"] - m["sicher"] - e["datenfeld"][1] - 4)
    fuss_y = round(fuss_unten - 4.5, 2) if fuss else None
    text_unten = min(x for x in (unten, fuss_y - 5 if fuss else None, feld_y - 6 if feld else None) if x is not None)
    if feld and fuss and fuss_y + 4.5 > feld_y and feld_x < m["u4"]["b"] - rand - 40:
        # Fusszeile neben dem Strichcode: Text endet ueber beidem
        text_unten = min(text_unten, feld_y - 6)
    ruecken_pt = _ruecken_schrift(werk, m)
    klappentext = _absaetze(werk.get("klappentext", "")) or _absaetze(werk["angaben"].get("kurzbeschreibung", ""))
    vita = _absaetze(werk["angaben"].get("vita", "")) if d["vita_zeigen"] else []
    oben = round(m["u1"]["b"] * 0.15, 1)

    def zeile(text):
        return auszeichnung.zeile(text, s)

    return {
        "werk": werk,
        "m": m,
        "e": e,
        "stil": stil,
        "farbe": farben,
        "grund": grund,
        "tinte": tinte,
        "leise": leise,
        "akzent": akzent_text,
        "pdfx": not hilfslinien,
        "farbprofil": farbprofil_css() if not hilfslinien else "",
        "hilfslinien": hilfslinien,
        "schriften": satzmodul._schriften(s),
        "hauptschrift": modell.SCHRIFTEN[s["schrift"]]["familie"],
        "auszeichnungsschrift": modell.AUSZEICHNUNGSSCHRIFT["familie"],
        "titel": Markup(zeile(werk["titel"] or "Ohne Titel")),
        "titel_roh": werk["titel"] or "Ohne Titel",
        "untertitel": Markup(zeile(werk["untertitel"])),
        "autor": Markup(zeile(werk["autor"])),
        "gattung": Markup(zeile(werk["gattung"])),
        "verlag": Markup(zeile(werk.get("verlag", ""))),
        "titelbild": titelbild,
        "titel_pt": _titelgroesse(werk["titel"] or "Ohne Titel", massstab),
        "massstab": round(massstab ** 0.85, 4),
        "rand": rand,
        "oben": oben,
        "klappentext": [Markup(zeile(a)) for a in klappentext],
        "vita": [Markup(zeile(a)) for a in vita],
        "text_unten": round(text_unten, 2),
        "fuss_y": fuss_y,
        "preis": preis,
        "barcode": barcode,
        "feld": feld,
        "feld_x": feld_x,
        "feld_y": feld_y,
        "ruecken_pt": ruecken_pt,
        "ruecken_dreh": -90 if d["ruecken_richtung"] == "aufwaerts" else 90,
        "datenfeld": e["datenfeld"],
        "marken": e["schnittmarken"] and not hilfslinien and e["dienst"] == "allgemein",
        "marken_platz": MARKEN_PLATZ,
    }


def html(werk: dict, seiten: int | None = None, hilfslinien: bool = False) -> str:
    from . import satz as satzmodul
    seiten = seitenzahl(werk) if seiten is None else seiten
    return satzmodul._umgebung.get_template("umschlag.html.j2").render(**daten(werk, seiten, hilfslinien))


def setzen(werk: dict, seiten: int | None = None, hilfslinien: bool = False):
    from weasyprint import HTML
    from . import satz as satzmodul
    with satzmodul.SATZ_PLAETZE:
        return HTML(string=html(werk, seiten, hilfslinien), base_url=str(WURZEL)).render()


def pdf(werk: dict, seiten: int | None = None, hilfslinien: bool = False) -> bytes:
    """Der Umschlag als PDF/X (oder mit Hilfslinien zur Ansicht)."""

    seiten = seitenzahl(werk) if seiten is None else seiten
    dokument = setzen(werk, seiten, hilfslinien)
    puffer = io.BytesIO()
    if hilfslinien:
        dokument.write_pdf(puffer)
    else:
        e = einstellungen(werk)
        marken = e["schnittmarken"] and e["dienst"] == "allgemein"
        dokument.write_pdf(puffer, pdf_variant=e["pdfx"],
                           finisher=pdfx_abschluss(masse(werk, seiten)["beschnitt"], marken))
    return puffer.getvalue()


def pruefen(werk: dict, seiten: int) -> list[dict]:
    """Befunde zu Druck und Umschlag: {stufe, text, abschnitt}."""

    befunde = []
    e = einstellungen(werk)
    m = masse(werk, seiten)
    d = werk["druck"]
    if seiten < e["seiten_min"]:
        befunde.append({"stufe": "fehler", "abschnitt": "druck",
                        "text": f"{seiten} Seiten – {e['dienst_name']} druckt erst ab "
                                f"{e['seiten_min']} Seiten{' als Hardcover' if e['hardcover'] else ''}."})
    if e["seiten_max"] and seiten > e["seiten_max"]:
        befunde.append({"stufe": "fehler", "abschnitt": "druck",
                        "text": f"{seiten} Seiten – {e['dienst_name']} druckt höchstens "
                                f"{e['seiten_max']} Seiten{' als Hardcover' if e['hardcover'] else ''}."})
    if e["barcode"] == "eigen" and not isbn13(werk.get("isbn", "")):
        befunde.append({"stufe": "warnung" if werk.get("isbn") else "hinweis",
                        "text": "Ohne gültige ISBN steht kein Strichcode auf dem Umschlag."
                        if werk.get("isbn") else "Ohne ISBN steht kein Strichcode auf dem Umschlag."})
    if not (werk.get("klappentext") or "").strip():
        befunde.append({"stufe": "hinweis", "text": "Kein Klappentext – die Rückseite des Umschlags bleibt "
                        + ("bis auf die Kurzbeschreibung leer." if werk["angaben"].get("kurzbeschreibung") else "leer.")})
    # Erst ab einem dicken Buch erwartet man Schrift auf dem Ruecken - darunter kein Hinweis.
    if seiten >= max(e["ruecken_text_ab"], 80) and (werk.get("titel") or werk.get("autor")) and not _ruecken_schrift(werk, m):
        befunde.append({"stufe": "hinweis", "text": f"Ohne Rückenschrift: der Rücken ist mit "
                                                   f"{str(m['ruecken']).replace('.', ',')} mm zu schmal."})
    if d["umschlag_stil"] == "bild" and (werk.get("titelbild") or {}).get("datei"):
        try:
            from . import satz as satzmodul
            pfad = speicher.bildpfad(werk["id"], werk["titelbild"]["datei"])
            bw, bh = satzmodul.bildgroesse(pfad)
            flaeche_b = m["u1"]["b"] + m["beschnitt"]
            flaeche_h = m["hoehe"] + 2 * m["beschnitt"]
            # Das Bild fuellt die Vorderseite (object-fit: cover): die knappere Richtung zaehlt.
            ppi = min(bw / (flaeche_b / 25.4), bh / (flaeche_h * 0.62 / 25.4)) if bw and bh else 0
            if ppi and ppi < 150:
                befunde.append({"stufe": "fehler", "text": f"Das Titelbild ist für die Vorderseite zu klein "
                                                          f"({round(ppi)} dpi, nötig sind 300)."})
            elif ppi and ppi < 250:
                befunde.append({"stufe": "warnung", "text": f"Das Titelbild hat auf der Vorderseite nur "
                                                           f"{round(ppi)} dpi – für den Druck sind 300 besser."})
        except (speicher.NichtGefunden, OSError):
            pass
    try:
        dokument = setzen(werk, seiten)
        if _klappentext_zu_lang(dokument):
            befunde.append({"stufe": "warnung", "text": "Der Klappentext passt nicht ganz auf die Rückseite des "
                                                       "Umschlags – kürze ihn etwas."})
    except Exception:  # noqa: BLE001 - die Pruefung selbst darf nicht scheitern
        pass
    return befunde


def _klappentext_zu_lang(dokument) -> bool:
    """Ragt eine Zeile des Klappentexts ueber sein Feld auf der Rueckseite hinaus?"""

    from weasyprint.formatting_structure import boxes as wboxen

    def nachfahren(box):
        for kind in getattr(box, "children", None) or []:
            kind = getattr(kind, "_box", kind)      # absolut gesetzte Boxen stecken in einem Platzhalter
            yield kind
            yield from nachfahren(kind)

    for seite in dokument.pages:
        for box in nachfahren(seite._page_box):
            if not isinstance(box, wboxen.BlockBox) or "u4-text" not in (box.element.get("class") or "").split():
                continue
            unten = box.content_box_y() + box.height
            return any(isinstance(zeile, wboxen.LineBox) and zeile.position_y + zeile.height > unten + 0.5
                       for zeile in nachfahren(box))
    return False

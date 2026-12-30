"""Word-Dokumente (.docx) lesen.

Eine .docx-Datei ist eine ZIP-Datei mit XML darin (Office Open XML). Dieses
Modul macht daraus eine schlichte Folge von Bloecken - Ueberschrift, Absatz,
Zitat, Bild, Tabelle, Szenenwechsel - samt Bildern und Fussnoten. Was die
Bloecke fuer ein Buch bedeuten (Titel, Kapitel, Werkart), entscheidet
``gliederung.py``.

Gelesen wird, was Word, LibreOffice, Google Docs und Pages schreiben. Dafuer
genuegt die Standardbibliothek; geoeffnet wird nichts als die Datei selbst:
verknuepfte Bilder und Vorlagen aus dem Netz laedt Druckreif nicht.

Bloecke (``art``):

    titel, untertitel    Formatvorlagen „Titel“ und „Untertitel“
    h                    Ueberschrift: stufe (1-9), text, nummer („Kapitel 1“ aus der
                         automatischen Nummerierung), sonst leer
    absatz               text (Druckreif-Auszeichnung), klar (reiner Text), dazu, wie
                         er aussieht: groesse (halbe Punkt), fett, mitte, liste
    zitat, beschriftung  text, klar
    szene, leer, seite   Szenenwechsel, leerer Absatz, Seitenumbruch
    bild                 datei, alt
    tabelle              zeilen: je Zelle eine Liste von Bloecken

Fussnoten stehen im Text als Marke ``NOTE_AUF nummer NOTE_ZU``; ihr Wortlaut
liegt in ``noten``.
"""

from __future__ import annotations

import io
import posixpath
import re
import xml.etree.ElementTree as ET
import zipfile

NOTE_AUF, NOTE_ZU = "\x0e", "\x0f"
FETT_AUF, FETT_ZU, KURSIV_AUF, KURSIV_ZU = "\x03", "\x04", "\x01", "\x02"

XML_HOECHSTENS = 150 * 1024 * 1024      # ausgepackt, je Teil; ein Roman hat wenige MB
BILDER_HOECHSTENS = 1024 * 1024 * 1024  # alle Bilder zusammen
TEILE_HOECHSTENS = 10_000

_UEBERSCHRIFT = re.compile(r"^(?:heading|überschrift|ueberschrift|berschrift)\s*([1-9])$")
_TITEL = {"title", "titel", "buchtitel"}
_UNTERTITEL = {"subtitle", "untertitel"}
_ZITAT = {"quote", "intense quote", "zitat", "intensives zitat", "block text", "blocktext", "quotations", "block quotation"}
_BESCHRIFTUNG = {"caption", "beschriftung", "illustration", "figure", "abbildung", "image caption", "bildunterschrift"}
_VERZEICHNIS = re.compile(r"^(toc|verzeichnis|contents|index heading|table of figures|abbildungsverzeichnis)\b")
_SZENE = re.compile(r"^[\s*∗⁎#~•·◆◇❖❦☙✻✽⁂†‡\-–—_=+]{1,20}$")
# Alternativtexte, die Word selbst erfindet - keine Beschreibung des Autors.
_ALT_AUTOMATISCH = re.compile(r"automatisch generierte beschreibung|description automatically generated|"
                              r"ki-generierte inhalte|ai-generated content", re.I)


class WordFehler(ValueError):
    """Die Datei laesst sich nicht als Word-Dokument lesen (Meldung fuer Menschen)."""


# ------------------------------------------------------------------ XML

class _Bauer(ET.TreeBuilder):
    """Baut den Baum ohne Namensraeume (Word kennt zwei Schreibweisen davon)
    und ohne Dokumenttyp: Word schreibt nie einen, praeparierte Dateien schon."""

    def doctype(self, *_):
        raise WordFehler("Die Datei ist kein gültiges Word-Dokument.")

    def start(self, tag, attrs):
        neu = {}
        for name, wert in attrs.items():
            raum, _, lokal = name.rpartition("}")
            neu["r:" + lokal if "relationships" in raum else lokal] = wert
        return super().start(tag.rpartition("}")[2], neu)

    def end(self, tag):
        return super().end(tag.rpartition("}")[2])


def _xml(roh: bytes):
    try:
        leser = ET.XMLParser(target=_Bauer())
        leser.feed(roh)
        return leser.close()
    except ET.ParseError as fehler:
        raise WordFehler("Das Word-Dokument ist beschädigt.") from fehler


def _wert(element, name: str, attribut: str = "val"):
    """Attribut eines Unterelements: <w:sz w:val="28"/> -> "28"."""
    kind = element.find(name) if element is not None else None
    return None if kind is None else kind.get(attribut, "")


def _schalter(element, name: str) -> bool | None:
    """Ein/aus-Eigenschaft wie <w:b/> oder <w:b w:val="0"/>; None = nicht gesetzt."""
    kind = element.find(name) if element is not None else None
    return None if kind is None else kind.get("val", "1") not in ("0", "false", "off", "none")


def _zahl(wert, sonst=None):
    try:
        return int(float(wert))
    except (TypeError, ValueError):
        return sonst


# ------------------------------------------------------------------ Paket

class _Paket:
    def __init__(self, roh: bytes):
        if roh[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            if "EncryptedPackage".encode("utf-16-le") in roh:
                raise WordFehler("Das Dokument ist mit einem Passwort geschützt. Bitte entferne in Word das Passwort "
                                 "(Datei › Informationen › Dokument schützen) und speichere es neu.")
            raise WordFehler("Das ist das alte Word-Format (.doc). Bitte öffne die Datei in Word oder LibreOffice "
                             "und speichere sie als Word-Dokument (.docx).")
        try:
            self.zip = zipfile.ZipFile(io.BytesIO(roh))
        except (zipfile.BadZipFile, ValueError) as fehler:
            raise WordFehler("Die Datei ist kein Word-Dokument (.docx).") from fehler
        eintraege = self.zip.infolist()
        if len(eintraege) > TEILE_HOECHSTENS:
            raise WordFehler("Das Word-Dokument ist zu groß.")
        self.namen = {e.filename.lower().lstrip("/"): e for e in eintraege}
        self.bilder_menge = 0

    def lies(self, pfad: str, grenze: int = XML_HOECHSTENS) -> bytes | None:
        eintrag = self.namen.get(pfad.lower().lstrip("/"))
        if eintrag is None:
            return None
        try:
            with self.zip.open(eintrag) as datei:
                daten = datei.read(grenze + 1)     # was im Verzeichnis steht, muss nicht stimmen
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, EOFError) as fehler:
            raise WordFehler("Das Word-Dokument ist beschädigt.") from fehler
        except Exception as fehler:  # noqa: BLE001 - zlib.error u. a.
            raise WordFehler("Das Word-Dokument ist beschädigt.") from fehler
        if len(daten) > grenze:
            raise WordFehler("Das Word-Dokument ist zu groß.")
        return daten

    def xml(self, pfad: str):
        roh = self.lies(pfad)
        return None if roh is None else _xml(roh)

    def beziehungen(self, pfad: str) -> dict[str, tuple[str, str, bool]]:
        """Verweise eines Teils: Kennung -> (Art, Ziel, liegt ausserhalb)."""
        ordner, name = posixpath.split(pfad)
        baum = self.xml(posixpath.join(ordner, "_rels", name + ".rels"))
        ergebnis = {}
        for r in ([] if baum is None else baum.iter("Relationship")):
            aussen = r.get("TargetMode") == "External"
            ziel = r.get("Target", "")
            if not aussen:
                ziel = posixpath.normpath(ziel.lstrip("/") if ziel.startswith("/") else posixpath.join(ordner, ziel))
            ergebnis[r.get("Id", "")] = (r.get("Type", "").rpartition("/")[2], ziel, aussen)
        return ergebnis


# ------------------------------------------------------------------ Formatvorlagen

class _Vorlagen:
    """styles.xml: Namen, Vererbung und die Eigenschaften, auf die es hier ankommt."""

    def __init__(self, baum):
        self.alle: dict[str, dict] = {}
        self.standard_absatz = ""
        self.groesse = 20                     # halbe Punkt; ohne Angabe gelten 10 pt
        if baum is None:
            return
        grund = baum.find("docDefaults/rPrDefault/rPr")
        self.groesse = _zahl(_wert(grund, "sz"), 20)
        for s in baum.iter("style"):
            kennung = s.get("styleId", "")
            ppr, rpr = s.find("pPr"), s.find("rPr")
            nummer = ppr.find("numPr") if ppr is not None else None
            self.alle[kennung] = {
                "name": (_wert(s, "name") or "").strip().lower(), "basis": _wert(s, "basedOn"),
                "b": _schalter(rpr, "b"), "i": _schalter(rpr, "i"), "vanish": _schalter(rpr, "vanish"),
                "sz": _zahl(_wert(rpr, "sz")), "outline": _zahl(_wert(ppr, "outlineLvl")), "jc": _wert(ppr, "jc"),
                "num": None if nummer is None else (_wert(nummer, "numId"), _zahl(_wert(nummer, "ilvl"))),
            }
            if s.get("default") in ("1", "true") and s.get("type") == "paragraph":
                self.standard_absatz = kennung

    def kette(self, kennung: str | None):
        gesehen = set()
        while kennung and kennung in self.alle and kennung not in gesehen:
            gesehen.add(kennung)
            yield self.alle[kennung]
            kennung = self.alle[kennung]["basis"]

    def eigenschaft(self, kennung: str | None, name: str):
        return next((s[name] for s in self.kette(kennung) if s[name] is not None), None)

    def namen(self, kennung: str | None) -> list[str]:
        return [s["name"] for s in self.kette(kennung)]


def _stufe(vorlagen: _Vorlagen, kennung: str | None, direkt: int | None) -> int | None:
    """Ueberschriftenebene 1-9 eines Absatzes, sonst None. Es gilt, was dem
    Absatz am naechsten steht: seine eigene Gliederungsebene, dann die Vorlage,
    dann die Vorlage, auf der sie beruht („Kapitelanfang“ auf „Überschrift 1“)."""

    if direkt is not None:
        return direkt + 1 if 0 <= direkt <= 8 else None
    for vorlage in vorlagen.kette(kennung):
        if vorlage["outline"] is not None:
            return vorlage["outline"] + 1 if 0 <= vorlage["outline"] <= 8 else None
        treffer = _UEBERSCHRIFT.match(vorlage["name"])
        if treffer:
            return int(treffer.group(1))
    return None


# ------------------------------------------------------------------ Nummerierung

def _roemisch(n: int) -> str:
    zeichen = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
               (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    ergebnis = ""
    for wert, z in zeichen:
        while 0 < wert <= n:
            ergebnis, n = ergebnis + z, n - wert
    return ergebnis


def _buchstaben(n: int) -> str:
    return chr(96 + (n - 1) % 26 + 1) * ((n - 1) // 26 + 1) if n > 0 else ""


class _Listen:
    """numbering.xml: Aufzaehlungszeichen und laufende Nummern, wie Word sie zeigt."""

    def __init__(self, baum):
        self.ebenen: dict[str, dict[int, tuple]] = {}
        self.zaehler: dict[str, dict[int, int]] = {}
        self.liste_von: dict[str, str] = {}
        self.neu_beginnen: set[tuple[str, int]] = set()
        if baum is None:
            return
        abstrakt = {}
        for a in baum.iter("abstractNum"):
            abstrakt[a.get("abstractNumId")] = {
                _zahl(e.get("ilvl"), 0): (_wert(e, "numFmt") or "decimal", _wert(e, "lvlText") or "",
                                          _zahl(_wert(e, "start"), 1)) for e in a.iter("lvl")}
        for n in baum.iter("num"):
            kennung = n.get("numId")
            grund = _wert(n, "abstractNumId")
            ebenen = dict(abstrakt.get(grund, {}))
            for o in n.iter("lvlOverride"):
                start = _zahl(_wert(o, "startOverride"))
                e = _zahl(o.get("ilvl"), 0)
                if start is not None and e in ebenen:
                    ebenen[e] = (*ebenen[e][:2], start)
                    self.neu_beginnen.add((kennung, e))
            self.ebenen[kennung] = ebenen
            self.liste_von[kennung] = grund            # Listen mit derselben Grundlage zaehlen weiter

    def zeichen(self, kennung: str | None, ebene: int) -> str | None:
        """Zaehlt weiter und liefert die Marke („3.“, „•“) - None, wenn es keine Liste ist."""

        ebenen = self.ebenen.get(kennung or "")
        if not ebenen or ebene not in ebenen:
            return None
        stand = self.zaehler.setdefault(self.liste_von[kennung], {})
        if (kennung, ebene) in self.neu_beginnen:
            self.neu_beginnen.discard((kennung, ebene))
            stand.pop(ebene, None)
        stand[ebene] = stand.get(ebene, ebenen[ebene][2] - 1) + 1
        for tiefer in [e for e in stand if e > ebene]:
            del stand[tiefer]
        art, muster, _ = ebenen[ebene]
        if art == "bullet":
            return "•"
        if art == "none":
            return ""

        def einsetzen(treffer):
            e = int(treffer.group(1)) - 1
            zahl = stand.get(e, ebenen.get(e, ("", "", 1))[2])
            form = ebenen.get(e, (art,))[0]
            return {"lowerLetter": _buchstaben(zahl), "upperLetter": _buchstaben(zahl).upper(),
                    "lowerRoman": _roemisch(zahl).lower(), "upperRoman": _roemisch(zahl)}.get(form, str(zahl))
        return re.sub(r"%([1-9])", einsetzen, muster).strip()


# ------------------------------------------------------------------ Bilder

class _Bilder:
    def __init__(self, paket: _Paket):
        self.paket = paket
        self.dateien: dict[str, bytes] = {}
        self.namen: dict[tuple, str | None] = {}
        self.unlesbar = 0
        self.verknuepft = 0

    def aufnehmen(self, pfad: str, schnitt: tuple = (0, 0, 0, 0), drehung: int = 0) -> str | None:
        """Legt das Bild bereit und liefert seinen Dateinamen. Beschnitten und
        gedreht wird wie in Word: Was dort weggeschnitten ist, soll niemand sehen."""

        schluessel = (pfad, schnitt, drehung)
        if schluessel in self.namen:
            return self.namen[schluessel]
        name = None
        daten = self.paket.lies(pfad, 200 * 1024 * 1024)
        if daten:
            self.paket.bilder_menge += len(daten)
            if self.paket.bilder_menge > BILDER_HOECHSTENS:
                raise WordFehler("Die Bilder im Word-Dokument sind zusammen zu groß.")
            fertig = _bild_aufbereiten(daten, schnitt, drehung)
            if fertig is None:
                self.unlesbar += 1
            elif fertig:
                endung, daten = fertig
                name = f"bild-{len(self.dateien) + 1:02d}.{endung}"
                self.dateien[name] = daten
        else:
            self.unlesbar += 1
        self.namen[schluessel] = name
        return name


_ENDUNG = {"JPEG": "jpg", "MPO": "jpg", "PNG": "png", "GIF": "gif", "TIFF": "tif", "WEBP": "webp"}


def _bild_aufbereiten(daten: bytes, schnitt: tuple, drehung: int) -> tuple[str, bytes] | bool | None:
    """(Endung, Bytes); None = nicht lesbar; False = winziges Zierbild, entfaellt."""

    from PIL import Image

    try:
        with Image.open(io.BytesIO(daten)) as bild:
            art = bild.format
            if art in ("WMF", "EMF"):          # nur unter Windows lesbar, und dort nur grob
                return None
            if bild.width < 16 or bild.height < 16:
                return False
            links, oben, rechts, unten = (min(0.95, max(0.0, s / 100_000)) for s in schnitt)
            schneiden = any(s > 0.002 for s in (links, oben, rechts, unten)) and links + rechts < 0.98 and oben + unten < 0.98
            if art in _ENDUNG and not schneiden and not drehung:
                bild.verify()
                return _ENDUNG[art], daten
            profil = bild.info.get("icc_profile")
            bild.load()
            neu = bild
            if schneiden:
                b, h = bild.size
                neu = neu.crop((round(b * links), round(h * oben), round(b * (1 - rechts)), round(h * (1 - unten))))
            if drehung:
                neu = neu.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                                     270: Image.Transpose.ROTATE_90}[drehung])
            puffer = io.BytesIO()
            if art in ("JPEG", "MPO"):
                neu.save(puffer, "JPEG", quality=95, subsampling=0, icc_profile=profil, dpi=bild.info.get("dpi", (300, 300)))
                return "jpg", puffer.getvalue()
            if neu.mode == "CMYK":
                neu.save(puffer, "TIFF", icc_profile=profil, compression="tiff_lzw")
                return "tif", puffer.getvalue()
            neu.save(puffer, "PNG", icc_profile=profil)
            return "png", puffer.getvalue()
    except Exception:  # noqa: BLE001 - jedes unlesbare Bild wird gemeldet, keines verhindert das Werk
        return None


# ------------------------------------------------------------------ Dokument

class _Leser:
    def __init__(self, paket: _Paket, vorlagen: _Vorlagen, listen: _Listen):
        self.vorlagen, self.listen, self.bilder = vorlagen, listen, _Bilder(paket)
        self.bezuege: dict = {}
        self.bloecke: list[dict] = []
        self.felder: list[dict] = []           # offene Felder (Inhaltsverzeichnis, Seitenzahl, ...)
        self.gezaehlt = {"geaendert": 0, "verzeichnis": 0, "diagramme": 0, "textfelder": 0, "eingebettet": 0}
        self.noten: dict[str, str] = {}
        self.noten_roh: dict[tuple, object] = {}
        self.noten_nummer: dict[tuple, str] = {}
        self.in_note = False

    # ---------------------------------------------------------- Bloecke

    def koerper(self, behaelter) -> None:
        for kind in behaelter:
            tag = kind.tag
            if tag == "p":
                self.absatz(kind)
            elif tag == "tbl":
                self.tabelle(kind)
            elif tag == "sdt":
                # Inhaltssteuerelement. Das Inhaltsverzeichnis setzt Druckreif selbst.
                if "table of contents" in (_wert(kind, "sdtPr/docPartObj/docPartGallery") or "").lower():
                    self.gezaehlt["verzeichnis"] += 1
                    continue
                inhalt = kind.find("sdtContent")
                if inhalt is not None:
                    self.koerper(inhalt)
            elif tag in ("ins", "moveTo", "customXml", "smartTag"):
                self.gezaehlt["geaendert"] += tag in ("ins", "moveTo")
                self.koerper(kind)
            elif tag in ("del", "moveFrom"):
                self.gezaehlt["geaendert"] += 1
            elif tag == "AlternateContent":
                self.koerper(self._fassung(kind))
            elif tag == "altChunk":
                self.gezaehlt["eingebettet"] += 1

    @staticmethod
    def _fassung(element):
        """Word legt manches doppelt ab (neu und fuer alte Fassungen). Eine genuegt."""
        wahl = element.find("Choice")
        ersatz = element.find("Fallback")
        return wahl if wahl is not None else ersatz if ersatz is not None else []

    def tabelle(self, tbl) -> None:
        zeilen = []
        for tr in tbl.iter("tr"):
            zellen = []
            for tc in tr:
                for zelle in ([tc] if tc.tag == "tc" else tc.iter("tc")):
                    vorher, self.bloecke = self.bloecke, []
                    self.koerper([k for k in zelle if k.tag != "tbl"])   # Tabellen in Tabellen kommen mit iter("tr")
                    zellen.append([b for b in self.bloecke if b["art"] not in ("leer", "seite")])
                    self.bloecke = vorher
            zeilen.append(zellen)
        zeilen = [z for z in zeilen if any(z)]
        if not zeilen:
            return
        if max(len(z) for z in zeilen) == 1:   # ein Kasten um normalen Text, keine Tabelle
            for zeile in zeilen:
                self.bloecke += zeile[0]
        else:
            self.bloecke.append({"art": "tabelle", "zeilen": zeilen})

    def absatz(self, p) -> None:
        ppr = p.find("pPr")
        kennung = _wert(ppr, "pStyle") or self.vorlagen.standard_absatz
        namen = self.vorlagen.namen(kennung)
        stufe = _stufe(self.vorlagen, kennung, _zahl(_wert(ppr, "outlineLvl")))
        if stufe:
            self.felder.clear()        # ein Verzeichnisfeld ohne Ende verschluckt nicht den Rest des Buchs
        lauf = _Lauf(self, kennung)
        lauf.gehe(p)
        self.felder[:] = [f for f in self.felder if f["ergebnis"]]

        if any(_VERZEICHNIS.match(n) for n in namen) or lauf.nur_verzeichnis:
            self.gezaehlt["verzeichnis"] += 1
            return
        art = ("titel" if namen and namen[0] in _TITEL else "untertitel" if namen and namen[0] in _UNTERTITEL else
               "h" if stufe else "zitat" if any(n in _ZITAT for n in namen) else
               "beschriftung" if any(n in _BESCHRIFTUNG for n in namen) else "absatz")
        nummer = ppr.find("numPr") if ppr is not None else None
        if nummer is not None:
            liste, ebene = _wert(nummer, "numId"), _zahl(_wert(nummer, "ilvl"), 0)
            if liste is None:                      # nur die Ebene geaendert: die Liste nennt die Vorlage
                liste = (self.vorlagen.eigenschaft(kennung, "num") or (None, 0))[0]
        else:
            liste, ebene = self.vorlagen.eigenschaft(kennung, "num") or (None, 0)
            ebene = ebene if ebene is not None else (stufe or 1) - 1
        klar = lauf.klartext()
        marke = self.listen.zeichen(liste, ebene or 0)

        if art in ("h", "titel", "untertitel"):        # ein Bild in der Ueberschrift gehoert zu diesem Kapitel, nicht zum vorigen
            lauf.bilder_danach, lauf.bilder_davor = lauf.bilder_davor + lauf.bilder_danach, []
        self.bloecke += lauf.bilder_davor
        if art == "h" and not klar.strip() and re.search(r"\w", marke or ""):
            klar = marke.rstrip(".:) ")            # die Ueberschrift besteht nur aus ihrer Nummer („Kapitel 1“)
            lauf.text, marke = [(klar, False, False)], None
        if not klar.strip():
            linie = ppr is not None and ppr.find("pBdr/bottom") is not None and not lauf.bilder_davor and not lauf.bilder_danach
            if lauf.linie or linie:
                self.bloecke.append({"art": "szene"})
            elif lauf.seite:
                self.bloecke.append({"art": "seite"})
            elif not (lauf.bilder_davor or lauf.bilder_danach or lauf.kaesten):
                self.bloecke.append({"art": "leer"})
        elif art in ("absatz", "zitat") and _SZENE.match(klar) and not marke:
            self.bloecke.append({"art": "szene"})
        elif art == "h":
            self.bloecke.append({"art": "h", "stufe": stufe, "text": lauf.reintext(),
                                 "nummer": marke if marke and re.search(r"[^\W\d_]{3,}", marke) else ""})
        elif art in ("titel", "untertitel"):
            self.bloecke.append({"art": art, "text": lauf.reintext()})
        else:
            if lauf.seite_davor:
                self.bloecke.append({"art": "seite"})
            text = lauf.auszeichnung(eigen=art != "absatz")
            if marke:
                text, klar = f"{marke} {text}", f"{marke} {klar}"
            self.bloecke.append({"art": art, "text": text, "klar": klar.strip(), "liste": bool(marke),
                                 "groesse": lauf.groesse(), "fett": lauf.ganz_fett(),
                                 "mitte": (_wert(ppr, "jc") or self.vorlagen.eigenschaft(kennung, "jc")) == "center"})
            if art == "absatz" and ppr is not None and ppr.find("pBdr/bottom") is not None and ppr.find("pBdr/top") is None:
                self.bloecke.append({"art": "szene"})      # Word macht aus „---“ eine Linie unter dem Absatz
        self.bloecke += lauf.bilder_danach
        if lauf.kaesten and not self.in_note:
            self.gezaehlt["textfelder"] += len(lauf.kaesten)
            for kasten in lauf.kaesten:
                self.koerper(kasten)

    # ---------------------------------------------------------- Fussnoten

    def note(self, art: str, kennung: str) -> str:
        """Marke fuer den Text; den Wortlaut liest noten_lesen()."""

        schluessel = (art, kennung)
        if self.in_note or schluessel not in self.noten_roh:
            return ""
        if schluessel not in self.noten_nummer:
            self.noten_nummer[schluessel] = str(len(self.noten_nummer) + 1)
        return f"{NOTE_AUF}{self.noten_nummer[schluessel]}{NOTE_ZU}"

    def noten_lesen(self, bezuege_je_art: dict) -> None:
        self.in_note = True
        for (art, kennung), nummer in self.noten_nummer.items():
            vorher, self.bloecke, self.bezuege = self.bloecke, [], bezuege_je_art.get(art, {})
            self.koerper(self.noten_roh[(art, kennung)])
            text = " ".join(b["text"].replace("\n", " ").strip() for b in self.bloecke if b.get("text"))
            self.noten[nummer] = re.sub(r"\s+", " ", text).strip()
            self.bloecke = vorher


class _Lauf:
    """Ein Absatz: seine Textstuecke mit Auszeichnung, seine Bilder und Textfelder."""

    def __init__(self, leser: _Leser, vorlage: str | None):
        self.leser, self.vorlage = leser, vorlage
        v = leser.vorlagen
        self.grund = {"b": bool(v.eigenschaft(vorlage, "b")), "i": bool(v.eigenschaft(vorlage, "i"))}
        self.grundgroesse = v.eigenschaft(vorlage, "sz") or v.groesse
        self.text: list[tuple[str, bool, bool]] = []       # (Text, fett, kursiv)
        self.groessen: dict[int, int] = {}
        self.bilder_davor: list[dict] = []
        self.bilder_danach: list[dict] = []
        self.kaesten: list = []
        self.linie = self.seite = self.seite_davor = self.verzeichnis = False

    # ---------------------------------------------------------- lesen

    def gehe(self, element) -> None:
        for kind in element:
            tag = kind.tag
            if tag == "r":
                self.stueck(kind)
            elif tag in ("del", "moveFrom"):
                self.leser.gezaehlt["geaendert"] += 1
            elif tag == "sdt":
                inhalt = kind.find("sdtContent")
                if inhalt is not None:
                    self.gehe(inhalt)
            elif tag == "fldSimple":
                if not re.match(r"\s*TOC\b", kind.get("instr", "")):
                    self.gehe(kind)
            elif tag in ("oMath", "oMathPara"):
                formel = "".join(t.text or "" for t in kind.iter("t"))
                self.anfuegen(formel, False, False)
            elif tag == "AlternateContent":
                self.gehe(self.leser._fassung(kind))
            elif tag in ("ins", "moveTo", "hyperlink", "smartTag", "customXml", "dir", "bdo"):
                self.leser.gezaehlt["geaendert"] += tag in ("ins", "moveTo")
                self.gehe(kind)

    def stueck(self, r) -> None:
        rpr = r.find("rPr")
        v = self.leser.vorlagen
        zeichen = _wert(rpr, "rStyle")
        versteckt = _schalter(rpr, "vanish")
        if versteckt if versteckt is not None else (v.eigenschaft(zeichen, "vanish") or v.eigenschaft(self.vorlage, "vanish")):
            return
        # Wie Word: Vorlagen schalten um (kursiv in kursivem Umfeld = gerade), das Zeichen selbst entscheidet.
        fett = _schalter(rpr, "b")
        fett = fett if fett is not None else self.grund["b"] != bool(v.eigenschaft(zeichen, "b"))
        kursiv = _schalter(rpr, "i")
        kursiv = kursiv if kursiv is not None else self.grund["i"] != bool(v.eigenschaft(zeichen, "i"))
        groesse = _zahl(_wert(rpr, "sz")) or v.eigenschaft(zeichen, "sz") or self.grundgroesse
        hoch = _wert(rpr, "vertAlign") == "superscript"
        self._inhalt(r, fett, kursiv, groesse, hoch)

    def _inhalt(self, r, fett, kursiv, groesse, hoch) -> None:
        felder = self.leser.felder
        for kind in r:
            tag = kind.tag
            if tag == "fldChar":
                art = kind.get("fldCharType")
                if art == "begin":
                    felder.append({"befehl": "", "ergebnis": False})
                elif art == "separate" and felder:
                    felder[-1]["ergebnis"] = True
                elif art == "end" and felder:
                    felder.pop()
                continue
            if tag == "instrText":
                if felder:
                    felder[-1]["befehl"] += kind.text or ""
                continue
            if felder and any(re.match(r"\s*TOC\b", f["befehl"]) for f in felder):
                self.verzeichnis = True            # ein Verzeichnis aus Feldern reicht ueber viele Absaetze
                continue
            if felder and not felder[-1]["ergebnis"]:
                continue
            if tag == "t":
                text = kind.text or ""
                if hoch and re.fullmatch(r"\d+", text):
                    text = text.translate(HOCHGESTELLT)
                self.anfuegen(text, fett, kursiv, groesse)
            elif tag in ("tab", "ptab"):
                self.anfuegen("\t", fett, kursiv)
            elif tag in ("br", "cr"):
                if kind.get("type") == "page":
                    self.seite = True
                    self.seite_davor = self.seite_davor or not self.klartext().strip()
                elif kind.get("type") != "column":
                    self.anfuegen("\n", fett, kursiv)
            elif tag == "noBreakHyphen":
                self.anfuegen("-", fett, kursiv)
            elif tag == "sym":
                wert = _zahl_hex(kind.get("char"))
                if wert and wert < 0xF000:
                    self.anfuegen(chr(wert), fett, kursiv)
            elif tag in ("footnoteReference", "endnoteReference"):
                self.anfuegen(self.leser.note(tag[:-9], kind.get("id", "")), False, False)
            elif tag in ("drawing", "pict", "object"):
                self.zeichnung(kind)
            elif tag == "AlternateContent":
                self._inhalt(self.leser._fassung(kind), fett, kursiv, groesse, hoch)

    def anfuegen(self, text: str, fett: bool, kursiv: bool, groesse: int | None = None) -> None:
        # Bindestriche mit Umbruchverbot, weiche Trennstriche, Zeichen aus Symbolschriften: Der Satz braucht sie nicht.
        text = re.sub("[\u00ad\ue000-\uf8ff\ufeff\u200b]", "", text).replace("\u2011", "-").replace("\u2010", "-")
        text = re.sub("[\x00-\x08\x0b\x0c\x10-\x1f]", "", text)
        if not text:
            return
        if groesse:
            self.groessen[groesse] = self.groessen.get(groesse, 0) + len(text.strip())
        if self.text and self.text[-1][1:] == (fett, kursiv):
            text = self.text.pop()[0] + text
        self.text.append((text, fett, kursiv))

    def zeichnung(self, element) -> None:
        im_kasten = set()                          # Bilder im Textfeld kommen mit dessen Absaetzen
        for kasten in element.iter("txbxContent"):
            self.kaesten.append(kasten)
            im_kasten.update(id(k) for k in kasten.iter())
        if any(form.get("hr") in ("t", "true") for form in element.iter("rect")):
            self.linie = True
        elif not self.kaesten and next(element.iter("wsp"), None) is not None:
            mass = next(element.iter("extent"), None)      # eine gezeichnete Linie quer ueber die Seite
            self.linie = mass is not None and _zahl(mass.get("cy"), 10**6) < 40_000 and _zahl(mass.get("cx"), 0) > 1_000_000
        if any(True for _ in element.iter("chart")) or any(True for _ in element.iter("relIds")):
            self.leser.gezaehlt["diagramme"] += 1
        if self.leser.in_note:
            return
        beschreibung = next((d.get("descr") or "" for d in element.iter("docPr")), "")
        funde = []
        for bild in element.iter("pic"):
            blip = next(bild.iter("blip"), None)
            if blip is not None and id(bild) not in im_kasten:
                schnitt = next(bild.iter("srcRect"), None)
                form = next(bild.iter("xfrm"), None)
                eigene = next((d.get("descr") or "" for d in bild.iter("cNvPr")), "")
                funde.append((blip.get("r:embed"), blip.get("r:link"), eigene or beschreibung,
                              tuple(_zahl(schnitt.get(s), 0) if schnitt is not None else 0 for s in "ltrb"),
                              _zahl(form.get("rot"), 0) if form is not None else 0))
        for bild in element.iter("imagedata"):
            if id(bild) in im_kasten:
                continue
            funde.append((bild.get("r:id"), bild.get("r:href"), bild.get("title") or beschreibung, (0, 0, 0, 0), 0))
        for ziel, verweis, alt, schnitt, drehung in funde:
            _, pfad, aussen = self.leser.bezuege.get(ziel or "", ("", "", bool(verweis)))
            if aussen or not pfad:
                self.leser.bilder.verknuepft += 1
                continue
            drehung = round(drehung / 60_000) % 360
            name = self.leser.bilder.aufnehmen(pfad, schnitt, drehung if drehung in (90, 180, 270) else 0)
            if name:
                alt = "" if _ALT_AUTOMATISCH.search(alt) or re.fullmatch(r"\S+\.(?:jpe?g|png|gif|tiff?|webp|bmp|heic)", alt.strip(), re.I) else re.sub(r"\s+", " ", alt).strip()
                ort = self.bilder_danach if self.klartext().strip() else self.bilder_davor
                ort.append({"art": "bild", "datei": name, "alt": alt})

    # ---------------------------------------------------------- auswerten

    @property
    def nur_verzeichnis(self) -> bool:
        return self.verzeichnis and not self.klartext().strip()

    def klartext(self) -> str:
        return re.sub(f"{NOTE_AUF}[^{NOTE_ZU}]*{NOTE_ZU}", "", "".join(t for t, _, _ in self.text))

    def reintext(self) -> str:
        """Ohne Auszeichnung, aber mit Fussnotenmarken (Titel, Ueberschriften)."""
        return _zeilen("".join(t for t, _, _ in self.text))

    def groesse(self) -> int:
        return max(self.groessen, key=self.groessen.get) if self.groessen else self.grundgroesse

    def ganz_fett(self) -> bool:
        return all(fett for t, fett, _ in self.text if t.strip())

    def auszeichnung(self, eigen: bool = False) -> str:
        """Text mit Marken fuer fett und kursiv. ``eigen``: nur, was von der
        Vorlage abweicht - ein Zitat ist schon als Zitat gesetzt."""

        teile = []
        for text, fett, kursiv in self.text:
            if eigen:
                fett, kursiv = fett and not self.grund["b"], kursiv and not self.grund["i"]
            # Leerraum bleibt ausserhalb, und jede Zeile traegt ihre eigenen Marken.
            for stueck in re.split(r"(\s*\n\s*)", text):
                kern = stueck.strip()
                if not kern or not (fett or kursiv):
                    teile.append(stueck)
                    continue
                vorn, hinten = stueck[: len(stueck) - len(stueck.lstrip())], stueck[len(stueck.rstrip()):]
                if kursiv:
                    kern = KURSIV_AUF + kern + KURSIV_ZU
                if fett:
                    kern = FETT_AUF + kern + FETT_ZU
                teile.append(vorn + kern + hinten)
        from .einlesen import _marken_setzen
        return _zeilen(_marken_setzen("".join(teile)))


HOCHGESTELLT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def _zahl_hex(wert) -> int:
    try:
        return int(wert or "", 16)
    except ValueError:
        return 0


def _zeilen(text: str) -> str:
    """Leerraum zusammenfassen, Zeilenumbrueche im Absatz behalten."""
    return "\n".join(z for z in (re.sub(r"[ \t\r]+", " ", z).strip() for z in text.split("\n")) if z)


def lies(roh: bytes) -> dict:
    """Liest eine .docx-Datei: bloecke, bilder {Name: Bytes}, noten, angaben, gezaehlt."""

    paket = _Paket(roh)
    with paket.zip:
        haupt = next((ziel for art, ziel, aussen in paket.beziehungen("").values()
                      if art == "officeDocument" and not aussen), "word/document.xml")
        baum = paket.xml(haupt)
        koerper = baum.find("body") if baum is not None else None
        if koerper is None:
            raise WordFehler("Die Datei ist kein Word-Dokument (.docx).")
        bezuege = paket.beziehungen(haupt)

        def teil(art):
            pfad = next((z for a, z, aussen in bezuege.values() if a == art and not aussen), None)
            return (paket.xml(pfad), pfad) if pfad else (None, None)

        leser = _Leser(paket, _Vorlagen(teil("styles")[0]), _Listen(teil("numbering")[0]))
        bezuege_je_art = {}
        for art in ("footnote", "endnote"):
            noten, pfad = teil(art + "s")
            if noten is not None:
                bezuege_je_art[art] = paket.beziehungen(pfad)
                for n in noten.iter(art):
                    if n.get("type", "normal") == "normal":
                        leser.noten_roh[(art, n.get("id", ""))] = n
        leser.bezuege = bezuege
        leser.koerper(koerper)
        leser.noten_lesen(bezuege_je_art)
        if not any(b["art"] in ("bild", "tabelle") or b.get("text") for b in leser.bloecke):
            raise WordFehler("Im Dokument steht kein Text.")

        kern = paket.xml(next((z for a, z, aussen in paket.beziehungen("").values()
                               if a == "core-properties" and not aussen), "docProps/core.xml"))
    angaben = {}
    for feld, name in (("titel", "title"), ("autor", "creator"), ("stichwoerter", "keywords")):
        element = kern.find(name) if kern is not None else None
        angaben[feld] = re.sub(r"\s+", " ", (element.text or "") if element is not None else "").strip()
    return {"bloecke": leser.bloecke, "bilder": leser.bilder.dateien, "noten": leser.noten, "angaben": angaben,
            "gezaehlt": {**leser.gezaehlt, "unlesbar": leser.bilder.unlesbar, "verknuepft": leser.bilder.verknuepft}}

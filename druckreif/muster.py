"""Musterdokumente fuer Word: je Werkart eine Datei, die sich selbst erklaert.

Sie zeigen, wie ein Dokument gegliedert sein soll, damit Druckreif daraus von
selbst ein Werk macht. Man oeffnet sie in Word oder LibreOffice, ersetzt den
Text durch den eigenen und liest sie wieder ein. Erzeugt werden sie hier aus
schlichten Listen - so stimmen Muster und Einlesen immer ueberein, und die
Tests lesen dieselben Dateien.
"""

from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape, quoteattr

_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_KOPF = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'

# (Kennung, Name in Word, Absatz, Zeichen). Word zeigt „heading 1“ in deutscher Oberflaeche als „Überschrift 1“.
_VORLAGEN = [
    ("Title", "Title", '<w:spacing w:before="1200" w:after="120"/><w:jc w:val="center"/>', '<w:b/><w:sz w:val="52"/>'),
    ("Subtitle", "Subtitle", '<w:spacing w:after="360"/><w:jc w:val="center"/>', '<w:color w:val="595959"/><w:sz w:val="28"/>'),
    ("Heading1", "heading 1", '<w:keepNext/><w:spacing w:before="480" w:after="160"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="34"/>'),
    ("Heading2", "heading 2", '<w:keepNext/><w:spacing w:before="320" w:after="120"/><w:outlineLvl w:val="1"/>', '<w:b/><w:sz w:val="28"/>'),
    ("Heading3", "heading 3", '<w:keepNext/><w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="2"/>', '<w:b/><w:sz w:val="24"/>'),
    ("Quote", "Quote", '<w:spacing w:after="160"/><w:ind w:left="567" w:right="567"/>', "<w:i/>"),
    ("Caption", "caption", '<w:spacing w:after="240"/>', '<w:i/><w:color w:val="595959"/><w:sz w:val="19"/>'),
    ("FootnoteText", "footnote text", '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/>', '<w:sz w:val="18"/>'),
]
_ART = {"titel": "Title", "untertitel": "Subtitle", "h1": "Heading1", "h2": "Heading2", "h3": "Heading3",
        "zitat": "Quote", "beschriftung": "Caption"}


def _laeufe(text: str, noten: list[str], bilder=None) -> str:
    """Text mit ``*kursiv*``, ``**fett**`` und ``[^Fussnote]`` als Word-Textstuecke."""

    ergebnis = []
    for stueck in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|\[\^[^\]]+\]|\n)", text):
        if not stueck:
            continue
        if stueck == "\n":
            ergebnis.append("<w:r><w:br/></w:r>")
        elif stueck.startswith("[^"):
            noten.append(stueck[2:-1])
            ergebnis.append(f'<w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr><w:footnoteReference w:id="{len(noten)}"/></w:r>')
        else:
            art = "<w:b/>" if stueck.startswith("**") else "<w:i/>" if stueck.startswith("*") and len(stueck) > 2 else ""
            kern = stueck.strip("*") if art else stueck
            ergebnis.append(f'<w:r>{f"<w:rPr>{art}</w:rPr>" if art else ""}<w:t xml:space="preserve">{escape(kern)}</w:t></w:r>')
    return "".join(ergebnis)


def _bild_xml(nummer: int, breite: int, hoehe: int, alt: str) -> str:
    cx, cy = 5_040_000, round(5_040_000 * hoehe / breite)        # 14 cm breit
    return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{nummer}" name="Bild {nummer}" descr={quoteattr(alt)}/>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{nummer}" name="Bild {nummer}"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="bild{nummer}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')


def _eintrag(name: str) -> zipfile.ZipInfo:
    """Mit festem Datum, damit dasselbe Muster immer dieselbe Datei ergibt."""

    eintrag = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
    eintrag.compress_type = zipfile.ZIP_DEFLATED
    return eintrag


def schreibe(absaetze: list[tuple], titel: str = "", autor: str = "") -> bytes:
    """Eine .docx-Datei aus ``(art, text)``-Paaren. Arten: titel, untertitel, h1,
    h2, h3, absatz, zitat, beschriftung, szene, seite, bild (text = PNG-Bytes, dazu
    Alternativtext), tabelle (text = Zeilen aus Zellen), xml (roher Absatz)."""

    from PIL import Image

    noten: list[str] = []
    bilder: list[bytes] = []
    koerper = []

    def absatz(art, text):
        vorlage = f'<w:pPr><w:pStyle w:val="{_ART[art]}"/></w:pPr>' if art in _ART else ""
        return f"<w:p>{vorlage}{_laeufe(text, noten)}</w:p>"

    for art, text, *mehr in absaetze:
        if art == "bild":
            bilder.append(text)
            with Image.open(io.BytesIO(text)) as bild:
                koerper.append(f"<w:p>{_bild_xml(len(bilder), *bild.size, mehr[0] if mehr else '')}</w:p>")
        elif art == "seite":
            koerper.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        elif art == "szene":
            koerper.append(f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>{escape(text)}</w:t></w:r></w:p>')
        elif art == "xml":
            koerper.append(text)
        elif art == "tabelle":
            zeilen = "".join("<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="0" w:type="auto"/></w:tcPr>{absatz("absatz", z)}</w:tc>' for z in zeile)
                             + "</w:tr>" for zeile in text)
            rand = "".join(f'<w:{s} w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
            gitter = "".join("<w:gridCol/>" for _ in text[0])
            koerper.append(f'<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblBorders>{rand}</w:tblBorders></w:tblPr><w:tblGrid>{gitter}</w:tblGrid>{zeilen}</w:tbl>')
        else:
            koerper.append(absatz(art, text))

    raeume = (f'xmlns:w="{_W}" xmlns:r="{_R}" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
              'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
    dokument = (f'<w:document {raeume}><w:body>{"".join(koerper)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="1418" w:right="1701" w:bottom="1418" w:left="1701" w:header="709" w:footer="709" w:gutter="0"/></w:sectPr></w:body></w:document>')
    vorlagen = "".join(
        f'<w:style w:type="paragraph" w:styleId="{k}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:uiPriority w:val="9"/><w:qFormat/>'
        f"<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>" for k, name, ppr, rpr in _VORLAGEN)
    stile = (f'<w:styles xmlns:w="{_W}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Georgia" w:hAnsi="Georgia" w:cs="Georgia"/><w:sz w:val="22"/>'
             '<w:lang w:val="de-DE"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="300" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
             f'<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>{vorlagen}</w:styles>')
    fussnoten = (f'<w:footnotes xmlns:w="{_W}"><w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote>'
                 '<w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote>'
                 + "".join(f'<w:footnote w:id="{i}"><w:p><w:pPr><w:pStyle w:val="FootnoteText"/></w:pPr><w:r><w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
                           f'<w:footnoteRef/></w:r><w:r><w:t xml:space="preserve"> {escape(n)}</w:t></w:r></w:p></w:footnote>' for i, n in enumerate(noten, start=1))
                 + "</w:footnotes>")
    paket = "http://schemas.openxmlformats.org/package/2006"
    wort = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    teile = {
        "[Content_Types].xml": f'<Types xmlns="{paket}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
        f'<Override PartName="/word/document.xml" ContentType="{wort}.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="{wort}.styles+xml"/>'
        f'<Override PartName="/word/footnotes.xml" ContentType="{wort}.footnotes+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{paket}/relationships"><Relationship Id="r1" Type="{_R}/officeDocument" Target="word/document.xml"/>'
        f'<Relationship Id="r2" Type="{paket}/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml": f'<cp:coreProperties xmlns:cp="{paket}/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{escape(titel)}</dc:title><dc:creator>{escape(autor)}</dc:creator></cp:coreProperties>",
        "word/document.xml": dokument, "word/styles.xml": stile, "word/footnotes.xml": fussnoten,
        "word/_rels/document.xml.rels": f'<Relationships xmlns="{paket}/relationships"><Relationship Id="stile" Type="{_R}/styles" Target="styles.xml"/>'
        f'<Relationship Id="noten" Type="{_R}/footnotes" Target="footnotes.xml"/>'
        + "".join(f'<Relationship Id="bild{i}" Type="{_R}/image" Target="media/bild{i}.png"/>' for i in range(1, len(bilder) + 1)) + "</Relationships>",
    }
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        for name, inhalt in teile.items():
            z.writestr(_eintrag(name), _KOPF + inhalt)
        for i, daten in enumerate(bilder, start=1):
            z.writestr(_eintrag(f"word/media/bild{i}.png"), daten)
    return puffer.getvalue()


def _beispielbild() -> bytes:
    """Ein schlichtes Bild, das zeigt, wo eines stehen kann: Huegel unter einer Sonne."""

    from PIL import Image, ImageDraw

    gross = Image.new("RGB", (3600, 2400), "#e9e2d5")
    stift = ImageDraw.Draw(gross)
    stift.ellipse((2350, 420, 2890, 960), fill="#c9835a")
    stift.ellipse((-900, 1350, 2500, 3900), fill="#a9b0a2")
    stift.ellipse((1300, 1550, 4900, 4300), fill="#7f8b7d")
    bild = gross.resize((1800, 1200), Image.Resampling.LANCZOS).quantize(64)
    puffer = io.BytesIO()
    bild.save(puffer, "PNG", optimize=True, dpi=(300, 300))
    return puffer.getvalue()


# ------------------------------------------------------------------ die vier Muster

_VORWORT = [
    ("h1", "Vorwort"),
    ("absatz", "Eine Überschrift mit dem Wort „Vorwort“ erkennt Druckreif von selbst. Der Text darunter kommt vor das erste Kapitel. "
               "Genauso funktionieren „Nachwort“, „Danksagung“, „Widmung“, „Klappentext“, „Impressum“ und „Über die Autorin“ oder „Über den Autor“. "
               "Was du nicht brauchst, löschst du einfach."),
]
_DANK = [
    ("h1", "Danksagung"),
    ("absatz", "Hier dankst du allen, die geholfen haben. Druckreif setzt diese Seite ans Ende des Buchs."),
]


def _titelseite(titel: str, untertitel: str) -> list[tuple]:
    return [("titel", titel), ("untertitel", untertitel), ("absatz", "von Vorname Nachname"), ("absatz", "Für alle, die gern lesen")]


def _kurzgeschichte() -> list[tuple]:
    return [
        *_titelseite("Titel der Geschichte", "Kurzgeschichte"),
        ("absatz", "Hier beginnt deine Geschichte. Dieses Dokument ist ein Muster: Ersetze den Text durch deinen eigenen und öffne die Datei "
                   "danach wieder in Druckreif. Um Schrift, Seitenränder und Seitenzahlen musst du dich hier nicht kümmern, das übernimmt Druckreif."),
        ("absatz", "Der Titel oben hat in Word die Formatvorlage „Titel“, die Zeile darunter „Untertitel“. Steht dort „Kurzgeschichte“ oder "
                   "„Erzählung“, bleibt das ganze Dokument eine Geschichte. *Kursive* und **fette** Wörter bleiben erhalten."),
        ("szene", "* * *"),
        ("absatz", "Drei Sternchen in einer eigenen Zeile sind ein Szenenwechsel. Im Buch wird daraus eine ruhige Pause im Text."),
        ("zitat", "Für Zitate und Briefe gibt es die Formatvorlage „Zitat“.\nSie werden im Buch eingerückt."),
        ("h2", "Ein Zwischentitel"),
        ("absatz", "Eine lange Geschichte kannst du mit Zwischentiteln gliedern. Sie haben die Formatvorlage „Überschrift 2“. "
                   "Hast du mehrere Geschichten, nimm das Muster „Kurzgeschichtenband“."),
    ]


def _band() -> list[tuple]:
    return [
        *_titelseite("Titel des Buchs", "Ein Untertitel, wenn du einen möchtest"),
        *_VORWORT,
        ("h1", "Titel der ersten Geschichte"),
        ("bild", _beispielbild(), "Hügel unter einer tief stehenden Sonne"),
        ("beschriftung", "Diese Bildunterschrift hat die Formatvorlage „Beschriftung“."),
        ("absatz", "Jede Geschichte beginnt mit einer „Überschrift 1“. Druckreif macht daraus ein Kapitel auf einer eigenen Seite und trägt es ins "
                   "Inhaltsverzeichnis ein. Ein Bild direkt unter der Überschrift wird das Bild dieser Geschichte."),
        ("absatz", "Alle weiteren Bilder bleiben an ihrer Stelle im Text. *Kursive* und **fette** Wörter bleiben erhalten, ebenso Fußnoten."
                   "[^Fußnoten sammelt Druckreif am Ende des Kapitels unter „Anmerkungen“.]"),
        ("h2", "Ein Zwischentitel in der Geschichte"),
        ("absatz", "Für Abschnitte innerhalb einer Geschichte nimmst du „Überschrift 2“, für noch kleinere „Überschrift 3“."),
        ("h1", "Titel der zweiten Geschichte"),
        ("absatz", "Die zweite Geschichte. Ersetze den Text durch deinen eigenen und lösche, was du nicht brauchst."),
        ("szene", "* * *"),
        ("absatz", "Drei Sternchen in einer eigenen Zeile sind ein Szenenwechsel."),
        ("zitat", "Für Zitate und Briefe gibt es die Formatvorlage „Zitat“."),
        ("h1", "Titel der dritten Geschichte"),
        ("absatz", "So viele Geschichten oder Kapitel, wie du möchtest. Gehören mehrere zusammen, gibst du dem Oberthema „Überschrift 1“ "
                   "und den Geschichten darunter „Überschrift 2“. Druckreif erkennt das."),
        *_DANK,
    ]


def _chronik() -> list[tuple]:
    return [
        *_titelseite("Titel der Chronik", "Ein Ort und seine Geschichte"),
        *_VORWORT,
        ("h1", "1903 – Der Bahnhof wird eröffnet"),
        ("bild", _beispielbild(), "Hügel unter einer tief stehenden Sonne"),
        ("beschriftung", "Diese Bildunterschrift hat die Formatvorlage „Beschriftung“."),
        ("absatz", "Jeder Eintrag der Zeitleiste beginnt mit einer „Überschrift 1“, in der zuerst das Datum steht und danach der Titel. "
                   "Daran erkennt Druckreif, dass dein Dokument eine Chronik ist."),
        ("h1", "Oktober 1921 – Die Brücke"),
        ("absatz", "Ein Datum darf ein Jahr sein, ein Monat mit Jahr, ein Tag, ein Zeitraum oder eine ungefähre Angabe wie „um 1500“. "
                   "Quellen kannst du als Fußnote angeben.[^Hier könnte eine Quelle stehen, zum Beispiel ein Buch oder ein Archiv.]"),
        ("h1", "9. November 1948 – Ein neuer Marktplatz"),
        ("absatz", "Der Text zum Eintrag darf kurz oder lang sein und Bilder enthalten."),
        ("h1", "1961–1964 – Die Umgehungsstraße"),
        ("absatz", "Die Reihenfolge der Einträge bleibt so, wie sie im Dokument steht. Ordnen und ergänzen kannst du sie in Druckreif."),
    ]


def _tagebuch() -> list[tuple]:
    return [
        *_titelseite("Titel des Tagebuchs", "Eine Novelle in Tagebuchform"),
        ("h1", "Der Aufbruch"),
        ("h2", "Montag, 3. März"),
        ("absatz", "Ein Abschnitt des Tagebuchs hat „Überschrift 1“, jeder Tag darin „Überschrift 2“ mit seinem Datum. "
                   "Daran erkennt Druckreif, dass dein Dokument ein Tagebuch ist."),
        ("h2", "Dienstag, 4. März"),
        ("absatz", "Schreib unter jeden Tag so viel oder so wenig, wie du möchtest."),
        ("h2", "Freitag, 7. März, abends"),
        ("absatz", "Ein Wochentag, eine Uhrzeit oder ein Ort dürfen beim Datum stehen."),
        ("h1", "Die Ankunft"),
        ("h2", "Mittwoch, 2. April"),
        ("absatz", "Der zweite Abschnitt. Er beginnt im Buch auf einer neuen Seite."),
        ("h2", "Donnerstag, 3. April"),
        ("absatz", "Lässt du die Abschnitte weg und schreibst nur die Tage, bildet Druckreif die Abschnitte nach Monaten."),
    ]


MUSTER = {"kurzgeschichte": ("Muster Kurzgeschichte", _kurzgeschichte), "band": ("Muster Kurzgeschichtenband", _band),
          "chronik": ("Muster Chronik", _chronik), "tagebuch": ("Muster Tagebuch", _tagebuch)}


def dokument(typ: str) -> tuple[str, bytes]:
    """(Dateiname, Bytes) des Musters fuer eine Werkart."""

    name, bauen = MUSTER[typ]
    return f"{name}.docx", schreibe(bauen(), titel=name)

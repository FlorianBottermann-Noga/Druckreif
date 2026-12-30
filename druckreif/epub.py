"""EPUB 3 fuer E-Reader (Tolino, Kindle ueber Send-to-Kindle, Apple Books).

Ein Kapitel je Datei, ein Navigationsdokument, die Hauptschrift
eingebettet. Gebaut mit ``zipfile`` - die erste Datei ist ``mimetype``,
unkomprimiert, wie die Norm es verlangt. Dazu reichen die Daten, die
``satz.aufbereiten`` ohnehin liefert.
"""

from __future__ import annotations

import io
import re
import time
import uuid
import zipfile
import html
from pathlib import Path
from html import escape

from . import auszeichnung, rechte
from . import satz as satzmodul
from . import speicher

_CSS = """
@font-face { font-family: "Buchschrift"; src: url("../schriften/regular.ttf"); }
@font-face { font-family: "Buchschrift"; font-style: italic; src: url("../schriften/italic.ttf"); }
@font-face { font-family: "Buchschrift"; font-weight: bold; src: url("../schriften/bold.ttf"); }
body { font-family: "Buchschrift", serif; line-height: 1.5; margin: 0 4%%; }
p { margin: 0; text-indent: 1.2em; text-align: justify; hyphens: manual; -epub-hyphens: manual; }
p.erster, p.erster-eintrag, blockquote p, .titelseite p, .kopf p { text-indent: 0; }
.kopf { text-align: center; margin: 2.5em 0 2em; }
.kicker { font-size: .75em; letter-spacing: .14em; text-transform: uppercase; color: %(akzent)s; }
h1, h2 { font-weight: normal; line-height: 1.2; }
h1 { font-size: 2em; } h2 { font-size: 1.5em; margin: .2em 0; }
.titelseite { text-align: center; margin-top: 25%%; }
.autor { letter-spacing: .14em; text-transform: uppercase; font-size: .8em; }
.untertitel, figcaption, .kapitel-untertitel { font-style: italic; }
.gattung { margin-top: 1.4em; font-size: .78em; letter-spacing: .22em; text-transform: uppercase; }
.spanne { margin-top: 1em; letter-spacing: .1em; font-variant-numeric: lining-nums; }
.szenenwechsel { text-align: center; text-indent: 0; margin: 1em 0; color: %(akzent)s; }
.zwischentitel { font-size: 1em; margin: 1.4em 0 .2em; }
.hoch { font-size: .7em; line-height: 0; vertical-align: super; text-decoration: none; color: inherit; }
p.anmerkung { font-size: .88em; text-indent: 0; text-align: left; margin-top: .4em; }
blockquote { margin: 1em 1.5em; }
figure { margin: 1.5em 0; text-align: center; }
img { max-width: 100%%; }
.initial { font-size: 1em; color: %(akzent)s; }
.kapitaelchen { letter-spacing: .06em; text-transform: uppercase; font-size: .8em; }
.gruppe { text-align: center; margin-top: 30%%; }
.datum { color: %(akzent)s; }
.ki-marke { font-style: normal; font-size: .72em; letter-spacing: .08em; text-transform: uppercase; color: #6b635a; }
.impressum-text { font-size: .85em; }
.impressum-text p { text-indent: 0; text-align: left; margin: 0 0 .9em; }
.imp-titel { font-variant: small-caps; letter-spacing: .05em; }
.imp-fiktion { font-style: italic; }
"""


def _xhtml(fragment: str) -> str:
    fragment = re.sub(r"<br\s*>", "<br/>", fragment)
    fragment = re.sub(r"<(img[^>]*?)\s*(?<!/)>", r"<\1/>", fragment)
    return fragment


def _klartext(html_text: str) -> str:
    """Aus gesetztem HTML (Entitaeten, weiche Trennungen) wieder reinen Text."""
    return html.unescape(re.sub(r"<[^>]+>", "", html_text)).replace("\u00ad", "").strip()


def _seite(titel: str, inhalt: str, sprache: str = "de") -> str:
    return ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
            f'lang="{sprache}" xml:lang="{sprache}">\n<head><meta charset="utf-8"/>'
            f"<title>{escape(titel)}</title>"
            '<link rel="stylesheet" type="text/css" href="../stil/buch.css"/></head>\n'
            f"<body>\n{_xhtml(inhalt)}\n</body>\n</html>\n")


def _barrierefreiheit(daten: dict, werk: dict) -> str:
    """Barrierefreiheits-Metadaten nach EPUB Accessibility 1.1 (schema.org).

    Gefordert fuer E-Books im Handel durch das BFSG (§ 18 BFSGV); fuer
    Kleinstunternehmen gilt eine Ausnahme. Eine Konformitaetsaussage
    (dcterms:conformsTo) setzt Druckreif bewusst nicht - die gehoert zu
    einer echten Pruefung.
    """

    figuren = re.findall(r"<img [^>]*>", " ".join(
        [daten["vorbemerkung"], daten["nachwort"], daten["widmung"]]
        + [t["html"] for t in daten["teile"]] + [e["html"] for e in daten["zeitleiste"]]))
    bilder = [b for b in [daten["titelbild"], *[t["bild"] for t in daten["teile"]],
                          *[e["bild"] for e in daten["zeitleiste"]]] if b and b.get("url")]
    hat_bilder = bool(figuren or bilder)
    alle_alt = all('alt=""' not in f for f in figuren) and all(b["alt"] for b in bilder)
    meta = ['<meta property="schema:accessMode">textual</meta>']
    if hat_bilder:
        meta.append('<meta property="schema:accessMode">visual</meta>')
    if not hat_bilder or alle_alt:
        meta.append('<meta property="schema:accessModeSufficient">textual</meta>')
    if hat_bilder:
        meta.append('<meta property="schema:accessModeSufficient">textual,visual</meta>')
    merkmale = ["structuralNavigation", "tableOfContents", "readingOrder", "displayTransformability"]
    if hat_bilder and alle_alt:
        merkmale.append("alternativeText")
    meta += [f'<meta property="schema:accessibilityFeature">{m}</meta>' for m in merkmale]
    meta.append('<meta property="schema:accessibilityHazard">none</meta>')
    zusammenfassung = werk["angaben"]["barrierefreiheit"].strip() or (
        "Fließtext mit Inhaltsverzeichnis und Überschriften-Navigation; Schriftgröße und Darstellung "
        "sind im Lesegerät anpassbar."
        + (" Alle Abbildungen haben einen Alternativtext." if hat_bilder and alle_alt else "")
        + (" Nicht alle Abbildungen haben einen Alternativtext." if hat_bilder and not alle_alt else ""))
    meta.append(f'<meta property="schema:accessibilitySummary">{escape(zusammenfassung)}</meta>')
    return "".join(meta)


def baue(werk: dict) -> bytes:
    daten = satzmodul.aufbereiten(werk, "epub")
    kennung = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'druckreif:' + werk['id'])}"
    dateien: list[tuple[str, str, str]] = []   # (pfad, titel, inhalt)

    kopf = '<div class="titelseite">'
    if werk["autor"]:
        kopf += f'<p class="autor">{daten["autor"]}</p>'
    kopf += f'<h1>{daten["titel"]}</h1>'
    if werk["untertitel"]:
        kopf += f'<p class="untertitel">{daten["untertitel"]}</p>'
    if werk["gattung"]:
        kopf += f'<p class="gattung">{daten["gattung"]}</p>'
    if daten["spanne"]:
        kopf += f'<p class="spanne">{escape(daten["spanne"])}</p>'
    if daten["titelbild"] and daten["titelbild"]["url"]:
        tb = daten["titelbild"]
        kopf += auszeichnung.figur_html(tb["url"], "", re.sub("<[^>]+>", "", tb["alt"]),
                                        tb["anker"], tb["marke"], "titelbild")
    kopf += "</div>"
    dateien.append(("text/titel.xhtml", daten["titel_roh"], kopf))
    if daten["widmung"]:
        dateien.append(("text/widmung.xhtml", "Widmung", f'<div class="titelseite">{daten["widmung"]}</div>'))
    if daten["vorbemerkung"]:
        name = daten["vorbemerkung_titel"]
        dateien.append(("text/vorbemerkung.xhtml", _klartext(name),
                        f'<div class="kopf"><h2>{name}</h2></div>{daten["vorbemerkung"]}'))

    def bild_html(bild):
        if not bild or not bild.get("url"):
            return ""
        return auszeichnung.figur_html(bild["url"], bild["unterschrift"],
                                       re.sub("<[^>]+>", "", bild["alt"]), bild["anker"], bild["marke"])

    def mit_bild(teil):
        """Bild ueber oder unter dem Text - wie im Druck (Lage im Bildeditor)."""
        b = teil["bild"]
        if b and b.get("lage", "oben") not in ("oben", "seite"):
            return teil["html"] + bild_html(b)
        return bild_html(b) + teil["html"]

    if daten["ist_chronologie"]:
        for nummer, e in enumerate(daten["zeitleiste"], start=1):
            inhalt = (f'<div class="kopf"><p class="kicker">{e["kicker"]}</p>'
                      + (f'<h2>{e["titel"]}</h2>' if e["titel"] else "") + "</div>" + mit_bild(e))
            dateien.append((f"text/eintrag-{nummer:03d}.xhtml",
                            _klartext(f'{e["datum"]} {e["titel"]}').strip() or f"Eintrag {nummer}", inhalt))
    else:
        for nummer, t in enumerate(daten["teile"], start=1):
            if t["neue_gruppe"]:
                g = t["neue_gruppe"]
                dateien.append((f"text/gruppe-{nummer:03d}.xhtml", _klartext(g["titel"]),
                                f'<div class="gruppe"><p class="kicker">{g["nummer"]}</p><h2>{g["titel"]}</h2></div>'))
            # Kopf wie im Druck: Kicker (Gruppe im Band, Datum im Tagebuch), Titel, Untertitel.
            inhalt = '<div class="kopf">' + (f'<p class="kicker">{t["kicker"]}</p>' if t["kicker"] else "")
            inhalt += f'<h2>{t["titel"]}</h2>' if t["titel"] else ""
            if t["untertitel"] and werk["typ"] != "tagebuch":
                inhalt += f'<p class="kapitel-untertitel">{t["untertitel"]}</p>'
            inhalt += "</div>" + mit_bild(t)
            dateien.append((f"text/kapitel-{nummer:03d}.xhtml", t["titel_roh"] or f"Kapitel {nummer}", inhalt))
    if daten["nachwort"]:
        name = daten["nachwort_titel"]
        dateien.append(("text/nachwort.xhtml", _klartext(name), f'<div class="kopf"><h2>{name}</h2></div>{daten["nachwort"]}'))
    impressum = satzmodul._umgebung.get_template("impressum.html.j2").render(**daten)
    dateien.append(("text/impressum.xhtml", "Impressum", f'<div class="kopf"><h2>Impressum</h2></div>{impressum}'))

    # Verweise des Bildnachweises (#abb-3) auf die Datei zeigen lassen, in der das Bild steht.
    fundort = {}
    for pfad, _, inhalt in dateien:
        for anker in re.findall(r'id="(abb-\d+)"', inhalt):
            fundort[anker] = pfad.split("/")[-1]
    dateien = [(pfad, titel, re.sub(r'href="#(abb-\d+)"',
                                    lambda t: f'href="{fundort.get(t.group(1), "")}#{t.group(1)}"', inhalt))
               for pfad, titel, inhalt in dateien]
    sprache = werk["angaben"]["sprache"]

    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as zipdatei:
        zipdatei.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)

        def schreibe(pfad, inhalt):
            zipdatei.writestr(pfad, inhalt, compress_type=zipfile.ZIP_DEFLATED)

        schreibe("META-INF/container.xml",
                 '<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 '<rootfiles><rootfile full-path="OEBPS/inhalt.opf" media-type="application/oebps-package+xml"/>'
                 "</rootfiles></container>")
        manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                    '<item id="css" href="stil/buch.css" media-type="text/css"/>']
        spine = []
        for nummer, (pfad, titel, inhalt) in enumerate(dateien):
            schreibe(f"OEBPS/{pfad}", _seite(titel, inhalt, sprache))
            manifest.append(f'<item id="d{nummer}" href="{pfad}" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="d{nummer}"/>')
        schreibe("OEBPS/stil/buch.css", _CSS % {"akzent": werk["satz"]["akzentfarbe"]})
        for schnitt, name in (("400", "regular"), ("400i", "italic"), ("700", "bold")):
            datei = satzmodul.SCHRIFTORDNER / f"{satzmodul.modell.SCHRIFTEN[werk['satz']['schrift']]['datei']}-{schnitt}.ttf"
            if datei.is_file():
                schreibe(f"OEBPS/schriften/{name}.ttf", datei.read_bytes())
                manifest.append(f'<item id="f{name}" href="schriften/{name}.ttf" media-type="font/ttf"/>')
        cover_id = None
        # Nur Bilder, die im Buch stehen - in Bildschirmfassung (TIFF als PNG).
        gesetzt = set(re.findall(r'src="\.\./bilder/([^"]+)"', "".join(i for _, _, i in dateien)))
        for nummer, bild in enumerate(speicher.bilder(werk["id"])):
            name = satzmodul.bildschirm_name(bild)
            if name not in gesetzt:
                continue
            pfad = speicher.bildpfad(werk["id"], bild)
            schreibe(f"OEBPS/bilder/{name}", rechte.mit_herkunft(satzmodul.bild_fuer_bildschirm(pfad),
                                                                rechte.bildangabe(werk, bild)["herkunft"]))
            art = satzmodul._MIME.get(Path(name).suffix.lower(), "image/jpeg")
            eigenschaft = ""
            if werk.get("titelbild") and werk["titelbild"].get("datei") == bild:
                eigenschaft = ' properties="cover-image"'
                cover_id = f"b{nummer}"
            manifest.append(f'<item id="b{nummer}" href="bilder/{name}" media-type="{art}"{eigenschaft}/>')
        # Ein leerer Eintrag im Inhaltsverzeichnis waere ein Fehler im E-Book.
        nav = "".join(f'<li><a href="{p}">{escape(t.strip() or f"Abschnitt {i}")}</a></li>'
                      for i, (p, t, _) in enumerate(dateien, start=1))
        schreibe("OEBPS/nav.xhtml",
                 '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
                 'xmlns:epub="http://www.idpf.org/2007/ops" '
                 f'lang="{sprache}" xml:lang="{sprache}"><head><meta charset="utf-8"/>'
                 f'<title>Inhalt</title></head><body><nav epub:type="toc"><h1>Inhalt</h1><ol>{nav}</ol></nav></body></html>')
        geaendert = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        meta_cover = f'<meta name="cover" content="{cover_id}"/>' if cover_id else ""
        isbn = re.sub(r"[^0-9Xx]", "", werk["angaben"]["isbn_ebook"])
        schreibe("OEBPS/inhalt.opf",
                 '<?xml version="1.0" encoding="utf-8"?>\n'
                 '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="kennung" '
                 f'xml:lang="{sprache}" prefix="tdm: http://www.w3.org/ns/tdmrep#">'
                 '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
                 f'<dc:identifier id="kennung">{kennung}</dc:identifier>'
                 + (f'<dc:identifier id="isbn">urn:isbn:{isbn}</dc:identifier>' if len(isbn) == 13 else "")
                 + "".join(f"<dc:rights>{escape(z)}</dc:rights>" for z in rechte.urheberrechtsvermerk(werk)[:1])
                 + _barrierefreiheit(daten, werk)
                 + ('<meta property="tdm:reservation">1</meta>' if daten["imp"]["tdm"] else "")
                 + f'<dc:title>{escape(werk["titel"] or "Ohne Titel")}</dc:title>'
                 + (f'<dc:creator>{escape(werk["autor"])}</dc:creator>' if werk["autor"].strip() else "")
                 + (f'<dc:publisher>{escape(werk["verlag"])}</dc:publisher>' if werk.get("verlag", "").strip() else "")
                 + (f'<dc:description>{escape(werk["klappentext"])}</dc:description>'
                    if werk.get("klappentext", "").strip() else "")
                 + f'<dc:language>{sprache}</dc:language>'
                 f'<meta property="dcterms:modified">{geaendert}</meta>{meta_cover}</metadata>'
                 f'<manifest>{"".join(manifest)}</manifest><spine>{"".join(spine)}</spine></package>')
    return puffer.getvalue()

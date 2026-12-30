"""Vom eingefuegten Text zum gesetzten HTML.

Der Text, den man aus dem Digitalen Zwilling oder einem anderen Werkzeug
kopiert, ist Fliesstext mit einer kleinen, Markdown-nahen Auszeichnung.
Mehr braucht ein literarischer Text nicht:

    Leerzeile              neuer Absatz
    # Ueberschrift         Zwischentitel (## und ### ebenso)
    *kursiv*  _kursiv_     Hervorhebung
    **fett**               starke Hervorhebung
    ***  * * *  ---  ⁂     Szenenwechsel (Leerzeile mit Zeichen)
    > Zitat                eingerueckter Block (Brief, Motto, Zitat)
    ![Unterschrift](datei.jpg)   Bild aus dem Werk
    Zeilenumbruch          bleibt im Absatz erhalten (Gedicht, Brief)
    Wort¹                  Fussnotenziffer; der Wortlaut steht unter dem
                           Zwischentitel „Anmerkungen“ als Absatz „¹ ...“

Alles wird zuerst escaped; HTML im eingefuegten Text erscheint als Text
und kann den Satz nicht veraendern.
"""

from __future__ import annotations

import hashlib
import re
from html import escape

from . import mikrotypografie, silbentrennung

_SZENE = re.compile(r"^\s*(\*\s*\*\s*\*|-{3,}|_{3,}|⁂|#\s*#\s*#|~{3,}|\*{3,})\s*$")
_UEBERSCHRIFT = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_BILD = re.compile(r"^\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*$")
_FETTKURSIV = re.compile(r"(?<![\w*])\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*(?![\w*])")
_FETT = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_KURSIV = re.compile(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])")
_KURSIV_STRICH = re.compile(r"(?<![\w_])_(?=\S)(.+?)(?<=\S)_(?![\w_])")
_HOCH = re.compile(r"[⁰¹²³⁴-⁹]+")
_EINHEIT = re.compile(r"(?<![^\W\d_])[kcdmµn]?m$")
_NOTENZIFFER = re.compile(r'<span class="hoch">(\d+)</span>')
_NORMAL = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")


def _hoch(treffer) -> str:
    """Hochgestellte Ziffern setzt Druckreif selbst: Die Buchschriften haben nur
    ¹, ² und ³, ab ⁴ kaeme sonst eine fremde Schrift. Flaechenmasse (m²) bleiben."""

    if treffer.group() in ("²", "³") and _EINHEIT.search(treffer.string[:treffer.start()]):
        return treffer.group()
    return f'<span class="hoch">{treffer.group().translate(_NORMAL)}</span>'


def _inline(text: str) -> str:
    text = escape(text, quote=False)
    text = _FETTKURSIV.sub(r"<strong><em>\1</em></strong>", text)
    text = _FETT.sub(r"<strong>\1</strong>", text)
    text = _KURSIV.sub(r"<em>\1</em>", text)
    text = _KURSIV_STRICH.sub(r"<em>\1</em>", text)
    return _HOCH.sub(_hoch, text)


def _noten_verlinken(teile: list[str], text: str) -> None:
    """Ziffer im Text und Anmerkung verweisen aufeinander (E-Book, Webseite, PDF)."""

    marke = hashlib.blake2s(text.encode("utf-8"), digest_size=4).hexdigest()
    noten = {}
    for i, teil in enumerate(teile):
        treffer = re.match(r'<p class="anmerkung"><span class="hoch">(\d+)</span>', teil)
        if treffer:
            noten.setdefault(treffer.group(1), i)
    offen = set(noten)

    def verweis(treffer):
        n = treffer.group(1)
        if n not in offen:
            return treffer.group()
        offen.discard(n)
        return f'<a class="hoch" id="ziffer-{marke}-{n}" href="#note-{marke}-{n}" role="doc-noteref">{n}</a>'

    for i, teil in enumerate(teile):
        if not teil.startswith('<p class="anmerkung">'):
            teile[i] = _NOTENZIFFER.sub(verweis, teil)
    for n, i in noten.items():
        if n not in offen:
            teile[i] = _NOTENZIFFER.sub(
                f'<a class="hoch" id="note-{marke}-{n}" href="#ziffer-{marke}-{n}" role="doc-backlink">{n}</a>', teile[i], count=1)


def bloecke(text: str) -> list[dict]:
    """Zerlegt den Text in Bloecke: absatz, titel, szene, zitat, bild."""

    ergebnis: list[dict] = []
    absatz: list[str] = []
    zitat: list[str] = []

    def absatz_ende():
        if absatz:
            ergebnis.append({"art": "absatz", "zeilen": list(absatz)})
            absatz.clear()

    def zitat_ende():
        if zitat:
            ergebnis.append({"art": "zitat", "zeilen": list(zitat)})
            zitat.clear()

    for zeile in (text or "").replace("\r\n", "\n").split("\n"):
        roh = zeile.rstrip()
        if not roh.strip():
            absatz_ende()
            zitat_ende()
            continue
        if _SZENE.match(roh):
            absatz_ende()
            zitat_ende()
            ergebnis.append({"art": "szene"})
            continue
        treffer = _UEBERSCHRIFT.match(roh)
        if treffer:
            absatz_ende()
            zitat_ende()
            ergebnis.append({"art": "titel", "stufe": len(treffer.group(1)), "text": treffer.group(2)})
            continue
        treffer = _BILD.match(roh)
        if treffer:
            absatz_ende()
            zitat_ende()
            ergebnis.append({"art": "bild", "unterschrift": treffer.group(1), "datei": treffer.group(2)})
            continue
        if roh.lstrip().startswith(">"):
            absatz_ende()
            zitat.append(roh.lstrip()[1:].strip())
            continue
        zitat_ende()
        absatz.append(roh.strip())
    absatz_ende()
    zitat_ende()
    return ergebnis


def veredeln(html: str, satz: dict) -> str:
    if satz.get("mikrotypografie", True):
        html = mikrotypografie.veredele(html, "de")
    if satz.get("silbentrennung", True):
        html = silbentrennung.trenne_html(html)
    return html


def figur_html(url: str, unterschrift_html: str, alt: str = "", anker: str = "",
               marke: str = "", klasse: str = "bild") -> str:
    """Eine Abbildung mit Unterschrift und - bei KI-Bildern - der Kurzmarke.

    Die Marke steht klein hinter der Unterschrift (oder allein darunter),
    im Ton der Unterschrift: sichtbar, aber ohne den Text zu stoeren.
    """

    kennung = f' id="{escape(anker)}"' if anker else ""
    unterschrift = unterschrift_html or ""
    if marke:
        trenner = '<span class="ki-trenner"> · </span>' if unterschrift else ""
        unterschrift += f'{trenner}<span class="ki-marke">{escape(marke)}</span>'
    return (f'<figure class="{klasse}"{kennung}><img src="{escape(url)}" alt="{escape(alt)}">'
            + (f"<figcaption>{unterschrift}</figcaption>" if unterschrift else "")
            + "</figure>")


def zu_html(text: str, satz: dict, bildquelle=None, erster_absatz_klasse: str = "erster",
            figur=None) -> str:
    """Setzt den Text als HTML-Fragment.

    ``bildquelle(datei) -> url | None`` loest Bildnamen auf; unbekannte
    Bilder erscheinen als sichtbarer Platzhalter, damit sie in der
    Pruefung und in der Vorschau auffallen statt still zu fehlen.
    ``figur(datei, unterschrift) -> {"anker", "marke", "alt"}`` meldet das
    Bild fuer Bildnachweis und KI-Kennzeichnung an.
    """

    teile: list[str] = []
    nach_bruch = True  # Erster Absatz nach Titel/Szene ohne Einzug
    in_noten = False   # Absaetze unter „Anmerkungen“ stehen kleiner
    for block in bloecke(text):
        art = block["art"]
        if art == "absatz":
            inhalt = "<br>".join(_inline(z) for z in block["zeilen"])
            klasse = (' class="anmerkung"' if in_noten else
                      f' class="{erster_absatz_klasse}"' if nach_bruch else "")
            teile.append(f"<p{klasse}>{inhalt}</p>")
            nach_bruch = False
        elif art == "titel":
            stufe = min(4, block["stufe"] + 1)
            in_noten = block["text"].strip() == "Anmerkungen"
            teile.append(f'<h{stufe} class="zwischentitel">{_inline(block["text"])}</h{stufe}>')
            nach_bruch = True
        elif art == "szene":
            teile.append('<p class="szenenwechsel" aria-label="Szenenwechsel">*\u00a0\u00a0*\u00a0\u00a0*</p>')
            nach_bruch = True
        elif art == "zitat":
            inhalt = "<br>".join(_inline(z) for z in block["zeilen"])
            teile.append(f"<blockquote><p>{inhalt}</p></blockquote>")
            nach_bruch = True
        elif art == "bild":
            url = bildquelle(block["datei"]) if bildquelle else None
            if url:
                info = figur(block["datei"], block["unterschrift"]) if figur else {}
                teile.append(figur_html(url, _inline(block["unterschrift"]),
                                        info.get("alt") or block["unterschrift"],
                                        info.get("anker", ""), info.get("marke", "")))
            else:
                teile.append(f'<p class="fehlt">Bild fehlt: {escape(block["datei"])}</p>')
            nach_bruch = True
    if any(t.startswith('<p class="anmerkung">') for t in teile):
        _noten_verlinken(teile, text)
    return veredeln("\n".join(teile), satz)


def zeile(text: str, satz: dict) -> str:
    """Eine Zeile (Titel, Datum, Unterschrift) - ohne Silbentrennung."""

    html = _inline(text or "")
    if satz.get("mikrotypografie", True):
        html = mikrotypografie.veredele(html, "de")
    return html


def woerter(text: str) -> int:
    return len(re.findall(r"\w+", text or ""))

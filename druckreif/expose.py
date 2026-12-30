"""Exposé und Metadatenblatt fuer Verlag und Handel.

Ein A4-PDF mit dem, was ein Verlag zu einem angebotenen Manuskript
erwartet - Eckdaten, Pitch, Synopsis, Vita, Vergleichstitel, Leseprobe -
und dem, was der Handel als Metadaten braucht (ISBN, Preise, Klassifikation).
Dazu die Erklaerung zu KI-Nutzung, Urheberrecht und Bildrechten, nach der
Verlage inzwischen fragen.

Die Leseprobe ist der Anfang des Werks bis etwa 20 Normseiten
(1 Normseite = 30 Zeilen zu 60 Anschlaegen = 1800 Zeichen).
"""

from __future__ import annotations

import io
import re
import time

from . import auszeichnung, modell, pruefung, rechte
from . import satz as satzmodul

NORMSEITE = pruefung.NORMSEITE
LESEPROBE_NORMSEITEN = 20
_BILDZEILE = re.compile(r"^\s*!\[[^\]]*\]\([^)\s]+\)\s*$")


def _umfang(werk: dict) -> dict:
    return {**pruefung.umfang(werk), "teile": len(modell.aktive_liste(werk))}


def _leseprobe(werk: dict) -> list[dict]:
    """Die ersten Kapitel, bis die Leseprobe ihren Umfang hat - am Absatzende geschnitten."""

    satz = {**werk["satz"], "silbentrennung": False}
    grenze = NORMSEITE * LESEPROBE_NORMSEITEN
    kapitel = []
    bisher = 0
    quellen = modell.zeitleiste(werk) if werk["typ"] == "chronik" else werk["teile"]
    for teil in quellen:
        # Bilder gehoeren nicht in die Leseprobe eines Exposés: nur der Text.
        # Zeilenweise: Ein Bild kann auch mitten in einem Absatz stehen.
        text = "\n".join(z for z in teil["text"].split("\n") if not _BILDZEILE.match(z))
        text = re.sub(r"\n{3,}", "\n\n", text)
        if not text.strip():
            continue
        if bisher + len(text) > grenze:
            absaetze, rest = [], grenze - bisher
            for absatz in text.split("\n\n"):
                if rest <= 0:
                    break
                absaetze.append(absatz)
                rest -= len(absatz)
            text = "\n\n".join(absaetze)
        titel = " – ".join(x for x in (teil.get("datum", ""), teil["titel"]) if x)
        kapitel.append({"titel": titel, "html": auszeichnung.zu_html(text, satz)})
        bisher += len(text)
        if bisher >= grenze:
            break
    return kapitel


def html(werk: dict, datum: str | None = None) -> str:
    angaben, ki = werk["angaben"], werk["ki"]
    bilder = []
    for datei in pruefung.verwendete_bilder(werk):
        angabe = rechte.bildangabe(werk, datei)
        bilder.append({"datei": datei, **angabe,
                       "herkunft_text": modell.BILD_HERKUNFT.get(angabe["herkunft"], "")})
    format_name = modell.FORMATE[werk["satz"]["format"]]["name"]
    metadaten = [
        ("Titel", werk["titel"]), ("Untertitel", werk["untertitel"]), ("Autor", werk["autor"]),
        ("Bürgerlicher Name", angaben["klarname"]), ("Werkart", modell.werkart(werk)),
        ("Genre", angaben["genre"]), ("Zielgruppe", angaben["zielgruppe"]),
        ("Thema-Klassifikation", angaben["thema"]), ("Schlagwörter", angaben["schlagwoerter"]),
        ("Sprache", angaben["sprache"]), ("Verlag", werk["verlag"]),
        ("Reihe", (werk["reihe"] + (f", Band {angaben['band']}" if angaben["band"] else "")) if werk["reihe"] else ""),
        ("Auflage", angaben["auflage"]), ("ISBN Druckausgabe", werk["isbn"]), ("ISBN E-Book", angaben["isbn_ebook"]),
        ("Format", format_name), ("Ladenpreis Buch", angaben["preis_druck"]),
        ("Ladenpreis E-Book", angaben["preis_ebook"]), ("Erscheinungstermin", angaben["erscheinungstermin"]),
    ]
    kontakt = [werk["autor"]] + [z for z in angaben["anschrift"].splitlines() if z.strip()] + [angaben["kontakt"]]
    vorlage = satzmodul._umgebung.get_template("expose.html.j2")
    return vorlage.render(
        werk=werk, angaben=angaben, ki=ki,
        umfang=_umfang(werk),
        typname=modell.werkart(werk) or "noch offen",
        metadaten=[(k, v) for k, v in metadaten if str(v).strip()],
        kontakt=[z for z in kontakt if z and z.strip()],
        ki_text=modell.KI_TEXT.get(ki["text"], ""),
        urheberrecht=modell.URHEBERRECHT.get(ki["urheberrecht"], ""),
        urheberrecht_erklaerung=rechte.URHEBERRECHT_ERKLAERUNG.get(ki["urheberrecht"], ""),
        ki_hinweis=rechte.ki_hinweis(werk),
        vermerk=rechte.urheberrechtsvermerk(werk),
        tdm=rechte.tdm_vorbehalt(werk),
        bilder=bilder,
        leseprobe=_leseprobe(werk),
        normseiten_probe=LESEPROBE_NORMSEITEN,
        schriften=satzmodul._schriften(werk["satz"]),
        hauptschrift=modell.SCHRIFTEN[werk["satz"]["schrift"]]["familie"],
        auszeichnungsschrift=modell.AUSZEICHNUNGSSCHRIFT["familie"],
        datum=datum or time.strftime("%d.%m.%Y"),
    )


def pdf(werk: dict, datum: str | None = None) -> bytes:
    from weasyprint import HTML

    puffer = io.BytesIO()
    with satzmodul.SATZ_PLAETZE:
        HTML(string=html(werk, datum), base_url=str(satzmodul.WURZEL)).write_pdf(puffer, custom_metadata=True)
    return puffer.getvalue()

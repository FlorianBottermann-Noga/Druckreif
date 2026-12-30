"""Druckreif - der Webserver.

Eine kleine Flask-Anwendung, die auf dem eigenen Rechner laeuft und im Browser
bedient wird. Kein Konto, keine Cloud: Sie ist nur auf diesem Rechner
erreichbar (127.0.0.1), solange ``DRUCKREIF_ADRESSE`` nichts anderes sagt.
Wer sie im Heimnetz oeffnet, setzt ``DRUCKREIF_ZUGANGSCODE``.

Schutz gegen fremde Webseiten: Jede schreibende Anfrage muss den Kopf
``X-Druckreif: 1`` tragen. Ein Browser schickt einen eigenen Kopf an eine
fremde Adresse nur nach einer CORS-Vorabfrage, und die beantwortet
Druckreif nicht - eine boeswillige Seite kann also nichts aendern.
"""

from __future__ import annotations

import hmac
import io
import json
import os
import re
import secrets
import zipfile
from pathlib import Path

from flask import Flask, Response, abort, jsonify, redirect, request, send_file

from . import (aktualisierung, druck, einlesen, epub, expose, gliederung, modell, muster, projekte, pruefung, rechte, satz, speicher,
               sprache, system, word)

WURZEL = Path(__file__).resolve().parent.parent
STAND = os.environ.get("DRUCKREIF_STAND", "lokal")


def _sitzungsmarke(zugangscode: str) -> str:
    """Bleibt ueber Neustarts gleich, solange der Code gleich bleibt: Geraete im
    Heimnetz bleiben nach einer Aktualisierung angemeldet. Ein neuer Code meldet alle ab."""

    if not zugangscode:
        return secrets.token_hex(16)
    datei = speicher.datenordner() / ".sitzungsgeheimnis"
    try:
        geheim = datei.read_bytes()
    except OSError:
        geheim = b""
    if len(geheim) < 32:
        geheim = secrets.token_bytes(32)
        try:
            speicher._schreibe_atomar(datei, geheim)
        except OSError:
            pass
    return hmac.new(geheim, zugangscode.encode(), "sha256").hexdigest()


def erzeuge(programm=None) -> Flask:
    """``programm`` ist das installierte Programm (programm.Programm) oder None."""

    app = Flask(__name__, static_folder=str(WURZEL / "statisch"), static_url_path="/statisch")
    app.config["MAX_CONTENT_LENGTH"] = 80 * 1024 * 1024

    @app.before_request
    def groesse():
        # Ein Werkpaket enthaelt alle Bilder in Druckqualitaet und darf deutlich groesser sein.
        if request.path in ("/api/einlesen/paket", "/api/einlesen/word"):
            request.max_content_length = 1024 * 1024 * 1024
    app.json.sort_keys = False   # Auswahllisten in der Reihenfolge des Modells
    zugangscode = os.environ.get("DRUCKREIF_ZUGANGSCODE", "")
    stand = getattr(programm, "stand", None) or STAND
    art = system.art() if programm else os.environ.get("DRUCKREIF_ART", "server")
    sitzungsmarke = _sitzungsmarke(zugangscode)

    @app.before_request
    def wache():
        # DNS-Rebinding: Eine fremde Seite, deren Name auf 127.0.0.1 zeigt,
        # gaelte sonst als "dieselbe Herkunft". Ohne Zugangscode nur lokale Namen.
        if not zugangscode and not _lokaler_name():
            abort(400)
        if request.path in ("/gesund", "/anmelden") or request.path.startswith("/statisch/"):
            return None
        # Am Rechner selbst braucht das Programm keinen Code, auch wenn es im Heimnetz offen ist.
        am_rechner = programm is not None and _lokal() and _lokaler_name()
        if zugangscode and not am_rechner and not hmac.compare_digest(request.cookies.get("druckreif", "").encode(), sitzungsmarke.encode()):
            if request.path.startswith("/api/"):
                abort(401)
            return redirect("/anmelden")
        if request.method not in ("GET", "HEAD") and request.headers.get("X-Druckreif") != "1":
            abort(403)
        return None

    @app.after_request
    def koepfe(antwort):
        antwort.headers.setdefault("X-Content-Type-Options", "nosniff")
        antwort.headers.setdefault("Referrer-Policy", "no-referrer")
        if antwort.mimetype == "text/html":
            antwort.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        return antwort

    @app.errorhandler(speicher.NichtGefunden)
    def nicht_gefunden(_fehler):
        return jsonify({"fehler": "Nicht gefunden."}), 404

    @app.errorhandler(speicher.Konflikt)
    def konflikt(_fehler):
        return jsonify({"fehler": "Das Werk wurde inzwischen an anderer Stelle geändert.", "konflikt": True}), 409

    @app.errorhandler(ValueError)
    def ungueltig(fehler):
        return jsonify({"fehler": str(fehler)}), 400

    @app.errorhandler(OverflowError)
    def zu_gross(_fehler):
        return jsonify({"fehler": "Eine Zahl ist zu groß."}), 400

    def _koerper() -> dict:
        daten = request.get_json(force=True, silent=True)
        if daten is None:
            daten = {}
        if not isinstance(daten, dict):
            raise ValueError("Erwartet wird ein JSON-Objekt.")
        return daten

    @app.errorhandler(Exception)
    def unerwartet(fehler):
        from werkzeug.exceptions import HTTPException
        if isinstance(fehler, HTTPException):
            return fehler
        app.logger.exception("Unerwarteter Fehler")
        return jsonify({"fehler": f"Interner Fehler: {type(fehler).__name__}: {fehler}"}), 500

    # ------------------------------------------------------------ Seiten

    @app.get("/")
    def start():
        return send_file(WURZEL / "vorlagen" / "oberflaeche.html", mimetype="text/html", max_age=0)

    @app.route("/anmelden", methods=["GET", "POST"])
    def anmelden():
        if not zugangscode:
            return redirect("/")
        fehler = ""
        if request.method == "POST":
            if hmac.compare_digest(request.form.get("code", "").strip().encode(), zugangscode.encode()):
                antwort = redirect("/")
                antwort.set_cookie("druckreif", sitzungsmarke, httponly=True, samesite="Strict", max_age=60 * 60 * 24 * 30)
                return antwort
            fehler = "<p class='fehler' id='code-fehler' role='alert'>Der Code stimmt nicht.</p>"
        seite = (WURZEL / "vorlagen" / "anmelden.html").read_text("utf-8")
        seite = seite.replace("<!--FEHLER-->", fehler)
        if fehler:
            seite = seite.replace('<input id="code"', '<input aria-invalid="true" aria-describedby="code-fehler" id="code"')
        return Response(seite, mimetype="text/html")

    @app.get("/gesund")
    def gesund():
        return jsonify({"ok": True, "stand": stand, "art": art})

    # ------------------------------------------------------------ Vorgaben

    @app.get("/api/vorgaben")
    def vorgaben():
        return jsonify({
            "typen": modell.TYPEN,
            "gattungen": modell.GATTUNG_VORGABE,
            "formate": {k: v["name"] for k, v in modell.FORMATE.items()},
            "formatmasse": {k: [v["breite"], v["hoehe"]] for k, v in modell.FORMATE.items()},
            "schriften": {k: {"name": v["name"], "beschreibung": v["beschreibung"], "datei": v["datei"]}
                          for k, v in modell.SCHRIFTEN.items()},
            "stile": modell.STILE,
            "satz_vorgabe": modell.SATZ_VORGABE,
            "druck_vorgabe": modell.DRUCK_VORGABE,
            "umschlag_stile": modell.UMSCHLAG_STILE,
            "druckdienste": {k: {"name": v["name"], "kurz": v["kurz"], "innen_beschnitt": v["innen_beschnitt"],
                                 "schnittmarken": v["schnittmarken"], "umschlag_beschnitt": v["umschlag_beschnitt"],
                                 "einschlag": v["hardcover"]["einschlag"], "barcode": v["barcode"],
                                 "pdfx": v["pdfx"].replace("pdf/x-1a", "PDF/X-1a").replace("pdf/x-3", "PDF/X-3")}
                             for k, v in druck.DIENSTE.items()},
            "ki_text": modell.KI_TEXT,
            "urheberrecht": modell.URHEBERRECHT,
            "bild_herkunft": modell.BILD_HERKUNFT,
            "fiktion": modell.FIKTION,
            "kurz": {"ki_text": rechte.KI_TEXT_KURZ, "urheberrecht": rechte.URHEBERRECHT_KURZ},
            "erklaerungen": {
                "ki_text": rechte.KI_TEXT_ERKLAERUNG,
                "urheberrecht": rechte.URHEBERRECHT_ERKLAERUNG,
                "bild_herkunft": rechte.BILD_HERKUNFT_ERKLAERUNG,
            },
            "quellen": rechte.QUELLEN,
            "stand": stand,
            "seite": aktualisierung.SEITE,
            "art": art,
            "programm": bool(programm) and _lokal(),
        })

    # ------------------------------------------------------------ Programm (nur installiert, nur von diesem Rechner)

    def _programm():
        if not programm or not _lokal():
            abort(404)
        return programm

    @app.get("/api/programm")
    def programm_status():
        return jsonify(_programm().status())

    @app.post("/api/programm/geweckt")
    def programm_geweckt():
        # Ein weiterer Doppelklick auf "Druckreif" (siehe programm._laufendes_wecken).
        return jsonify(_programm().geweckt())

    @app.post("/api/programm/beenden")
    def programm_beenden():
        return jsonify(_programm().beenden_gleich())

    @app.post("/api/programm/pruefen")
    def programm_pruefen():
        return jsonify(_programm().pruefen())

    @app.post("/api/programm/aktualisieren")
    def programm_aktualisieren():
        from .aktualisierung import AktualisierungsFehler
        try:
            _programm().aktualisieren()
        except AktualisierungsFehler as fehler:
            return jsonify({"fehler": str(fehler)}), 409
        return jsonify({"ok": True})

    @app.post("/api/programm/einstellung")
    def programm_einstellung():
        daten = _koerper()
        return jsonify(_programm().einstellung(daten.get("schluessel", ""), daten.get("wert")))

    @app.post("/api/programm/sprachpaket")
    def programm_sprachpaket():
        return jsonify(_programm().sprachpaket(str(_koerper().get("aktion", ""))))

    # ------------------------------------------------------------ Rechtschreibung und Grammatik

    @app.errorhandler(sprache.SprachFehler)
    def sprachfehler(fehler):
        return jsonify({"fehler": str(fehler)}), 409

    @app.get("/api/sprache")
    def sprache_status():
        antwort = sprache.status()
        antwort["kann_laden"] = bool(programm) and _lokal()
        antwort["laden"] = programm.sprachpaket_stand() if antwort["kann_laden"] else None
        return jsonify(antwort)

    @app.post("/api/sprache/pruefen")
    def sprache_pruefen():
        daten = _koerper()
        texte = daten.get("texte")
        if not isinstance(texte, list) or len(texte) > 400:
            raise ValueError("Erwartet wird eine Liste von Texten.")
        if sum(len(str((t or {}).get("text") or "")) for t in texte if isinstance(t, dict)) > 2_000_000:
            raise ValueError("Zu viel Text auf einmal.")
        texte = [t for t in texte if isinstance(t, dict)]
        return jsonify({"ergebnisse": sprache.pruefe(
            texte, str(daten.get("sprache") or "de"), bool(daten.get("streng")), daten.get("typografie", True) is not False)})

    @app.get("/api/woerterbuch")
    def woerterbuch():
        return jsonify({"woerter": sprache.woerterbuch()})

    @app.post("/api/woerterbuch")
    def woerterbuch_aendern():
        daten = _koerper()
        dazu, weg = daten.get("dazu") or [], daten.get("weg") or []
        if not isinstance(dazu, list) or not isinstance(weg, list) or len(dazu) + len(weg) > 1000:
            raise ValueError("Erwartet werden Wortlisten.")
        return jsonify({"woerter": sprache.woerterbuch_aendern(dazu, weg)})

    @app.post("/api/programm/oeffnen")
    def programm_oeffnen():
        _programm().oeffnen(str(_koerper().get("was", "")))
        return jsonify({"ok": True})

    # ------------------------------------------------------------ Werke

    def _ins_projekt(kennungen, projekt):
        """Neue Werke gleich in das Projekt stellen, aus dem sie angelegt wurden."""
        if projekt:
            for kennung in kennungen:
                projekte.zuordnen(kennung, str(projekt))

    @app.get("/api/werke")
    def werke():
        zuordnung = projekte.zuordnung()
        liste = speicher.liste()
        for werk in liste:
            werk["projekt"] = zuordnung.get(werk["id"], "")
        return jsonify(liste)

    @app.post("/api/werke")
    def werk_neu():
        daten = _koerper()
        projekte.pruefe(daten.get("projekt"))
        werk = modell.neues_werk(modell.TYP_ALIAS.get(daten.get("typ"), daten.get("typ", "kurzgeschichte")),
                                 daten.get("titel", ""))
        neu = speicher.speichere(werk)
        _ins_projekt([neu["id"]], daten.get("projekt"))
        return jsonify(neu), 201

    @app.post("/api/werke/<kennung>/projekt")
    def werk_projekt(kennung):
        projekt = _koerper().get("projekt") or None
        projekte.zuordnen(kennung, projekt)
        return jsonify({"id": kennung, "projekt": projekt or ""})

    # ------------------------------------------------------------ Projekte

    @app.get("/api/projekte")
    def projekte_liste():
        return jsonify(projekte.liste())

    @app.post("/api/projekte")
    def projekt_neu():
        return jsonify(projekte.anlegen(_koerper().get("name"))), 201

    @app.put("/api/projekte/<kennung>")
    def projekt_umbenennen(kennung):
        return jsonify(projekte.umbenennen(kennung, _koerper().get("name")))

    @app.delete("/api/projekte/<kennung>")
    def projekt_loeschen(kennung):
        projekte.loeschen(kennung)
        return jsonify({"ok": True})

    @app.get("/api/werke/<kennung>")
    def werk_lesen(kennung):
        return jsonify(speicher.lade(kennung))

    @app.put("/api/werke/<kennung>")
    def werk_schreiben(kennung):
        if not speicher.existiert(kennung):
            raise speicher.NichtGefunden(kennung)
        daten = _koerper()
        daten["id"] = kennung
        ueberschreiben = daten.pop("ueberschreiben", None) is True
        basis = daten.get("fassung") if isinstance(daten.get("fassung"), int) and not isinstance(daten.get("fassung"), bool) else None
        return jsonify(speicher.speichere(daten, basis=None if ueberschreiben else basis, ueberschreiben=ueberschreiben))

    @app.put("/api/werke/<kennung>/titel")
    def werk_titel(kennung):
        """Nur den Titel aendern (Umbenennen in Seitenleiste und Bibliothek):
        Laden und Speichern geschehen hier unter einem Zug, nichts anderes wird ueberschrieben."""
        titel = str(_koerper().get("titel") or "").strip()
        for versuch in range(3):
            werk = speicher.lade(kennung)
            werk["titel"] = titel
            try:
                return jsonify(speicher.speichere(werk, basis=werk["fassung"]))
            except speicher.Konflikt:
                if versuch == 2:
                    raise
        raise speicher.Konflikt(kennung)

    @app.post("/api/datumsfolge")
    def datumsfolge():
        """Reihenfolge freier Datumsangaben, genau wie im Satz (stabil sortiert)."""
        daten = _koerper().get("daten")
        if not isinstance(daten, list) or len(daten) > 10000:
            return jsonify({"fehler": "Liste von Datumsangaben erwartet."}), 400
        return jsonify(sorted(range(len(daten)), key=lambda i: modell.sortierschluessel(str(daten[i] or ""))))

    @app.delete("/api/werke/<kennung>")
    def werk_loeschen(kennung):
        speicher.loesche(kennung)
        projekte.vergessen(kennung)
        return jsonify({"ok": True})

    @app.post("/api/werke/<kennung>/kopie")
    def werk_kopieren(kennung):
        werk = speicher.lade(kennung)
        werk["id"] = None
        werk["titel"] = (werk["titel"] or "Ohne Titel") + " (Kopie)"
        neu = speicher.speichere(werk)
        speicher.bilder_kopieren(kennung, neu["id"])
        _ins_projekt([neu["id"]], projekte.zuordnung().get(kennung))
        return jsonify(neu), 201

    @app.post("/api/einlesen")
    def einlesen_route():
        daten = _koerper()
        projekte.pruefe(daten.get("projekt"))
        ziel = speicher.lade(daten["in_werk"]) if daten.get("in_werk") else None
        typ = ziel["typ"] if ziel else (daten.get("typ") or None)
        dateien = daten.get("dateien") if isinstance(daten.get("dateien"), list) else None
        werke_neu = einlesen.erkenne_und_lies(daten.get("text", ""), typ, daten.get("html"),
                                              [str(d) for d in dateien] if dateien else None, anhaengen=bool(ziel))
        if not werke_neu:
            raise ValueError("Darin steht kein Werk, das Druckreif übernehmen kann.")
        if ziel:
            # In ein bestehendes Werk anhaengen statt ein neues anzulegen -
            # Kapitel werden zu Eintraegen und umgekehrt, nichts geht verloren.
            for werk in werke_neu:
                if ziel["typ"] == "chronik":
                    ziel["eintraege"].extend(werk["eintraege"] or modell.als_eintraege(werk["teile"]))
                else:
                    ziel["teile"].extend(werk["teile"] or modell.als_teile(werk["eintraege"]))
            return jsonify({"werke": [speicher.speichere(ziel)["id"]]})
        ergebnis = [speicher.speichere(werk)["id"] for werk in werke_neu]
        _ins_projekt(ergebnis, daten.get("projekt"))
        return jsonify({"werke": ergebnis}), 201

    @app.post("/api/einlesen/paket")
    def einlesen_paket():
        """Werkpakete (.druckreif.zip aus „Werk sichern“): Werk und Bilder -
        oder ZIP-Dateien, in denen ein oder mehrere Werkpakete liegen."""
        dateien = request.files.getlist("paket")
        if not dateien:
            raise ValueError("Keine Datei übergeben.")
        projekte.pruefe(request.form.get("projekt") or None)
        pakete = []
        for datei in dateien:                       # erst alles lesen, dann anlegen
            try:
                pakete += _pakete_lesen(datei.read())
            except ValueError as fehler:
                if len(dateien) == 1:
                    raise
                raise ValueError(f"{datei.filename}: {fehler}") from fehler
        ergebnis = []
        for werk, bilder_ in pakete:
            neu = speicher.speichere(werk)
            for name, daten in bilder_:
                speicher.bild_einsetzen(neu["id"], name, daten)
            ergebnis.append(neu["id"])
        _ins_projekt(ergebnis, request.form.get("projekt") or None)
        return jsonify({"werke": ergebnis}), 201

    @app.post("/api/einlesen/word")
    def einlesen_word():
        """Word-Dokumente (.docx): je Datei ein Werk, samt Bildern. ``ansehen``
        legt nichts an und meldet nur, was Druckreif erkannt hat; ``typ`` und
        ``ebene`` (Überschriftenebene der Kapitel) gehen vor der Erkennung;
        ``in_werk`` hängt die Kapitel an ein bestehendes Werk an."""
        dateien = request.files.getlist("datei")
        if not dateien:
            raise ValueError("Keine Datei übergeben.")
        projekt = request.form.get("projekt") or None
        projekte.pruefe(projekt)
        ziel = speicher.lade(request.form["in_werk"]) if request.form.get("in_werk") else None
        ebene = request.form.get("ebene", "")
        typ = ziel["typ"] if ziel else request.form.get("typ") or None
        gelesen = []
        for datei in dateien:                       # erst alles lesen, dann anlegen
            name = (datei.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
            try:
                dok = word.lies(datei.read())
            except word.WordFehler as fehler:
                raise ValueError(f"{name}: {fehler}" if len(dateien) > 1 else str(fehler)) from fehler
            werk, bericht = gliederung.baue(dok, typ, int(ebene) if ebene.isdecimal() else None, name, anhaengen=bool(ziel))
            gelesen.append((werk, dok["bilder"], {**bericht, "datei": name, "bilder": len(dok["bilder"])}))
        if request.form.get("ansehen"):
            return jsonify({"berichte": [bericht for _, _, bericht in gelesen]})
        ergebnis = []
        for werk, bilder_, _ in gelesen:
            if ziel:
                _word_anhaengen(ziel, werk, bilder_)
                continue
            neu = speicher.speichere(werk)
            for name, daten in bilder_.items():
                speicher.bild_einsetzen(neu["id"], name, daten)
            ergebnis.append(neu["id"])
        if ziel:
            return jsonify({"werke": [speicher.speichere(ziel)["id"]]})
        _ins_projekt(ergebnis, projekt)
        return jsonify({"werke": ergebnis}), 201

    @app.get("/api/muster/<typ>.docx")
    def musterdokument(typ):
        if typ not in muster.MUSTER:
            raise speicher.NichtGefunden(typ)
        name, daten = muster.dokument(typ)
        return send_file(io.BytesIO(daten), as_attachment=True, download_name=name,
                         mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document")

    # ------------------------------------------------------------ Bilder

    @app.get("/api/werke/<kennung>/bilder")
    def bilder(kennung):
        return jsonify(speicher.bilder(kennung))

    @app.post("/api/werke/<kennung>/bilder")
    def bild_hochladen(kennung):
        if not speicher.existiert(kennung):
            raise speicher.NichtGefunden(kennung)
        namen = []
        for datei in request.files.getlist("bild"):
            inhalt = datei.read()
            _bild_pruefen(inhalt)
            namen.append(speicher.bild_ablegen(kennung, datei.filename or "bild.jpg", inhalt))
        return jsonify({"bilder": namen}), 201

    @app.get("/api/werke/<kennung>/bilder/<name>")
    def bild(kennung, name):
        pfad = speicher.bildpfad(kennung, name)
        if request.args.get("klein"):
            return Response(_vorschaubild(pfad), mimetype="image/jpeg", headers={"Cache-Control": "max-age=60"})
        return send_file(pfad, max_age=60)

    @app.get("/api/werke/<kennung>/bilder/<name>/info")
    def bild_info(kennung, name):
        from PIL import Image
        pfad = speicher.bildpfad(kennung, name)
        breite, hoehe = satz.bildgroesse(pfad)
        with Image.open(pfad) as datei:
            modus = datei.mode
        werk = speicher.lade(kennung)
        textbreite = satz.satzspiegel(werk["satz"])["textbreite"]
        return jsonify({"breite": breite, "hoehe": hoehe, "farbmodus": modus,
                        "dpi_textbreite": round(breite / (textbreite / 25.4)),
                        "max_breite_mm_300dpi": round(breite / 300 * 25.4)})

    @app.get("/api/eingang")
    def eingang():
        ordner = _eingang()
        return jsonify(sorted((p.name for p in ordner.iterdir()
                               if p.is_file() and p.suffix.lower() in speicher.BILDENDUNGEN),
                              key=lambda n: -(ordner / n).stat().st_mtime))

    @app.get("/api/eingang/<name>")
    def eingang_bild(name):
        pfad = _eingang_datei(name)
        return Response(_vorschaubild(pfad), mimetype="image/jpeg")

    @app.post("/api/werke/<kennung>/bilder/aus-eingang")
    def aus_eingang(kennung):
        if not speicher.existiert(kennung):
            raise speicher.NichtGefunden(kennung)
        name = _koerper().get("name", "")
        pfad = _eingang_datei(name)
        inhalt = pfad.read_bytes()
        _bild_pruefen(inhalt)   # wie beim Hochladen: eine kaputte Datei kommt nicht ins Werk
        return jsonify({"bilder": [speicher.bild_ablegen(kennung, pfad.name, inhalt)]}), 201

    # ------------------------------------------------------------ Satz

    def _werk_fuer_vorschau(kennung):
        werk = speicher.lade(kennung)
        nur = request.args.get("nur")
        if nur == "anfang":
            # Fuer Angaben und Gestaltung: Titelei, Impressum und die ersten
            # beiden Kapitel - zeigt alles Einstellbare, ohne das ganze Buch zu setzen.
            werk["_zeitleiste_ganz"] = modell.zeitleiste(werk)
            werk["teile"] = werk["teile"][:2]
            werk["eintraege"] = werk["_zeitleiste_ganz"][:2]
            werk["satz"]["zeitleiste_sortieren"] = False
            werk["nachwort"] = ""
        elif nur:
            # Nur ein Kapitel/Eintrag: schnell, ohne Titelei.
            stelle = next((i for i, t in enumerate(werk["teile"]) if t["id"] == nur), None)
            if stelle is not None and werk["typ"] != "chronik":
                # Nummer und Oberthema wie im ganzen Buch (Tagebuch „Abschnitt III“, Band „II“)
                davor = werk["teile"][:stelle]
                gruppen = [t["gruppe"] for t in davor if t.get("gruppe")]
                werk["_erste_nummer"] = stelle + 1
                werk["_gruppen_vorher"] = sum(1 for i, g in enumerate(gruppen) if i == 0 or g != gruppen[i - 1])
                werk["_gruppe_vorher"] = gruppen[-1] if gruppen else None
            werk["teile"] = [t for t in werk["teile"] if t["id"] == nur] or werk["teile"]
            if werk["typ"] == "chronik":
                auswahl = [e for e in werk["eintraege"] if e["id"] == nur]
                werk["eintraege"] = auswahl or werk["eintraege"]
            werk["satz"]["titelei"] = False
            werk["satz"]["inhaltsverzeichnis"] = False
            werk["vorbemerkung"] = werk["nachwort"] = ""
        return werk

    @app.get("/api/werke/<kennung>/vorschau.pdf")
    def vorschau(kennung):
        werk = _werk_fuer_vorschau(kennung)
        daten, kapitelseite = satz.vorschau(werk)
        return Response(daten, mimetype="application/pdf",
                        headers={"Cache-Control": "no-store", "Content-Disposition": "inline; filename=vorschau.pdf",
                                 "X-Kapitelseite": str(kapitelseite)})

    @app.get("/api/werke/<kennung>/umschlag-vorschau.pdf")
    def umschlag_vorschau(kennung):
        """Der Umschlag mit Hilfslinien (Falze, Beschnitt, sichere Zone) zur Ansicht."""
        werk = speicher.lade(kennung)
        return Response(druck.pdf(werk, hilfslinien=True), mimetype="application/pdf",
                        headers={"Cache-Control": "no-store", "Content-Disposition": "inline; filename=umschlag.pdf"})

    @app.get("/api/werke/<kennung>/umschlag")
    def umschlag_masse(kennung):
        """Masse des Umschlags - zum Vergleich mit dem Umschlagrechner des Druckdienstes."""
        werk = speicher.lade(kennung)
        seiten = druck.seitenzahl(werk)
        m = druck.masse(werk, seiten)
        return jsonify({"seiten": seiten, "ruecken": m["ruecken"], "breite": m["gesamt_b"], "hoehe": m["gesamt_h"],
                        "beschnitt": m["beschnitt"], "hardcover": m["hardcover"],
                        "ruecken_berechnet": druck.ruecken_mm({**werk, "druck": {**werk["druck"], "ruecken_mm": 0}}, seiten)})

    @app.get("/api/werke/<kennung>/rechtstexte")
    def rechtstexte(kennung):
        """Was im Impressum steht - fuer die Vorschau in der Oberflaeche."""
        werk = speicher.lade(kennung)
        imp = rechte.impressum(werk)
        return jsonify({"ki": imp["ki"], "vermerk": imp["vermerk"], "tdm": imp["tdm"], "fiktion": imp["fiktion"],
                        "verlag": imp["verlag"]})

    @app.get("/api/werke/<kennung>/pruefung")
    def pruefen(kennung):
        return jsonify(pruefung.pruefe(speicher.lade(kennung), mit_satz=request.args.get("satz") != "0"))

    @app.get("/api/werke/<kennung>/export/<art>")
    def export(kennung, art):
        werk = speicher.lade(kennung)
        stamm = _dateiname(werk)
        if art == "druck.pdf":
            inhalt, mime, name = satz.pdf(werk, "druck"), "application/pdf", f"{stamm}-druck.pdf"
        elif art == "umschlag.pdf":
            inhalt, mime, name = druck.pdf(werk), "application/pdf", f"{stamm}-umschlag.pdf"
        elif art == "bildschirm.pdf":
            inhalt, mime, name = satz.pdf(werk, "bildschirm"), "application/pdf", f"{stamm}-digital.pdf"
        elif art == "web.html":
            inhalt, mime, name = satz.html(werk, "web").encode("utf-8"), "text/html", f"{stamm}.html"
        elif art == "buch.epub":
            inhalt, mime, name = epub.baue(werk), "application/epub+zip", f"{stamm}.epub"
        elif art == "expose.pdf":
            inhalt, mime, name = expose.pdf(werk), "application/pdf", f"{stamm}-expose.pdf"
        elif art == "werk.json":
            inhalt = json.dumps(werk, ensure_ascii=False, indent=2).encode("utf-8")
            mime, name = "application/json", f"{stamm}.druckreif.json"
        elif art == "werk.zip":
            inhalt, mime, name = _werkpaket(werk), "application/zip", f"{stamm}.druckreif.zip"
        else:
            abort(404)
        return send_file(io.BytesIO(inhalt), mimetype=mime, as_attachment=request.args.get("ansehen") != "1",
                         download_name=name)

    return app


PAKET_HOECHSTENS = 2 * 1024 * 1024 * 1024   # ausgepackt; schuetzt vor praeparierten Archiven


def _werkpaket(werk: dict) -> bytes:
    """Werk und alle seine Bilder in einer Datei - die Sicherung, aus der
    Druckreif das Werk vollstaendig wiederherstellt, auch auf einem anderen Rechner."""

    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as paket:
        paket.writestr("werk.json", json.dumps({**werk, "id": None}, ensure_ascii=False, indent=2))
        for name in speicher.bilder(werk["id"]):
            # Bilder sind schon gepackt: unkomprimiert ablegen geht schneller und kostet nichts.
            paket.write(speicher.bildpfad(werk["id"], name), f"bilder/{name}", compress_type=zipfile.ZIP_STORED)
    return puffer.getvalue()


def _pakete_lesen(roh: bytes) -> list[tuple[dict, list[tuple[str, bytes]]]]:
    """Das Werkpaket selbst - oder die Werkpakete in einer ZIP-Datei darum
    herum, etwa einem gepackten Ordner mit Werkpaket, Bildern und Sicherung."""

    try:
        with zipfile.ZipFile(io.BytesIO(roh)) as huelle:
            innen = [e for e in huelle.infolist() if e.filename.lower().endswith(".druckreif.zip")
                     and not e.filename.startswith("__MACOSX/")]
            if "werk.json" in huelle.namelist():
                innen = []
            elif not innen:
                raise ValueError("In dieser ZIP-Datei liegt kein Werkpaket von Druckreif. Entpacke sie und öffne "
                                 "die Datensicherung (.json), das Buch-HTML oder den Text (.md) daraus.")
            if len(innen) > 50 or sum(e.file_size for e in innen) > PAKET_HOECHSTENS:
                raise ValueError("Die ZIP-Datei ist zu groß.")
            inhalte = [huelle.read(e) for e in innen] or [roh]
    except zipfile.BadZipFile as fehler:
        raise ValueError("Die Datei ist kein Werkpaket von Druckreif.") from fehler
    return [_paket_lesen(inhalt) for inhalt in inhalte]


def _paket_lesen(roh: bytes) -> tuple[dict, list[tuple[str, bytes]]]:
    try:
        paket = zipfile.ZipFile(io.BytesIO(roh))
    except zipfile.BadZipFile as fehler:
        raise ValueError("Die Datei ist kein Werkpaket von Druckreif.") from fehler
    with paket:
        eintraege = paket.infolist()
        if len(eintraege) > 5000 or sum(e.file_size for e in eintraege) > PAKET_HOECHSTENS:
            raise ValueError("Das Paket ist zu groß.")
        try:
            werke = einlesen.aus_json(paket.read("werk.json").decode("utf-8"))
        except KeyError as fehler:
            raise ValueError("Im Paket fehlt die Datei werk.json.") from fehler
        if len(werke) != 1:
            raise ValueError("Das Paket enthält kein einzelnes Druckreif-Werk.")
        bilder_ = []
        for eintrag in eintraege:
            name = eintrag.filename
            if not name.startswith("bilder/") or eintrag.is_dir():
                continue
            name = name[len("bilder/"):]
            if "/" in name or "\\" in name:
                continue
            daten = paket.read(eintrag)
            try:
                _bild_pruefen(daten)
            except ValueError:
                continue   # ein beschaedigtes Bild verhindert nicht das ganze Werk
            bilder_.append((name, daten))
    return werke[0], bilder_


def _word_anhaengen(ziel: dict, werk: dict, bilder: dict[str, bytes]) -> None:
    """Kapitel eines Word-Dokuments ans Ende von ``ziel`` setzen. Ein Bild, dessen
    Name im Werk schon vergeben ist, bekommt einen neuen - auch im Text."""

    namen = {name: speicher.bild_ablegen(ziel["id"], name, daten) for name, daten in bilder.items()}
    liste = werk["eintraege"] if ziel["typ"] == "chronik" else werk["teile"]
    for teil in liste:
        teil["text"] = re.sub(r"(!\[[^\]\n]*\]\()([^)\s]+)(\))", lambda t: t[1] + namen.get(t[2], t[2]) + t[3], teil["text"])
        if teil["bild"]:
            teil["bild"]["datei"] = namen.get(teil["bild"]["datei"], teil["bild"]["datei"])
    ziel["bilder"].update({namen[name]: angabe for name, angabe in werk["bilder"].items() if name in namen})
    ziel["eintraege" if ziel["typ"] == "chronik" else "teile"].extend(liste)


def _bild_pruefen(inhalt: bytes) -> None:
    from PIL import Image
    try:
        with Image.open(io.BytesIO(inhalt)) as bild:
            bild.verify()
    except Exception as fehler:  # noqa: BLE001
        raise ValueError("Die Datei ist kein lesbares Bild.") from fehler


def _vorschaubild(pfad: Path) -> bytes:
    from PIL import Image, ImageOps
    with Image.open(pfad) as bild:
        bild.draft("RGB", (480, 480))   # grosse JPEGs gleich verkleinert lesen: viel schneller
        bild = ImageOps.exif_transpose(bild).convert("RGB")
        bild.thumbnail((480, 480))
        puffer = io.BytesIO()
        bild.save(puffer, "JPEG", quality=82)
    return puffer.getvalue()


def _eingang() -> Path:
    ordner = Path(os.environ.get("DRUCKREIF_EINGANG", speicher.datenordner() / "eingang"))
    ordner.mkdir(parents=True, exist_ok=True)
    return ordner


def _lokal() -> bool:
    return request.remote_addr in ("127.0.0.1", "::1")


def _lokaler_name() -> bool:
    name = request.host.rsplit(":", 1)[0] if not request.host.endswith("]") else request.host
    return name.lower() in ("localhost", "127.0.0.1", "[::1]")


def _eingang_datei(name: str) -> Path:
    if not re.match(r"^[^/\\:]{1,200}$", name or "") or name.startswith("."):
        raise speicher.NichtGefunden(name)
    pfad = _eingang() / name
    if not pfad.is_file() or pfad.suffix.lower() not in speicher.BILDENDUNGEN:
        raise speicher.NichtGefunden(name)
    return pfad


def _dateiname(werk: dict) -> str:
    name = (werk.get("titel") or "werk").lower()
    for alt, neu in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        name = name.replace(alt, neu)
    return re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:60] or "werk"


def main() -> None:
    from waitress import serve

    adresse = os.environ.get("DRUCKREIF_ADRESSE", "127.0.0.1")
    port = int(os.environ.get("DRUCKREIF_PORT", "8091"))
    print(f"Druckreif ({STAND}) läuft auf http://{'localhost' if adresse in ('127.0.0.1', '0.0.0.0') else adresse}:{port}/")
    serve(erzeuge(), host=adresse, port=port, threads=6)


if __name__ == "__main__":
    main()

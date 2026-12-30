# Entwicklung

## Starten und testen

```sh
./start_lokal.sh                                  # Linux/macOS, braucht Python 3.10+ und Pango
pip install -r requirements-dev.txt
python -m pytest -q                               # Tests
python -m druckreif.referenz setzen /tmp/a        # Referenzsatz: fünf Werke als PDF
python -m druckreif.referenz vergleichen /tmp/a /tmp/b /tmp/bericht
```

## Was vor jeder Freigabe geprüft wird

Jeder Push nach `main` oder `claude/**` startet
[`druckreif.yml`](../.github/workflows/druckreif.yml):

1. **Tests und Referenzsatz** im Linux-Bild (`Dockerfile`, Debian mit Pango):
   fünf Werke über alle Werkarten, Formate, Schriften und Stile, mit Bildern,
   Titelei, Impressum, Bildnachweis und Exposé.
2. **Windows und Linux:** das Programm bauen und denselben Referenzsatz mit dem
   fertigen Programm setzen. Jede Seite muss gleich sein: Seitenzahl,
   Zeilenfall und die gerasterten Bildpunkte (`druckreif/referenz.py`).
3. **Installer:** installieren, starten, ein Werk einlesen, alle Ausgaben
   erzeugen, entfernen. Für Linux in frischen Umgebungen ohne Pango und
   Schriften (Debian 12 und 13, Ubuntu 24.04 und 26.04, Fedora;
   `linux/pruefen.py`). Auch die Installation per Befehl läuft dabei mit, samt
   einer verfälschten Datei, die abgelehnt werden muss.
4. **Lizenzen:** Fehlt zu einem mitgelieferten Bestandteil der Lizenztext,
   bricht der Bau ab (`paket/lizenzen.py`, `linux/laufzeit.py`).

Erst wenn alles stimmt und der Stand auf `main` liegt, erscheint er als Freigabe
`entwicklung`. Von dort holen ihn die Installationsbefehle und die installierten
Programme. Arbeitszweige werden genauso geprüft, aber nie ausgeliefert. Jede Woche
sieht [`wochenpruefung.yml`](../.github/workflows/wochenpruefung.yml) nach, ob die
Installation von außen noch klappt und ob in den Python-Paketen Lücken bekannt
geworden sind; schlägt sie fehl, legt sie ein Issue an. Damit der
Satz überall derselbe ist, bringt das Programm die Ersatzschriften und
Fontconfig-Regeln des Linux-Bilds mit; installierte Schriften spielen keine Rolle.

Das Sprachpaket (LanguageTool mit eigener Java-Laufzeit) baut
[`sprachpaket.yml`](../.github/workflows/sprachpaket.yml) aus `sprachpaket/pom.xml`.
Wie der Bau den Windows-Installer signiert, sobald ein Zertifikat da ist, steht
in [`windows/SIGNIEREN.md`](../windows/SIGNIEREN.md).

## Aufbau

```
druckreif/programm.py       Programm für Windows und Linux: Start, Infobereich, Einstellungen
druckreif/system.py         alles, was Windows und Linux unterscheidet (Ordner, Browser, Meldungen)
druckreif/aktualisierung.py neue Fassung von GitHub holen
druckreif/referenz.py       Referenzsatz und Satzvergleich
druckreif/app.py            Webserver (Flask + waitress), Schnittstelle /api
druckreif/modell.py         Werkarten, Formate, Schriften, Datenmodell, Datumsordnung
druckreif/word.py           Word-Dokumente (.docx) lesen: Absätze, Überschriften, Bilder, Fußnoten
druckreif/gliederung.py     aus einem gegliederten Dokument ein Werk machen (Titel, Kapitel, Werkart)
druckreif/muster.py         Musterdokumente für Word, zugleich Testdaten
druckreif/einlesen.py       HTML, Datensicherung des Digitalen Zwillings, Text/Markdown
druckreif/auszeichnung.py   einfache Schreibweise -> HTML
druckreif/satz.py           Satz mit WeasyPrint (CSS Paged Media)
druckreif/umbruch.py        Zeilenumbruch über den ganzen Absatz (Knuth-Plass)
druckreif/mikrotypografie.py, silbentrennung.py   deutsche Typografie und Trennung
druckreif/druck.py          Druckdienste, Umschlag, Strichcode, PDF/X
druckreif/epub.py           EPUB 3
druckreif/pruefung.py       Druckprüfung
druckreif/sprache.py        Rechtschreibung und Grammatik (LanguageTool), Wörterbuch, Sprachpaket
druckreif/rechte.py         Impressum, KI-Kennzeichnung, Urheberrecht, Bildnachweis
druckreif/expose.py         Exposé und Metadatenblatt für Verlage
druckreif/speicher.py       Ablage in Ordnern, Sicherungsstände, Papierkorb
druckreif/projekte.py       Projekte in der Seitenleiste
vorlagen/satz/              Buchvorlage, Impressum, Satz-CSS, Lese-Webseite, Exposé
vorlagen/oberflaeche.html, statisch/   Bedienoberfläche (ohne Build-Schritt)
installieren.ps1, installieren.sh      Installation per Befehl
paket/                      PyInstaller-Beschreibung, Einstieg und Lizenztexte für beide Systeme
windows/                    Laufzeit (Pango, Schriften) und Inno-Setup-Installer
linux/                      Laufzeit, Installer (setup.sh), Bau und Abnahme
werkzeuge/                  Musterbücher des Zwillings, Probe des Sprachpakets
sprachpaket/                Maven-Beschreibung und Lizenzhinweise des Sprachpakets
Dockerfile                  das Linux-Bild für den Referenzsatz
```

Daten liegen offen als JSON und Bilddateien im Werke-Ordner: `werke/<id>/`,
`projekte.json`, `woerterbuch.txt`.

Wie die Oberfläche aussieht und warum, steht in [GESTALTUNG.md](GESTALTUNG.md).

## Musterbücher des Digitalen Zwillings

In `tests/zwilling/` liegen Musterbücher aus den Buch-Generatoren des Digitalen
Zwillings, Sicherungen in allen drei Formen und alle Bausteine seines
Texte-Editors. Beim Einlesen darf davon kein Wort verloren gehen. Ändert sich
dort eine Buchvorlage:

```sh
node werkzeuge/zwilling_muster.js pfad/zu/index.html tests/zwilling
python -m pytest -q tests/test_zwilling.py
```

(`index.html` ist die Seite des Zwillings.)

## Beiträge

Fehlerberichte helfen am meisten. Vor einem größeren Pull Request bitte erst ein
Issue öffnen. Druckreif steht unter der [GNU General Public License, Version
3](../LICENSE). Mit einem Beitrag (Code, Text, Daten, Grafik) bestätigst du,
dass du ihn selbst geschaffen hast oder ihn beitragen darfst, und stellst ihn
unter dieselbe Lizenz (GPL-3.0-only). Deine eigenen Rechte an deinem Beitrag
bleiben dir.

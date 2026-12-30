<p align="center">
  <img src="statisch/icon.svg" width="72" height="72" alt="">
</p>
<h1 align="center">Druckreif</h1>
<p align="center">
  Aus einem fertigen Text ein sauber gesetztes Buch machen: für den Druck, als E-Book und als Lese-Webseite.<br>
  Ein Programm für Windows und Linux. Läuft auf dem eigenen Rechner, ohne Cloud, ohne Konto, ohne KI.
</p>
<p align="center">
  <a href="#installieren">Installieren</a> ·
  <a href="docs/HANDBUCH.md">Handbuch</a> ·
  <a href="#lizenz">Lizenz</a> ·
  <a href="#in-english">English</a>
</p>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/bilder/schreiben-dunkel.webp">
  <img src="docs/bilder/schreiben-hell.webp" alt="Druckreif: links die Werke, in der Mitte der Text einer Geschichte, rechts die gesetzte Buchseite">
</picture>

## Installieren

**Windows** (10 ab Version 1809 oder 11) – in PowerShell:

```powershell
irm https://raw.githubusercontent.com/FlorianBottermann-Noga/Druckreif/main/installieren.ps1 | iex
```

**Linux** (Ubuntu ab 24.04, Linux Mint ab 22, Debian ab 12, aktuelles Fedora) – im Terminal:

```sh
wget -qO- https://raw.githubusercontent.com/FlorianBottermann-Noga/Druckreif/main/installieren.sh | sh
```

Fehlt `wget`, etwa unter Fedora: `curl -fsSL` statt `wget -qO-`.

Danach öffnet sich Druckreif im Browser und steht auf dem Desktop und im
Startmenü. Du brauchst keine Administratorrechte und keine weiteren Programme,
nur einen 64-Bit-Rechner mit Intel- oder AMD-Prozessor.

<details>
<summary>Was der Befehl tut</summary>

Er lädt den Installer aus der
[aktuellen Freigabe](https://github.com/FlorianBottermann-Noga/Druckreif/releases/latest),
vergleicht seine Prüfsumme und startet ihn. Installiert wird nur in dein
Benutzerkonto. Du kannst das Skript vorher lesen:
[installieren.ps1](installieren.ps1), [installieren.sh](installieren.sh).

Lieber ohne Befehl? Lade `Druckreif-Setup.exe` oder `Druckreif-Setup.run` aus der
Freigabe. Die Windows-Datei startest du per Doppelklick; Windows warnt dann vor
einem unbekannten Herausgeber (*Weitere Informationen › Trotzdem ausführen*). Die
Linux-Datei startest du mit `sh Druckreif-Setup.run`.
</details>

**Aktualisieren:** Druckreif sieht beim Start selbst nach und installiert neue
Fassungen. Das lässt sich in den Einstellungen abschalten. Der Befehl von oben
aktualisiert ebenfalls.

**Entfernen:** unter Windows über *Einstellungen › Apps*, unter Linux mit
`sh ~/.local/share/druckreif/programm/deinstallieren.sh`. Deine Werke bleiben dabei erhalten.

## Was Druckreif kann

![Zwei aufgeschlagene Bücher, mit Druckreif gesetzt: ein Kurzgeschichtenband und eine Chronik mit Zeitleiste](docs/bilder/seiten.webp)

- **Vier Werkarten:** Kurzgeschichte, Kurzgeschichtenband, Chronik mit Zeitleiste und Tagebuchnovelle.
- **Text übernehmen:** aus Word, dem Browser oder einem Chat einfügen, oder eine Text- oder Markdown-Datei öffnen.
- **Satz wie im Buch:** Blocksatz mit gleichmäßigen Wortabständen über den ganzen Absatz, deutsche Silbentrennung
  und Anführungszeichen, Initialen, Kolumnentitel, Inhaltsverzeichnis, Titelei und Impressum.
- **Gestaltung:** sieben Buchformate, fünf Buchschriften, drei Stile. Die Vorschau zeigt die echte Buchseite.
- **Umschlag:** Vorderseite, Rücken und Rückseite in einer Datei, mit Strichcode aus der ISBN.
- **Druckdaten** als PDF/X, eingestellt auf BoD, Amazon KDP, tolino media, epubli oder die eigene Druckerei.
- **E-Book** (EPUB 3), **Lese-Webseite** mit Lesemodus und **Exposé** für Verlage.
- **Prüfen vor dem Druck:** zu kleine Bilder, fehlende Angaben, offene Anführungszeichen, dazu auf Wunsch
  Rechtschreibung und Grammatik mit LanguageTool auf dem eigenen Rechner.
- **KI-Kennzeichnung und Urheberrecht:** Angaben für Text und Bilder, die Druckreif passend ins Impressum setzt.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/bilder/gestalten-dunkel.webp">
  <img src="docs/bilder/gestalten-hell.webp" alt="Die Gestaltung: Stil und Buchformat wählen, rechts der Umschlag mit Hilfslinien">
</picture>

Wie alles funktioniert, steht im [Handbuch](docs/HANDBUCH.md).

## Deine Texte bleiben bei dir

Werke, Bilder und Einstellungen liegen als gewöhnliche Dateien auf deinem
Rechner. Druckreif sendet nichts davon, hat kein Konto und misst nichts. Ins
Netz geht es nur an zwei Stellen, beide Male zu GitHub: um nach einer neuen
Fassung zu sehen (abschaltbar) und um auf deinen Wunsch das Sprachpaket für die
Rechtschreibprüfung zu laden. Erreichbar ist Druckreif nur auf dem eigenen
Rechner, solange du es nicht selbst für das Heimnetz freigibst.

## Lizenz

Druckreif steht unter der [PolyForm Noncommercial License 1.0.0](LICENSE). Der
Quelltext ist offen einsehbar, aber nicht zur kommerziellen Nutzung freigegeben.

| Kostenlos erlaubt | Nur mit schriftlicher Erlaubnis |
|---|---|
| Privatpersonen, solange kein Geschäft dahintersteht: Hobby, Familie, Lernen | Nutzung in Unternehmen und für gewerbliche oder freiberufliche Arbeit |
| Behörden und andere öffentliche Einrichtungen | Druckreif oder Teile des Quelltexts verkaufen oder in ein Produkt einbauen |
| Schulen, Hochschulen und öffentliche Forschung | Druckreif als bezahlten Dienst anbieten oder damit Aufträge erledigen |
| Gemeinnützige Organisationen | Bücher setzen, die verkauft werden sollen |

Ändern und weitergeben darfst du Druckreif zu den erlaubten Zwecken, wenn der
Lizenztext und der Urheberhinweis dabeibleiben. Die Tabelle fasst nur zusammen;
verbindlich ist der [Lizenztext](LICENSE).

**Kommerzielle Nutzung: bitte vorher fragen.** Florian Bottermann-Noga steht einer
kommerziellen Nutzung grundsätzlich offen gegenüber, möchte aber vorher ausdrücklich
kontaktiert und um Einwilligung gebeten werden: per E-Mail an [mail@bottermann-noga.com](mailto:mail@bottermann-noga.com)
oder öffentlich als [Issue](https://github.com/FlorianBottermann-Noga/Druckreif/issues/new?template=kommerzielle-nutzung.md).
Beschreibe kurz, was du vorhast. Dieser Hinweis ist noch keine Erlaubnis: Ohne
ausdrückliche schriftliche Zusage ist kommerzielle Nutzung nicht erlaubt.

Schriften, Trennmuster und mitgelieferte Bibliotheken haben eigene Lizenzen:
[LIZENZEN-DRITTER.md](LIZENZEN-DRITTER.md).

## Mitmachen und Fehler melden

Fehler und Wünsche gern als [Issue](https://github.com/FlorianBottermann-Noga/Druckreif/issues).
Bitte hänge keine unveröffentlichten Texte an, denn Issues sind öffentlich. Wie
Druckreif aufgebaut ist und geprüft wird, steht in [docs/ENTWICKLUNG.md](docs/ENTWICKLUNG.md).

## Kontakt

Florian Bottermann-Noga<br>
Im Hufschmied 8<br>
45894 Gelsenkirchen<br>
Nordrhein-Westfalen, Deutschland

E-Mail: [mail@bottermann-noga.com](mailto:mail@bottermann-noga.com)<br>
Website: [bottermann-noga.com](https://bottermann-noga.com)

## In English

Druckreif ("ready for print") turns a finished manuscript into a properly
typeset book: print PDF (PDF/X), cover, EPUB 3 and a reading web page. It runs
locally on Windows and Linux, without cloud, account or AI. The interface and
the manual are in German, and the typography follows German conventions.

Install it with the commands [above](#installieren). Druckreif is source-available
under the [PolyForm Noncommercial License 1.0.0](LICENSE): free for private,
educational, charitable and government use. Commercial use, including selling
the software, parts of its code or books made with it, requires prior written
permission. The author is open to commercial use in principle, but asks to be
contacted expressly beforehand and asked for consent: mail@bottermann-noga.com
([contact details](#kontakt)).

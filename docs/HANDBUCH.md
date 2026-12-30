# Handbuch

Druckreif macht aus einem fertigen Entwurf (Kurzgeschichte, Kurzgeschichtenband
oder Roman, Chronik, Tagebuchnovelle) ein sauber gesetztes Buch: für den Druck,
als E-Book und als Lese-Webseite. Der Entwurf kann einfach ein Word-Dokument sein. Installieren und Lizenz stehen im [README](../README.md),
der Aufbau des Programms in [ENTWICKLUNG.md](ENTWICKLUNG.md).

- [Vom Word-Dokument zum Buch](#vom-word-dokument-zum-buch)
- [Was Druckreif übernimmt](#was-druckreif-übernimmt)
- [Die Oberfläche](#die-oberfläche)
- [Arbeiten mit Druckreif](#arbeiten-mit-druckreif)
- [Installieren, aktualisieren, umziehen](#installieren-aktualisieren-umziehen)
- [Texte aus dem Digitalen Zwilling](#texte-aus-dem-digitalen-zwilling)
- [Sicherheit](#sicherheit)

## Vom Word-Dokument zum Buch

**In Kürze:** Gib in Word dem Buchtitel die Formatvorlage „Titel“ und jedem
Kapitel „Überschrift 1“. In Druckreif: *Neues Werk*, Dokument öffnen oder
hineinziehen, nachsehen, was erkannt wurde, *Übernehmen*.

Die Formatvorlagen stehen in Word auf der Registerkarte *Start*. Wie groß oder
bunt die Überschriften im Dokument aussehen, ist gleich: Druckreif übernimmt
den Aufbau, nicht das Aussehen. Schrift, Ränder und Seitenzahlen setzt es neu.

Am leichtesten geht es mit einem **Musterdokument**: Im Dialog „Neues Werk“
gibt es für jede Werkart eines zum Herunterladen. Du ersetzt den Text durch
deinen und öffnest die Datei wieder in Druckreif.

### Was woran erkannt wird

| In Word | In Druckreif |
|---|---|
| Formatvorlage „Titel“, „Untertitel“ | Titel und Untertitel des Buchs |
| darunter „von Vorname Nachname“, „Roman“, „Für …“ | Autor, Gattung, Widmung |
| Überschrift 1 | ein Kapitel (in der Chronik ein Eintrag) |
| Überschrift 1 nur als „Teil I“, darunter Überschrift 2 mit Text | Oberthema und seine Kapitel |
| Überschriften darunter | Zwischentitel im Kapitel |
| Überschrift „Vorwort“, „Nachwort“, „Danksagung“ | eigene Seite vor oder nach dem Hauptteil |
| Überschrift „Widmung“, „Impressum“, „Klappentext“, „Über die Autorin“ | das Feld in Druckreif, das dafür da ist |
| Inhaltsverzeichnis | entfällt, Druckreif setzt es selbst mit den richtigen Seitenzahlen |
| kursiv, fett | kursiv, fett |
| `* * *` oder eine Linie zwischen zwei Absätzen | Szenenwechsel |
| Formatvorlage „Zitat“ | eingerücktes Zitat |
| Bild gleich unter der Kapitelüberschrift | Bild am Kapitelanfang |
| Bild mitten im Text | Bild an dieser Stelle |
| Bild auf der Titelseite | Titelbild für Umschlag und E-Book |
| Beschriftung unter dem Bild | Bildunterschrift |
| Fußnoten und Endnoten | „Anmerkungen“ am Ende ihres Kapitels |

Steht im Dokument kein Titel, nimmt Druckreif die einzige oberste Überschrift,
sonst die erste kurze Zeile, sonst den Dateinamen.

### Welches Buch daraus wird

| Die Kapitelüberschriften lauten … | Werkart |
|---|---|
| „1903 – Der Bahnhof“, „Oktober 1921: Die Brücke“, „1961–1964“ | **Chronik** mit Zeitleiste |
| „3. März 2031“, „Montag, 4. März“ | **Tagebuch** |
| „Die Schleuse“, „Kapitel 2“, „Der Kiosk“ | **Kurzgeschichtenband / Roman** |
| gar nicht vorhanden, oder nur „1“, „2“, „3“ | **Kurzgeschichte** |

Eine Chronik darf auch zwei Ebenen haben (Überschrift 1 „1903“, Überschrift 2
„3. Mai – Der Bahnhof“) oder aus einer Tabelle mit Datum und Ereignis bestehen.

Vor dem Übernehmen zeigt Druckreif Titel, Werkart, jedes Kapitel mit seiner
Länge und was dir auffallen sollte. Stimmt etwas nicht, wählst du dort die
**Werkart** oder die Überschrift, mit der **ein Kapitel beginnt**. Alles
andere lässt sich danach im Werk ändern; das Word-Dokument bleibt, wie es ist.

### Gut zu wissen

* **Format.** Druckreif liest `.docx`, wie Word, LibreOffice und Google Docs es
  speichern. Das alte Format `.doc` und Dokumente mit Passwort speicherst du
  vorher neu, ein PDF geht nicht.
* **Ohne Formatvorlagen** geht es oft auch: Dann gelten kurze Zeilen, die fett
  oder größer gesetzt sind, als Überschriften. Druckreif sagt dazu, dass es
  geraten hat.
* **Bilder** verkleinert Word beim Speichern gern. Für den Druck brauchst du
  300 dpi: Schalte in Word unter *Datei › Optionen › Erweitert › Bildgröße
  und -qualität* die Option *Bilder nicht in Datei komprimieren* ein, bevor du
  sie einfügst. Oder tausche das Bild in Druckreif gegen das Original.
* **Änderungen nachverfolgen:** Druckreif nimmt den Text, als wären alle
  Änderungen angenommen. Kommentare bleiben weg.
* **Tabellen** werden zu Textzeilen, denn Druckreif setzt Erzähltexte. Auch
  Spalten, Textfarben und Formeln gibt es nicht.
* **Mehrere Dokumente** auf einmal: Jedes wird ein eigenes Werk. Soll ein
  Dokument in ein vorhandenes Werk, öffne es dort mit *Text anhängen…* unten im
  Navigator.
* **Kopieren und Einfügen** aus Word geht ebenso. Fußnoten und Bilder kommen
  nur mit, wenn du das Dokument öffnest.

## Was Druckreif übernimmt

Wenn ein Werk in Druckreif ankommt, ist die schöpferische Arbeit getan. Was
fehlt, ist Handwerk mit festen Regeln. Das kann ein Programm genau und
wiederholbar, ohne KI:

| Aufgabe | Wie Druckreif sie löst |
|---|---|
| Typografie | Deutsche Anführungszeichen „…“, Gedankenstriche, geschützte Leerzeichen (z. B., 20 km), Auslassungspunkte |
| Silbentrennung | Deutsche Trennmuster aus dem TeX-Projekt (trennt an der Wortfuge: Grund-stücks, Ur-instinkt), ab 5 Buchstaben, kein einzelner Buchstabe zwischen zwei Trennstellen, höchstens drei Trennstriche untereinander; Web- und Mailadressen werden nie getrennt, sondern nach dem Schrägstrich umbrochen |
| Zeilenumbruch | Über den ganzen Absatz nach dem Verfahren von Knuth und Plass (TeX): gleichmäßige Wortabstände, wenig Trennungen, gemessen mit denselben Schriften wie der Satz und am fertigen Satz geprüft |
| Satzspiegel | Klassische Ränder (Bund schmal, außen breit, Fuß größer als Kopf), Kolumnentitel, Seitenzahlen außen, Kapitel beginnen rechts |
| Buchaufbau | Schmutztitel, Haupttitel, Impressum, Widmung, Inhaltsverzeichnis mit Seitenzahlen, Vorbemerkung, Nachwort |
| Zeitleiste | Einträge nach Datum ordnen („1989“, „9. November 1989“, „Frühjahr 1961“, „44 v. Chr.“), Jahresachse über jedem Kapitel oder kompakte Zeitleiste |
| Bilder | Bildgröße in dpi bezogen auf die tatsächliche Druckbreite prüfen; Bildunterschrift, Lage (vor/nach dem Text, neben dem Text, ganzseitig auf eigener Seite ohne Kolumnentitel); ein Bild am Kapitelanfang wird so weit verkleinert, dass Überschrift, Bild und die ersten Zeilen zusammen auf der Seite stehen |
| Rechtschreibung und Grammatik | LanguageTool – Wörterbücher und Grammatikregeln für Deutsch und Englisch, ohne KI – auf dem eigenen Rechner (Sprachpaket, einmal zu laden); was Druckreif beim Satz ohnehin richtet (Anführungszeichen, Striche, Leerzeichen), wird nicht gemeldet |
| Druckprüfung | Fehlende Bilder, zu geringe Auflösung, doppelte Wörter, offene Anführungszeichen und Klammern, Entwurfsmarken wie [TODO], fehlende Daten, leere Einträge, fast leere letzte Seiten eines Kapitels, Seitenzahl in 4er-Lagen, Rückenbreite für den Umschlag |
| Ausgabe | Druck-PDF und Umschlag als PDF/X nach den Vorgaben des Druckdienstes (Beschnitt, Farbprofil, Rückenbreite, Strichcode), Digital-PDF mit verlinktem Inhalt, EPUB 3 (geprüft mit EPUBCheck), Lese-Webseite als eine Datei |

## Die Oberfläche

Druckreif ist wie ein Buchsatzprogramm aufgebaut (Vorbilder: Vellum, Atticus,
Reedsy Studio). Die Grundsätze stehen in [GESTALTUNG.md](GESTALTUNG.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="bilder/werke-dunkel.webp">
  <img src="bilder/werke-hell.webp" alt="Alle Werke als Buchumschläge, links die Seitenleiste mit Projekten und Werken">
</picture>

* **Seitenleiste links.** Oben *Neues Werk* und *Alle Werke*, darunter die
  **Projekte** (wie Projekte in Chat-Apps: ein Name, unter dem Werke stehen,
  etwa eine Reihe oder ein Thema) und die **Werke** ohne Projekt; unten das
  Zahnrad für die **Einstellungen**. Ein Werk kommt per Ziehen auf ein
  Projekt oder über ⋯ → *In Projekt verschieben* hinein; auf „Werke“
  gezogen nimmt man es wieder heraus. ⋯, Rechtsklick oder die Menütaste
  öffnen das Menü einer Zeile (Umbenennen, Kopie anlegen, Projekt,
  Papierkorb), F2 benennt um, Entf löscht. Ein gelöschtes Projekt nimmt
  keine Werke mit, sie stehen danach ohne Projekt. Die Leiste lässt sich
  einklappen (dann eine schmale Symbolleiste) und am Rand breiter oder
  schmaler ziehen; Doppelklick auf den Rand setzt die Breite zurück.
  In schmalen Fenstern klappt sie über den Inhalt.
* **Werke.** *Alle Werke* und jedes Projekt zeigen die Werke als
  Buchumschläge: mit Titelbild oder als typografischer Umschlag in Format
  und Akzentfarbe des Werks. **Neues Werk** bietet zwei Wege: *Text
  übernehmen* (ein Word-Dokument oder eine andere Datei öffnen, hineinziehen
  oder Text einfügen) oder *leer beginnen* mit einer der vier Werkarten; gibt es Projekte,
  wählt man gleich eines (auf einer Projektseite ist es vorgewählt).
* **Einstellungen** (Zahnrad unten links): eine Seite mit Bereichen –
  *Aktualisierung*, *Rechtschreibung*, *Ordner und Daten*, *Heimnetz* und
  *Über Druckreif*. Esc oder ‹ führt dorthin
  zurück, wo man herkam, auch an dieselbe Stelle im offenen Werk.
* **Drei Arbeitsschritte** oben in der Mitte: **Inhalt**, **Gestaltung**,
  **Veröffentlichung**. Die Aufteilung bleibt immer gleich: links der
  Navigator, in der Mitte die Arbeitsfläche, rechts die Vorschau. Die
  Vorschau lässt sich ausblenden und in der Breite ziehen; Druckreif merkt
  sich beides.
  * *Inhalt:* „Titel & Angaben“ (Werkart, Titel, Autor, Gattung, ISBN,
    Titelbild, daneben der Umschlag), „Widmung, Vor- & Nachwort“ und
    darunter die Einträge, Geschichten oder Abschnitte.
  * *Gestaltung* und *Veröffentlichung* sind je eine Seite mit Abschnitten;
    der Navigator springt hin und zeigt, wo man gerade ist. Bei
    Veröffentlichung zeigt ein Punkt je Abschnitt, ob noch etwas fehlt.
* **Kopfleiste:** links Projekt, Werkart und Titel des offenen Werks, oben
  rechts Vorschau, Bilder, Lesen, **Prüfen** (mit der Zahl der Punkte; ein
  Klick auf einen Befund springt an die Stelle) und **Exportieren** (Druck,
  Digital, Verlag und Sicherung).
* **Erklärungen.** Wo ein Fachbegriff steht (Wendepunkt, Kolumnentitel,
  Beschnittzugabe, Synopsis …), öffnet ein kleines i daneben ein Fenster,
  das in zwei, drei einfachen Sätzen sagt, was die Einstellung bewirkt.
* **Hell und dunkel** folgt der Einstellung des Rechners.

## Arbeiten mit Druckreif

* **Text übernehmen.** Unter *Neues Werk* ein
  [Word-Dokument](#vom-word-dokument-zum-buch), einfachen Text, Markdown, HTML
  oder ein gesichertes Werk öffnen, oder Text einfügen. Druckreif bestimmt die
  Werkart aus den Überschriften; du kannst sie auch selbst wählen. In Markdown
  wird ein Bild gleich unter einer Überschrift (`![Bildidee](bild.jpg)`) der
  Bildplatz des Kapitels, der Text in den Klammern seine Bildidee.
* **Werk sichern** (unter „Exportieren“) legt Text, Einstellungen und alle
  Bilder in eine Datei (`.druckreif.zip`). „Datei öffnen…“ im Dialog „Neues
  Werk“ stellt das Werk daraus vollständig wieder her, auch auf einem anderen
  Rechner. Auch eine ZIP-Datei, in der Werkpakete liegen (ein gepackter
  Ordner), lässt sich so öffnen: Druckreif übernimmt jedes Werkpaket darin.
  Mehrere ZIP-Dateien lassen sich auf einmal auswählen.
* **Zeitleiste bearbeiten.** Einträge anlegen (+ im Navigator), entfernen, mit
  der Maus oder mit Alt+↑/↓ verschieben, mit ⇅ nach Datum ordnen. Ein Eintrag
  hat Datum, Zusatz (z. B. „Winter 2038 · Zehn Jahre später“), Titel, Text
  und Bild und kann als Wendepunkt hervorgehoben werden.
* **Text per Kopieren und Einfügen.** Formatierungen aus Word oder dem Browser
  werden in eine einfache Schreibweise übersetzt:

  | Schreibweise | Ergebnis |
  |---|---|
  | Leerzeile | neuer Absatz |
  | `*kursiv*`, `**fett**` | *kursiv*, **fett** |
  | `***` oder `* * *` | Szenenwechsel ⁂ |
  | `## Zwischentitel` | Zwischenüberschrift |
  | `### Montag, 3. März` | Datumszeile (Tagebuch) |
  | `> Zitat` | eingerücktes Zitat |
  | `![Unterschrift](bild.jpg)` | Bild mitten im Text |

* **Bilder.** Entweder im Browser hochladen (Bilder → hierher ziehen) oder in
  den Ordner `eingang` im Werke-Ordner legen, etwa über eine Netzwerkfreigabe; dann erscheinen sie unter „Bilder-Eingang“.
  Ein Bild ersetzt einen Bildplatz aus dem Entwurf; die Bildidee bleibt als
  Notiz stehen. Sind die Bilder in der Reihenfolge des Buchs benannt
  (`00-titelbild.jpg`, `01-…`, `02-…`), füllt „Offene Bildplätze füllen“ im
  Fenster „Bilder des Werks“ alle Plätze mit einem Klick; ein Name mit
  „titel“, „cover“ oder „umschlag“ wird das Titelbild.
* **Satz.** Blocksatz mit deutscher Silbentrennung, höchstens drei
  Trennstriche untereinander, keine Hurenkinder und Schusterjungen.
  Umbrochen wird über den ganzen Absatz, wie in TeX oder dem Absatz-Setzer
  von InDesign: Druckreif wägt alle Umbruchstellen eines Absatzes
  gegeneinander ab und nimmt die Folge mit den gleichmäßigsten
  Wortabständen, wenigen Trennungen und ohne Trennleitern – aber nur, wo
  sie deutlich besser ist als der Zeile-für-Zeile-Umbruch, keine Zeile
  lockerer wird und der Absatz nicht länger. Eine einzelne Silbe als letzte
  Zeile („geöff-/net.“) vermeidet Druckreif, auch wenn eine andere Zeile
  dafür ein wenig lockerer wird. Zeilen neben einem Initial oder
  Bild bleiben dabei, wie sie sind.
  Das Initial reicht über zwei Zeilen: oben bündig mit den Kapitälchen, unten
  auf der Grundlinie, berechnet aus den Maßen der gewählten Schrift.
  Bleibt trotzdem eine sehr lockere Zeile (Wortabstand um mehr als ½ Geviert
  gedehnt), gleicht Druckreif sie aus, wie es ein Setzer täte: Der Absatz wird um eine
  Spur enger oder weiter gesetzt (höchstens 0,04 Geviert Wortabstand, 0,01 Geviert Laufweite), und
  nur, wenn er dadurch nicht länger wird. Beides merkt sich Druckreif,
  solange es läuft – beim nächsten Setzen geht es schneller.
* **Gestaltung.** Sieben Buchformate (A5, Taschenbuch 12 × 19, Roman
  13,5 × 21,5, Hardcover 14,8 × 21, Sachbuch 17 × 24, Quadrat 21 × 21, A4),
  fünf Buchschriften (Source Serif, EB Garamond, Cormorant, Lora, Alegreya),
  drei Stile, Schriftgröße, Zeilenabstand, Akzentfarbe.
* **Druck und Umschlag** (unter Gestaltung, Abschnitte „Druck“ und
  „Umschlag“). Man wählt den
  Druckdienst – BoD, Amazon KDP, tolino media, epubli oder eine eigene
  Druckerei –, Bindung und Papier; Beschnitt, Farbprofil, Rückenbreite,
  Rückenschrift und Strichcode richten sich nach dessen Vorgaben (Stand
  Dezember 2026), Hardcover mit Einschlag. Der **Umschlag** (Exportieren ›
  Umschlag) enthält Vorderseite, Buchrücken und Rückseite in einer Datei:
  typografisch, mit Titelbild oder als Farbfläche, mit Klappentext,
  Kurzvita, Preis und EAN-13-Strichcode aus der ISBN – oder mit freier
  Fläche, wo der Dienst den Strichcode selbst setzt. Druck-PDF und Umschlag
  entstehen als **PDF/X-3** (für KDP PDF/X-1a) mit der Ausgabebedingung
  FOGRA39: Text in reinem Schwarz, Bilder über das Farbprofil umgerechnet,
  ein Schwarz-Weiß-Innenteil in Graustufen. Die Vorschau zeigt ihn dann in
  Graustufen und den Umschlag mit Hilfslinien für Beschnitt, Rücken und
  Strichcode. Die errechnete Rückenbreite ist ein Richtwert: Vor dem
  Hochladen mit dem Umschlagrechner des Dienstes vergleichen und dessen
  Wert eintragen.
* **Veröffentlichung.** Eigener Arbeitsschritt mit allem, was neben dem Text ins Buch gehört:
  * **KI-Kennzeichnung der Texte** – Texte ohne KI, mit KI-Unterstützung
    oder vollständig mit KI generiert – und **Urheberrecht**: eigenes Werk,
    KI als Hilfsmittel, als Inspiration, beides oder vollständige
    Generierung. Daraus entstehen der Satz „Zur Entstehung“ und der
    Urheberrechtsvermerk im Impressum; bei vollständig generiertem Text
    steht dort kein © auf den Text (er ist gemeinfrei). Die Ansicht zeigt
    sofort, was im Buch stehen wird, und warnt, wenn sich beide Angaben
    widersprechen.
  * **Bilder:** Herkunft je Bilddatei (ohne KI, mit KI bearbeitet, mit KI
    generiert, fremd) mit Werkzeug, Urheber, Lizenz und Alternativtext.
    Haben alle Bilder dieselbe Herkunft, genügt es, sie einmal anzugeben und
    „Auf … weitere Bilder übertragen“ zu wählen. Ohne eigenen
    Alternativtext dient die Bildunterschrift oder Bildidee als
    Alternativtext.
    KI-Bilder tragen eine kleine Marke in der Bildunterschrift (oder stehen
    nur im Bildnachweis); E-Book und Webseite bekommen die Herkunft
    zusätzlich maschinenlesbar (IPTC DigitalSourceType als XMP im Bild).
    Der Bildnachweis im Impressum verweist im Druck mit Seitenzahl, im
    E-Book mit Link auf jedes Bild.
  * **Impressum und Herstellerangaben:** Anschrift, E-Mail (GPSR), Auflage,
    Reihe und Band, eigene ISBN für das E-Book, Druckerei, Lektorat,
    Korrektorat, Umschlag, Satz, DNB-Hinweis, Nutzungsvorbehalt für Text
    und Data Mining (§ 44b UrhG, im E-Book auch maschinenlesbar),
    Fiktionshinweis, freier Platz für den Druckvermerk von tolino media
    oder BoD.
  * **Für Verlag und Handel:** Klappentext, Genre, Zielgruppe, Thema-Klassifikation,
    Schlagwörter, Pitch, Synopsis, Vita, Vergleichstitel, Preise,
    Erscheinungstermin. Daraus entsteht unter „Exportieren“ das
    **Exposé** (A4-PDF mit Eckdaten, Metadaten, KI- und Rechteerklärung,
    Bildrechten und rund 20 Normseiten Leseprobe).
  * Die **Druckprüfung** meldet fehlende Anschrift oder E-Mail, ungültige
    oder doppelte ISBN, fehlende KI-Angabe, Widersprüche, Bilder ohne
    Herkunft, fremde Bilder ohne Lizenz und fehlende Alternativtexte.

  Die Texte folgen dem Stand vom Dezember 2026. Sie sind keine Rechtsberatung.
* **Rechtschreibung und Grammatik** (Prüfen › Rechtschreibung): prüft alles,
  was im Buch steht – Titel, Texte, Bildunterschriften, Impressum,
  Klappentext und Exposé – mit **LanguageTool** auf dem eigenen Rechner,
  ohne Internet und ohne KI. Ein Klick auf die Stelle springt in den Text und
  markiert sie; ein Vorschlag ersetzt sie (Strg+Z nimmt ihn zurück).
  „Ignorieren“ merkt sich die Stelle im Werk, „Ins Wörterbuch“ ein Wort für
  alle Werke (Einstellungen › Rechtschreibung, Datei `woerterbuch.txt` im Werke-Ordner).
  „Streng prüfen“ zeigt zusätzlich Stil- und Typografiehinweise. Was
  Druckreif beim Setzen selbst richtet – typografische Anführungszeichen,
  Gedankenstriche, Leerzeichen vor Satzzeichen –, meldet die Prüfung nicht.
  Geprüft wird in der Sprache des Werks (Deutsch, Österreich, Schweiz,
  Englisch).

  Das **Sprachpaket** (LanguageTool mit eigener Java-Laufzeit, rund 150 MB)
  lädt Druckreif einmal unter Einstellungen › Rechtschreibung aus der
  Freigabe `sprachpaket` des Repositorys und prüft die Prüfsumme. Es liegt
  unter Windows in `%LOCALAPPDATA%\Druckreif\sprachpaket`, unter Linux in
  `~/.local/share/druckreif/sprachpaket`. LanguageTool startet erst
  beim Prüfen, ist nur über `127.0.0.1` erreichbar, belegt dann bis zu etwa
  700 MB Arbeitsspeicher und wird nach zehn Minuten ohne Prüfung beendet.
* **Vorschau** rechts: „Ausschnitt“ setzt nur das gerade bearbeitete Kapitel
  (schnell) und öffnet es auf seiner ersten Seite, bei Angaben, Gestaltung und Veröffentlichung Titelei, Impressum
  und die ersten beiden Kapitel; „Ganzes Werk“ das ganze Buch. Die Vorschau
  setzt immer nur einmal zugleich, im ganzen Programm laufen höchstens zwei
  Satzaufträge zugleich.
* **Lesen** öffnet das Werk als Lese-Webseite in einem neuen Tab, gleich im
  **Lesemodus**: nur der Text, ohne Bedienelemente der App. Oben rechts
  lassen sich Inhaltsverzeichnis, Schriftgröße und Farbe (hell, Sepia,
  dunkel) wählen; die Leiste verschwindet beim Lesen und kommt beim
  Zurückscrollen wieder. Werbung oder Fremdinhalte gibt es in Druckreif
  nicht – die Seite lädt nichts aus dem Netz. Dieselbe Leiste steckt in der
  exportierten Lese-Webseite (Adresse mit `#lesen` öffnet sie im Lesemodus).
* **Sicherheit der Arbeit.** Alles speichert sich nach jeder Änderung von
  selbst; schlägt das Speichern fehl, versucht Druckreif es von selbst
  erneut, und der Browser warnt vor dem Schließen. Je Werk bleiben frühere
  Stände in `werke/<id>/staende` erhalten (alle der letzten Stunde,
  stündliche für zwei Tage, tägliche für zwei Monate, danach wöchentliche);
  Gelöschtes wandert in `papierkorb`. Ist ein Werk an zwei Stellen
  offen (zweites Fenster, Laptop im Heimnetz) und wird an der einen
  gespeichert, überschreibt die andere es nicht still: Druckreif fragt, ob du
  deine Fassung behalten oder die andere laden willst. Eine überschriebene
  Fassung bleibt als `…-andere-fassung.json` unter `staende` erhalten. Wurde
  das Werk inzwischen gelöscht, lässt sich der offene Stand als neues Werk
  sichern.

## Installieren, aktualisieren, umziehen

Die Befehle zum Installieren stehen im [README](../README.md#installieren).
Druckreif ist ein eigenes Programm: Python, der Satz und alle Schriften liegen
im Programmordner, Administratorrechte braucht es nicht.

**Windows:** Druckreif legt ein Symbol in den Infobereich der Taskleiste (unten
rechts) und öffnet <http://localhost:8091/>. Ein Rechtsklick auf das Symbol
zeigt: Druckreif öffnen · Werke-Ordner · Bilder-Eingang · Im Heimnetz
erreichbar · Auf neuen Stand aktualisieren · Beenden.

**Linux:** Druckreif steht in der Programmübersicht und auf dem Desktop. GNOME
zeigt Desktop-Symbole nur mit einer Erweiterung; die Programmübersicht geht
immer. Ein Symbol im Infobereich gibt es nicht, denn nicht jeder Desktop hat
einen. Stattdessen: Rechtsklick auf Druckreif in der Programmübersicht
(*Werke-Ordner öffnen*, *Bilder-Eingang öffnen*, *Druckreif beenden*) oder
*Einstellungen → Über Druckreif → Beenden*. Im Terminal geht dasselbe mit
`~/.local/bin/druckreif` und `--werke`, `--eingang`, `--beenden`.

### Aktualisieren

Druckreif sieht bei jedem Start auf GitHub nach, ob es eine neuere geprüfte
Fassung gibt, installiert sie still und startet neu. Das gilt auch für den
Doppelklick auf „Druckreif“, wenn das Programm schon läuft. Im Hintergrund sieht
es außerdem alle sechs Stunden nach und meldet eine neue Fassung. Ein offener
Browser-Reiter lädt sich danach selbst neu, sobald alles gespeichert ist.

Unter *Einstellungen → Aktualisierung* lässt sich das abschalten. Druckreif fragt
dann nur noch bei GitHub nach, wenn du dort *Nach neuem Stand sehen* wählst.

### Werke von Windows nach Linux mitnehmen (und zurück)

Die Ablage ist auf beiden Systemen gleich. Druckreif auf beiden Rechnern
beenden, dann den **Inhalt** des Werke-Ordners (`werke`, `projekte.json`,
`eingang` …) in den Werke-Ordner des anderen Rechners kopieren. Wo er liegt,
steht unter *Einstellungen → Ordner und Daten*. Auf einem Rechner, auf dem
schon Werke liegen, stattdessen einzelne Werke über *Exportieren → Werk
sichern* mitnehmen und dort mit *Neues Werk → Datei öffnen* einlesen: Kopieren
würde die Projekte überschreiben. Das Sprachpaket für die Rechtschreibprüfung
lädst du auf dem neuen Rechner neu.

### Heimnetz und Ablage

**Heimnetz:** Unter *Einstellungen → Heimnetz* oder im Symbolmenü einschalten. Druckreif ist
dann unter `http://<Rechnername>:8091/` mit einem Zugangscode erreichbar.
Fragt Windows nach der Firewall: *Private Netzwerke* erlauben. Unter Ubuntu und
Linux Mint gibt `sudo ufw allow 8091/tcp` den Zugang frei, falls die Firewall
eingeschaltet ist. Ordner und Aktualisierung lassen sich nur am Rechner selbst bedienen.

**Ablage:**

| Was | Windows | Linux |
|---|---|---|
| Programm | `%LOCALAPPDATA%\Programs\Druckreif` | `~/.local/share/druckreif/programm` |
| Werke | *Dokumente\Druckreif* | *Dokumente/Druckreif* |
| Einstellungen | `%APPDATA%\Druckreif` | `~/.config/druckreif` |
| Protokoll | `%LOCALAPPDATA%\Druckreif\protokoll.txt` | `~/.local/share/druckreif/protokoll.txt` |

Deinstallieren entfernt nur das Programm, nie Werke oder Einstellungen: unter
Windows über *Einstellungen → Apps*, unter Linux mit
`sh ~/.local/share/druckreif/programm/deinstallieren.sh`.

## Texte aus dem Digitalen Zwilling

Der Digitale Zwilling ist eine eigene Schreibumgebung mit KI-Assistenz, für die
Druckreif ursprünglich entstand. Wer sie nicht benutzt, kann diesen Abschnitt
überspringen: Druckreif braucht sie nicht.

Im Zwilling in der Phase „Buch“ den Text markieren, kopieren und in Druckreif
einfügen. Erkannt werden Titel, Autor, Untertitel, Gattung, Oberthemen, Kapitel
mit Jahr und Jahreszeit, Tagebuch-Datumszeilen, Szenenwechsel, Zitate und die
**Bildideen** als Bildplätze. Absätze, die der Texte-Editor an einer Seitengrenze
teilt, werden wieder einer. Ebenso einlesbar ist die Datensicherung (`.json`, bei
großen Sicherungen alle Teile zusammen auswählen).

Jede Buchvorlage hat in Druckreif ihr Gegenstück:

| Zwilling (Projekt anlegen) | Druckreif (Werkart) | Gattung auf der Titelseite |
|---|---|---|
| Chronik | Chronik | – (stattdessen die Zeitspanne) |
| Kurzgeschichtenband | Kurzgeschichtenband / Roman | Kurzgeschichten |
| Tagebuchnovelle | Tagebuch | Novelle |
| Kurzgeschichte | Kurzgeschichte | Kurzgeschichte |

Was der Zwilling im Buch setzt, kommt an derselben Stelle an: der Kicker
über jedem Kapitel (Jahreszeit und Zeitsprung, Oberthema, Zeitraum des
Tagebuchabschnitts), der Auftakt je Oberthema, die Datumszeilen, die
Bildideen als Bildplätze. Aus der Datensicherung kommen zusätzlich Pitch
oder Prämisse als Kurzbeschreibung fürs Exposé, und zwischen zwei Szenen
eines Kapitels steht ein Szenenwechsel (⁂); im Tagebuch trennt schon die
Datumszeile die Einträge.

Welcher Weg am meisten mitnimmt:

| Weg | Szenenwechsel | Bilder an ihrem Platz | Autor |
|---|---|---|---|
| Datensicherung (`.json`) | ja | Bildplätze, dann „Offene Bildplätze füllen“ | ja |
| Markdown (`text.md`) | ja | Bildplätze, dann „Offene Bildplätze füllen“ | nein, unter „Titel & Angaben“ eintragen |
| Buch-HTML (Phase „Buch“) | ja | Bildplätze, dann „Offene Bildplätze füllen“ | ja |
| Werkpaket (`.druckreif.zip`) | wie das Werk, aus dem es entstand | ja | ja |

Als KI-Werkzeug ist „Claude (Anthropic) im Digitalen Zwilling“ vorbelegt; Art
der KI-Nutzung und Urheberrecht wählt man unter „Veröffentlichung“ selbst.

## Sicherheit

* Standardmäßig nur auf dem Rechner selbst erreichbar (`127.0.0.1`).
* Im Heimnetz nur mit Zugangscode; jede Änderung braucht zusätzlich einen
  eigenen Kopf (`X-Druckreif`), damit fremde Webseiten nichts auslösen
  können.
* Eingefügtes HTML wird bereinigt (keine Skripte, Stile oder Bilder von
  außen); Bilder werden beim Hochladen geprüft.

Welche Schriften und Bibliotheken Druckreif mitbringt und unter welchen Lizenzen,
steht in [LIZENZEN-DRITTER.md](../LIZENZEN-DRITTER.md).

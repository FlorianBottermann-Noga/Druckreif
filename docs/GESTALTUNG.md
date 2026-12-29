# Gestaltung der Oberfläche

Dieser Text hält fest, wie Druckreif aussieht und warum. Wer etwas hinzufügt,
richtet sich danach, damit die Oberfläche einheitlich bleibt.

## Leitidee

**Das Buch steht im Mittelpunkt, die Werkzeuge treten zurück.**

Druckreif ist der letzte Schritt vor der Veröffentlichung. Die Oberfläche
soll ruhig und klar sein und zeigen, was am Ende auf Papier und im E-Book
steht. Vorbilder sind Buchsatzprogramme wie Vellum, Atticus und Reedsy
Studio: links die Gliederung, in der Mitte der Text, rechts das gesetzte
Buch.

Der Rahmen: links eine Seitenleiste, rechts der Hauptbereich mit
einer Kopfleiste, die Einstellungen hinter dem Zahnrad unten links.

## Grundsätze

1. **Ein Rahmen, ein Gerüst.** Links die Seitenleiste (Werke, Projekte,
   Zahnrad), rechts der Hauptbereich. Jede Werkansicht hat dort dieselben
   drei Spalten:
   Navigator (264 px), Arbeitsfläche (höchstens 760 px breit, mittig) und
   Vorschau (40 %, ziehbar, ausblendbar). Beim Wechsel springt nichts.
2. **Drei Arbeitsschritte statt vieler Ansichten.** *Inhalt*, *Gestaltung*,
   *Veröffentlichung* als Umschalter in der Kopfleiste. Jede Einstellung hat
   genau einen Ort.
3. **Unabhängig und anschlussfähig.** Ein Werk entsteht entweder leer oder
   aus übernommenem Text, und beide Wege sind gleichwertig. Der Digitale
   Zwilling ist eine Quelle unter mehreren, keine Voraussetzung.
4. **Zeigen statt beschreiben.** Formate sind maßstabsgetreue Seiten,
   Schriften erscheinen in der eigenen Schrift, Stile als Miniaturseite,
   Werke als Umschläge, und das Impressum ist schon als Buchtext zu sehen.
5. **Eine Hauptaktion je Fläche.** Nur ein dunkler Knopf ist sichtbar
   (Exportieren, Neues Werk, Übernehmen). Alles andere ist ruhiger.
6. **Zustand ist immer sichtbar.** Speicherstand neben dem Titel, Punkte für
   offene Bildplätze und unvollständige Abschnitte, die Zahl am Prüfen-Knopf,
   ein Punkt am Zahnrad für einen neuen Stand.
7. **Folgt dem System.** Hell oder dunkel nach der Einstellung des Rechners,
   ruhige Bewegung nach „Animationen reduzieren“, alles mit der Tastatur
   bedienbar.

## Grundwerte

Alle Werte stehen als Variablen am Anfang von `statisch/app.css`. Bausteine
verwenden nur diese Variablen, nie eigene Farben oder Abstände.

| Bereich | Werte |
|---|---|
| Flächen | `--grund` #FAF9F5 (Hauptbereich, Navigator), `--flaeche` #FFF, `--flaeche-2` #F0EEE6, `--seite` #F4F2EB (Seitenleiste), `--tisch` #EBE8E0 (Vorschau) |
| Linien | `--linie` #E3E0D6, `--linie-stark`, `--linie-feld` |
| Text | `--text` #1F1E1D, `--text-2`, `--leise` #6B6963 |
| Akzent | Kupfer `--akzent` #B4623A, für Text `--akzent-text` #9A4C28 |
| Zustände | `--gut`, `--warn`, `--fehler`, jeweils mit `-zart` als Fläche |
| Schrift | Bedienung: Open Sans (400, 600, 700). Buchtext und Titel: Source Serif 4 |
| Größen | Text 14 px, Hinweise 12,5 px, Überschriften 15 / 18 / 24 px, Kicker 11 px Versalien |
| Abstände | 4 · 8 · 12 · 16 · 24 · 32 · 48 px (`--a1` … `--a7`) |
| Rundungen | 6 px (klein), 10 px (Standard), 14 px (Fenster, Dialoge) |
| Höhen | Felder und Knöpfe 36 px, Zeilen der Seitenleiste 34–36 px, Kopfleiste 56 px |
| Seitenleiste | 260 px (ziehbar 200–460), eingeklappt 56 px; unter 1024 px Symbolleiste, unter 760 px Schublade |

Flächen und Linien sind warm und zurückhaltend, damit die Buchseite wirkt.
Druckreifs eigene Farbe ist Kupfer, wie der Buchschnitt eines gebundenen Buchs.

Das dunkle Erscheinungsbild hat einen eigenen Satz derselben Variablen.

## Bausteine

| Baustein | Verwendung |
|---|---|
| Knopf | Standard umrandet; `primaer` dunkel (eine Hauptaktion); `geist` ohne Rand; `gefahr` rot; `symbol` nur Symbol (36 px, mit `aria-label`) |
| Umschalter (`segment`) | Arbeitsschritte, Ausschnitt/Ganzes Werk |
| Feld | Beschriftung oben, Hinweis darunter, Einheit rechts im Feld |
| Schalter (`haken`) | Ja/Nein-Einstellungen mit Erklärung |
| Wahlkarte (`wahl`) | Eine aus wenigen Möglichkeiten, jede mit Erklärung |
| Musterkarte (`muster`) | Auswahl mit Bild: Stil, Format, Schrift |
| Abschnitt | Überschrift, Satz darunter, Inhalt; Trennlinie zum nächsten |
| Bildkarte | Bild, Auflösung, Unterschrift, Lage; Herkunft aufklappbar |
| Chip | kurzer Zustand: `gut`, `warn`, `fehler` |
| Erklärung | kleines i (`erklaerKnopf`) neben einem Begriff, der nicht für sich spricht; ein Klick öffnet das Erklärfenster mit dem Begriff und ein bis drei Sätzen. Esc, Klick daneben oder ein zweiter Klick schließt es. Alle Texte stehen in `ERKLAERT` in `statisch/app.js`; in `feld()` genügt `erklaerung: "<schlüssel>"` |
| Seitenleiste | Kopf mit Marke und Einklappen; *Neues Werk*, *Alle Werke*; Abschnitte mit Versal-Titel und Zahl dahinter, einklappbar; Zeilen mit Symbol, Name und ⋯ (erscheint beim Darüberfahren, ersetzt die Zahl); aktive Zeile weiß mit feinem Rand; Zahnrad im Fuß |
| Einstellungsseite | links die Bereiche, rechts Gruppen aus Zeilen: Titel und ein Satz links, Bedienelement rechts |
| Kopfleiste | links Kennzeile (Versalien, Kupfer) und Titel der Seite oder des Werks, rechts die Aktionen; Unterkante bündig mit der Seitenleiste |
| Seitenfenster | Bilder, Prüfung, Text anhängen |
| Menü | Exportieren; schwebendes Menü für ⋯ und Rechtsklick an Zeilen, Umschlägen und Projekten (Pfeile, Pos1/Ende, Esc) |
| Namensfeld | Umbenennen an Ort und Stelle: Enter oder Wegklicken speichert, Esc bricht ab |
| Dialog | Neues Werk (mit Projektwahl, wenn es Projekte gibt); schmal für Rückfragen, die eine Entscheidung brauchen (Speicherkonflikt): zwei Knöpfe rechts, der empfohlene betont |
| Meldung | unten mittig, verschwindet von selbst; bleibt als Statuszeile im Baum, damit Vorleseprogramme jede neue Meldung hören |

Symbole sind einfache Linienzeichnungen (24er-Raster, 1,75 px Strich) und
stehen in `SYMBOLE` in `statisch/app.js`.

## Tastatur

In der Seitenleiste: Pfeile wandern durch die
Zeilen, rechts/links klappt ein Projekt auf und zu, F2 benennt um, Entf
löscht, Menütaste oder Umschalt+F10 öffnet das Menü. Esc schließt Menüs,
Seitenfenster und die ausgeklappte Leiste und führt aus den Einstellungen
zurück – nur nicht, solange im Seitenfenster eingefügter Text steht. Im
Navigator verschieben Alt+↑/↓ einen Eintrag; beim Ziehen ordnet die obere
Hälfte eines Eintrags davor ein, die untere danach.

Der Fokus geht bei keinem Neuaufbau verloren: Bedienelemente, die neu
gezeichnet werden können, tragen `data-fokus` (Schlüssel des Feldes, bei
Auswahlen `schlüssel=wert`), und `fokusMerken`/`fokusSetzen` finden sie
danach wieder. Schließt ein Seitenfenster, steht der Fokus wieder dort, wo er
vorher war. Die ausgeklappte Leiste in schmalen Fenstern macht den Inhalt
dahinter unerreichbar (`inert`), bis sie wieder zu ist.

## Sprache

Deutsch, kurz, in der Du-Form. Knöpfe sagen, was passiert („Übernehmen“,
„Bild wählen“). Hinweise erklären in einem Satz, wofür etwas gut ist.
Befunde der Druckprüfung nennen das Problem und wo es zu beheben ist.

Jede Beschriftung soll ohne Vorwissen verständlich sein. Wo ein Fachbegriff
des Buchdrucks oder des Verlagswesens nötig ist (Kolumnentitel, Titelei,
Beschnittzugabe, Synopsis …), bekommt er eine Erklärung: einfache Sprache,
vollständige Sätze, höchstens drei. Sie sagt, was die Einstellung bewirkt
und wann man sie braucht. Paragrafen und Abkürzungen nur, wenn sie für die
Entscheidung wichtig sind, und dann ausgeschrieben.

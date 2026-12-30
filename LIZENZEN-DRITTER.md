# Lizenzen der Bestandteile anderer

Druckreif selbst steht unter der [GNU General Public License, Version 3](LICENSE).
Diese Lizenz gilt nur für Druckreif. Was andere geschaffen haben, behält seine
eigene Lizenz.

## In diesem Repository

| Bestandteil | Ort | Lizenz |
|---|---|---|
| Alegreya, EB Garamond, Cormorant Garamond, Lora, Open Sans, Source Serif 4 | `statisch/schriften` | SIL Open Font License 1.1 (Texte liegen daneben) |
| Deutsche Trennmuster der Deutschsprachigen Trennmustermannschaft | `statisch/trennmuster` | MIT (`LIZENZ.txt`) |
| Farbprofil FOGRA39L_coated aus dem Projekt colord | `statisch/farbprofile` | CC0 1.0 (`LIESMICH.txt`) |

## In den Installern

Alle Lizenztexte liegen im Programmordner unter `_internal/lizenzen`, unter
Windows zusätzlich in `_internal/gtk/lizenzen`. Du öffnest sie auch in
Druckreif selbst: **Einstellungen › Über Druckreif › Lizenztexte**.

| Bestandteil | Lizenz |
|---|---|
| Python | Python Software Foundation License |
| WeasyPrint, pydyf, tinycss2, cssselect2, webencodings | BSD |
| tinyhtml5, Brotli, fontTools, blinker, six (nur Windows) | MIT |
| Flask, Werkzeug, Jinja2, MarkupSafe, click, ItsDangerous, pycparser | BSD |
| cffi | MIT-0 |
| waitress | Zope Public License 2.1 |
| Pillow und die Bildbibliotheken darin | MIT-CMU; die Bildbibliotheken stehen in Pillows Lizenztext |
| zopfli | Apache 2.0 |
| Pyphen (genutzt nach der LGPL) mit den deutschen Mustern aus OpenOffice | LGPL 2.1 oder neuer |
| pystray (nur Windows) | LGPL 3 |
| Pango, GLib, FriBidi, libthai, libdatrie, libmount, libblkid | LGPL 2.1 oder neuer |
| HarfBuzz, FreeType, Fontconfig, Graphite, Expat, libffi, PCRE2, zlib und weitere | freie Lizenzen ohne Copyleft oder mit Wahlrecht |
| Laufzeit des GCC (libgcc, libstdc++) | GPL 3 mit GCC Runtime Library Exception |
| OpenSSL | Apache 2.0 |
| Schriften DejaVu (Ersatzschriften) | Bitstream Vera License und gemeinfrei (`_internal/fontconfig/schriften/LIZENZ.txt`) |
| Starter von PyInstaller | GPL 2 mit Ausnahme für die gebauten Programme |

**LGPL:** Diese Bibliotheken sind unverändert und liegen als eigene Dateien im
Programmordner. Du darfst sie durch andere Fassungen ersetzen und dafür auch
untersuchen, wie Druckreif sie benutzt. Die Quelltexte der Linux-Bibliotheken
stammen aus Debian 12 ([Quellpakete](https://snapshot.debian.org/)), die der
Windows-Bibliotheken aus MSYS2 ([Quellpakete](https://repo.msys2.org/mingw/sources/)),
die der Python-Pakete von [PyPI](https://pypi.org/). Welche Fassungen genau
dabei sind, steht dort in `BIBLIOTHEKEN.txt` und `UEBERSICHT.txt`. Kommst du an einen Quelltext nicht
heran, öffne ein [Issue](https://github.com/FlorianBottermann-Noga/Druckreif/issues).

## Sprachpaket für die Rechtschreibprüfung

Das Sprachpaket ist ein eigener Download und ein eigenes Programm. Es enthält
unverändert LanguageTool (LGPL 2.1 oder neuer), die deutschen Wörterbücher
(GPL 2 und 3) und eine Java-Laufzeit aus Eclipse Temurin (GPL 2 mit Classpath
Exception). Einzelheiten stehen in [`sprachpaket/LIZENZEN.txt`](sprachpaket/LIZENZEN.txt).

## Mit Druckreif gesetzte Bücher

Die Buchschriften dürfen nach der SIL Open Font License in PDF und E-Book
eingebettet werden. Ein Hinweis im Impressum ist dafür nicht nötig.

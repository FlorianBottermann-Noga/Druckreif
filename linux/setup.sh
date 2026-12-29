#!/bin/sh
# Druckreif - Installer fuer Linux
#
#   sh Druckreif-Setup.run                  installieren oder erneuern, danach oeffnen
#   sh Druckreif-Setup.run --deinstallieren  Programm entfernen, Werke behalten
#
# Fuer das eigene Benutzerkonto, ohne Administratorrechte:
#   Programm        ~/.local/share/druckreif/programm
#   Werke           Dokumente/Druckreif
#   Einstellungen   ~/.config/druckreif
#
# Diese Datei ist ein lesbares Skript; dahinter haengt das gepackte Programm.
# linux/packen.py setzt die Werte mit @...@ ein und haengt es an.

set -eu
umask 022

STAND='@STAND@'
BAU='@BAU@'
GLIBC='@GLIBC@'
PAKETZEILE='@PAKETZEILE@'
PAKETSUMME='@PAKETSUMME@'
PLATZ_MB='@PLATZ_MB@'

STILL=''
STARTEN=ja
for wahl in "$@"; do
  case "$wahl" in
    --still) STILL=ja ;;                    # Selbstaktualisierung: ohne Ausgabe, danach starten
    --nicht-starten) STARTEN='' ;;
    --deinstallieren) DEINSTALLIEREN=ja ;;
    -h|--hilfe|--help) sed -n '2,12s/^# \{0,1\}//p' "$0"; exit 0 ;;
    *) echo "Unbekannte Angabe: $wahl (Hilfe: sh $0 --hilfe)" >&2; exit 2 ;;
  esac
done

[ -n "${HOME:-}" ] || { echo 'HOME ist nicht gesetzt.' >&2; exit 1; }
case "${XDG_DATA_HOME:-}" in /*) DATEN="$XDG_DATA_HOME" ;; *) DATEN="$HOME/.local/share" ;; esac
case "${XDG_CONFIG_HOME:-}" in /*) KONFIG="$XDG_CONFIG_HOME" ;; *) KONFIG="$HOME/.config" ;; esac
ORT="$DATEN/druckreif"
PROGRAMM="$ORT/programm"
MENUE="$DATEN/applications/druckreif.desktop"
SYMBOLE="$DATEN/icons/hicolor"
BEFEHL="$HOME/.local/bin/druckreif"

# ------------------------------------------------------------------ Meldungen

sagen() { [ -n "$STILL" ] || echo "$1"; }

# Doppelklick statt Terminal: dann steht das Ergebnis in einem Fenster oder Hinweis.
fenster() { # Art (info|error), Text
  [ -n "$STILL" ] || [ -t 1 ] && return 0
  [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] || return 0
  if command -v zenity >/dev/null 2>&1; then
    zenity "--$1" --no-markup --title=Druckreif --width=420 --text="$2" >/dev/null 2>&1 || true
  elif command -v kdialog >/dev/null 2>&1; then
    kasten=--msgbox; [ "$1" != error ] || kasten=--error
    kdialog --title Druckreif "$kasten" "$2" >/dev/null 2>&1 || true
  elif command -v notify-send >/dev/null 2>&1; then
    notify-send --app-name=Druckreif -- Druckreif "$2" >/dev/null 2>&1 || true
  fi
}

abbrechen() {
  echo "Druckreif: $1" >&2
  # Selbstaktualisierung misslungen: mit dem bisherigen Programm weiter.
  if [ -n "$STILL" ] && [ -x "$PROGRAMM/Druckreif" ]; then anhalten; starten; fi
  fenster error "$1"
  exit 1
}

starten() { # losgeloest von Terminal und Installer
  if command -v setsid >/dev/null 2>&1; then
    setsid "$PROGRAMM/Druckreif" </dev/null >/dev/null 2>&1 &
  else
    nohup "$PROGRAMM/Druckreif" </dev/null >/dev/null 2>&1 &
  fi
}

# ------------------------------------------------------------------ Laufendes Programm

laeuft() { # gibt die Prozessnummer aus, wenn Druckreif aus diesem Ordner laeuft
  [ -r "$ORT/druckreif.pid" ] || return 1
  pid=$(head -n 1 "$ORT/druckreif.pid" 2>/dev/null || true)
  case "$pid" in ''|*[!0-9]*) return 1 ;; esac
  # Nur wirklich Druckreif: Die Nummer kann inzwischen einem anderen Programm gehoeren.
  case "$(readlink "/proc/$pid/exe" 2>/dev/null || true)" in
    "$(cd "$ORT" && pwd -P)"/programm*/Druckreif*) echo "$pid" ;;
    *) return 1 ;;
  esac
}

anhalten() {
  pid=$(laeuft) || return 0
  sagen 'Beende das laufende Druckreif ...'
  kill -TERM "$pid" 2>/dev/null || true
  i=0
  while kill -0 "$pid" 2>/dev/null && [ "$i" -lt 100 ]; do sleep 0.2; i=$((i + 1)); done
  if kill -0 "$pid" 2>/dev/null; then kill -KILL "$pid" 2>/dev/null || true; sleep 1; fi
}

schreibtisch() { # der Ordner des Desktops, falls es einen gibt
  ordner=''
  if command -v xdg-user-dir >/dev/null 2>&1; then ordner=$(xdg-user-dir DESKTOP 2>/dev/null || true); fi
  if [ -z "$ordner" ] && [ -r "$KONFIG/user-dirs.dirs" ]; then
    ordner=$(sed -n 's/^XDG_DESKTOP_DIR="\(.*\)"$/\1/p' "$KONFIG/user-dirs.dirs" | sed "s|^\\\$HOME|$HOME|")
  fi
  if [ -z "$ordner" ]; then
    for name in Schreibtisch Desktop; do [ -d "$HOME/$name" ] && { ordner="$HOME/$name"; break; }; done
  fi
  # Ist nichts eingestellt, nennt xdg-user-dir das Benutzerverzeichnis: Das ist kein Desktop.
  [ -n "$ordner" ] && [ -d "$ordner" ] && [ "${ordner%/}" != "${HOME%/}" ] && printf '%s\n' "${ordner%/}"
}

auffrischen() { # Programmuebersicht; fehlt ein Werkzeug, sieht der Desktop von selbst nach
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database -q "$DATEN/applications" >/dev/null 2>&1 || true
  command -v gtk-update-icon-cache >/dev/null 2>&1 && [ -f "$SYMBOLE/index.theme" ] && gtk-update-icon-cache -q -t "$SYMBOLE" >/dev/null 2>&1 || true
}

# ------------------------------------------------------------------ Entfernen

if [ -n "${DEINSTALLIEREN:-}" ]; then
  anhalten
  ziel=$(schreibtisch || true)
  [ -z "$ziel" ] || rm -f "$ziel/Druckreif.desktop"
  rm -f "$MENUE" "$SYMBOLE/scalable/apps/druckreif.svg" "$SYMBOLE/256x256/apps/druckreif.png"
  [ ! -L "$BEFEHL" ] || rm -f "$BEFEHL"
  rm -rf "$PROGRAMM" "$PROGRAMM.neu" "$PROGRAMM.alt" "$ORT/installer" "$ORT/fontconfig-cache" "$ORT/sprachpaket"
  rm -f "$ORT/fonts.conf" "$ORT/druckreif.pid"
  auffrischen
  sagen 'Druckreif ist entfernt. Deine Werke und Einstellungen sind noch da.'
  exit 0
fi

# ------------------------------------------------------------------ Voraussetzungen

[ -z "${SUDO_USER:-}" ] || abbrechen 'Bitte ohne "sudo" starten: Druckreif wird nur für dein Benutzerkonto eingerichtet und braucht keine Administratorrechte.'
[ "$(uname -s)" = Linux ] || abbrechen 'Dieser Installer ist für Linux. Für Windows gibt es Druckreif-Setup.exe.'
[ "$(uname -m)" = x86_64 ] || abbrechen "Druckreif gibt es für Linux nur auf 64-Bit-Rechnern mit Intel- oder AMD-Prozessor, nicht für $(uname -m)."
glibc=$(getconf GNU_LIBC_VERSION 2>/dev/null | sed -n 's/^glibc //p' || true)
[ -n "$glibc" ] || abbrechen "Dieses Linux verwendet eine andere C-Bibliothek. Druckreif braucht glibc $GLIBC oder neuer, zum Beispiel Ubuntu 24.04, Linux Mint 22, Debian 12 oder Fedora."
aelteste=$(printf '%s\n%s\n' "$GLIBC" "$glibc" | sort -t. -k1,1n -k2,2n | head -n 1)
[ "$aelteste" = "$GLIBC" ] || abbrechen "Dieses Linux ist zu alt (glibc $glibc). Druckreif braucht glibc $GLIBC oder neuer, zum Beispiel Ubuntu 24.04, Linux Mint 22, Debian 12 oder Fedora."
for werkzeug in tar gzip tail sha256sum; do
  command -v "$werkzeug" >/dev/null 2>&1 || abbrechen "Es fehlt das Programm \"$werkzeug\". Bitte über die Paketverwaltung nachinstallieren."
done
[ -f "$0" ] || abbrechen 'Bitte die Datei speichern und mit "sh Druckreif-Setup.run" starten.'

mkdir -p "$ORT" || abbrechen "Der Ordner $ORT lässt sich nicht anlegen."
if [ -n "$STILL" ]; then exec >"$ORT/installation.log" 2>&1; echo "Druckreif $STAND (Bau $BAU), $(date)"; fi
frei=$(df -Pm "$ORT" | awk 'NR == 2 { print $4 }')
[ "${frei:-0}" -ge "$PLATZ_MB" ] || abbrechen "Auf der Festplatte ist zu wenig Platz: Druckreif braucht $PLATZ_MB MB, frei sind ${frei:-0} MB."

sagen "Prüfe die Datei (Bau $BAU) ..."
summe=$(tail -n "+$PAKETZEILE" "$0" | sha256sum | cut -d ' ' -f 1)
[ "$summe" = "$PAKETSUMME" ] || abbrechen 'Die Datei ist unvollständig oder beschädigt. Bitte noch einmal herunterladen.'

# ------------------------------------------------------------------ Installieren

# Erst vollstaendig daneben auspacken, dann tauschen: Bricht etwas ab, bleibt das alte Programm.
rm -rf "$PROGRAMM.neu"
FERTIG=''
aufraeumen() { # auch bei einem unerwarteten Abbruch: Nach einer Selbstaktualisierung laeuft Druckreif wieder
  rm -rf "$PROGRAMM.neu"
  if [ -n "$STILL" ] && [ -z "$FERTIG" ] && [ -x "$PROGRAMM/Druckreif" ] && ! laeuft >/dev/null; then starten; fi
}
trap aufraeumen EXIT
trap 'exit 1' HUP INT TERM
mkdir "$PROGRAMM.neu"
sagen 'Packe Druckreif aus ...'
tail -n "+$PAKETZEILE" "$0" | gzip -dc | tar -xf - -C "$PROGRAMM.neu" || abbrechen 'Das Auspacken ist fehlgeschlagen.'
[ -x "$PROGRAMM.neu/Druckreif" ] || abbrechen 'Das Auspacken ist fehlgeschlagen.'

erneuern=''; [ ! -d "$PROGRAMM" ] || erneuern=ja
anhalten
rm -rf "$PROGRAMM.alt"
[ -z "$erneuern" ] || mv "$PROGRAMM" "$PROGRAMM.alt"
if ! mv "$PROGRAMM.neu" "$PROGRAMM"; then
  [ -z "$erneuern" ] || mv "$PROGRAMM.alt" "$PROGRAMM"
  abbrechen 'Druckreif ließ sich nicht an seinen Platz legen. Das bisherige Programm ist noch da.'
fi
rm -rf "$PROGRAMM.alt"

# Programmuebersicht, Symbol, Befehl
mkdir -p "$DATEN/applications" "$SYMBOLE/scalable/apps" "$SYMBOLE/256x256/apps" "$HOME/.local/bin"
cp "$PROGRAMM/_internal/statisch/icon.svg" "$SYMBOLE/scalable/apps/druckreif.svg"
cp "$PROGRAMM/druckreif.png" "$SYMBOLE/256x256/apps/druckreif.png"
# Pfad fuer "Exec=" in Anfuehrungszeichen: \ " ` $ mit \, dann \ verdoppelt (Desktop-Entry-Vorgabe), % als %%.
pfad=$(printf '%s' "$PROGRAMM/Druckreif" | sed -e 's/[\\"`$]/\\&/g' -e 's/\\/\\\\/g' -e 's/%/%%/g')
{
  printf '%s\n' '[Desktop Entry]' 'Type=Application' 'Version=1.0' 'Name=Druckreif' 'GenericName=Buchsatz' \
    'Comment=Werke setzen: Druck-PDF, E-Book, Lese-Webseite' 'Icon=druckreif' 'Terminal=false' \
    'Categories=Office;Publishing;' 'Keywords=Buch;Satz;PDF;EPUB;' 'StartupNotify=false' 'Actions=werke;eingang;beenden;'
  printf 'Exec="%s"\n' "$pfad"
  printf '\n[Desktop Action werke]\nName=Werke-Ordner öffnen\nExec="%s" --werke\n' "$pfad"
  printf '\n[Desktop Action eingang]\nName=Bilder-Eingang öffnen\nExec="%s" --eingang\n' "$pfad"
  printf '\n[Desktop Action beenden]\nName=Druckreif beenden\nExec="%s" --beenden\n' "$pfad"
} >"$MENUE.neu"
mv "$MENUE.neu" "$MENUE"
if [ -L "$BEFEHL" ] || [ ! -e "$BEFEHL" ]; then ln -sfn "$PROGRAMM/Druckreif" "$BEFEHL"; fi
auffrischen

# Symbol auf dem Desktop. Hast du es geloescht, legt eine Aktualisierung es nicht wieder hin.
ziel=$(schreibtisch || true)
if [ -n "$ziel" ] && { [ -z "$STILL" ] || [ -f "$ziel/Druckreif.desktop" ]; }; then
  symbol="$ziel/Druckreif.desktop"
  cp "$MENUE" "$symbol" && chmod 755 "$symbol"
  # GNOME und Xfce starten nur Symbole, denen der Benutzer vertraut.
  if command -v gio >/dev/null 2>&1; then
    gio set "$symbol" metadata::trusted true >/dev/null 2>&1 || true
    gio set -t string "$symbol" metadata::xfce-exe-checksum "$(sha256sum "$symbol" | cut -d ' ' -f 1)" >/dev/null 2>&1 || true
  fi
fi

if [ -n "$erneuern" ]; then sagen "Druckreif ist erneuert (Bau $BAU)."; else sagen "Druckreif ist installiert (Bau $BAU)."; fi
sagen 'Frei für nicht kommerzielle Nutzung (PolyForm Noncommercial 1.0.0).'
if [ -n "$STARTEN" ]; then
  if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] || [ -n "$STILL" ]; then
    sagen 'Druckreif öffnet sich gleich im Browser: http://localhost:8091/'
    FERTIG=ja
    starten
  else
    sagen "Starten: $PROGRAMM/Druckreif"
  fi
fi
# Von der Selbstaktualisierung geladen: wird nicht mehr gebraucht.
case "$0" in "$ORT/installer/"*) rm -f "$0" ;; esac
sagen 'Künftig öffnest du Druckreif über das Symbol auf dem Desktop oder in der Programmübersicht.'
FERTIG=ja
exit 0

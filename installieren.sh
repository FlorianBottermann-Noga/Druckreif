#!/bin/sh
# Druckreif unter Linux installieren oder erneuern. Im Terminal:
#
#   wget -qO- https://raw.githubusercontent.com/FlorianBottermann-Noga/Druckreif/main/installieren.sh | sh
#
# Wo es wget nicht gibt, etwa unter Fedora:
#
#   curl -fsSL https://raw.githubusercontent.com/FlorianBottermann-Noga/Druckreif/main/installieren.sh | sh
#
# Das Skript lädt den geprüften Installer aus der Freigabe auf GitHub,
# vergleicht seine Prüfsumme und startet ihn. Druckreif landet nur im eigenen
# Benutzerkonto, ohne Administratorrechte. Vorhandene Werke bleiben unberührt.

set -eu

druckreif_installieren() {
  # DRUCKREIF_QUELLE: andere Adresse mit denselben Dateien (für die Prüfung in der CI)
  quelle="${DRUCKREIF_QUELLE:-https://github.com/FlorianBottermann-Noga/Druckreif/releases/download/entwicklung}"
  unset DRUCKREIF_QUELLE
  datei=Druckreif-Setup.run

  [ "$(uname -s)" = Linux ] || fehler 'Dieses Skript ist für Linux. Den Befehl für Windows nennt https://github.com/FlorianBottermann-Noga/Druckreif'
  [ "$(uname -m)" = x86_64 ] || fehler "Druckreif gibt es für Linux nur auf 64-Bit-Rechnern mit Intel- oder AMD-Prozessor, nicht für $(uname -m)."

  ordner=$(mktemp -d)
  trap 'rm -rf "$ordner"' EXIT
  trap 'exit 1' HUP INT TERM

  echo 'Lade Druckreif von GitHub ...'
  laden "$quelle/SHA256SUMS" "$ordner/SHA256SUMS"
  laden "$quelle/$datei" "$ordner/$datei"
  soll=$(sed -n 's/^\([0-9a-f]\{64\}\)  Druckreif-Setup\.run$/\1/p' "$ordner/SHA256SUMS")
  ist=$(sha256sum "$ordner/$datei" | cut -d ' ' -f 1)
  [ -n "$soll" ] && [ "$soll" = "$ist" ] || fehler 'Der Download ist unvollständig oder beschädigt. Bitte noch einmal versuchen.'

  # Die Eingabe ist hier dieses Skript selbst: Der Installer darf sie nicht mitlesen.
  sh "$ordner/$datei" </dev/null
}

laden() { # Adresse, Ziel
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL --retry 3 -o "$2" "$1" || fehler 'GitHub ist nicht erreichbar. Bitte später noch einmal versuchen.'
  elif command -v wget >/dev/null 2>&1; then
    wget -q -O "$2" "$1" || fehler 'GitHub ist nicht erreichbar. Bitte später noch einmal versuchen.'
  else
    fehler 'Es fehlt curl oder wget. Bitte eines davon über die Paketverwaltung nachinstallieren.'
  fi
}

fehler() {
  echo "Druckreif: $1" >&2
  exit 1
}

# Erst hier, in der letzten Zeile: Ein abgebrochener Download des Skripts führt nichts aus.
druckreif_installieren

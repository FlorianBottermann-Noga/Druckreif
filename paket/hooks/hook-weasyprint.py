# Ersetzt den Hook aus pyinstaller-hooks-contrib: Der sucht Pango & Co. im
# PATH des Bau-Rechners und legt Treffer lose in den Programmordner. Druckreif
# bringt seine Bibliotheken selbst mit (siehe windows/laufzeit.py, linux/laufzeit.py) -
# genau einmal, aus einer bekannten Quelle.
from PyInstaller.utils.hooks import collect_data_files

datas = collect_data_files("weasyprint")

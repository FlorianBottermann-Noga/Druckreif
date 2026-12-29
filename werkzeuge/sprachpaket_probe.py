"""Probe des gebauten Sprachpakets: startet LanguageTool ueber Druckreifs
eigenes Modul, prueft einen langen deutschen Text und misst die Zeit.

    DRUCKREIF_SPRACHPAKET=<ordner> python werkzeuge/sprachpaket_probe.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from druckreif import sprache  # noqa: E402

ABSATZ = ("Kunigunde Ochsenknecht stieg am Bahnhof aus dem Zug. Es regnete, und sie ging nach Hause, "
          "ohne sich umzusehen. Ihr Koffer war schwerer als gedacht, und die Straßen waren leer. ")


def main() -> int:
    paket = sprache.paket()
    if not paket:
        print("Kein Sprachpaket unter", sprache.ort())
        return 1
    java = sprache._java() or ""
    print("Paket:", paket, "\nJava:", java)
    if not Path(java).resolve().is_relative_to(sprache.ort().resolve()):
        print("FEHLER: Die Java-Laufzeit kommt nicht aus dem Paket.")
        return 1
    start = time.monotonic()
    sprache.pruefe([{"schluessel": "warm", "text": "Ein kurzer Satz mit einem Fehlr."}])
    print(f"Start und erste Prüfung: {time.monotonic() - start:.1f} s")
    text = "\n\n".join(ABSATZ * 3 for _ in range(60)) + "\n\nHier steht ein Fehlr."   # rund 5 000 Wörter
    start = time.monotonic()
    befunde = sprache.pruefe([{"schluessel": "lang", "text": text}])["lang"]
    dauer = time.monotonic() - start
    woerter = len(text.split())
    print(f"{woerter} Wörter in {dauer:.1f} s, {len(befunde)} Befunde: {sorted({b['wort'] for b in befunde})}")
    sprache.dienst.stoppen()
    if "Fehlr" not in {b["wort"] for b in befunde}:
        print("FEHLER: Der Tippfehler am Ende wurde nicht gefunden.")
        return 1
    if dauer > 120:
        print("FEHLER: Die Prüfung ist zu langsam.")
        return 1
    print("Probe bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

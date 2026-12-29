# PyInstaller: Druckreif als Ordner-Programm (onedir) - dieselbe Vorschrift fuer
# Windows und Linux.
# Aufruf aus dem Repository-Wurzelordner:  pyinstaller paket/druckreif.spec
# Pango/HarfBuzz/Fontconfig und die Ersatzschriften (fontconfig/) legt danach
# windows/laufzeit.py bzw. linux/laufzeit.py in dist/Druckreif/_internal.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

WURZEL = Path(SPECPATH).parent
WINDOWS = sys.platform == "win32"

a = Analysis(
    [str(WURZEL / "paket" / "start.py")],
    pathex=[str(WURZEL)],
    datas=[
        (str(WURZEL / "vorlagen"), "vorlagen"),
        (str(WURZEL / "statisch"), "statisch"),
        *collect_data_files("tinycss2"),
        *collect_data_files("cssselect2"),
        *collect_data_files("tinyhtml5"),
    ],
    hiddenimports=[*collect_submodules("druckreif"), "druckreif._stand", *(["pystray._win32"] if WINDOWS else [])],
    hookspath=[str(WURZEL / "paket" / "hooks")],
    # readline: GPL, und Druckreif hat keine Eingabezeile.
    excludes=["tkinter", "pydoc_data", "pytest", "pypdf", "pypdfium2", "readline", "setuptools", "pkg_resources", "wheel",
              *([] if WINDOWS else ["pystray", "gi"])],
    # pystray ist LGPL: als lesbare Dateien daneben, damit man es austauschen kann.
    module_collection_mode={"pystray": "py"},
    noarchive=False,
    optimize=0,
)
# Druckreif trennt mit eigenen Mustern (statisch/trennmuster). Aus pyphen bleiben nur die deutschen als
# Rueckfall - die uebrigen Sprachen stehen unter vielerlei Lizenzen, manche nur unter der GPL.
a.datas = [d for d in a.datas if "pyphen" not in d[0] or "dictionaries" not in d[0]
           or Path(d[0]).name in ("hyph_de_DE.dic", "README_hyph_de.txt")]
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Druckreif",
    icon=str(WURZEL / "statisch" / "druckreif.ico") if WINDOWS else None,
    console=not WINDOWS,   # unter Windows kein Konsolenfenster; Linux kennt den Unterschied nicht
    disable_windowed_traceback=False,
    upx=False,
    version=str(WURZEL / "build" / "version.txt") if (WURZEL / "build" / "version.txt").is_file() else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Druckreif")

# Qué lleva dentro la app instalada: Python, Z3, el validador de Lean de este sistema, la página y el ejemplo.
# Lo usa PyInstaller. Se construye con empaquetar/construir.sh, en el mismo sistema para el que es.
import platform
import sys
from pathlib import Path

import z3
from PyInstaller.utils.hooks import collect_submodules

RAIZ = Path(SPECPATH).parent
sys.path.insert(0, str(RAIZ))
from ghostwriter import VERSION  # noqa: E402
from ghostwriter.formal import lean  # noqa: E402

MAC, WINDOWS = sys.platform == "darwin", sys.platform == "win32"
PARA_LEER = ("README.md", "ARNES.md", "NOVEDADES.md", "LICENSE", "valdemora.md", "valdemora.ghost")

# Cada archivo conserva su sitio: el código lo busca igual, instalado o no.
paquete = [f for f in (RAIZ / "ghostwriter").rglob("*") if f.is_file() and f.suffix not in (".py", ".pyc")]
datos = [(str(f), str(f.relative_to(RAIZ).parent)) for f in paquete if not f.name.startswith(".")]
datos += [(str(RAIZ / nombre), ".") for nombre in PARA_LEER]

# PyInstaller no sabe que Z3 es, además de Python, una biblioteca. En Windows va con las de Microsoft que necesita.
BIBLIOTECA = "libz3.dylib" if MAC else "*.dll" if WINDOWS else "libz3.so"
z3s = [(str(f), "z3/lib") for f in (Path(z3.__file__).parent / "lib").glob(BIBLIOTECA)]
if not z3s:
    raise SystemExit(f"no encuentro {BIBLIOTECA} en z3-solver")

validador = lean.programa()
if not validador or not validador.is_relative_to(RAIZ / "lean" / "bin"):
    raise SystemExit(f"falta el validador de Lean para {platform.system()} {platform.machine()} en lean/bin")

programa = Analysis(
    [str(RAIZ / "empaquetar" / "arranque.py")],
    pathex=[str(RAIZ)],
    datas=datos,
    binaries=[(str(validador), str(validador.relative_to(RAIZ).parent)), *z3s],
    hiddenimports=collect_submodules("ghostwriter"),
    excludes=["tkinter", "pytest"],
)
exe = EXE(
    PYZ(programa.pure),
    programa.scripts,
    exclude_binaries=True,
    name="Ghostwriter" if MAC or WINDOWS else "ghostwriter",
    console=not (MAC or WINDOWS),
    icon=str(RAIZ / ("icono.icns" if MAC else "icono.ico")) if MAC or WINDOWS else None,
)
carpeta = COLLECT(exe, programa.binaries, programa.datas, name="Ghostwriter")
if MAC:
    app = BUNDLE(
        carpeta,
        name="Ghostwriter.app",
        icon=str(RAIZ / "icono.icns"),
        bundle_identifier="io.github.drupalio.ghostwriter",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": "Ghostwriter",
            "CFBundleDevelopmentRegion": "es",
            "LSMinimumSystemVersion": "13.0",  # la que pide Z3
            "NSHighResolutionCapable": True,
            "NSDocumentsFolderUsageDescription": "Ghostwriter guarda tus textos en Documentos/Ghostwriter.",
        },
    )

"""Hace icono.ico con los tamaños que usa Windows. Solo si cambia icono.png, y en un Mac:

python empaquetar/icono_de_windows.py
"""

import struct
import subprocess
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TAMANOS = (16, 24, 32, 48, 64, 128, 256)

with tempfile.TemporaryDirectory() as carpeta:
    dibujos = []
    for lado in TAMANOS:
        png = Path(carpeta) / f"{lado}.png"
        orden = ["sips", "-z", str(lado), str(lado), str(RAIZ / "icono.png"), "--out", str(png)]
        subprocess.run(orden, check=True, capture_output=True)
        dibujos.append(png.read_bytes())

# Un .ico es una lista de dónde empieza cada dibujo, y detrás los dibujos (aquí, en PNG). 256 se escribe como 0.
cabecera = struct.pack("<HHH", 0, 1, len(dibujos))
sitio = len(cabecera) + 16 * len(dibujos)
for lado, dibujo in zip(TAMANOS, dibujos):
    cabecera += struct.pack("<BBBBHHII", lado % 256, lado % 256, 0, 0, 1, 32, len(dibujo), sitio)
    sitio += len(dibujo)
(RAIZ / "icono.ico").write_bytes(cabecera + b"".join(dibujos))

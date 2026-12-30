"""escritorio: lo que hace la app instalada al abrirla. Arranca Ghostwriter con los textos de Documentos y enseña la página."""

from __future__ import annotations

import errno
import os
import shutil
import subprocess
import sys
import traceback
import webbrowser
from pathlib import Path

from ghostwriter import sistema
from ghostwriter.web.servidor import Servidor, cerrar_sin_pagina

PUERTO = 8420
CARPETA = "Ghostwriter"
REGISTRO_LLENO = 1_000_000  # bytes: se empieza de nuevo
EJEMPLO = ("valdemora.md", "valdemora.ghost")
OCUPADO = {errno.EADDRINUSE, errno.EACCES}  # el puerto; Windows, según el caso, dice lo uno o lo otro


def anadir(ordenes):
    p = ordenes.add_parser("escritorio", help="abre los textos de Documentos/Ghostwriter, como la app instalada")
    p.add_argument("--carpeta", help="otra carpeta de textos")
    p.add_argument("--puerto", type=int, default=int(os.environ.get("GHOSTWRITER_PUERTO", PUERTO)))
    p.add_argument("--sin-pagina", action="store_true", help="no abrir el navegador")
    p.add_argument("--aqui", action="store_true", help="quedarse en este proceso (en un Mac, la app se aparta)")
    p.set_defaults(hacer=abrir)


def abrir(a):
    if sistema.MAC and not a.aqui:
        return _apartarse(a)
    sistema.sin_lo_del_paquete()
    if sys.stderr is None or not sys.stderr.isatty():
        _al_registro()
    try:
        return _servir(a)
    except Exception as fallo:
        traceback.print_exc()
        sistema.avisar(f"No se ha podido abrir Ghostwriter: {fallo}\n\nLos detalles están en {sistema.registro()}")
        return 1


def _servir(a):
    carpeta = Path(a.carpeta) if a.carpeta else sistema.documentos() / CARPETA
    _primera_vez(carpeta)
    direccion = f"http://localhost:{a.puerto}"
    try:
        servidor = Servidor(carpeta, a.puerto)
    except OSError as fallo:
        if fallo.errno not in OCUPADO:
            raise
        servidor = None  # Ghostwriter ya está abierto, y solo falta enseñarlo
    if not a.sin_pagina:
        webbrowser.open(direccion)
    if servidor:
        cerrar_sin_pagina(servidor)
        servidor.serve_forever()


def _primera_vez(carpeta):
    """Crea la carpeta de los textos, con la novela de ejemplo dentro."""
    if carpeta.is_dir():
        return
    carpeta.mkdir(parents=True)
    for nombre in EJEMPLO:
        shutil.copyfile(sistema.RAIZ / nombre, carpeta / nombre)


def _apartarse(a):
    """En un Mac, una app que sigue en marcha no se abre otra vez: al pulsar su icono no pasaría nada. Por eso el programa
    se queda aparte y la app termina enseguida, así que volver a pulsarla vuelve a enseñar la página."""
    orden = [sys.executable] if sistema.INSTALADA else [sys.executable, "-m", "ghostwriter"]
    orden += ["escritorio", "--aqui", "--puerto", str(a.puerto)]
    if a.carpeta:
        orden += ["--carpeta", str(Path(a.carpeta).resolve())]
    if a.sin_pagina:
        orden += ["--sin-pagina"]
    subprocess.Popen(
        orden,
        cwd=sistema.RAIZ,
        stdin=subprocess.DEVNULL,
        start_new_session=True,
    )


def _al_registro():
    """Se añade al final: abrir la app otra vez no borra lo que apuntó la que sigue en marcha."""
    archivo = sistema.registro()
    archivo.parent.mkdir(parents=True, exist_ok=True)
    lleno = archivo.is_file() and archivo.stat().st_size > REGISTRO_LLENO
    sys.stdout = sys.stderr = archivo.open("w" if lleno else "a", encoding="utf-8", buffering=1)

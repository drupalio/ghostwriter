"""arnes: lo que usa un modelo para escribir una novela con Ghostwriter.

python -m ghostwriter arnes CARPETA guia
python -m ghostwriter arnes CARPETA nuevo PROYECTO "Título"
python -m ghostwriter arnes CARPETA declarar PROYECTO < teoria.ghost
python -m ghostwriter arnes CARPETA escribir PROYECTO ESCENA [--ensayo] < escena.md
python -m ghostwriter arnes CARPETA comprobar PROYECTO
python -m ghostwriter arnes CARPETA leer PROYECTO [ESCENA] [--anotado]
python -m ghostwriter arnes CARPETA estado PROYECTO ESCENA [--cuando="2024-11-22 20:00"]
python -m ghostwriter arnes CARPETA teoria PROYECTO
python -m ghostwriter arnes CARPETA revisar PROYECTO [ESCENA] [--sin-ia]
python -m ghostwriter arnes CARPETA descartar PROYECTO ID MOTIVO…
python -m ghostwriter arnes CARPETA deshacer PROYECTO
python -m ghostwriter arnes CARPETA grafo PROYECTO [escena:8 | personaje:Clara | capa:tiempo…] [--desde=2004] [--hasta=2010]
python -m ghostwriter arnes CARPETA buscar PROYECTO NOMBRE
python -m ghostwriter arnes CARPETA impacto PROYECTO escena:8
python -m ghostwriter arnes CARPETA cambios PROYECTO [VERSION]
python -m ghostwriter arnes CARPETA saga SAGA
python -m ghostwriter arnes CARPETA mcp                   # servidor MCP por la entrada y salida estándar

Todo contesta en JSON. Un proyecto son dos archivos de la carpeta: PROYECTO.ghost (la teoría y el plan) y PROYECTO.md
(el texto con sus anotaciones). Se abren también en la app, y su «Deshacer» deshace lo que haga el modelo.
"""

from __future__ import annotations

import argparse
import json
import sys

from ghostwriter.arnes import mcp
from ghostwriter.arnes.arnes import Arnes
from ghostwriter.arnes.herramientas import HERRAMIENTAS
from ghostwriter.lenguaje.modelo import ErrorGhost


def anadir(ordenes):
    p = ordenes.add_parser(
        "arnes",
        help="las herramientas con las que un modelo escribe, en JSON o como servidor MCP",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("carpeta", help="la carpeta de las historias")
    p.add_argument("herramienta", help="una de las de arriba")
    p.add_argument("resto", nargs=argparse.REMAINDER, help="lo que lleva esa herramienta")
    p.set_defaults(hacer=usar)


def usar(a):
    arnes = Arnes(a.carpeta)
    if a.herramienta == "mcp":
        sys.stdin.reconfigure(encoding="utf-8")
        sys.stdout.reconfigure(encoding="utf-8")
        mcp.servidor_mcp(arnes)
        return 0
    try:
        r = llamar(arnes, a.herramienta, a.resto)
    except (ErrorGhost, IndexError, TypeError, OSError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        return 2
    print(r["guia"] if a.herramienta == "guia" else json.dumps(r, ensure_ascii=False, indent=1))
    return 0


def llamar(arnes, herramienta, resto):
    """Traduce lo escrito en la terminal a los argumentos de la herramienta."""
    opciones = dict(x[2:].partition("=")[::2] for x in resto if x.startswith("--"))  # «--desde=2004» o «--ensayo»
    valores = [x for x in resto if not x.startswith("--")]
    if herramienta == "declarar":
        return arnes.declarar(valores[0], sys.stdin.read())
    if herramienta == "escribir":
        return arnes.escribir(valores[0], valores[1], sys.stdin.read(), "ensayo" in opciones)
    if herramienta == "estado":
        return arnes.estado(valores[0], valores[1], opciones.get("cuando"))
    if herramienta == "leer":
        return arnes.leer(valores[0], valores[1] if len(valores) > 1 else None, "anotado" in opciones)
    if herramienta == "revisar":
        return arnes.revisar(valores[0], valores[1] if len(valores) > 1 else None, "sin-ia" not in opciones)
    if herramienta == "descartar":
        return arnes.descartar(valores[0], valores[1], " ".join(valores[2:]))
    nombres = next((list(h[2]) for h in HERRAMIENTAS if h[0] == herramienta), [])  # en el orden en que se declaran
    argumentos = dict(zip(nombres, valores))
    argumentos.update({k: opciones[k] for k in ("desde", "hasta") if opciones.get(k)})
    return mcp.llamar(arnes, herramienta, argumentos)

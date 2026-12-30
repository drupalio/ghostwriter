"""Lee la orden y llama al módulo que la hace.

Cada módulo de órdenes tiene una función `anadir(ordenes)` que declara las suyas y dice, con `hacer`, qué función las
cumple. Esa función recibe los argumentos y devuelve el código de salida (nada o 0 si todo fue bien).
"""

from __future__ import annotations

import argparse
import sys

from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.terminal import app, arnes, comprobar, consultar, escribir, escritorio, generos, motores, proponer


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="ghostwriter", description="Comprueba que un texto no se contradiga, y ayuda a escribirlo."
    )
    ordenes = ap.add_subparsers(dest="orden", required=True, metavar="orden")
    for modulo in (app, escritorio, comprobar, consultar, motores, proponer, escribir, generos, arnes):
        modulo.anadir(ordenes)
    a = ap.parse_args(argv)
    try:
        return a.hacer(a) or 0
    except (ErrorGhost, ErrorGrafo, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2

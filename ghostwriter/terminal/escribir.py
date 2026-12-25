"""escribir: el modelo local planea y escribe un libro (o un ensayo, si ya tiene sus fuentes) a través del arnés."""

from __future__ import annotations

import sys
from pathlib import Path

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor.escritor import PALABRAS, VERSOS, Escritor
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.revision.cuaderno import REVISOR
from ghostwriter.textos import lo_pedido

ESCENAS = 6


def anadir(ordenes):
    p = ordenes.add_parser("escribir", help="un modelo de tu equipo planea y escribe un texto a través del arnés")
    p.add_argument("carpeta", help="la carpeta de las historias")
    p.add_argument("proyecto", help="nombre del proyecto: letras, números, - o _")
    p.add_argument("--idea", help="de qué va el libro (para un proyecto nuevo o sin plan)")
    p.add_argument("--escenas", type=int, help=f"si no se dice, {ESCENAS}, o las normales en su género")
    p.add_argument(
        "--palabras", type=int, help=f"por escena, más o menos; si no se dice, {PALABRAS}, o las de su género"
    )
    p.add_argument("--versos", type=int, help=f"por poema; si no se dice, {VERSOS}, o los de su forma")
    p.add_argument("--modelo", help=f"si no se dice, el mejor de los que tengas: {', '.join(ollama.QUE_ESCRIBEN)}")
    p.add_argument("--sin-revision", action="store_true", help="sin auditor ni crítico (más rápido)")
    p.add_argument("--rondas", type=int, default=2, help="arreglos por escena tras cada comprobación")
    p.add_argument("--intentos", type=int, default=5, help="versiones del plan antes de rendirse")
    p.set_defaults(hacer=escribir)


def escribir(a):
    carpeta = Path(a.carpeta).expanduser()
    if not carpeta.is_dir():
        print(f"no existe la carpeta {carpeta}", file=sys.stderr)
        return 2
    modelo = a.modelo or ollama.los_que_escriben()[0]
    ollama.comprobar_ia(modelo)
    if not a.sin_revision:
        ollama.comprobar_ia(REVISOR)
    arnes = Arnes(carpeta)
    ghost = arnes.abrir(a.proyecto).ghost if arnes.existe(a.proyecto) else ""
    if ghost and (chocan := lo_pedido.choques(lectura.leer(ghost))):
        for parte, choque in chocan:
            print(f"✗ {f'(escena {parte}) ' if parte else ''}{lo_pedido.decir(choque)}", file=sys.stderr)
        return 2
    genero = lectura.genero_de(ghost)
    escritor = Escritor(
        arnes, a.proyecto, Modelo(modelo), a.palabras, max(0, a.rondas), not a.sin_revision, decir,
        genero, a.versos,
    )  # fmt: skip
    try:
        if not escritor.tiene_plan():
            if not a.idea:
                print("Este proyecto aún no tiene plan: dime de qué va con --idea.", file=sys.stderr)
                return 2
            titulo = lectura.leer(ghost).titulo if ghost else None
            cuantas = genero.configuracion().cuantas("partes", a.escenas, ESCENAS)
            idea = escritor.planificador.reunir(Idea(a.idea, cuantas, titulo, (), ghost, carpeta))
            if escritor.planificador.planear(idea, max(1, a.intentos)).problemas:
                return 1
        elif a.idea:
            decir("El proyecto ya tiene plan: sigo con él (la idea nueva no se usa; cambia el plan en la app).")
        escritor.escribir_todo()
        return escritor.resumen()
    except KeyboardInterrupt:
        print("\nParado. Lo escrito se queda; vuelve a llamarme para seguir.", file=sys.stderr)
        return 130


def decir(texto):
    print(texto, flush=True)

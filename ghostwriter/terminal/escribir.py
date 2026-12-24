"""escribir: el modelo local planea y escribe un libro (o un ensayo, si ya tiene sus fuentes) a través del arnés."""

from __future__ import annotations

import sys
from pathlib import Path

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor.escritor import VERSOS, Escritor
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import lectura
from ghostwriter.revision.cuaderno import REVISOR


def anadir(ordenes):
    p = ordenes.add_parser("escribir", help="un modelo de tu equipo planea y escribe un libro a través del arnés")
    p.add_argument("carpeta", help="la carpeta de las historias")
    p.add_argument("proyecto", help="nombre del proyecto: letras, números, - o _")
    p.add_argument("--idea", help="de qué va el libro (para un proyecto nuevo o sin plan)")
    p.add_argument("--escenas", type=int, default=6)
    p.add_argument("--palabras", type=int, default=500, help="palabras por escena, más o menos")
    p.add_argument("--versos", type=int, default=VERSOS, help="versos por poema, si no lo dice su forma")
    p.add_argument("--modelo", default=MODELO)
    p.add_argument("--sin-revision", action="store_true", help="sin auditor ni crítico (más rápido)")
    p.add_argument("--rondas", type=int, default=2, help="arreglos por escena tras cada comprobación")
    p.add_argument("--intentos", type=int, default=5, help="versiones del plan antes de rendirse")
    p.set_defaults(hacer=escribir)


def escribir(a):
    carpeta = Path(a.carpeta).expanduser()
    if not carpeta.is_dir():
        print(f"no existe la carpeta {carpeta}", file=sys.stderr)
        return 2
    ollama.comprobar_ia(a.modelo)
    if not a.sin_revision:
        ollama.comprobar_ia(REVISOR)
    arnes = Arnes(carpeta)
    ghost = arnes.abrir(a.proyecto).ghost if arnes.existe(a.proyecto) else ""
    escritor = Escritor(
        arnes, a.proyecto, Modelo(a.modelo), a.palabras, max(0, a.rondas), not a.sin_revision, decir,
        lectura.genero_de(ghost), a.versos,
    )  # fmt: skip
    try:
        if not escritor.tiene_plan():
            if not a.idea:
                print("Este proyecto aún no tiene plan: dime de qué va con --idea.", file=sys.stderr)
                return 2
            titulo = lectura.leer(ghost).titulo if ghost else None
            idea = escritor.planificador.reunir(Idea(a.idea, max(1, a.escenas), titulo, (), ghost, carpeta))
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

"""grafo y preguntar: mirar una historia o una saga sin cambiar nada."""

from __future__ import annotations

import sys
from pathlib import Path

from ghostwriter.grafo import abrir, formatos
from ghostwriter.grafo.elementos import VISTAS
from ghostwriter.grafo.filtro import Filtro
from ghostwriter.grafo.formatos import EXPORTADORES
from ghostwriter.ia import ollama
from ghostwriter.ia.asistente.asistente import Asistente
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller.taller import Taller


def anadir(ordenes):
    p = ordenes.add_parser("grafo", help="navega la historia como un grafo de grafos, o lo exporta")
    p.add_argument("archivo")
    p.add_argument("vista", nargs="?", default="historia", choices=VISTAS)
    p.add_argument("args", nargs="?", help="la capa, el capítulo, la escena, el nodo (personaje:Clara) o A|B")
    p.add_argument("--desde")
    p.add_argument("--hasta")
    p.add_argument("--ocultar", default="", help="capas o tipos separados por comas")
    p.add_argument("--profundidad", default=1)
    p.add_argument("--formato", default="texto", choices=list(EXPORTADORES))
    p.add_argument("--buscar")
    p.set_defaults(hacer=ver_grafo)
    p = ordenes.add_parser("preguntar", help="pregunta algo sobre una historia al modelo local")
    p.add_argument("historia", help="un archivo .ghost o .saga")
    p.add_argument("pregunta")
    p.add_argument("--consultas", action="store_true", help="enseña qué mira el modelo")
    p.add_argument("--pensar", action="store_true", help="que lo piense más: acierta más y tarda más")
    p.set_defaults(hacer=preguntar)


def ver_grafo(a):
    grafo = abrir.de_archivo(a.archivo)
    if a.buscar is not None:
        for nodo in grafo.buscar(a.buscar):
            print(f"{nodo['id']}\t{nodo['tipo']}\t{nodo['nombre']}")
        return
    vista = grafo.ver(a.vista, a.args, Filtro(a.desde, a.hasta, a.ocultar, a.profundidad))
    sys.stdout.write(formatos.exportar(vista, a.formato))


def preguntar(a):
    ruta = Path(a.historia)
    if not ruta.is_file():
        raise ErrorGhost(f"no existe {ruta}")
    ollama.comprobar_ia(MODELO)
    avisa = (lambda texto: print("  ·", texto, file=sys.stderr)) if a.consultas else None
    r = Asistente(Taller(ruta.parent), ruta.name, avisa=avisa, pensar=a.pensar).preguntar(a.pregunta)
    print(r["texto"])
    if r["dudas"]:
        print(f"\nOjo: nombra cosas que no están en la historia ({', '.join(r['dudas'])}).")

"""proponer y aprobar: de un manuscrito a una propuesta de .ghost, con el modelo local."""

from __future__ import annotations

from pathlib import Path

from ghostwriter.ia.lectura import propuesta
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje.modelo import ErrorGhost


def anadir(ordenes):
    p = ordenes.add_parser("proponer", help="lee un manuscrito con la IA y propone sus hechos")
    p.add_argument("manuscrito", type=Path)
    p.add_argument("--base", type=Path, help=".ghost con tus personajes, lugares y secretos")
    p.add_argument("--modelo", default=MODELO)
    p.add_argument("--pensar", action="store_true", help="más lento, a veces más preciso")
    p.set_defaults(hacer=proponer)
    p = ordenes.add_parser("aprobar", help="repasa uno a uno los hechos propuestos")
    p.add_argument("propuesta", type=Path)
    p.set_defaults(hacer=aprobar)


def proponer(a):
    final, descartes = propuesta.proponer(a.manuscrito, a.base, a.modelo, a.pensar)
    destino = a.manuscrito.with_suffix(".propuesta.ghost")
    if destino.exists():
        raise ErrorGhost(f"{destino.name} ya existe; bórralo o renómbralo para no perder lo aprobado")
    destino.write_text(final, encoding="utf-8")
    for d in descartes:
        print(f"descartado, {d}")
    print(f"Propuesta en {destino.name}. Ahora: python -m ghostwriter aprobar {destino.name}")


def aprobar(a):
    quedan = propuesta.aprobar(a.propuesta)
    print(f"\nGuardado. Quedan {quedan} hechos sin aprobar.")

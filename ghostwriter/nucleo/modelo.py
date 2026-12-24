"""Las reglas que se comprueban y las contradicciones que salen."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

ORDEN = 1000  # hueco para ordenar lo que ocurre dentro de una misma escena


@dataclass
class Regla:
    tipo: str
    formula: object
    hechos: list
    motivo: str
    escenas: tuple = ()
    pista: str = ""
    en_detalle: Callable | None = None  # da (la fórmula sin dar nada por sabido, {marca: línea en que se apoya})


@dataclass
class Conflicto:
    regla: Regla
    hechos: list  # conjunto mínimo de líneas que chocan

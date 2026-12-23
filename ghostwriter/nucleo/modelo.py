"""Las reglas que se comprueban y las contradicciones que salen."""

from __future__ import annotations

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


@dataclass
class Conflicto:
    regla: Regla
    hechos: list  # conjunto mínimo de líneas que chocan

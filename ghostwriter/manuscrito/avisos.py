"""Un aviso sobre lo que dice el texto. Los de la historia (edades, lugares, secretos) los da el núcleo."""

from __future__ import annotations

from typing import NamedTuple


class Aviso(NamedTuple):
    clase: str  # cada comprobación tiene las suyas: fuentes/respaldo.py, poemas/metrica.py
    motivo: str
    hechos: list = []
    parte: str | None = None
    frase: str = ""  # la del texto, si el aviso es del texto
    sitio: tuple | None = None  # (línea, desde, hasta) en el texto, como los de las anotaciones

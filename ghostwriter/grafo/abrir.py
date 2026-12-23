"""El grafo de una historia en disco."""

from __future__ import annotations

from pathlib import Path

from ghostwriter.grafo.grafo import Grafo
from ghostwriter.lenguaje import lectura
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.nucleo.nucleo import Nucleo


def de_archivo(ruta):
    """El grafo de una historia en disco: su .ghost con las anotaciones de su manuscrito."""
    ruta = Path(ruta)
    ghost = lectura.leer_archivo(ruta)
    historia = lectura.leer(ghost)
    md = ""
    if historia.manuscrito:
        camino = ruta.parent / historia.manuscrito[0]
        md = camino.read_text(encoding="utf-8") if camino.is_file() else ""
    texto, _ = anotaciones.combinar(ghost, md)
    nucleo = Nucleo(lectura.leer(texto))
    prosa = dict(partes.partir(anotaciones.limpiar(md))) if md else {}
    return Grafo(nucleo, prosa, ruta.name)

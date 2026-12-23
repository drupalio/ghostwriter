"""Las historias ya leídas y comprobadas, para no repetir el trabajo."""

from __future__ import annotations

from ghostwriter.lenguaje import lectura
from ghostwriter.manuscrito import anotaciones
from ghostwriter.nucleo.nucleo import Nucleo


class Biblioteca:
    """Las historias ya leídas y comprobadas, para no repetir el trabajo."""

    def __init__(self, carpeta):
        self.carpeta = carpeta
        self.memoria = (None, None)  # (texto, su núcleo)

    def nucleo(self, texto):
        if self.memoria[0] != texto:
            historia = lectura.leer(texto)
            self.memoria = (texto, Nucleo(historia))
        return self.memoria[1]

    def todo(self, ruta, ghost=None, md=None):
        """(.ghost con las anotaciones del texto al final, origen de esas líneas en el texto, texto con anotaciones)."""
        ghost = ruta.read_text(encoding="utf-8") if ghost is None else ghost
        if md is None:
            camino = self.carpeta.manuscrito_de(ruta, ghost)
            md = camino.read_text(encoding="utf-8") if camino else ""
        texto, origen = anotaciones.combinar(ghost, md)
        return texto, origen, md

    def manuscrito(self, ruta, historia):
        if not historia.manuscrito:
            return None, None
        md = (ruta.parent / historia.manuscrito[0]).resolve()
        if not md.is_relative_to(self.carpeta.raiz) or not md.is_file():
            return None, None
        return md, md.read_text(encoding="utf-8")

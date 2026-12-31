"""Lo que el auditor y el crítico dicen de cada escena."""

from __future__ import annotations

from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision.cuaderno import Cuaderno
from ghostwriter.taller import organizador


class Revisiones:
    """Lo que el auditor y el crítico dicen de cada escena."""

    def __init__(self, carpeta, biblioteca):
        self.carpeta, self.biblioteca = carpeta, biblioteca

    def pulir(self, d, nucleo, escena):
        """Lo que queda por pulir en una escena: estilo (al momento) y lo que dijeron el auditor y el crítico."""
        prosas = organizador.prosas_de(d["md"])
        if escena not in prosas:
            return {"abiertos": [], "revisada": False, "escrita": False}
        abiertos, sin_revisar = self._cuaderno(d, nucleo, prosas).abiertos(escena)
        return {"abiertos": abiertos, "revisada": escena not in sin_revisar, "escrita": True}

    def revisar(self, d):
        """Pasa el auditor y el crítico por la escena del cursor (tarda alrededor de un minuto) y guarda lo que digan."""
        texto, origen, md = self.biblioteca.todo(self.carpeta.ruta(d["archivo"]))
        nucleo, prosas, escena = self.biblioteca.nucleo(texto), organizador.prosas_de(md), d["escena"]
        if escena not in prosas:
            raise ErrorGhost("esta escena todavía no tiene texto guardado")
        fallos = self._cuaderno(d, nucleo, prosas, texto).revisar(escena, nucleo, origen)
        if fallos:
            raise ErrorGhost(f"el {', '.join(fallos)} no dio una respuesta completa; prueba otra vez")
        return {"hecho": True}

    def descartar(self, d):
        texto, _, md = self.biblioteca.todo(self.carpeta.ruta(d["archivo"]))
        cuaderno = self._cuaderno(d, self.biblioteca.nucleo(texto), organizador.prosas_de(md))
        return {"quedan": cuaderno.descartar(d["id"], d["motivo"])}

    def _cuaderno(self, d, nucleo, prosas, ghost=""):
        """Se guarda junto a la historia: es el mismo que usa el arnés."""
        ruta = self.carpeta.ruta(d["archivo"])
        return Cuaderno(ruta.parent, ruta.stem, nucleo.libro, prosas, ghost)

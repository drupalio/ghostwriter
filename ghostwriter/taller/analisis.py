"""Analizar un texto y buscar rimas, con lo que hay en el editor aunque no se haya guardado."""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import partes
from ghostwriter.revision import analisis
from ghostwriter.textos import metrica, rimas


class Analisis:
    def __init__(self, carpeta, biblioteca):
        self.carpeta, self.biblioteca = carpeta, biblioteca

    def ver(self, pide):
        """Una escena en números, al lado del texto entero. De un poema, además, sus versos medidos."""
        historia, md = self._abrir(pide)
        prosas = dict(partes.partir(md))
        ident = pide.get("escena") or next(iter(prosas), None)
        if ident not in prosas:
            raise ErrorGhost(historia.genero.decir("aquí no hay texto: pon el cursor en una escena escrita"))
        nombres = [*historia.personajes, *historia.lugares]
        titulos = {escena.id: escena.titulo for escena in historia.escenas.values()}
        if historia.genero.versifica:
            poemas = metrica.verso_a_verso(historia, md)
            suyo = next((poema for poema in poemas if poema["escena"] == ident), None)
            datos = {"poema": suyo, "mas_usadas": analisis.mas_usadas(prosas[ident], nombres)}
        else:
            datos = analisis.analizar(prosas, ident, nombres)
        return {"escena": ident, "titulo": titulos.get(ident, ""), "titulos": titulos, **datos}

    def rimas(self, pide):
        """Las rimas de `palabra`; si no se dice, de la que toque en el verso de la línea `linea`. `antes`: lo que ya hay
        en ese verso."""
        toca = {"con": None, "rima": rimas.CONSONANTE, "mide": None, "letra": None}
        if pide.get("linea"):
            toca = rimas.lo_que_pide(*self._abrir(pide), pide["linea"])
        palabra = sintaxis.limpio(pide.get("palabra") or toca["con"] or "")
        rima, antes = pide.get("rima") or toca["rima"], pide.get("antes") or ""
        mide = toca["mide"] if pide.get("que_quepan", True) else None
        return {**toca, "van": rimas.mide_ahora(antes), **rimas.sugerir(palabra, rima, antes, mide)}

    def _abrir(self, pide):
        texto, _, md = self.biblioteca.todo(self.carpeta.ruta(pide["archivo"]), pide.get("ghost"), pide.get("md"))
        return self.biblioteca.nucleo(texto).historia, md or ""

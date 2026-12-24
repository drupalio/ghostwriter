"""Dos maneras de leer cuándo pasa cada cosa.

Una ley se escribe una sola vez y se lee con los dos relojes. Con el del libro, las escenas van en el orden en que se
leen mientras nada diga otra cosa: las respuestas son True o False. Con el libre, el orden es lo que Z3 tenga que
averiguar: las respuestas son fórmulas, y lo que no cabe con ningún orden es una contradicción.
"""

from __future__ import annotations

import re
from datetime import date

import z3

from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.nucleo import edades, saber
from ghostwriter.nucleo.formulas import no, o, y


class RelojDelLibro:
    def __init__(self, nucleo):
        self.nucleo = nucleo
        self.puesto = {ident: i for i, ident in enumerate(nucleo.cronologia)}
        self._dias, self._edades = {}, {}

    def pasa(self, hecho):
        """Lo que está escrito, pasa."""
        return True

    def antes(self, una, otra):
        return self.puesto[una] < self.puesto[otra]

    def en_plazo(self, desde, ident, plazo):
        """Empieza, seguro, antes de que termine el plazo."""
        return self.nucleo.ventanas[ident][1] <= self._fin(desde, 0, plazo)

    def fuera_de_plazo(self, desde, ident, plazo):
        """Empieza, seguro, cuando el plazo ya ha terminado."""
        return self.nucleo.ventanas[ident][0] > self._fin(desde, 1, plazo)

    def _fin(self, desde, extremo, plazo):
        """extremo 0: lo antes que puede acabar; 1: lo más tarde."""
        return self.nucleo.ventanas[desde][extremo] + self.nucleo.historia.escenas[desde].dura + plazo

    def sabe(self, ident, personaje, secreto):
        """(¿seguro que lo sabe?, ¿seguro que no?)"""
        lo_sabe = o(*saber.lo_sabia(self.nucleo, ident, personaje, secreto, self.pasa))
        if isinstance(lo_sabe, bool):
            return lo_sabe, not lo_sabe
        return self.nucleo.seguro(lo_sabe), not self.nucleo.posible(lo_sabe)

    def cumplidos(self, ident, personaje, anios):
        """(¿seguro que ya los ha cumplido?, ¿seguro que no?)"""
        entre = self._edad(ident, personaje)
        return (entre[0] >= anios, entre[1] < anios) if entre else (False, False)

    def _edad(self, ident, personaje):
        """(la mínima, la máxima), o None si no se sabe."""
        if (ident, personaje) not in self._edades:
            if ident not in self._dias:
                self._dias[ident] = self.nucleo.extremos(self.nucleo.inicio[ident])
            dicha = edades.decir_edad(self.nucleo, personaje, self._dias[ident])
            m = re.fullmatch(r"(?:entre (\d+) y )?(\d+) años", dicha)
            self._edades[ident, personaje] = (int(m[1] or m[2]), int(m[2])) if m else None
        return self._edades[ident, personaje]


class RelojLibre:
    def __init__(self, nucleo, en_detalle=False):
        """`en_detalle`: nada se da por sabido, ni las fechas ni las líneas escritas. Es más lento, y sirve para que
        Z3 diga cuáles hacen falta para que algo choque; quedan en `dichos` (marca -> hecho)."""
        self.nucleo, self.en_detalle = nucleo, en_detalle
        self.puesto = {ident: i for i, ident in enumerate(nucleo.cronologia)}
        self.dichos = {}

    def pasa(self, hecho):
        if not self.en_detalle or hecho is None:
            return True
        marca = z3.Bool(f"dicho|{hecho.linea}|{hecho.escena}")
        self.dichos[marca] = hecho
        return marca

    def antes(self, una, otra):
        """Dos escenas del mismo minuto van en el orden del libro."""
        if una == otra:
            return False
        if not self.en_detalle:
            (antes_una, tarde_una), (antes_otra, tarde_otra) = self.nucleo.ventanas[una], self.nucleo.ventanas[otra]
            if tarde_una < antes_otra:
                return True
            if tarde_otra < antes_una:
                return False
        inicio = self.nucleo.inicio
        return inicio[una] <= inicio[otra] if self.puesto[una] < self.puesto[otra] else inicio[una] < inicio[otra]

    def en_plazo(self, desde, ident, plazo):
        return self.nucleo.inicio[ident] <= self._fin(desde, plazo)

    def fuera_de_plazo(self, desde, ident, plazo):
        return self.nucleo.inicio[ident] > self._fin(desde, plazo)

    def _fin(self, desde, plazo):
        return self.nucleo.inicio[desde] + self.nucleo.historia.escenas[desde].dura + plazo

    def sabe(self, ident, personaje, secreto):
        lo_sabe = o(*saber.lo_sabia(self.nucleo, ident, personaje, secreto, self.pasa))
        return lo_sabe, no(lo_sabe)

    def cumplidos(self, ident, personaje, anios):
        """Como en las reglas de edad: exacto si la escena tiene fecha, y si no con unos días de margen."""
        empieza, nace = self.nucleo.inicio[ident], self.nucleo.nace[personaje]
        cumple = nace + 365 * anios + anios // 4
        ya, aun_no = empieza > (cumple + 2) * DIA, empieza + DIA < (cumple - 2) * DIA
        cuando = self.nucleo.historia.escenas[ident].cuando
        if not cuando:
            return ya, aun_no
        en_fecha = y(empieza >= cuando[0], empieza <= cuando[1])
        primero, ultimo = (
            fechas.hace_anios(date.fromordinal(minuto // DIA), anios).toordinal() for minuto in cuando[:2]
        )
        return o(ya, y(en_fecha, nace <= primero)), o(aun_no, y(en_fecha, nace > ultimo))

"""Comprueba las leyes que el escritor pone a su mundo.

Cada ley se prueba con todos los nombres que pueden ocupar sus variables (∀), escena a escena, en orden cronológico.
"""

from __future__ import annotations

import z3

from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.vocabulario import EVENTOS_LEY, FICHAS_LEY
from ghostwriter.nucleo.modelo import Conflicto, Regla
from ghostwriter.nucleo.predicados import Predicados

DEMASIADAS = 200_000  # combinaciones por escenas que ya no se comprueban


def seguir(nucleo):
    if not nucleo.historia.leyes:
        return
    predicados = Predicados(nucleo)
    for ley in nucleo.historia.leyes:
        combinaciones = _combinaciones(nucleo, ley)
        if len(combinaciones) * len(nucleo.cronologia) > DEMASIADAS:
            nucleo.preguntar(f"La ley «{ley.nombre}» tiene demasiadas combinaciones para comprobarla", ley.hecho)
            continue
        for nombres in combinaciones:
            _Prueba(nucleo, predicados, ley, nombres).comprobar()


def _combinaciones(nucleo, ley):
    """[{variable: nombre}], una por cada forma de rellenar la ley."""
    combinaciones = [{}]
    for variable, clase in ley.variables.items():
        nombres = list(getattr(nucleo.historia, FICHAS_LEY[clase]))
        if clase == "personaje":  # cada persona, una vez
            nombres = [p for p in nombres if nucleo.uno[p] == p]
        combinaciones = [{**una, variable: nombre} for una in combinaciones for nombre in nombres]
    return combinaciones


class _Prueba:
    """Una ley con sus variables ya puestas."""

    def __init__(self, nucleo, predicados, ley, nombres):
        self.nucleo, self.predicados, self.ley, self.nombres = nucleo, predicados, ley, nombres
        self.prohibe = ley.conclusion[0]  # la conclusión lleva ¬
        self.si = " y ".join(self._decir(literal) for literal in ley.condicion)
        self.cosa = self._decir((False, ley.conclusion[1]))
        self.por = f"Por la ley «{ley.nombre}»" + (f" ({ley.explicacion})" if ley.explicacion else "")

    def comprobar(self):
        """Con un suceso en la condición, la consecuencia «tiene que pasar» después. Pero si la consecuencia es un
        estado (sabe, tiene, está, una propiedad) y no lleva plazo, tiene que ser verdad ya en ese momento: se
        comprueba como una invariante."""
        es_suceso = lambda literal: literal[1][0] in EVENTOS_LEY or literal[1][0] in self.nucleo.historia.posibles
        al_momento = self.ley.modo is None and not es_suceso(self.ley.conclusion)
        if al_momento or not any(es_suceso(literal) for literal in self.ley.condicion):
            self._como_invariante()
        elif self.prohibe:
            self._como_prohibicion()
        else:
            self._como_obligacion()

    def _como_invariante(self):
        """En cada escena en que vale la condición vale la conclusión."""
        for ident in self.nucleo.cronologia:
            condicion = self._condicion(ident)
            if not all(verdad is True for verdad, _ in condicion):
                continue
            verdad, hecho = self._conclusion(ident)
            if verdad is False:
                debia = "no puede ser «{}», y lo es" if self.prohibe else "tendría que ser «{}», y no lo es"
                self._rota(
                    ident,
                    hecho or next((h for _, h in condicion if h), self.nucleo.historia.escenas[ident].hecho),
                    f"{self.por}: en la escena {ident} se cumple «{self.si}», así que {debia.format(self.cosa)}",
                )

    def _como_obligacion(self):
        """Desde que se da la condición, la conclusión tiene que pasar (y antes del plazo, si lo hay)."""
        desde = None  # escena en que se cumplió la condición, si sigue pidiendo algo
        con_plazo = self.ley.modo == "antes"
        for ident in self.nucleo.cronologia:
            if desde is None and self._se_da(ident):
                desde = ident
            if desde is None:
                continue
            if self._conclusion(ident)[0] is True:
                desde = None
            elif con_plazo and self._fuera_de_plazo(desde, ident):
                self._rota(
                    desde,
                    self.nucleo.historia.escenas[desde].hecho,
                    f"{self.por}: tras «{self.si}» en la escena {desde} tenía que pasar «{self.cosa}» antes de "
                    f"{fechas.formato_duracion(self.ley.plazo)}, y la escena {ident} ya es después",
                )
                desde = None
        if desde is not None:
            plazo = f" antes de {fechas.formato_duracion(self.ley.plazo)}" if con_plazo else ""
            self.nucleo.deber(
                f"{self.por}: tras «{self.si}» en la escena {desde} falta que pase «{self.cosa}»{plazo}",
                self.nucleo.historia.escenas[desde].hecho,
            )

    def _como_prohibicion(self):
        """Desde que se da la condición, la conclusión no puede pasar (mientras dure el plazo, si lo hay)."""
        desde = None
        con_plazo = self.ley.modo == "durante"
        for ident in self.nucleo.cronologia:
            if desde is None and self._se_da(ident):
                desde = ident
            if desde is None:
                continue
            if con_plazo and ident != desde and not self._en_plazo(desde, ident):
                if self._fuera_de_plazo(desde, ident):
                    desde = None
                continue
            verdad, hecho = self._conclusion(ident)
            if verdad is False:
                plazo = f" durante {fechas.formato_duracion(self.ley.plazo)}" if self.ley.modo else ""
                self._rota(
                    ident,
                    hecho or self.nucleo.historia.escenas[ident].hecho,
                    f"{self.por}: desde «{self.si}» en la escena {desde} no puede pasar «{self.cosa}»{plazo}, "
                    f"y pasa en la escena {ident}",
                )

    # Preguntas sobre una escena

    def _condicion(self, ident):
        return [self.predicados.literal(ident, literal, self.nombres) for literal in self.ley.condicion]

    def _se_da(self, ident):
        return all(verdad is True for verdad, _ in self._condicion(ident))

    def _conclusion(self, ident):
        return self.predicados.literal(ident, self.ley.conclusion, self.nombres)

    def _fuera_de_plazo(self, desde, ident):
        """La escena empieza, seguro, cuando el plazo ya ha terminado."""
        return self.nucleo.ventanas[ident][0] > self._fin_del_plazo(desde, 1)

    def _en_plazo(self, desde, ident):
        """La escena empieza, seguro, antes de que termine el plazo."""
        return self.nucleo.ventanas[ident][1] <= self._fin_del_plazo(desde, 0)

    def _fin_del_plazo(self, desde, extremo):
        """extremo 0: lo antes que puede acabar; 1: lo más tarde."""
        return self.nucleo.ventanas[desde][extremo] + self.nucleo.historia.escenas[desde].dura + self.ley.plazo

    # Lo que se cuenta al escritor

    def _decir(self, literal):
        negado, (predicado, args, operador, valor) = literal
        partes = [predicado, *[self.nombres.get(a, a) for a in args]]
        if operador:
            partes += [operador, str(self.nombres.get(valor, valor)).removesuffix(".0")]
        return ("¬ " if negado else "") + " ".join(partes)

    def _rota(self, ident, hecho, texto):
        motivo = self.nucleo.historia.escenas[ident].intencional.get("ley")
        if motivo is None:
            self.nucleo.preguntar(texto, hecho)
            return
        hechos = [self.ley.hecho, hecho]
        conflicto = Conflicto(Regla("ley", z3.BoolVal(True), hechos, texto, (ident,)), hechos)
        self.nucleo.intencionales.append((conflicto, ident, motivo))

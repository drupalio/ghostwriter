"""Comprueba las leyes que el escritor pone a su mundo.

Cada ley se prueba con todos los nombres que pueden ocupar sus variables (∀). De cada prueba salen «roturas»: las
escenas en las que se incumpliría. Una rotura es una contradicción si choca con algo escrito y no hay ningún orden de
las escenas que la evite; entonces Z3 dice qué líneas chocan. Si solo falta contarlo, queda sin explicar.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass

import z3

from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.modelo import Hecho
from ghostwriter.lenguaje.vocabulario import EVENTOS_LEY, FICHAS_LEY
from ghostwriter.nucleo.formulas import no, o, y
from ghostwriter.nucleo.modelo import Conflicto, Regla
from ghostwriter.nucleo.predicados import Predicados
from ghostwriter.nucleo.reloj import RelojDelLibro, RelojLibre

DEMASIADAS = 200_000  # combinaciones por escenas que ya no se comprueban
PISTA = "cambia la escena · cambia la ley · intencional ley"


def seguir(nucleo):
    if not nucleo.historia.leyes:
        return
    en_el_libro, libre = Predicados(nucleo, RelojDelLibro(nucleo)), Predicados(nucleo, RelojLibre(nucleo))
    for ley in nucleo.historia.leyes:
        if son_demasiadas(nucleo, ley):
            nucleo.preguntar(f"La ley «{ley.nombre}» tiene demasiadas combinaciones para comprobarla", ley.hecho)
            continue
        for nombres in _combinaciones(nucleo, ley):
            _Prueba(nucleo, ley, nombres, en_el_libro, libre).comprobar()


def son_demasiadas(nucleo, ley):
    """Si hay tantas formas de rellenar la ley que no se comprueba."""
    formas = math.prod(len(_nombres(nucleo, clase)) for clase in ley.variables.values())
    return formas * len(nucleo.cronologia) > DEMASIADAS


def _combinaciones(nucleo, ley):
    """[{variable: nombre}], una por cada forma de rellenar la ley."""
    opciones = [_nombres(nucleo, clase) for clase in ley.variables.values()]
    return [dict(zip(ley.variables, nombres)) for nombres in itertools.product(*opciones)]


def _nombres(nucleo, clase):
    """Los que puede ocupar una variable; cada persona, una vez."""
    nombres = list(getattr(nucleo.historia, FICHAS_LEY[clase]))
    return [p for p in nombres if nucleo.uno[p] == p] if clase == "personaje" else nombres


@dataclass
class _Rotura:
    """Una forma de incumplir la ley, y cómo se le cuenta al escritor."""

    si: Callable  # con unos predicados, la fórmula que dice que se incumple
    escena: str  # donde se avisa, y donde vale un «intencional ley»
    hecho: Hecho
    texto: str
    escrita: bool  # choca con algo escrito; si no, es que nadie lo cuenta


class _Prueba:
    """Una ley con sus variables ya puestas."""

    def __init__(self, nucleo, ley, nombres, en_el_libro, libre):
        self.nucleo, self.ley, self.nombres = nucleo, ley, nombres
        self.en_el_libro, self.libre = en_el_libro, libre
        self.escenas = nucleo.historia.escenas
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
        debia = "no puede ser «{}», y lo es" if self.prohibe else "tendría que ser «{}», y no lo es"
        for ident in self._donde_puede(self._condicion):
            hecho = self._hecho_que_choca(ident)
            texto = f"{self.por}: en la escena {ident} se cumple «{self.si}», así que {debia.format(self.cosa)}"
            rota = lambda leer, e=ident: y(self._condicion(leer, e), self._conclusion(leer, e).falso)
            self._juzgar(_Rotura(rota, ident, hecho, texto, self._esta_escrito(ident, ident)))

    def _como_prohibicion(self):
        """Desde que se da la condición, la conclusión no puede pasar (mientras dure el plazo, si lo hay)."""
        plazo = f" durante {fechas.formato_duracion(self.ley.plazo)}" if self.ley.modo else ""
        disparan = self._donde_puede(self._condicion)
        for ident in self._donde_puede(lambda leer, e: self._conclusion(leer, e).falso) if disparan else ():
            for desde in disparan:
                texto = (
                    f"{self.por}: desde «{self.si}» en la escena {desde} no puede pasar «{self.cosa}»{plazo}, "
                    f"y pasa en la escena {ident}"
                )
                hecho = self._conclusion(self.libre, ident).hecho or self.escenas[ident].hecho
                rota = lambda leer, d=desde, e=ident: y(
                    self._condicion(leer, d), self._sigue_en_pie(leer, d, e), self._conclusion(leer, e).falso
                )
                if self._juzgar(_Rotura(rota, ident, hecho, texto, self._esta_escrito(desde, ident))):
                    break  # con la primera basta

    def _sigue_en_pie(self, leer, desde, ident):
        """Si la prohibición que empieza en una escena alcanza a la otra."""
        if desde == ident:
            return True
        en_plazo = self.ley.modo != "durante" or leer.reloj.en_plazo(desde, ident, self.ley.plazo)
        return y(leer.reloj.antes(desde, ident), en_plazo)

    def _como_obligacion(self):
        """Desde que se da la condición, la conclusión tiene que pasar (y antes del plazo, si lo hay)."""
        pendiente, avisado_hasta = None, None
        for desde in self._donde_puede(self._condicion):
            if avisado_hasta and not self.en_el_libro.reloj.antes(avisado_hasta, desde):
                continue
            tarde = self._primera_fuera_de_plazo(desde) if self.ley.modo == "antes" else None
            if tarde:
                texto = (
                    f"{self.por}: tras «{self.si}» en la escena {desde} tenía que pasar «{self.cosa}» antes de "
                    f"{fechas.formato_duracion(self.ley.plazo)}, y la escena {tarde} ya es después"
                )
                rota = lambda leer, d=desde, x=tarde: y(
                    self._condicion(leer, d), leer.reloj.fuera_de_plazo(d, x, self.ley.plazo), no(self._pasa(leer, d))
                )
                if self._juzgar(_Rotura(rota, desde, self.escenas[desde].hecho, texto, escrita=False)):
                    avisado_hasta = tarde
                    continue
            if self._condicion(self.en_el_libro, desde) is True and self._pasa(self.en_el_libro, desde) is not True:
                pendiente = pendiente or desde
        if pendiente:
            plazo = f" antes de {fechas.formato_duracion(self.ley.plazo)}" if self.ley.modo == "antes" else ""
            self.nucleo.deber(
                f"{self.por}: tras «{self.si}» en la escena {pendiente} falta que pase «{self.cosa}»{plazo}",
                self.escenas[pendiente].hecho,
            )

    def _primera_fuera_de_plazo(self, desde):
        fuera = lambda ident: self.en_el_libro.reloj.fuera_de_plazo(desde, ident, self.ley.plazo)
        return next((ident for ident in self.nucleo.cronologia if fuera(ident)), None)

    def _pasa(self, leer, desde):
        """La conclusión llega a pasar, en la misma escena o después, y a tiempo."""
        llega = []
        for ident in self._donde_puede(lambda con, e: self._conclusion(con, e).cierto):
            a_tiempo = self.ley.modo != "antes" or no(leer.reloj.fuera_de_plazo(desde, ident, self.ley.plazo))
            luego = ident == desde or leer.reloj.antes(desde, ident)
            llega.append(y(self._conclusion(leer, ident).cierto, luego, a_tiempo))
        return o(*llega)

    # Lo que dicen los predicados

    def _donde_puede(self, formula):
        """Las escenas, en orden, en las que no está descartado."""
        return [ident for ident in self.nucleo.cronologia if formula(self.libre, ident) is not False]

    def _condicion(self, leer, ident):
        return y(*[leer.literal(ident, literal, self.nombres).cierto for literal in self.ley.condicion])

    def _conclusion(self, leer, ident):
        return leer.literal(ident, self.ley.conclusion, self.nombres)

    def _hecho_que_choca(self, ident):
        respuestas = [self.libre.literal(ident, literal, self.nombres) for literal in self.ley.condicion]
        hechos = [self._conclusion(self.libre, ident).hecho, *[respuesta.hecho for respuesta in respuestas]]
        return next((hecho for hecho in hechos if hecho), self.escenas[ident].hecho)

    def _esta_escrito(self, desde, ident):
        """Ni la condición se da, ni la conclusión falla, solo porque nadie lo cuente."""
        condicion = [self.libre.literal(desde, literal, self.nombres) for literal in self.ley.condicion]
        callado = any(respuesta.por_silencio is True for respuesta in condicion)
        return not callado and self._conclusion(self.libre, ident).por_silencio is not False

    # El veredicto

    def _juzgar(self, rotura):
        """Avisa si se incumple. Si no, la ley pasa a ser una regla más, y ayuda a saber cuándo pasa cada escena."""
        se_rompe = rotura.si(self.libre)
        if se_rompe is False:
            return False
        en_el_libro = rotura.si(self.en_el_libro) is True
        sin_remedio = se_rompe is True or not self.nucleo.posible(no(se_rompe))
        if rotura.escrita and sin_remedio:
            self.nucleo.motor.probar(self._regla(rotura, se_rompe))
            return True
        if en_el_libro:
            self._preguntar(rotura, sin_remedio)
            return True
        if rotura.escrita and not sin_remedio:
            self.nucleo.motor.probar(self._regla(rotura, se_rompe))
        return False

    def _regla(self, rotura, se_rompe):
        cumplida = z3.BoolVal(False) if se_rompe is True else z3.Not(se_rompe)
        hechos = [self.ley.hecho, rotura.hecho]
        return Regla("ley", cumplida, hechos, rotura.texto, (rotura.escena,), PISTA, lambda: self._en_detalle(rotura))

    def _en_detalle(self, rotura):
        """La misma regla sin dar nada por sabido, y las líneas en las que se apoya."""
        reloj = RelojLibre(self.nucleo, en_detalle=True)
        return z3.Not(rotura.si(Predicados(self.nucleo, reloj))), reloj.dichos

    def _preguntar(self, rotura, sin_remedio):
        motivo = self.escenas[rotura.escena].intencional.get("ley")
        if motivo is not None:
            hechos = [self.ley.hecho, rotura.hecho]
            conflicto = Conflicto(Regla("ley", z3.BoolVal(True), hechos, rotura.texto, (rotura.escena,)), hechos)
            self.nucleo.intencionales.append((conflicto, rotura.escena, motivo))
            return
        otro_orden = "" if sin_remedio else ". Si las escenas no van en ese orden, dilo con «tras» o con la fecha"
        self.nucleo.preguntar(rotura.texto + otro_orden, rotura.hecho)

    def _decir(self, literal):
        negado, (predicado, args, operador, valor) = literal
        partes = [predicado, *[self.nombres.get(a, a) for a in args]]
        if operador:
            partes += [operador, str(self.nombres.get(valor, valor)).removesuffix(".0")]
        return ("¬ " if negado else "") + " ".join(partes)

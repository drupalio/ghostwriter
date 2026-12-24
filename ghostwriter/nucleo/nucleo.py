"""El núcleo: comprueba que todo lo que dice la historia puede ser verdad a la vez."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from functools import cached_property

import z3

from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.nucleo import (
    consecuencias,
    cumplimiento,
    edades,
    estado,
    giros,
    huecos,
    identidades,
    lector,
    leyes_propias,
    lugares,
    mentiras,
    momento,
    perspectiva,
    saber,
    tiempo,
    valores,
    vida,
)
from ghostwriter.nucleo.motor import Motor


class Nucleo:
    """Todo lo que se deduce de una historia.

    Primero pasan por el motor las reglas (fechas, viajes, edades, quién sabe qué…): las que no caben son los
    `conflictos`. Después, cada módulo recorre la historia y añade lo suyo: `sin_explicar` es lo que pasa sin que
    nadie lo cuente, y `abiertos`, lo que el libro aún debe al lector.
    """

    def __init__(self, historia):
        # El núcleo razona con todo lo que pasó, también fuera de las páginas; «libro» es lo que se lee.
        self.libro = historia
        self.historia = historia = replace(historia, escenas={**historia.trasfondos, **historia.escenas})
        self.motor = Motor(self._exenciones)
        self.conflictos, self.intencionales = self.motor.conflictos, self.motor.intencionales
        self.sin_resolver = self.motor.sin_resolver
        self.sin_explicar = []  # (texto, hecho)
        self.abiertos = []  # (texto, hecho)
        self.lector = {}  # escena -> qué sabe y qué cree quien lee, y qué hilos siguen abiertos, al empezarla
        self.se_entera_en = {}  # secreto -> escena en la que quien lee se entera
        self.situacion = {}  # escena -> personaje -> qué lleva, qué sufre, qué cree… al empezarla

        self.inicio = {escena: z3.Int(f"inicio_{escena}") for escena in historia.escenas}
        self.nace = {personaje: z3.Int(f"nace_{personaje}") for personaje in historia.personajes}
        self.uno, self.pruebas = identidades.unir(self)
        self.distancia = lugares.distancias(self)
        self.anios = tiempo.anios(self)
        self._acotar()
        for regla in self._reglas():
            self.motor.probar(regla)
        self.cronologia = tiempo.cronologia(self)
        self.por_escribir = cumplimiento.por_escribir(historia)

        mentiras.seguir(self)
        huecos.buscar(self)
        giros.buscar(self)
        lector.seguir(self)
        perspectiva.seguir(self)
        estado.seguir(self)
        consecuencias.seguir(self)
        leyes_propias.seguir(self)
        self.conflictos.sort(key=lambda choque: choque.regla.hechos[-1].linea)

    # Las reglas

    def _acotar(self):
        """Las fechas tienen que caber en el calendario."""
        for minuto in self.inicio.values():
            self.motor.suponer(minuto >= DIA, minuto < (date.max.toordinal() + 1) * DIA)
        for dia in self.nace.values():
            self.motor.suponer(dia >= -200 * 366, dia <= date.max.toordinal())

    def _reglas(self):
        yield from edades.nacimientos(self)
        yield from edades.parentescos(self)
        yield from saber.desde_siempre(self)
        yield from identidades.reglas(self)
        # Primero las fechas: acotan cada escena y ahorran casi todos los pares.
        for escena in self.historia.escenas.values():
            yield from tiempo.reglas(self, escena)
        self.ventanas = tiempo.ventanas(self)
        previas = []
        for escena in self.historia.escenas.values():
            yield from edades.reglas(self, escena)
            for otra in previas:
                yield from lugares.reglas(self, otra, escena)
            yield from saber.reglas(self, escena)
            previas.append(escena)
        yield from vida.reglas(self)
        yield from valores.reglas(self)

    def _exenciones(self, regla):
        """Las (escena, motivo) en las que el escritor ha dicho «intencional» para este tipo de regla."""
        return [
            (ident, self.historia.escenas[ident].intencional[regla.tipo])
            for ident in regla.escenas
            if regla.tipo in self.historia.escenas[ident].intencional
        ]

    # Lo que los módulos van encontrando

    def preguntar(self, texto, hecho):
        """No es una contradicción, pero nadie lo explica."""
        self.sin_explicar.append((texto, hecho))

    def deber(self, texto, hecho):
        """Algo que el libro promete y todavía no cumple."""
        self.abiertos.append((texto, hecho))

    @cached_property
    def fuentes(self):
        """(persona, secreto) -> los momentos en que se entera; None si lo sabe desde siempre."""
        return saber.fuentes(self)

    # Preguntas al motor

    def posible(self, formula):
        return self.motor.posible(formula)

    def seguro(self, formula):
        return not self.posible(z3.Not(formula))

    def extremos(self, variable):
        return self.motor.extremos(variable)

    # Personas con varios nombres

    def es(self, nombre, otro):
        """¿Son la misma persona?"""
        return nombre == otro or nombre in self.uno and self.uno[nombre] == self.uno.get(otro)

    def nombres(self, nombre):
        """Todos los nombres de una persona, el suyo primero."""
        return [nombre] + [otro for otro in self.uno if otro != nombre and self.es(nombre, otro)]

    def personas(self, presentes=()):
        """Un nombre por persona: el que lleva en la escena, si está, o el primero que se declaró."""
        elegido = lambda nombre: next((otro for otro in self.nombres(nombre) if otro in presentes), self.uno[nombre])
        return [nombre for nombre in self.uno if nombre == elegido(nombre)]

    def prueba(self, nombre, otro):
        """Los hechos que dicen que son la misma persona (ninguno si son el mismo nombre)."""
        return [] if nombre == otro else self.pruebas[self.uno[nombre]]

    # Cómo está todo en un punto de la historia

    def estado(self, ident):
        return momento.personajes(self, ident)

    def rasgos(self, ident, incluida=False):
        return momento.rasgos(self, ident, incluida)

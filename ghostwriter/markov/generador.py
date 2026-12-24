"""Escribe frases nuevas con las cadenas léxica y sintáctica a la vez, siempre las mismas con la misma semilla."""

from __future__ import annotations

import random

from ghostwriter.markov import discurso, fichas, gramatica
from ghostwriter.markov.cadena import FIN, INICIO

COPIA = 7  # palabras seguidas iguales a un texto leído: desde ahí ya no es una propuesta, es una cita
LARGA = 45  # fichas de una frase, como mucho
PESO_SINTAXIS = 0.7
FRIO = 1.3  # más de 1: se arriesga menos al elegir la palabra siguiente
PAUSAS = set(",;:.")
MEJORES = 60


class Generador:
    def __init__(self, lexica, sintactica, leido, semilla):
        """`leido`: los textos ya partidos en frases de fichas, para no copiarlos."""
        self.lexica, self.sintactica = lexica, sintactica
        self.azar = random.Random(semilla)
        self._sabidas = {}  # las últimas fichas -> lo que sigue: muchas frases empiezan igual
        self.enteras = {tuple(frase) for frase in leido}
        self.citas = {tuple(frase[i : i + COPIA]) for frase in leido for i in range(len(frase) - COPIA + 1)}

    def siguientes(self, escritas, cuantas=None):
        """[(ficha, probabilidad)]: lo que dice la cadena léxica, corregido con la clase de palabra que toca."""
        clases = gramatica.etiquetar(escritas) if escritas else []
        cerca = (*escritas[1 - self.lexica.orden :], len(escritas) < self.lexica.orden)
        clave = (cerca, tuple(clases[1 - self.sintactica.orden :]), len(clases) < self.sintactica.orden)
        if clave not in self._sabidas:
            self._sabidas[clave] = self._calcular(escritas, clases)
        return self._sabidas[clave][:cuantas]

    def _calcular(self, escritas, clases):
        pesos = []
        for ficha, p in self.lexica.distribucion(escritas, MEJORES):
            clase = FIN if ficha == FIN else gramatica.clase(ficha, clases[-1] if clases else None)
            encaje = self.sintactica.probabilidad(clases, clase) / self.sintactica.probabilidad((), clase)
            pesos.append((ficha, p * encaje**PESO_SINTAXIS))
        total = sum(peso for _, peso in pesos)
        return sorted(((ficha, peso / total) for ficha, peso in pesos), key=lambda uno: -uno[1])

    def frase(self, empieza=()):
        """Una frase que sigue a `empieza` (sin repetirlo), o None si no sale una entera sin copiar."""
        escritas = list(empieza)
        while len(escritas) < len(empieza) + LARGA:
            opciones = [uno for uno in self.siguientes(escritas) if self._sirve(escritas, uno[0])]
            if not opciones:
                return None
            ficha = self.azar.choices([uno for uno, _ in opciones], [peso**FRIO for _, peso in opciones])[0]
            if ficha == FIN:
                nueva = escritas[len(empieza) :]
                buena = nueva and fichas.equilibrada(escritas) and tuple(escritas) not in self.enteras
                return nueva if buena else None
            escritas.append(ficha)
        return None

    def _sirve(self, escritas, ficha):
        """Ni copia siete palabras seguidas, ni repite las largas, ni pone dos pausas juntas."""
        if ficha == INICIO or tuple([*escritas, ficha][-COPIA:]) in self.citas:
            return False
        if len(ficha) > 3 and ficha in escritas:
            return False
        return ficha not in PAUSAS or bool(escritas) and escritas[-1] not in PAUSAS

    def con_forma(self, forma, intentos=30, prefiere=None):
        """Una frase de esa forma («acción corta»), o None si no sale. `prefiere(frase)` dice cuánto pega con lo de
        antes, para elegir entre las que salgan."""
        salen = [frase for frase in (self.frase() for _ in range(intentos)) if frase and tiene_cuerpo(frase)]
        buenas = [frase for frase in salen if discurso.forma(frase) == forma]
        if not buenas:
            hace = discurso.sin_largo(forma)
            buenas = [frase for frase in salen if discurso.forma(frase).startswith(hace)]
        return max(buenas, key=prefiere or (lambda frase: -self.bits(frase)), default=None)

    def bits(self, frase, empieza=()):
        """Lo que sorprende una frase, en bits por ficha."""
        return _media(self.lexica.bits([*empieza, *frase])[len(empieza) :])

    def tropiezo(self, frase, empieza=()):
        """Lo rara que es su construcción, en su peor paso y de media: con poco, la frase se deja leer."""
        bits = self.sintactica.bits(gramatica.etiquetar([*empieza, *frase]))[len(empieza) :]
        return _media(bits) + max(b for _, b in bits) / 4


def _media(bits):
    return sum(b for _, b in bits) / len(bits)


def tiene_cuerpo(frase):
    """Tres palabras o más: con menos no hay nada que proponer."""
    return sum(ficha[0].isalpha() for ficha in frase) >= 3

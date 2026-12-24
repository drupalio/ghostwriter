"""Escribe frases nuevas con las cadenas léxica y sintáctica a la vez, siempre las mismas con la misma semilla."""

from __future__ import annotations

import random

from ghostwriter.markov import discurso, fichas, gramatica
from ghostwriter.markov.cadena import FIN, INICIO
from ghostwriter.markov.oraciones import Oraciones

COPIA = 7  # palabras seguidas iguales a un texto leído: desde ahí ya no es una propuesta, es una cita
LARGA = 45  # fichas de una frase, como mucho
PESO_SINTAXIS = 0.7
FRIO = 1.3  # más de 1: se arriesga menos al elegir la palabra siguiente
PAUSAS = set(",;:.")
MEJORES = 60
APOYO = 2  # palabras de antes con las que se ha tenido que leer cada una
APOYO_CLASES = 3  # y clases de palabra
NADA, ENLACE, ENTERO = range(3)  # el respaldo que tiene una palabra en lo leído
ENLACES = 1  # veces que puede pasar de una frase leída a otra por una sola palabra en común, si no hay otra cosa


class Generador:
    def __init__(self, lexica, sintactica, leido, semilla, contado=(), presentes=()):
        """`leido`: los textos ya partidos en frases de fichas, para no copiarlos. `contado`: lo que narra la obra, para
        sacar de ahí lo que hace cada uno; `presentes`, de quién puede hablar."""
        self.lexica, self.sintactica = lexica, sintactica
        self.azar = random.Random(semilla)
        self.oraciones, self.presentes = Oraciones(contado, random.Random(semilla)), presentes
        self._sabidas = {}  # las últimas fichas -> lo que sigue: muchas frases empiezan igual
        self.enteras = {tuple(frase) for frase in leido}
        self.citas = {tuple(frase[i : i + COPIA]) for frase in leido for i in range(len(frase) - COPIA + 1)}

    def siguientes(self, escritas, cuantas=None):
        """[(ficha, probabilidad)]: lo que dice la cadena léxica, corregido con la clase de palabra que toca."""
        return [(ficha, p) for ficha, p, _ in self._pasos(escritas)[:cuantas]]

    def _pasos(self, escritas):
        """[(ficha, probabilidad, su respaldo)]"""
        clases = gramatica.etiquetar(escritas) if escritas else []
        cerca = (*escritas[1 - self.lexica.orden :], len(escritas) < self.lexica.orden)
        clave = (cerca, tuple(clases[1 - self.sintactica.orden :]), len(clases) < self.sintactica.orden)
        if clave not in self._sabidas:
            self._sabidas[clave] = self._calcular(escritas, clases)
        return self._sabidas[clave]

    def _calcular(self, escritas, clases):
        pesos = []
        for ficha, p in self.lexica.distribucion(escritas, MEJORES):
            clase = FIN if ficha == FIN else gramatica.clase(ficha, clases[-1] if clases else None)
            encaje = self.sintactica.probabilidad(clases, clase) / self.sintactica.probabilidad((), clase)
            pesos.append((ficha, p * encaje**PESO_SINTAXIS, self._respaldo(escritas, clases, ficha, clase)))
        total = sum(peso for _, peso, _ in pesos)
        return sorted(((ficha, peso / total, tiene) for ficha, peso, tiene in pesos), key=lambda uno: -uno[1])

    def _respaldo(self, escritas, clases, ficha, clase):
        """ENTERO si esa ficha se ha leído detrás de esas, ENLACE si solo detrás de la última, NADA si no se sostiene."""
        apoyo = self.lexica.apoyo(escritas, ficha)
        if not apoyo or self.sintactica.apoyo(clases, clase) < APOYO_CLASES:
            return NADA
        dicen_algo = apoyo > APOYO or bool(gramatica.CON_PESO & set(clases[-apoyo:]))
        return ENTERO if apoyo >= APOYO and dicen_algo else ENLACE

    def frase(self, empieza=()):
        """Una frase que sigue a `empieza` (sin repetirlo), o None si no sale una entera, legible y sin copiar."""
        escritas, enlaces = list(empieza), 0 if self.oraciones.bastan and not empieza else ENLACES
        while len(escritas) < len(empieza) + LARGA:
            vale = {ENTERO, ENLACE} if enlaces else {ENTERO}
            opciones = [uno for uno in self._pasos(escritas) if uno[2] in vale and self._sirve(escritas, uno[0])]
            if not opciones:
                return None
            ficha, _, respaldo = self.azar.choices(opciones, [peso**FRIO for _, peso, _ in opciones])[0]
            if ficha == FIN:
                nueva = escritas[len(empieza) :]
                return nueva if nueva and self._se_deja_leer(escritas) else None
            enlaces -= respaldo == ENLACE
            escritas.append(ficha)
        return None

    def con_acciones(self, empieza=()):
        """Una frase hecha con acciones enteras, o None: solo si no hay nada empezado, o nada más que un nombre."""
        if len(empieza) > 1 or empieza and empieza[0] not in self.oraciones.veces:
            return None
        frase = self.oraciones.frase(self.presentes, *empieza)
        return None if not frase or self._es_cita([*empieza, *frase]) else frase

    def _es_cita(self, frase):
        trozos = (tuple(frase[i : i + COPIA]) for i in range(len(frase) - COPIA + 1))
        return tuple(frase) in self.enteras or any(trozo in self.citas for trozo in trozos)

    def _se_deja_leer(self, frase):
        """Entera, sin copiar, con un verbo por cada oración y con el participio de acuerdo con el sujeto."""
        clases = gramatica.etiquetar(frase)
        return (
            fichas.equilibrada(frase)
            and tuple(frase) not in self.enteras
            and gramatica.completa(frase, clases)
            and gramatica.concuerda(frase, clases)
        )

    def _sirve(self, escritas, ficha):
        """Ni copia siete palabras seguidas, ni repite las largas, ni pone dos pausas juntas."""
        if ficha == INICIO or tuple([*escritas, ficha][-COPIA:]) in self.citas:
            return False
        if len(ficha) > 3 and ficha in escritas:
            return False
        return ficha not in PAUSAS or bool(escritas) and escritas[-1] not in PAUSAS

    def con_forma(self, forma, intentos=30, prefiere=None, tras=()):
        """Una frase de esa forma («acción corta»), o None si no sale. `prefiere(frase)` dice cuánto pega con lo de
        antes, para elegir entre las que salgan. No repite las palabras largas de las de `tras`."""
        dichas = {ficha for frase in tras for ficha in frase if len(ficha) > 3 and ficha[0].islower()}
        escritas = [escribe() for escribe in (self.con_acciones, self.frase) for _ in range(intentos)]
        salen = [frase for frase in escritas if frase and tiene_cuerpo(frase) and not dichas & set(frase)]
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

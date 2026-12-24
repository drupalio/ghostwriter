"""Frases hechas con acciones enteras: «Tomás cerró el agua y no se movió».

Palabra a palabra, un solo libro da para poco. Aquí cada pieza es algo que el libro ya ha contado de alguien («cerró el
agua»), y una cadena dice qué suele hacerse después. Como siempre lo hace una persona, casi todo puede hacerlo otra.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from ghostwriter.markov import fichas, gramatica
from ghostwriter.markov.cadena import Cadena

YO = ""  # quien narra en primera persona: no hace falta decirlo
LARGO = 9  # fichas de una acción, como mucho
INTENTOS = 40
POCAS = 6  # con menos acciones leídas, saldrían siempre las mismas
FORMAS = ((2, 1), (3, 1), (2, 2), (1, 1))  # (cuántas acciones, entre cuántas personas)
SEÑALAN = set("él ella ello ellos ellas esto eso aquello".split())  # a algo dicho antes, que aquí ya no estaría
CON_PRONOMBRE = tuple(verbo + a for verbo in ("ar", "er", "ir", "ír", "ndo") for a in "lo la le los las les".split())
UNA_VEZ = set("murió nació falleció".split())
FAMILIA = set("padre madre padres hijo hija hijos hijas hermano hermana hermanos marido mujer abuelo abuela".split())
CONCUERDAN = set("solo sola mismo misma".split())
COMO_ES = set("tenía sabía quería podía debía parecía llevaba vivía conocía creía solía".split())  # no es algo que haga
YO_HICE = set("fui hice dije tuve puse quise pude supe vine di traje anduve".split())
SIN_ACABAR = {"PREP", "ART", "DET", "SUB", "REL", "CONJ", "CLIT", "NEG", "AUX"}
JUNTAN = {"y", "e", "pero"}
CORTAN = {",", ";", ":", "—", *fichas.FINALES}
SUENA_I = ("i", "í", "hi", "hí")


@dataclass(frozen=True)
class Accion:
    """Lo que hace alguien, sin decir quién."""

    dice: tuple  # sus fichas, desde el verbo o desde el «no» o el «se» de delante
    verbo: str
    tiempo: str  # «cerró» y «cerraba» no se mezclan
    de: str
    solo_suya: bool  # no puede decirse de otra persona: «se quedó quieta», «abrió la puerta de su padre»


class Oraciones:
    def __init__(self, textos, azar):
        """`textos`: de cada uno, sus párrafos; de cada párrafo, las fichas de cada frase."""
        self.azar, self.acciones, self.veces = azar, defaultdict(list), Counter()
        self.cadena, self._siguen = Cadena(3, "acciones"), {}
        for texto in textos:
            for parrafo in texto:
                hechas = [accion for frase in parrafo for accion in acciones(frase)]
                for accion in hechas:
                    self.veces[accion.de] += 1
                    self.acciones[accion.verbo].append(accion)
                if hechas:
                    self.cadena.aprender([accion.verbo for accion in hechas])

    @property
    def bastan(self):
        return sum(self.veces.values()) >= POCAS

    def frase(self, presentes=(), quien=None):
        """Las fichas de una frase nueva, o None. `presentes`: de quién puede hablar, si se sabe. Con `quien`, sigue a ese
        nombre, que ya está escrito."""
        pueden = [uno for uno in self.veces if uno in presentes] or [uno for uno in self.veces if uno]
        if quien is None and self.veces[YO] > sum(self.veces.values()) / 3:
            pueden = [YO, *pueden]
        for _ in range(INTENTOS if self.bastan else 0):
            cuantas, personas = self.azar.choice(FORMAS)
            primero = quien or self.azar.choice(pueden)
            otros = [uno for uno in pueden if uno not in (primero, YO)]
            if personas > 1 and not otros:
                continue
            nombres = [primero] * cuantas if personas == 1 else [primero, self.azar.choice(otros)]
            hechas = self._encadenadas(nombres)
            if hechas:
                return _decir(nombres, hechas, callado=primero in (quien, YO))
        return None

    def _encadenadas(self, nombres):
        """Una acción para cada nombre: cada una, de las que suelen ir detrás de la anterior."""
        hechas = []
        for nombre in nombres:
            verbos, pesos = self._verbos_tras(tuple(una.verbo for una in hechas))
            for verbo in self.azar.choices(verbos, pesos, k=INTENTOS):
                accion = self.azar.choice(self.acciones[verbo])
                if _puede(nombre, accion) and _sigue_bien(accion, hechas):
                    hechas.append(accion)
                    break
            else:
                return None
        return hechas

    def _verbos_tras(self, antes):
        """Los verbos que conoce y cuánto se espera cada uno detrás de esos."""
        if antes not in self._siguen:
            self._siguen[antes] = [self.cadena.probabilidad(antes, verbo) for verbo in self.acciones]
        return list(self.acciones), self._siguen[antes]


def _puede(nombre, accion):
    if YO in (nombre, accion.de) or accion.solo_suya:
        return nombre == accion.de
    return nombre not in accion.dice


def _sigue_bien(accion, hechas):
    """En el mismo tiempo y sin repetir ni el verbo ni las palabras: «dejó el vaso y dejó el sobre al lado del vaso»."""
    ya = {ficha for una in hechas for ficha in una.dice if len(ficha) > 3}
    return not ya & set(accion.dice) and all(
        una.tiempo == accion.tiempo and una.verbo != accion.verbo for una in hechas
    )


def _decir(nombres, hechas, callado):
    """Las acciones unidas: con comas y una «y». El nombre se dice al principio y cuando cambia."""
    frase, antes = [], nombres[0] if callado else None
    for i, (nombre, accion) in enumerate(zip(nombres, hechas)):
        trozo = [*([nombre] if nombre != antes else []), *accion.dice]
        if i:
            une = "e" if trozo[0].lower().startswith(SUENA_I) else "y"
            frase.append(une if i == len(hechas) - 1 else ",")
        frase += trozo
        antes = nombre
    return [*frase, "."]


# Sacarlas de lo leído


def acciones(frase):
    """Lo que hace el sujeto de una frase que empieza por un nombre o por un verbo en primera persona."""
    clases = gramatica.etiquetar(frase)
    if not frase or not (clases[0] == "PROP" or _es_mia(frase, clases)):
        return
    quien, i = (frase[0], 1) if clases[0] == "PROP" else (YO, 0)
    while i < len(frase):
        corte = _corte(frase, clases, i)
        accion = _accion(frase[i:corte], clases[i:corte], quien)
        if accion:
            yield accion
        if corte == len(frase) or frase[corte] not in JUNTAN:
            return
        i = corte + 1


def _es_mia(frase, clases):
    """«Cerré», «me acostaba». «Cerraba», sola, puede ser de cualquiera."""
    v = _verbo(clases, 0)
    return v is not None and (_en_primera(frase[v]) or clases[v] == "VIMP" and "me" in frase[:v])


def _en_primera(verbo):
    return verbo in YO_HICE or verbo.endswith(("é", "í"))


def _corte(frase, clases, i):
    """Dónde acaba la acción que empieza en `i`: en un signo, o en una «y» con otro verbo detrás."""
    for j in range(i, len(frase)):
        if frase[j] in CORTAN or frase[j] in JUNTAN and _verbo(clases, j + 1) is not None:
            return j
    return len(frase)


def _verbo(clases, i):
    """Dónde está el verbo si ahí empieza una acción, o None."""
    while i < len(clases) and clases[i] in ("NEG", "CLIT"):
        i += 1
    return i if i < len(clases) and clases[i] in gramatica.VERBOS else None


def _accion(dice, clases, quien):
    """La acción, o None si no se entiende fuera de su sitio."""
    v = _verbo(clases, 0)
    if v is None or clases[v] not in ("VPAS", "VIMP") or dice[v] in UNA_VEZ | COMO_ES:
        return None
    if clases[v] == "VPAS" and _en_primera(dice[v]) != (quien == YO) or dice[v].endswith(("n", "mos", "ste")):
        return None
    suyo = "me" if quien == YO else "se"
    ajenos = {ficha for ficha, clase in zip(dice, clases) if clase == "CLIT" and ficha != suyo}
    if len(dice) > LARGO or ajenos or SEÑALAN & set(dice) or any(ficha.endswith(CON_PRONOMBRE) for ficha in dice):
        return None
    if clases[-1] in SIN_ACABAR or not gramatica.completa([*dice, "."], [*clases, "."]):
        return None
    solo_suya = bool((FAMILIA | CONCUERDAN) & set(dice)) or "PART" in clases or _concuerda(dice, clases, v)
    return Accion(tuple(dice), dice[v], clases[v], quien, solo_suya)


def _concuerda(dice, clases, v):
    """«se quedó quieta»: detrás del verbo, sin artículo y acabada en «a» o en «o»."""
    return clases[v + 1 : v + 2] == ["NOM"] and dice[v + 1].endswith(("a", "o"))

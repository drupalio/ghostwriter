"""Cómo escribe alguien, en números (M5): qué palabras de enlace usa, cómo puntúa, cuánto miden sus frases…

Comparar dos perfiles dice en qué se diferencian, no cuál es mejor. Y que un fragmento se salga del perfil de su autor
no es un error: puede ser justo lo que busca.
"""

from __future__ import annotations

import math
import random
from collections import Counter

from ghostwriter.markov import discurso, gramatica

RASGOS = {
    "enlaces": "las palabras de enlace",
    "puntuacion": "la puntuación",
    "largo": "el largo de las frases",
    "construccion": "cómo construye las frases",
    "forma": "el reparto de acción, descripción y diálogo",
}
DE_ENLACE = {"ART", "DET", "PREP", "CONJ", "SUB", "REL", "PRON", "CLIT", "NEG", "ADV"}
CORTES = (4, 8, 13, 20, 30, 45)  # palabras: dónde se parten los largos de frase
MUESTRAS = 60
MINIMO = 60  # palabras de un fragmento, para poder decir algo


def medir(frases):
    """{rasgo: Counter} de unas frases ya en fichas."""
    suyo = {rasgo: Counter() for rasgo in RASGOS}
    for frase in frases:
        clases = gramatica.etiquetar(frase)
        largo = sum(ficha[0].isalnum() for ficha in frase)
        if not largo:
            continue
        suyo["enlaces"].update(f.lower() for f, clase in zip(frase, clases) if clase in DE_ENLACE)
        suyo["puntuacion"].update(ficha for ficha in frase if not ficha[0].isalnum())
        suyo["largo"][_tramo(largo)] += 1
        suyo["construccion"].update(f"{a} {b}" for a, b in zip(clases, clases[1:]))
        suyo["forma"][discurso.sin_largo(discurso.forma(frase, clases))] += 1
    return suyo


def _tramo(largo):
    antes = 0
    for corte in CORTES:
        if largo <= corte:
            return f"{antes + 1} a {corte} palabras"
        antes = corte
    return f"más de {antes} palabras"


def distancia(uno, otro):
    """De 0 (iguales) a 1 (nada en común): la media de lo que se separa cada rasgo."""
    return sum(_separacion(uno[rasgo], otro[rasgo]) for rasgo in RASGOS) / len(RASGOS)


def _separacion(uno, otro):
    """Distancia de Jensen-Shannon entre dos repartos."""
    n, m = sum(uno.values()), sum(otro.values())
    if not n or not m:
        return 0.0 if n == m else 1.0
    return math.sqrt(max(0.0, sum(_aporta(uno[x] / n, otro[x] / m) for x in uno.keys() | otro.keys())))


def _aporta(p, q):
    medio = (p + q) / 2
    return sum(0.5 * parte * math.log2(parte / medio) for parte in (p, q) if parte)


def diferencias(uno, otro, cuantas=8):
    """[{trait, what, in_a, in_b}]: lo que más separa dos perfiles, con cuánto lo usa cada uno (de 0 a 1)."""
    salida = []
    for rasgo, dice in RASGOS.items():
        n, m = sum(uno[rasgo].values()) or 1, sum(otro[rasgo].values()) or 1
        for que in uno[rasgo].keys() | otro[rasgo].keys():
            p, q = uno[rasgo][que] / n, otro[rasgo][que] / m
            salida.append((_aporta(p, q), {"trait": dice, "what": que, "in_a": round(p, 4), "in_b": round(q, 4)}))
    salida.sort(key=lambda una: (-una[0], una[1]["trait"], una[1]["what"]))
    return [una for _, una in salida[:cuantas]]


def cuanto_se_sale(fragmento, frases, semilla):
    """Dónde cae un fragmento entre trozos de su mismo tamaño sacados del propio perfil.

    {distance, usual, percentile}: `usual` es la distancia que no supera el 95 % de esos trozos. None si no hay
    bastante texto para saberlo."""
    largo = palabras(fragmento)
    if largo < MINIMO or palabras(frases) < 4 * largo:
        return None
    azar, entero = random.Random(semilla), medir(frases)
    normales = sorted(_distancia_al_resto(trozo, entero) for trozo in _trozos(frases, largo, azar))
    suya = distancia(medir(fragmento), entero)
    return {
        "distance": round(suya, 4),
        "usual": round(normales[int(0.95 * (len(normales) - 1))], 4),
        "percentile": round(sum(una <= suya for una in normales) / len(normales), 3),
    }


def _trozos(frases, largo, azar):
    for _ in range(MUESTRAS):
        i, trozo, lleva = azar.randrange(len(frases)), [], 0
        while lleva < largo:
            trozo.append(frases[i % len(frases)])
            lleva += palabras([trozo[-1]])
            i += 1
        yield trozo


def _distancia_al_resto(trozo, entero):
    """Sin contarse a sí mismo: si no, un trozo siempre se parecería de más a su perfil."""
    suyo = medir(trozo)
    return distancia(suyo, {rasgo: entero[rasgo] - suyo[rasgo] for rasgo in RASGOS})


def palabras(frases):
    return sum(ficha[0].isalnum() for frase in frases for ficha in frase)

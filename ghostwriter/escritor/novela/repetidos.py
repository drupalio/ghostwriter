"""Los pasos del plan en los que se vuelve a hacer lo de otro: Irene le enseñaba el cuaderno a Beatriz, que confesaba; y un capítulo
después, el billete a Rosario, que también confesaba.

Preguntar por todas las parejas de un libro eran diez minutos. Las que se repiten comparten palabras: se pregunta solo por las que más, y
si no comparten casi ninguna, por ninguna. Y si una frase es la misma, no hace falta preguntar: «Bruno recibe el sobre con las copias» en la
quince, y en la dieciocho.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from ghostwriter.escritor.novela.nombres import plano
from ghostwriter.manuscrito import prosa

CUENTA = re.compile(r"\w{4,}")
RAIZ = 5  # letras con las que se reconocen «confiesa» y «confiesan»
CANDIDATAS = 3  # de las que se repetían en dos planes de verdad, ninguna pasaba del segundo puesto
COMPARTEN = 0.25  # parte de sus palabras, como poco: de siete parejas que se repetían, la que menos, 0,27. Lo pasan veinte de 190
CALCADA = 0.8  # parte de sus palabras que comparten dos frases que son la misma
CON_SENTIDO = 6  # palabras de una frase, como poco, para que repetirla sea hacer lo mismo


def ya_hechos(pasos, hechos, modelo):
    """Lo de antes (`hechos`) que se vuelve a hacer en alguno de estos pasos, o en dos de ellos."""
    vistos, repetidos = list(hechos), []
    for paso in pasos:
        calcados = [antes for antes in vistos if _con_la_misma_frase(antes, paso["que"])]
        repetidos += calcados or [
            antes for antes in _mas_parecidos(vistos, paso["que"]) if modelo.es_lo_mismo(antes, paso["que"])
        ]
        vistos.append(paso["que"])
    return list(dict.fromkeys(repetidos))


def _mas_parecidos(vistos, que):
    """Los que comparten más palabras con él. Una que sale en todos, como el nombre de la protagonista, apenas cuenta."""
    en_cuantos = Counter(raiz for uno in [*vistos, que] for raiz in _raices(uno))

    def comparten(uno):
        return sum(math.log(1 + len(vistos) / en_cuantos[raiz]) for raiz in _raices(uno) & _raices(que))

    return sorted((uno for uno in vistos if _en_comun(uno, que) >= COMPARTEN), key=comparten, reverse=True)[:CANDIDATAS]


def _con_la_misma_frase(uno, otro):
    unas, otras = ([frase for frase in prosa.frases(que) if len(_raices(frase)) >= CON_SENTIDO] for que in (uno, otro))
    return any(_en_comun(una, otra) >= CALCADA for una in unas for otra in otras)


def _en_comun(uno, otro):
    """Parte de las palabras del más corto que están también en el otro."""
    unas, otras = _raices(uno), _raices(otro)
    return len(unas & otras) / (min(len(unas), len(otras)) or 1)


def _raices(texto):
    return {plano(palabra)[:RAIZ] for palabra in CUENTA.findall(texto)}

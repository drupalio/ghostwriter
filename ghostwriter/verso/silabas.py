"""Una palabra, partida en sílabas y con su acento, según las reglas de la ortografía."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

PALABRA = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
FUERTES = set("aeoáéóàèò")
DEBILES = set("iuüï")
DEBILES_CON_TILDE = set("íú")
VOCALES = FUERTES | DEBILES | DEBILES_CON_TILDE
CON_TILDE = set("áéíóú")
SIN_TILDE = str.maketrans("áéíóúàèìòùâêîôûäëïö", "aeiouaeiouaeiouaeio")  # la ü se queda: suena
# Dos consonantes que empiezan sílaba juntas: a-bra-zo, a-cha-que
JUNTAS = {a + b for a in "pbtdcgfk" for b in "rl"} - {"dl", "tl"} | {"ch", "ll", "rr"}
# No llevan acento al decirlas dentro de una frase
ATONAS = frozenset(
    """el la los las lo al del a ante bajo con contra de desde en entre hacia hasta para por sin sobre tras y e o u ni que
    si pero mas sino porque pues aunque como cuando donde mientras me te se le les nos os mi mis tu tus su sus nuestro
    nuestra nuestros nuestras vuestro vuestra vuestros vuestras quien quienes cual cuales cuyo cuya cuyos cuyas tan don
    doña san fray sor""".split()
)


def _llana(palabra):
    """En minúsculas, con cada tilde en su letra y sin las muertas: la h no suena y la u de «que» y «gue», tampoco."""
    return unicodedata.normalize("NFC", palabra).lower().replace("’", "'")


def _nucleos(palabra):
    """[(desde, hasta)] de las vocales de cada sílaba. Una h entre vocales no las separa: «ahu-mar», «prohi-bir»."""
    grupos, actual = [], []
    for i, letra in enumerate(palabra):
        if _es_vocal(palabra, i):
            actual.append(i)
        elif letra != "h" or not actual or i + 1 >= len(palabra) or not _es_vocal(palabra, i + 1):
            if actual:
                grupos.append(actual)
            actual = []
    if actual:
        grupos.append(actual)
    return [nucleo for grupo in grupos for nucleo in _separar(palabra, grupo)]


def _es_vocal(palabra, i):
    letra, antes, despues = palabra[i], palabra[i - 1 : i], palabra[i + 1 : i + 2]
    if letra == "u" and antes == "q":
        return False
    if letra == "u" and antes == "g" and despues and despues in "eiéí":
        return False
    if letra == "y":  # al final de palabra, o sola, suena i: «rey», «y»
        return despues == "" or despues not in VOCALES
    return letra in VOCALES


def _separar(palabra, grupo):
    """Las vocales seguidas que se dicen en golpes distintos: «po-e-ta», «dí-a», «a-hue-car»."""
    nucleos, actual = [], [grupo[0]]
    for k, i in enumerate(grupo[1:], 1):
        antes, letra = palabra[grupo[k - 1]], palabra[i]
        sigue = palabra[grupo[k + 1]] if k + 1 < len(grupo) else None
        partida = antes == "ü" and palabra[grupo[k - 1] - 1 : grupo[k - 1]] != "g"  # «süave», como en los clásicos
        if partida or _hiato(antes, letra) or letra in DEBILES and antes in FUERTES and sigue in FUERTES:
            nucleos.append(actual)
            actual = []
        actual.append(i)
    return [*nucleos, actual]


def _hiato(a, b):
    if a in FUERTES and b in FUERTES or a == "ï":
        return True
    if a in DEBILES_CON_TILDE and b in FUERTES or a in FUERTES and b in DEBILES_CON_TILDE:
        return True
    return a.translate(SIN_TILDE) == b.translate(SIN_TILDE)  # «chi-i-ta»


@lru_cache(maxsize=100_000)
def silabas(palabra):
    """«abrazo» -> ("a", "bra", "zo"). Una palabra sin vocales es una sola sílaba."""
    escrita, llana = palabra, _llana(palabra)
    if len(llana) != len(escrita):
        escrita = llana
    nucleos = _nucleos(llana)
    if len(nucleos) < 2:
        return (escrita,)
    cortes = [0]
    for antes, despues in zip(nucleos, nucleos[1:]):
        cortes.append(_corte(llana, antes[-1] + 1, despues[0]))
    return tuple(escrita[desde:hasta] for desde, hasta in zip(cortes, [*cortes[1:], len(escrita)]))


def _corte(palabra, desde, hasta):
    """Dónde empieza la sílaba siguiente, con las consonantes que hay entre dos vocales."""
    entre = palabra[desde:hasta]
    if len(entre) < 2:
        return desde
    if entre[-2:] in ("qu", "gu"):  # la u no es vocal, pero va con ella: «pe-que-ño», «sin-gue»
        return hasta - 2
    return hasta - (2 if entre[-2:] in JUNTAS else 1)


@lru_cache(maxsize=100_000)
def tonica(palabra):
    """En qué sílaba lleva el acento, contando desde 0."""
    partes, llana = silabas(palabra), _llana(palabra)
    if len(partes) == 1:
        return 0
    if es_adverbio(llana):  # «rápidamente»: el último acento es el de «mente»
        return len(partes) - 2
    con_tilde = [k for k, parte in enumerate(partes) if CON_TILDE & set(_llana(parte))]
    if con_tilde:
        return con_tilde[-1]
    acaba_en_vocal = llana[-1] in "aeiou"
    en_n_o_s = llana[-1] in "ns" and llana[-2] in "aeiou"
    return len(partes) - (2 if acaba_en_vocal or en_n_o_s else 1)


def es_adverbio(palabra):
    """Los que acaban en -mente, que llevan dos acentos. No «demente» ni «vehemente»."""
    return palabra.endswith("mente") and len(palabra) > 7 and palabra not in NO_SON_ADVERBIOS


NO_SON_ADVERBIOS = {"vehemente", "inclemente", "clemente"}


def acentos(palabra):
    """Las sílabas que suenan fuertes al decirla en una frase: ninguna, una o, en los adverbios, dos."""
    llana = _llana(palabra)
    if llana in ATONAS:
        return ()
    if es_adverbio(llana) and len(silabas(palabra)) > 3:
        return tonica(palabra[: -len("mente")]), tonica(palabra)
    return (tonica(palabra),)

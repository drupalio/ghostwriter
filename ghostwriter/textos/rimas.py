"""Qué palabra puede acabar un verso: con cuál tiene que rimar, cuánto ha de medir y cuáles valen."""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis
from ghostwriter.textos import metrica
from ghostwriter.verso import diccionario, formas
from ghostwriter.verso.medida import medir
from ghostwriter.verso.rima import ASONANTE, CONSONANTE, ultima_palabra
from ghostwriter.verso.silabas import silabas

A_LA_VISTA, DE_MAS = 90, 240  # cuántas se enseñan: las comunes y, si se piden, las demás
POCAS = 8  # con menos comunes que estas, se enseñan también otras
CASI_ACABADO = 4  # sílabas que le faltan a un verso para que merezca la pena mirar cuáles caben


def lo_que_pide(historia, md, linea):
    """Lo que la forma pide al verso que hay (o que iría) en esa línea del texto: {con, rima, mide, letra}. `con`: la
    palabra con la que rima, o None si abre una rima nueva."""
    for _, forma, lineas in metrica.poemas(historia, md):
        if not lineas[0].numero <= linea <= lineas[-1].numero + 2:
            continue
        n = sum(una.numero < linea for una in lineas)
        aqui = [una.numero for una in lineas].count(linea)
        otros = [una.texto for una in lineas if una.numero != linea]
        if forma:
            return _con_forma(forma, n, otros, len(lineas) + (1 - aqui))
        return {"con": ultima_palabra(otros[n - 1]) if n else None, "rima": CONSONANTE, "mide": None, "letra": None}
    return {"con": None, "rima": CONSONANTE, "mide": None, "letra": None}


def _con_forma(forma, n, otros, cuantos):
    pide = [uno for estrofa in formas.para_escribir(forma, cuantos) for uno in estrofa]
    if n >= len(pide):
        return {"con": None, "rima": forma.rima, "mide": None, "letra": None}
    suya = pide[n].rima
    # los demás versos, cada uno en su puesto: detrás de este van corridos uno
    finales = [ultima_palabra(texto) for texto in otros]
    puestos = [k if k < n else k + 1 for k in range(len(finales))]
    con = next((final for k, final in zip(puestos, finales) if k < len(pide) and pide[k].rima == suya), None)
    suelto = suya == formas.SUELTO
    return {
        "con": None if suelto else con,
        "rima": forma.rima,
        "mide": pide[n].silabas,
        "letra": None if suelto else suya.upper() if pide[n].silabas > 8 else suya,
    }


def sugerir(palabra, rima=CONSONANTE, antes="", mide=None):
    """Las que riman, por sílabas y con las comunes primero. `antes`: lo que ya hay en el verso; con `mide`, solo salen
    las que lo dejan en esa medida."""
    palabra = ultima_palabra(sintaxis.limpio(palabra) or "")
    if not palabra:
        return {"con": None, "rima": rima, "solo_las_que_caben": False, "comunes": [], "demas": [], "hay": 0}
    comunes, *grupos = diccionario.rimas(palabra, ASONANTE if rima == ASONANTE else CONSONANTE)
    otras = [otra for grupo in grupos for otra in grupo]
    filtra = bool(mide) and 0 < mide - mide_ahora(antes) <= CASI_ACABADO
    if filtra:  # una asonante puede tener miles: se miran las bastantes para llenar la lista
        comunes = diccionario.caben(antes, comunes, mide)
        otras = diccionario.caben(antes, otras[: DE_MAS * 12], mide)
    if len(comunes) < POCAS:
        comunes, otras = [*comunes, *otras[:40]], otras[40:]
    return {
        "con": palabra,
        "rima": rima,
        "solo_las_que_caben": filtra,
        "comunes": _por_silabas(comunes[:A_LA_VISTA]),
        "demas": _por_silabas(otras[:DE_MAS]),
        "hay": len(comunes) + len(otras),
    }


def _por_silabas(palabras):
    grupos = {}
    for palabra in palabras:
        grupos.setdefault(len(silabas(palabra)), []).append(palabra)
    return [{"silabas": cuantas, "palabras": grupos[cuantas]} for cuantas in sorted(grupos)]


def mide_ahora(texto):
    """Las sílabas de un verso a medias, sin la que suma o quita su final: aún no lo es."""
    verso = medir(texto)
    return len(verso.golpes) if verso else 0

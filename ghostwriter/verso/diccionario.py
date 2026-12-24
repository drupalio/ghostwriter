"""Qué palabras riman con una. El diccionario va con el programa: no hace falta internet ni IA.

Cómo se hace y de dónde sale: verso/palabras/hacer.py y verso/palabras/LICENCIA.md.
"""

from __future__ import annotations

import gzip
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from ghostwriter.verso.medida import ajustar
from ghostwriter.verso.rima import ASONANTE, CONSONANTE, como_suena, vocales
from ghostwriter.verso.silabas import silabas

ARCHIVO = Path(__file__).resolve().parent / "palabras" / "rimas.txt.gz"
INFINITIVOS = ("ar", "er", "ir")  # cómo suenan
GRUPOS = 4  # de más a menos corriente: las comunes, los verbos comunes, los demás nombres y los demás verbos


@lru_cache(maxsize=1)
def _por_sonido():
    """{cómo suena: sus grupos, sin partir}."""
    lineas = gzip.decompress(ARCHIVO.read_bytes()).decode("utf-8").splitlines()
    return dict(linea.split("\t", 1) for linea in lineas)


@lru_cache(maxsize=1)
def _por_vocales():
    """{vocales de la asonante: [cómo suena cada rima que las tiene]}."""
    salida = defaultdict(list)
    for suena, grupos in _por_sonido().items():
        salida[vocales(grupos.replace("|", " ").split(None, 1)[0])].append(suena)
    return salida


def _grupos(suena):
    return [grupo.split() for grupo in _por_sonido().get(suena, "|" * (GRUPOS - 1)).split("|")]


def rimas(palabra, rima=CONSONANTE):
    """Las que riman, en GRUPOS. En la asonante, sin las que también riman en consonante."""
    palabra, suya = palabra.lower(), como_suena(palabra)
    suenan = [suya] if rima == CONSONANTE else [otra for otra in _por_vocales()[vocales(palabra)] if otra != suya]
    juntas = [[] for _ in range(GRUPOS)]
    for suena in suenan:
        for grupo, otras in zip(juntas, _grupos(suena)):
            grupo += [otra for otra in otras if otra != palabra]
    if rima == ASONANTE:
        juntas = [sorted(grupo, key=lambda otra: len(silabas(otra))) for grupo in juntas]
    return juntas


def con_muchas_rimas(cuantas):
    """Las palabras corrientes que riman en consonante con otras tantas. Sin infinitivos: riman todos entre sí, pero
    acabar un verso con uno obliga a torcer la frase."""
    comunes = {suena: _grupos(suena)[0] for suena in _por_sonido() if suena not in INFINITIVOS}
    return [palabra for grupo in comunes.values() if len(grupo) >= cuantas for palabra in grupo]


def existe(palabra):
    """¿Está en el diccionario? Los nombres propios, no."""
    return palabra.lower() in _todas_las_de(como_suena(palabra))


@lru_cache(maxsize=512)
def _todas_las_de(suena):
    return frozenset(palabra for grupo in _grupos(suena) for palabra in grupo)


def caben(antes, palabras, mide):
    """De unas palabras, las que dejan en `mide` sílabas un verso que empieza por `antes`. Si ninguna, las que lo dejan
    con una licencia."""
    licencias = [(palabra, ajustar(f"{antes} {palabra}", mide)[1]) for palabra in palabras]
    justas = [palabra for palabra, licencia in licencias if licencia == ""]
    return justas or [palabra for palabra, licencia in licencias if licencia is not None]

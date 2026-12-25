"""Qué palabras riman con una. El diccionario va con el programa: no hace falta internet ni IA.

Cómo se hace y de dónde sale: verso/palabras/hacer.py y verso/palabras/LICENCIA.md.
"""

from __future__ import annotations

import gzip
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from ghostwriter.verso.medida import ajustar
from ghostwriter.verso.rima import ASONANTE, CONSONANTE, como_suena, vocales
from ghostwriter.verso.silabas import silabas

ARCHIVO = Path(__file__).resolve().parent / "palabras" / "rimas.txt.gz"
INFINITIVOS = ("ar", "er", "ir")  # cómo suenan
CON_PRONOMBRE = re.compile(r"(.{2,}?)(?:me|te|se|nos|os|(?:me|te|se|nos|os)?l[aeo]s?)$")  # «decirlo», «dándoselo»
DIMINUTIVO = re.compile(r"(?:it|ill)([oa])$")
PREFIJO = re.compile(r"(?:des|de|in|im|re|pre|a|con|com|en|em|sub|sobre|inter|auto|micro|ante|bi)(?=.{4})")
TILDE, SIN_TILDE = re.compile("[áéíóú]"), str.maketrans("áéíóú", "aeiou")
EN_ES = ("des", "jes", "les", "nes", "res")  # así acaban los plurales de lo que acaba en consonante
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


@lru_cache(maxsize=4096)
def existe(palabra):
    """¿Está en el diccionario, o sale de una que está: «dedos», «decirlo», «compruébalo», «imposible»? Los nombres propios, no."""
    palabra = palabra.lower()
    return palabra in _todas_las_de(como_suena(palabra)) or any(map(existe, _de_donde_sale(palabra)))


def _de_donde_sale(palabra):
    """Las que podrían ser su raíz. Todas más cortas."""
    if palabra.endswith("s"):
        yield palabra[:-1]
    if palabra[-3:] in EN_ES:  # «lugares», «canciones»
        yield from (palabra[:-2], re.sub("on$", "ón", palabra[:-2]))
    if palabra.endswith("mente"):
        yield from (palabra[:-5], palabra[:-6] + "o")
    if sufijo := DIMINUTIVO.search(palabra):
        yield palabra[: sufijo.start()] + sufijo[1]
    verbo = CON_PRONOMBRE.match(palabra)
    if verbo and (TILDE.search(verbo[1]) or verbo[1].endswith(("ar", "er", "ir", "ndo"))):  # «porla» no es una palabra
        yield verbo[1].translate(SIN_TILDE)
    if prefijo := PREFIJO.match(palabra):
        yield palabra[prefijo.end() :]


@lru_cache(maxsize=512)
def _todas_las_de(suena):
    return frozenset(palabra for grupo in _grupos(suena) for palabra in grupo)


def caben(antes, palabras, mide):
    """De unas palabras, las que dejan en `mide` sílabas un verso que empieza por `antes`. Si ninguna, las que lo dejan
    con una licencia."""
    licencias = [(palabra, ajustar(f"{antes} {palabra}", mide)[1]) for palabra in palabras]
    justas = [palabra for palabra, licencia in licencias if licencia == ""]
    return justas or [palabra for palabra, licencia in licencias if licencia is not None]

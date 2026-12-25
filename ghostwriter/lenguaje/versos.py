"""Lo que lleva un poema: su forma, y los versos que se la saltan a propósito.

    forma mia "7a 11B 7a 7b 11B"      delante de los poemas: una forma propia
    forma soneto                      dentro de un poema: la que tiene que cumplir

Qué significa cada forma está en `verso/formas.py`, y quien mira si el texto la cumple es `textos/metrica.py`.
"""

from __future__ import annotations

import re

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.verso import formas
from ghostwriter.verso.rima import ASONANTE, CONSONANTE

LIBRE = "libre"
# «A la octava no volvió», «toca la lira», «un cuarteto de jazz»: estas palabras solo son una forma si se pide
CON_DOS_SENTIDOS = {
    "octava": "octavas?",
    "décima": "decimas?(?! de segundo)",
    "romance": "romances?(?! (?:de (?:verano|juventud|oficina|instituto)|entre|con|secreto|prohibido|imposible))",
    "copla": "coplas?",
    "cuarteto": "cuartetos?(?! de (?:jazz|cuerdas?|viento|musicos|camara))",
    "lira": "liras?",
}
UNA = r"(?:(?:un|una|unos|unas|dos|tres|cuatro|cinco|seis|\d+)\s+)?"
SE_PIDE = (  # lo que va delante cuando se pide
    r"(?:(?:^|[.:;]\s+)(?:(?:quiero|necesito|hazme|haz|escrib\w+|compon\w*)\s+)?|\b(?:en|en forma de)\s+(?!un)"
    rf"|\b(?:mejor|sean?|hazl[oa]|(?:cambi|pas|convi[er]+t)\w+\s+(?:a|en|por))\s+){UNA}"
)
COMO = 'forma NOMBRE "11A 11B 11B 11A" [consonante | asonante] [repite]'


def leer(historia, escena, verbo, args):
    if verbo == "licencia":
        sintaxis.negar(escena is not None, "«licencia» va dentro de un verso")
        sintaxis.exigir(len(args) <= 1, 'licencia ["por qué"]')
    elif escena is None:
        _declarar(historia, args)
    else:
        sintaxis.exigir(len(args) == 1, "forma NOMBRE")
        forma = buscar(historia, args[0])
        escena.pide["forma"] = forma.clave if forma else LIBRE  # es lo mismo que «pide forma soneto»


def buscar(historia, nombre):
    """La Forma que se llama así, propia o de siempre; None si es verso libre."""
    if sintaxis.llano(nombre) == LIBRE:
        return None
    todas = {**formas.FORMAS, **historia.formas}
    de_siempre = {sintaxis.llano(clave): clave for clave in todas}  # «decima» también vale
    clave = de_siempre.get(sintaxis.llano(nombre), nombre)
    sintaxis.conocido(clave, todas, "forma")
    return todas[clave]


def nombrada(dicho):
    """La clave de la forma de siempre que pide el autor al contar lo que quiere, o None."""
    dicho = sintaxis.llano(". ".join(dicho.splitlines()))  # cada línea empieza una frase
    if re.search(r"\b(?:versos? libres?|sin rimas?)\b", dicho):
        return LIBRE
    return next((clave for clave, forma in formas.FORMAS.items() if _se_pide(clave, forma.nombre, dicho)), None)


def _se_pide(clave, nombre, dicho):
    entero = r"\s+".join(rf"{palabra}(?:e?s)?" for palabra in sintaxis.llano(nombre).split())
    if " " in nombre and re.search(rf"\b{entero}\b", dicho):  # «octavas reales», «tercetos encadenados»
        return True
    if clave == "blancos":  # «zapatos blancos»: hace falta el nombre entero
        return False
    if clave in CON_DOS_SENTIDOS:
        return bool(re.search(rf"{SE_PIDE}{CON_DOS_SENTIDOS[clave]}\b", dicho))
    return bool(re.search(rf"\b{sintaxis.llano(clave)}s?\b", dicho))


def _declarar(historia, args):
    sintaxis.exigir(len(args) >= 2, COMO)
    nombre, patron, *como = args
    sintaxis.nuevo(nombre, {**formas.FORMAS, **historia.formas, LIBRE: None}, "forma")
    sintaxis.exigir(set(como) <= {CONSONANTE, ASONANTE, "repite"}, COMO)
    try:
        estrofas = formas.leer(patron)
    except ValueError as e:
        raise ErrorGhost(str(e)) from None
    rima = ASONANTE if ASONANTE in como else CONSONANTE
    historia.formas[nombre] = formas.Forma(nombre, nombre, estrofas, rima, "estrofa" if "repite" in como else "")

"""Lo que lleva un poema: su forma, y los versos que se la saltan a propósito.

    forma mia "7a 11B 7a 7b 11B"      delante de los poemas: una forma propia
    forma soneto                      dentro de un poema: la que tiene que cumplir

Qué significa cada forma está en `verso/formas.py`, y quien mira si el texto la cumple es `textos/metrica.py`.
"""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.verso import formas
from ghostwriter.verso.rima import ASONANTE, CONSONANTE

LIBRE = "libre"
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

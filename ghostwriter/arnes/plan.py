"""El .ghost que declara el modelo: lo que el arnés le pone y cómo se numeran las escenas."""

from __future__ import annotations

import re
from pathlib import Path

from ghostwriter.lenguaje import lectura, peticiones, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import numeracion

GENERO = re.compile(r"(?:\s*#.*\n|\s*\n)*[ \t]*(genero[ \t]+\S+)")  # la primera línea, sin contar los comentarios
TITULO = re.compile(r"(?m)^\s*historia\s.*$")
EMPIEZA = re.compile(r"(?m)^[ \t]*(?:capitulo|escena|trasfondo)\s")  # donde acaban las fichas


def con_lo_del_autor(teoria, actual):
    """La teoría, con la clase de texto y lo que pide el autor para él. Si no lo trae, no es que lo haya quitado."""
    teoria, genero = str(teoria).rstrip() + "\n", GENERO.match(actual)
    if genero and not GENERO.match(teoria):
        teoria = genero[1] + "\n" + teoria
    dichas = _peticiones(teoria)
    faltan = [linea for dimension, linea in _peticiones(actual).items() if dimension not in dichas]
    if not faltan:
        return teoria
    empieza = EMPIEZA.search(teoria)  # detrás de todas las fichas: «pide forma mia» necesita que «mia» esté dicha
    corte = empieza.start() if empieza else len(teoria)
    return teoria[:corte] + "\n".join(faltan) + "\n" + ("\n" if empieza else "") + teoria[corte:]


def _peticiones(teoria):
    """{dimensión: su línea «pide …»}, de las que son para todo el texto."""
    empieza = EMPIEZA.search(teoria)
    salida = {}
    for linea in teoria[: empieza.start() if empieza else None].splitlines():
        if linea.split()[:1] == ["pide"]:
            try:
                verbo, *args = [pieza for pieza, _ in sintaxis.trocear(linea)]
            except ErrorGhost:
                continue
            if peticiones.es_una(verbo, args):
                salida[args[0]] = linea.strip()
    return salida


def con_cabecera(teoria, actual, manuscrito):
    """La teoría con lo que es del autor, su título (el que ya tenía, si no lo trae) y su manuscrito."""
    teoria = con_lo_del_autor(teoria, actual)
    if not TITULO.search(teoria):
        titulo = TITULO.search(actual)
        teoria = (titulo[0].strip() if titulo else f'historia "{Path(manuscrito).stem}"') + "\n" + teoria
    if not re.search(rf'(?m)^\s*manuscrito\s+"{re.escape(manuscrito)}"', teoria):
        teoria = re.sub(r"(?m)^\s*manuscrito\s.*\n?", "", teoria)
        teoria = re.sub(r"(?m)^(\s*historia\s.*)$", rf'\1\nmanuscrito "{manuscrito}"', teoria, count=1)
    return teoria


def renumerar(teoria, prosas, titulos_de_antes):
    """Las escenas se numeran 1, 2, 3… en el orden del plan, y el texto sigue a su escena. Así se mete una escena
    en medio (con cualquier nombre: «4b») o se mueve un bloque sin renumerar nada a mano.
    Devuelve (teoría, prosas, {viejo: nuevo}) o un error si parece renumerada a mano."""
    escenas = lectura.leer(teoria).escenas
    _exigir_sin_renumerar({ident: escena.titulo for ident, escena in escenas.items()}, prosas, titulos_de_antes)
    numeros = {ident: str(n) for n, ident in enumerate(escenas, 1)}
    cambian = {antes: ahora for antes, ahora in numeros.items() if antes != ahora}
    if not cambian:
        return teoria, prosas, {}

    lineas = [_con_su_numero(linea, numeros) for linea in teoria.split("\n")]
    prosas = {numeros.get(ident, ident): numeracion.renumerar_texto(prosa, numeros) for ident, prosa in prosas.items()}
    return "\n".join(lineas), prosas, cambian


def _con_su_numero(linea, numeros):
    cabecera = numeracion.CABECERA.match(linea)
    if not cabecera:
        return numeracion.renumerar(linea, numeros)
    ident = cabecera[2].strip('"')
    return numeracion.cabecera(linea, numeros.get(ident, ident))


def _exigir_sin_renumerar(titulos, escritas, titulos_de_antes):
    """Si «4» ya tiene texto y su título está ahora en otra escena, el modelo ha renumerado a mano."""
    for ident in escritas:
        antes = titulos_de_antes.get(ident)
        if not antes or ident not in titulos or titulos[ident] == antes:
            continue
        otra = next((otra for otra, titulo in titulos.items() if titulo == antes and otra != ident), None)
        if otra:
            raise ErrorGhost(
                f"la escena {ident} («{antes}») ya tiene texto, y en el plan nuevo ese título es la "
                f"{otra}. No renumeres a mano: deja a cada escena su número y llama como quieras a "
                "la nueva («4b»); el arnés renumera y mueve el texto."
            )


def titulos(teoria):
    """{escena: su título}; vacío si la teoría no se puede leer."""
    try:
        return {ident: escena.titulo for ident, escena in lectura.leer(teoria).escenas.items()}
    except ErrorGhost:
        return {}


def con_fecha(teoria, escena, linea):
    """La teoría con una línea más bajo la escena, o None si no la declara."""
    teoria, puesta = re.subn(
        rf"(?m)^([ \t]*escena {re.escape(escena)}(?![\w.]).*)$", lambda m: f"{m[1]}\n  {linea}", teoria, count=1
    )
    return teoria if puesta else None

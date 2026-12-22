"""Anotaciones escritas dentro del manuscrito.

    Tenía treinta y cuatro años[[edad Elena 34]] y llevaba nueve sin volver.
    :: en Puerto

`[[hecho]]` va pegado a una frase, y esa frase es su prueba (su cita). Una línea `:: hecho` vale para toda la
escena. Las dos se escriben en el lenguaje de los .ghost y desaparecen del texto que se lee, se cita o se exporta.
"""
from __future__ import annotations

import re

import extraer

EN_FRASE = re.compile(r"\[\[(.*?)\]\]")
DE_ESCENA = re.compile(r"(?m)^[ \t]*::(.*)$")
FIN_FRASE = re.compile(r"[.!?…][»”\"')]*\s+")


def limpiar(md):
    """El texto sin anotaciones: lo que lee el lector."""
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)  # comentarios del autor (Cmd+/ en el editor)
    md = DE_ESCENA.sub("", md)
    md = re.sub(r"\n[ \t]*(?=\n)", "\n", md)  # la línea de la anotación no deja huecos raros
    md = re.sub(r"\n{3,}", "\n\n", md)
    return EN_FRASE.sub("", md)


def _frase(md, inicio, fin):
    """La frase a la que va pegada la anotación que ocupa md[inicio:fin], sin anotaciones."""
    a = md.rfind("\n\n", 0, inicio)
    a = 0 if a < 0 else a + 2
    b = md.find("\n\n", fin)
    b = len(md) if b < 0 else b
    antes = EN_FRASE.sub("", md[a:inicio])
    despues = EN_FRASE.sub("", md[fin:b])
    cortes = list(FIN_FRASE.finditer(antes))
    frase = antes[cortes[-1].end():] if cortes else antes
    frase = re.sub(r"^\s*(\*\*\d+\.\*\*|#+|—|-)\s*", "", frase)
    if len(frase.strip()) < 3:  # la anotación abre la frase: vale la que sigue
        m = FIN_FRASE.search(despues)
        frase = despues[:m.start() + 1] if m else despues
    return " ".join(frase.split()).strip(" —").replace('"', "'")


def leer(md):
    """[(escena, hecho, cita o None, (línea, desde, hasta))]: las anotaciones de cada escena, en orden.
    La línea cuenta desde 1 y las columnas desde 0, en el texto con anotaciones."""
    tramos = extraer.tramos(md)
    principio = [md.rfind("\n", 0, a) + 1 for _, a, _ in tramos]  # una línea :: de la escena empieza en su línea

    def escena(pos):
        cual = None
        for (ident, _, _), desde in zip(tramos, principio):
            if desde <= pos:
                cual = ident
        return cual

    def sitio(a, b):
        linea = md.count("\n", 0, a) + 1
        col = a - (md.rfind("\n", 0, a) + 1)
        return linea, col, col + (b - a)

    salida = []
    for m in EN_FRASE.finditer(md):
        salida.append((m.start(), escena(m.start()), m[1].strip(), _frase(md, m.start(), m.end()), sitio(m.start(), m.end())))
    for m in DE_ESCENA.finditer(md):
        salida.append((m.start(), escena(m.start()), m[1].strip(), None, sitio(m.start(), m.end())))
    return [x[1:] for x in sorted(salida, key=lambda x: x[0])]


def combinar(ghost, md):
    """(texto .ghost con las anotaciones del manuscrito al final, {línea del texto: (línea, desde, hasta) en md}).
    Las líneas del .ghost no se mueven, así que sus números siguen valiendo."""
    if not md:
        return ghost, {}
    salida = ghost.rstrip("\n").split("\n") if ghost.strip() else []
    origen = {}
    declaradas = set(re.findall(r'(?m)^\s*escena\s+"?([^"\s]+)', ghost))
    anotadas = {}
    for ident, hecho, cita, sitio in leer(md):
        if ident is not None:
            anotadas.setdefault(ident, []).append((hecho, cita, sitio))
    if not anotadas and declaradas:
        return ghost, {}
    caps = dict(zip((i for i, _, _ in extraer.tramos(md)), extraer.capitulos_de(md)))
    previo = None
    salida.append("")
    for ident, _, _ in extraer.tramos(md):
        if ident not in anotadas and (ident in declaradas or declaradas):
            continue  # sin anotaciones, una escena que el .ghost no declara no se inventa (salvo si no declara ninguna)
        if ident in declaradas:
            salida.append(f"sigue {ident}")
        else:
            if caps.get(ident) and caps[ident] != previo:
                salida.append(f'capitulo "{caps[ident]}"')
            salida.append(f'escena {ident} "{caps.get(ident) or f"Escena {ident}"}"')
        previo = caps.get(ident)
        for hecho, cita, sitio in anotadas.get(ident, []):
            salida.append("  " + hecho + (f' | "{cita}"' if cita and "|" not in hecho else ""))
            origen[len(salida)] = sitio
    return "\n".join(salida) + "\n", origen

"""El texto del libro en el arnés: cómo se parte en escenas y se vuelve a montar."""

from __future__ import annotations

import re

from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes

# Lo que la prosa de una escena no puede llevar: lo pone el arnés al montar el libro.
ESTRUCTURA = re.compile(r"(?m)^(?:#|\*\*\d+\.\*\*|[ \t]*(?:\*[ \t]*){3,}$|[ \t]*-{3,}[ \t]*$)")


def partir(md):
    """{escena: prosa con anotaciones}, tal como está en el texto. Si no va numerado, por orden."""
    return dict(partes.partir(md))


def exigir_en_el_plan(prosas, historia):
    """Al montar el texto se perdería lo que no fuera de ninguna escena."""
    sueltas = [escena for escena in prosas if escena not in historia.escenas]
    if sueltas:
        raise ErrorGhost(
            f"el texto tiene escenas que el plan no declara ({', '.join(sueltas)}): iguálalos antes de escribir"
        )


def exigir_sin_estructura(prosa):
    mala = ESTRUCTURA.search(prosa)
    if mala:
        fila = prosa[mala.start() :].split("\n")[0]
        raise ErrorGhost(
            "la prosa de una escena no lleva títulos, números de escena ni separadores "
            f"(los pone el arnés): «{fila[:60]}»"
        )


def final(prosa, letras=900):
    """Cómo acaba una escena, para seguir desde ahí."""
    limpia = anotaciones.limpiar(prosa).strip()
    return ("…" if len(limpia) > letras else "") + limpia[-letras:]


def montar(historia, prosas):
    """El texto entero, en el orden del plan: un ## por capítulo y **N.** delante de cada escena escrita."""
    trozos, previo = [f"# {historia.titulo}"], None
    for escena in historia.escenas.values():
        if escena.id not in prosas:
            continue
        if escena.capitulo and escena.capitulo != previo:
            trozos.append(f"## {escena.capitulo}")
            previo = escena.capitulo
        trozos.append(partes.con_su_numero(escena.id, ordenar(prosas[escena.id])))
    return "\n\n".join(trozos) + "\n"


def poner(md, historia, escena, prosa):
    """El texto con esa escena: en su sitio, si no estaba, o en lugar de la que había. Lo demás se queda como estaba."""
    tramo = next(((a, b) for ident, a, b in partes.tramos(md) if ident == escena), None)
    if tramo is None or not partir(md).get(escena):
        return insertar(md, historia, escena, prosa)
    exigir_sin_estructura(prosa)
    nuevo = md[: tramo[0]] + ordenar(prosa).strip() + md[tramo[1] :]
    if partir(nuevo) != {**partir(md), escena: ordenar(prosa).strip()}:
        raise ErrorGhost(f"no he sabido cambiar la escena {escena} en el texto")
    return nuevo


def insertar(md, historia, escena, prosa):
    """El texto con una escena más, en su sitio según el plan. Todo lo demás se queda como estaba."""
    exigir_sin_estructura(prosa)
    escritas = partir(md)
    exigir_en_el_plan(escritas, historia)
    if escena in escritas:
        raise ErrorGhost(f"la escena {escena} ya tiene texto")
    if escritas and not partes.numerado(md):  # sin números no se sabría cuál falta
        md = montar(historia, escritas)
    orden, puesta = list(historia.escenas), partes.con_su_numero(escena, ordenar(prosa))
    aqui = orden.index(escena)
    antes = next((ident for ident in reversed(orden[:aqui]) if ident in escritas), None)
    despues = next((ident for ident in orden[aqui + 1 :] if ident in escritas), None)
    capitulo_de = lambda ident: historia.escenas[ident].capitulo if ident else None
    abre = capitulo_de(escena) and capitulo_de(escena) != capitulo_de(antes)
    if abre and capitulo_de(escena) == capitulo_de(despues):  # el título del capítulo ya está puesto
        corte = re.search(rf"(?m)^\*\*{re.escape(despues)}\.\*\*", md).start()
        nuevo = f"{md[:corte]}{puesta}\n\n{md[corte:]}"
    else:
        titulo = partes.TITULO_DEL_LIBRO.match(md)
        fin = {ident: b for ident, _, b in partes.tramos(md)}.get(antes, titulo.end() if titulo else 0)
        cabeza = md[:fin].rstrip() or f"# {historia.titulo}"
        trozos = [cabeza, *([f"## {capitulo_de(escena)}"] if abre else []), puesta, md[fin:].strip()]
        nuevo = "\n\n".join(trozo for trozo in trozos if trozo).rstrip() + "\n"
    if partir(nuevo) != {**escritas, escena: ordenar(prosa).strip()}:
        raise ErrorGhost(f"no he sabido poner la escena {escena} en su sitio del texto")
    return nuevo


def ordenar(prosa):
    """Las líneas «::» del principio pasan al final: valen para toda la escena, y pegadas al número de la escena
    dejarían de ser anotaciones."""
    lineas = prosa.strip().split("\n")
    n = 0
    while n < len(lineas) and (lineas[n].lstrip().startswith("::") or not lineas[n].strip()):
        n += 1
    cabeza = [linea.strip() for linea in lineas[:n] if linea.strip()]
    cuerpo = "\n".join(lineas[n:]).strip()
    return "\n".join(([cuerpo] if cuerpo else [""]) + cabeza)


def narracion(texto):
    """El texto sin lo que dicen los personajes: ni las réplicas tras la raya ni lo que va entre comillas. Quedan
    los incisos del narrador («—dijo Marcos—»)."""
    lineas = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("—"):
            linea = " ".join(linea.lstrip()[1:].split("—")[1::2])
        lineas.append(re.sub(r"«[^»]*»|“[^”]*”", " ", linea))
    return "\n".join(lineas)

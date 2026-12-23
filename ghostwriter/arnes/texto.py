"""El texto del libro en el arnés: cómo se parte en escenas y se vuelve a montar."""

from __future__ import annotations

import re

from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes

# Lo que la prosa de una escena no puede llevar: lo pone el arnés al montar el libro.
ESTRUCTURA = re.compile(r"(?m)^(?:#|\*\*\d+\.\*\*|[ \t]*(?:\*[ \t]*){3,}$|[ \t]*-{3,}[ \t]*$)")


def partir(md):
    """{escena: prosa con anotaciones}, tal como está en el texto."""
    return {i: md[a:b] for i, a, b in partes.tramos(md) if i} if partes.numerado(md) else {}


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
        trozos.append(f"**{escena.id}.** {ordenar(prosas[escena.id])}")
    return "\n\n".join(trozos) + "\n"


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

"""El texto de un poema, verso a verso y sin perder de qué línea sale cada uno."""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.manuscrito import anotaciones, estribillo
from ghostwriter.verso.silabas import PALABRA

LICENCIA = re.compile(r"\[\[\s*licencia\b[^\]]*\]\]")  # «este verso va así a propósito»
NO_ES_VERSO = re.compile(r"^\s*(#|::|>|!\[|(\*\s*){3,}$|-{3,}\s*$)")  # títulos, anotaciones, epígrafes, imágenes
COMENTARIO = re.compile(r"<!--.*?-->", re.S)


class Linea(NamedTuple):
    texto: str
    numero: int  # de línea en el manuscrito, contando desde 1
    desde: int  # columnas, contando desde 0
    hasta: int
    estrofa: int  # contando desde 0
    licencia: bool


def de_un_poema(md, desde, hasta):
    """Los versos que hay entre dos posiciones del manuscrito."""
    trozo = COMENTARIO.sub(lambda m: re.sub(r"[^\n]", " ", m[0]), md[desde:hasta])
    numero = md.count("\n", 0, desde) + 1
    columna = desde - (md.rfind("\n", 0, desde) + 1)  # el primero puede ir detrás de su «**1.**»
    salida, estrofa, hueco = [], 0, False
    for k, escrito in enumerate(trozo.split("\n")):
        antes = columna if k == 0 else 0
        limpio = anotaciones.EN_FRASE.sub("", escrito)
        etiqueta = estribillo.ETIQUETA.match(limpio)
        if etiqueta or NO_ES_VERSO.match(escrito) or not PALABRA.search(limpio):
            hueco = hueco or etiqueta or not escrito.strip()
            continue
        if hueco and salida:
            estrofa += 1
        hueco = False
        sangria = len(escrito) - len(escrito.lstrip())
        fin = len(escrito.rstrip())
        licencia = bool(LICENCIA.search(escrito))
        salida.append(Linea(limpio.strip(), numero + k, antes + sangria, antes + fin, estrofa, licencia))
    return salida


def para_leer(trozo):
    """Un poema en Markdown: dos espacios al final de un verso son un salto de línea. Una canción, con el estribillo cada vez
    que se canta."""
    limpio = estribillo.desplegar(anotaciones.limpiar(trozo).strip())
    lineas = [linea.strip() for linea in limpio.split("\n")]
    con_salto = (f"{linea}  " if linea and sigue else linea for linea, sigue in zip(lineas, [*lineas[1:], ""]))
    return "\n".join(con_salto)

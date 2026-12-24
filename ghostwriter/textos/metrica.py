"""Los versos de un poema, contados y comparados con su forma. Sin IA: son reglas y siempre dan lo mismo.

Se puede asegurar cuánto mide un verso, con qué rima y si cumple la forma elegida. Que el poema sea bueno, no. Un verso
que se salta la forma a propósito lleva [[licencia]] y deja de avisar.
"""

from __future__ import annotations

import re

from ghostwriter.manuscrito import partes, versos
from ghostwriter.manuscrito.avisos import Aviso
from ghostwriter.verso import formas
from ghostwriter.verso.medida import ajustar, medir, ritmo
from ghostwriter.verso.rima import ASONANTE

MEDIDA, RIMA, FORMA = formas.MEDIDA, formas.RIMA, formas.FORMA
CIFRA = re.compile(r"\d")


def comprobar(historia, md):
    """[Aviso] de cada poema con forma. En verso libre no hay nada que comprobar."""
    if not historia.genero.versifica:
        return []
    return [aviso for parte, forma, lineas in poemas(historia, md) if forma for aviso in _avisos(parte, forma, lineas)]


def poemas(historia, md):
    """(el poema, su Forma o None, sus versos), de los que ya tienen alguno."""
    for ident, desde, hasta in partes.tramos(md or ""):
        lineas = versos.de_un_poema(md, desde, hasta)
        if lineas:
            declarado = historia.escenas.get(ident)
            yield ident, declarado.forma if declarado else None, lineas


def _avisos(parte, forma, lineas):
    for fallo in formas.repasar([linea.texto for linea in lineas], forma).fallos:
        linea = lineas[-1 if fallo.verso is None else fallo.verso]
        if fallo.verso is not None and linea.licencia:
            continue
        motivo = "Escribe la cifra con letras, para poder contarla" if _con_cifras(fallo, linea) else fallo.motivo
        frase = "" if fallo.verso is None else linea.texto
        yield Aviso(fallo.clase, motivo, [], parte, frase, (linea.numero, linea.desde, linea.hasta))


def _con_cifras(fallo, linea):
    return fallo.clase == MEDIDA and CIFRA.search(linea.texto)


# Para verlos uno a uno


def verso_a_verso(historia, md):
    """Cada poema con sus versos medidos: lo que enseña el editor al lado del texto."""
    return [_poema(*poema) for poema in poemas(historia, md)]


def _poema(parte, forma, lineas):
    textos = [linea.texto for linea in lineas]
    repaso = formas.repasar(textos, forma) if forma else None
    letras, rima = formas.esquema(textos)
    parecida = None if forma else formas.reconocer(textos)
    return {
        "escena": parte,
        "forma": {"clave": forma.clave, "nombre": forma.nombre, "patron": forma.patron} if forma else None,
        "parece": {"clave": parecida.clave, "nombre": parecida.nombre} if parecida else None,
        "asonante": (forma.rima if forma else rima) == ASONANTE,
        "de_todos": [fallo.motivo for fallo in repaso.fallos if fallo.verso is None] if repaso else [],
        "versos": [_verso(n, linea, letras[n], repaso) for n, linea in enumerate(lineas)],
    }


def _verso(n, linea, letra, repaso):
    pide = repaso.pide[n] if repaso and n < len(repaso.pide) else None
    verso, licencia = ajustar(linea.texto, pide.silabas) if pide else (medir(linea.texto), "")
    fallos = [fallo for fallo in repaso.fallos if fallo.verso == n] if repaso and not linea.licencia else []
    if pide and pide.rima not in (formas.SUELTO, formas.LIBRE):
        letra = pide.rima
    return {
        "linea": linea.numero,
        "desde": linea.desde,
        "hasta": linea.hasta,
        "texto": linea.texto,
        "estrofa": linea.estrofa,
        "silabas": verso.silabas if licencia is None or not pide else pide.silabas,
        "va": pide.silabas if pide else None,
        "golpes": verso.golpes,
        "acentos": verso.acentos,
        "final": verso.final,
        "corte": len(verso.golpes) // 2 if verso.corte else None,
        "letra": letra.upper() if letra != formas.SUELTO and verso.silabas > 8 else letra,
        "decir": licencia or "",  # cómo hay que decirlo para que mida lo que toca
        "ritmo": ritmo(verso),
        "licencia": linea.licencia,
        "fallos": [{"clase": fallo.clase, "motivo": fallo.motivo} for fallo in fallos],
    }

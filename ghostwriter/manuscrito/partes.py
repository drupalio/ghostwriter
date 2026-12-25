"""El manuscrito en Markdown, partido en capítulos y escenas."""

from __future__ import annotations

import re

TITULO_DEL_LIBRO = re.compile(r"\s*# .*(\n|\Z)")
CAPITULO = re.compile(r"(?m)^#{2,} .*$")
NUMERO = re.compile(r"(?m)^\*\*(\d+)\.\*\*")  # **1.** empieza la escena 1
SEPARADOR = re.compile(r"(?m)^(?:[ \t]*(?:\*[ \t]*){3,}|-{3,}|#{2,} .*)$")


LISTA = re.compile(r"\s*(?:[-•*]|\d{1,2}[.)])\s")


def tramos(texto):
    """[(escena, inicio, fin)]: marcadas con **1.**, con un título ## o separadas por *** o ---."""
    titulo = TITULO_DEL_LIBRO.match(texto)
    desde = titulo.end() if titulo else 0
    escenas = _numeradas(texto, desde) or _separadas(texto, desde)
    return [(escena, *_sin_blancos(texto, inicio, fin)) for escena, inicio, fin in escenas]


def _numeradas(texto, desde):
    """Cada una llega hasta la siguiente, o hasta el título del capítulo siguiente."""
    marcas = list(NUMERO.finditer(texto, desde))
    finales = [marca.start() for marca in marcas[1:]] + [len(texto)]
    escenas = []
    for marca, fin in zip(marcas, finales):
        capitulo = CAPITULO.search(texto, marca.end(), fin)
        escenas.append((marca[1], marca.end(), capitulo.start() if capitulo else fin))
    return escenas


def _separadas(texto, desde):
    cortes = []
    for separador in SEPARADOR.finditer(texto, desde):
        cortes.append((desde, separador.start()))
        desde = separador.end()
    cortes.append((desde, len(texto)))
    con_texto = [(inicio, fin) for inicio, fin in cortes if texto[inicio:fin].strip()]
    return [(str(n), inicio, fin) for n, (inicio, fin) in enumerate(con_texto, 1)]


def _sin_blancos(texto, inicio, fin):
    prosa = texto[inicio:fin]
    inicio += len(prosa) - len(prosa.lstrip())
    return inicio, inicio + len(prosa.strip())


def partir(texto):
    """[(escena, prosa)]."""
    return [(escena, texto[inicio:fin]) for escena, inicio, fin in tramos(texto)]


def numerado(texto):
    return bool(NUMERO.search(texto))


def capitulos_de(texto):
    """El capítulo de cada escena: el último título ## que la precede, o "" si no hay."""
    titulos = [(m.start(), m[0].lstrip("#").strip()) for m in CAPITULO.finditer(texto)]
    return [
        next((titulo for donde, titulo in reversed(titulos) if donde < inicio), "") for _, inicio, _ in tramos(texto)
    ]


def recomponer(texto, escenas, primera=1):
    """Vuelve a montar el manuscrito con estas escenas [(capítulo, prosa)], en este orden y en su estilo:
    un título ## al empezar cada capítulo y, entre escenas del mismo, el separador de siempre. Una prosa None es una
    escena del plan que aún no está escrita: no sale, y las demás van numeradas para que se sepa cuál falta."""
    titulo = TITULO_DEL_LIBRO.match(texto)
    raya = "---" if re.search(r"(?m)^-{3,}$", texto) else "***"
    con_numeros = numerado(texto) or any(prosa is None for _, prosa in escenas)
    return _montar(titulo[0].strip() if titulo else "", escenas, primera if con_numeros else None, raya)


def con_su_numero(numero, prosa):
    """**1.** y su texto. Si empieza por una lista, en otro renglón: pegada al número no se leería como una."""
    return f"**{numero}.**" + ("\n\n" if LISTA.match(prosa) else " ") + prosa


def _montar(cabeza, escenas, numero=None, raya="***"):
    """`numero`: el de la primera escena, si van numeradas."""
    partes, previo, tras_titulo = [cabeza] if cabeza else [], None, True
    for n, (capitulo, prosa) in enumerate(escenas):
        if prosa is None:
            continue
        if capitulo and capitulo != previo:
            partes.append(f"## {capitulo}")
            tras_titulo = True
        if numero is not None:
            partes.append(con_su_numero(numero + n, prosa))
        else:
            partes += [prosa] if tras_titulo else [raya, prosa]
        previo, tras_titulo = capitulo, False
    return "\n\n".join(partes) + "\n"


def a_manuscrito(nombre, escenas):
    """[(capítulo, título, prosa)] -> manuscrito .md: un ## por capítulo y *** entre sus escenas."""
    return _montar(f"# {nombre}", [(capitulo, prosa) for capitulo, _, prosa in escenas])

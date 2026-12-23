"""Lo que lee el lector, sin anotaciones ni notas."""

from __future__ import annotations

import re

from ghostwriter.manuscrito import partes


def en_orden(texto):
    """Lo que lee el lector, en orden: [(capítulo, prosa, es_escena)]. Las escenas, y también lo que en un manuscrito
    numerado queda fuera de ellas (un epígrafe, una dedicatoria), que no es escena pero se lee: eso no lleva
    separador."""
    titulo = re.match(r"\s*# .*(\n|\Z)", texto)
    desde = titulo.end() if titulo else 0
    titulos = [(m.start(), m[0].lstrip("#").strip()) for m in re.finditer(r"(?m)^#{2,} .*$", texto)]
    capitulo = lambda pos: next((t for i, t in reversed(titulos) if i < pos), "")
    trozos, a = [], desde
    for _, inicio, fin in partes.tramos(texto):
        trozos.append((a, inicio, False))
        trozos.append((inicio, fin, True))
        a = fin
    trozos.append((a, len(texto), False))
    salida = []
    for inicio, fin, escena in trozos:
        if escena:
            salida.append((capitulo(inicio), texto[inicio:fin], True))
            continue
        # Fuera de las escenas: lo que no es un título ni un separador también se lee.
        pos = inicio
        for linea in texto[inicio:fin].splitlines(keepends=True):
            if (
                re.match(r"#{2,} |\s*((\*\s*){3,}|-{3,})\s*$", linea)
                or not re.sub(r"^\*\*\d+\.\*\*", "", linea).strip()
            ):
                pos += len(linea)
                continue
            if not salida or salida[-1][2] is True or salida[-1][2] != pos - 1:
                salida.append((capitulo(pos), "", pos))
            cap, prosa, _ = salida[-1]
            salida[-1] = (cap, prosa + linea, pos + len(linea) - 1)
            pos += len(linea)
    return [(c, p.strip(), e is True) for c, p, e in salida if p.strip()]

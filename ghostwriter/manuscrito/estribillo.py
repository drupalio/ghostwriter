"""El estribillo de una canción. Se escribe una vez, debajo de su etiqueta, y donde se repite basta con ella:

    [Estribillo]
    Que me lleve el tren de las seis,
    que me deje donde estés.

    …otra estrofa…

    [Estribillo]

Así, al cambiarlo, cambia en todas partes. Quien lee la canción lo ve entero cada vez, y en cursiva.
"""

from __future__ import annotations

import re

from ghostwriter.lenguaje.sintaxis import llano

ETIQUETA = re.compile(
    r"^\s*\[\s*(estribillo|coro|estrofa|puente|intro|introducci[oó]n|final)(?:\s+\d+)?\s*\]\s*$", re.I
)
SE_REPITEN = ("estribillo", "coro")
DE_SERIE = "[Estribillo]"


def hay(texto):
    """Si lleva alguno."""
    return any(se_repite for se_repite, _ in _estrofas(texto))


def sin_escribir(texto):
    """Si dice dónde va, y no está en ningún sitio."""
    return hay(texto) and _el_suyo(_estrofas(texto)) is None


def cual(texto):
    """El puesto de la estrofa que es el estribillo, sin contar las veces que solo se repite; None si no hay."""
    escritas = [estrofa for estrofa in _estrofas(texto) if estrofa[1]]
    suyo = _el_suyo(_estrofas(texto))
    return next((n for n, (_, versos) in enumerate(escritas) if versos == suyo), None)


def desplegar(texto):
    """La canción como la lee quien no la está escribiendo: sin etiquetas y con el estribillo entero cada vez."""
    estrofas = _estrofas(texto)
    if not any(ETIQUETA.match(linea) for linea in texto.split("\n")):
        return texto
    suyo, salida, ya = _el_suyo(estrofas), [], False
    for se_repite, versos in estrofas:
        if versos == suyo and not se_repite and ya:
            ya = False  # el que iba suelto debajo de su etiqueta: ya ha salido con ella
            continue
        ya = se_repite and not versos
        puestos = (versos or suyo) if se_repite else versos
        if puestos:
            salida.append("\n".join(map(_en_cursiva, puestos) if se_repite else puestos))
    return "\n\n".join(salida)


def poner(texto, puesto):
    """Una canción recién escrita, con la estrofa de ese puesto como estribillo y su etiqueta detrás de las que siguen."""
    estrofas = [versos for _, versos in _estrofas(texto)]
    if puesto is None or not 0 <= puesto < len(estrofas):
        return texto
    suyo = estrofas[puesto]
    salida = [*estrofas[:puesto], [DE_SERIE, *suyo]]
    for versos in estrofas[puesto + 1 :]:
        if _suena(versos) != _suena(suyo):  # si el modelo ya lo ha repetido, no va dos veces
            salida += [versos, [DE_SERIE]]
    return "\n\n".join("\n".join(versos) for versos in salida)


def _estrofas(texto):
    """[(si lleva la etiqueta de lo que se repite, [sus versos])]"""
    salida, nueva = [], True
    for linea in texto.split("\n"):
        etiqueta = ETIQUETA.match(linea)
        if etiqueta:
            salida.append((etiqueta[1].lower() in SE_REPITEN, []))
        elif linea.strip():
            if nueva:
                salida.append((False, []))
            salida[-1][1].append(linea.strip())
        nueva = not linea.strip()
    return salida


def _el_suyo(estrofas):
    """Los versos del primero que está escrito. Si debajo de la etiqueta hay un renglón en blanco, los que vienen detrás."""
    escrito = next((versos for se_repite, versos in estrofas if se_repite and versos), None)
    if escrito:
        return escrito
    detras = zip(estrofas, estrofas[1:])
    return next((versos for (se_repite, _), (_, versos) in detras if se_repite and versos), None)


def _suena(versos):
    return re.findall(r"\w+", llano(" ".join(versos)))


def _en_cursiva(verso):
    return verso if "*" in verso else f"*{verso}*"

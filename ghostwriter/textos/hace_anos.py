"""«Hace veinte años», con su año: «hace veinte años (en 1958)».

En un libro de 1978, el niño que hacía veinte años que nadie nombraba salió muerto en 1976. Restar no es lo suyo de un modelo, y ninguna
comprobación de edades podía verlo: solo miran los años que están escritos."""

from __future__ import annotations

import re

UN_ANO = re.compile(r"\b(?:1\d|20)\d\d\b")
_SUELTOS = (
    "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve "
    "veinte veintiuno veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve"
).split()
_DECENAS = "treinta cuarenta cincuenta sesenta setenta ochenta noventa cien".split()
CUANTOS = {
    **{palabra: n for n, palabra in enumerate(_SUELTOS)},
    **{palabra: 30 + 10 * n for n, palabra in enumerate(_DECENAS)},
}
DE_UN_TIRON = {"medio siglo": 50, "un siglo": 100}
HACE = re.compile(
    r"\bhace (?:ya |casi |unos |más de |cerca de )*(?:(?P<cuantos>\d{1,3}|[a-záéíóú]+(?: y [a-z]+)?) años|(?P<siglo>medio siglo|un siglo))\b"
    r"(?!,? \(?en (?:1\d|20)\d\d)",
    re.IGNORECASE,
)


def con_su_ano(texto, ahora=None):
    """El texto, con el año de cada «hace … años». `ahora`: el del libro; si no se da, el que diga el propio texto."""
    ahora = ahora or _el_de_ahora(texto)
    return HACE.sub(lambda m: _con_el_suyo(m, ahora), texto) if ahora else texto


def _el_de_ahora(texto):
    """El primero que nombra, si no hay otro después: «Otoño de 1978…». Si empieza por lo de antes, no se sabe."""
    anos = [int(ano) for ano in UN_ANO.findall(texto)]
    return anos[0] if anos and anos[0] == max(anos) else None


def _con_el_suyo(m, ahora):
    cuantos = DE_UN_TIRON[m["siglo"].lower()] if m["siglo"] else _cuantos(m["cuantos"].lower())
    return f"{m[0]} (en {ahora - cuantos})" if cuantos else m[0]


def _cuantos(dicho):
    """«treinta y dos» → 32. None si no es un número: «hace muchos años»."""
    if dicho.isdigit():
        return int(dicho)
    decenas, _, sueltos = dicho.partition(" y ")
    if decenas not in CUANTOS or (sueltos and sueltos not in CUANTOS):
        return None
    return CUANTOS[decenas] + CUANTOS.get(sueltos, 0)

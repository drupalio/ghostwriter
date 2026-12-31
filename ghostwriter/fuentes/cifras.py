"""Los datos de un texto: sus cifras, escritas como se escriban («1.200», «1 200», «31 %»)."""

from __future__ import annotations

import re
from typing import NamedTuple

CIFRA = re.compile(r"(?<![\w.,])(?<![^\W\d_]-)\d+(?:[.,\u00a0\u202f ]\d{3})*(?:[.,]\d+)?(?![\w])")
UNIDAD = re.compile(
    r"\s*(?:%|‰|€|\$|°|por\s+ciento|por\s+mil\b|mil(?:es)?\b|millon|billon|millón|billón|euros?\b|dólar|pesos?\b|[kcm]?m[²³23]?\b"
    r"|km|kg|hect|(?:kiló|centí|milí)?metros?\b|kilos?\b|litros?\b|toneladas?\b|minutos?\b|horas?\b|semanas?\b|años?\b|meses\b|días?\b|veces\b|personas?\b|habitantes?\b)",
    re.IGNORECASE,
)
MES = re.compile(
    r"\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|sep?tiembre|octubre|noviembre|diciembre)\b",
    re.IGNORECASE,
)
PEQUENO = 10  # hasta aquí, una cifra suelta suele contar cosas del propio texto («las 3 razones»)


class Cifra(NamedTuple):
    escrita: str  # con su «%», si lo lleva
    valores: frozenset  # lo que puede valer: «1.200» es mil doscientos o, en otros países, uno con dos
    desde: int
    hasta: int
    es_fecha: bool  # un año, o el día de un mes
    es_dato: bool  # pide una fuente


def en(texto):
    """Las cifras de un texto, en orden."""
    return [_cifra(texto, m) for m in CIFRA.finditer(texto)]


def _cifra(texto, m):
    unidad = UNIDAD.match(texto, m.end())
    valores = _valores(m[0])
    fecha = bool(re.fullmatch(r"1[5-9]\d\d|20\d\d", m[0])) and not unidad or bool(MES.match(texto, m.end()))
    porciento = re.match(r"\s*%", texto[m.end() :])
    dato = not fecha and (bool(unidad) or max(valores) > PEQUENO or not m[0].isdigit())
    return Cifra(m[0] + (" %" if porciento else ""), valores, m.start(), m.end(), fecha, dato)


def _valores(escrita):
    junta = re.sub(r"[\u00a0\u202f ]", "", escrita)
    salida = set()
    for de_miles, de_decimales in ((".", ","), (",", ".")):
        numero = junta.replace(de_miles, "").replace(de_decimales, ".")
        if numero.count(".") <= 1 and _bien_separada(junta, de_miles):
            salida.add(float(numero))
    return frozenset(salida or {float(re.sub(r"\D", "", junta))})


def _bien_separada(junta, de_miles):
    """«31.5» no puede ser 315: detrás de un separador de miles van tres cifras."""
    entera = re.split(r"[.,]", junta) if de_miles in junta else []
    return all(len(grupo) == 3 for grupo in entera[1:-1]) and (
        de_miles not in junta or len(entera[-1]) == 3 or junta.rfind(de_miles) < max(junta.rfind(c) for c in ".,")
    )


def valores_de(texto):
    """Todo lo que valen las cifras de un texto."""
    return frozenset().union(*(cifra.valores for cifra in en(texto)))

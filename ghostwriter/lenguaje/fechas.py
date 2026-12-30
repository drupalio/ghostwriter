"""Fechas, periodos y duraciones, como se escriben en un .ghost."""

from __future__ import annotations

import calendar
import re
from datetime import date, timedelta

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost

DIA = 24 * 60  # en minutos
MINUTOS = {"d": DIA, "h": 60, "m": 1}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def leer_fecha(texto):
    """'2001', '2001-07' o '2001-07-15' -> primer y último día posibles."""
    if not re.fullmatch(r"\d{4}(-\d{2}){0,2}", texto):
        raise ErrorGhost(f"fecha no válida: {texto} (usa AAAA, AAAA-MM o AAAA-MM-DD)")
    numeros = [int(parte) for parte in texto.split("-")]
    try:
        if len(numeros) == 1:
            return date(*numeros, 1, 1), date(*numeros, 12, 31)
        if len(numeros) == 2:
            return date(*numeros, 1), _fin_de_mes(*numeros)
        return date(*numeros), date(*numeros)
    except ValueError:
        raise ErrorGhost(f"esa fecha no existe: {texto}") from None


def en_palabras(texto):
    """«1951-11-14» -> «14 de noviembre de 1951»; «1951-11» -> «noviembre de 1951»."""
    anio, *resto = texto.split("-")
    mes_y_dia = [str(int(resto[1]))] if len(resto) == 2 else []
    return " de ".join([*mes_y_dia, *(MESES[int(mes) - 1] for mes in resto[:1]), anio])


def _fin_de_mes(anio, mes):
    return date(anio, mes, calendar.monthrange(anio, mes)[1])


def _mes(dia, mas):
    """(año, mes) de `mas` meses después."""
    meses = dia.year * 12 + dia.month - 1 + mas
    return meses // 12, meses % 12 + 1


def leer_periodo(args):
    """Una fecha que puede ser aproximada o abierta -> (primer día, último día):
    «2001-07», «hacia 1990» (1988–1992; «hacia 1990-05» es de abril a junio; «hacia 1990-05-12», tres días antes o
    después), «antes de 1990», «después de 1990», «entre 1988 y 1990»."""
    palabras = [sintaxis.llano(arg) for arg in args]
    try:
        if len(args) == 1:
            return leer_fecha(args[0])
        if len(args) == 2 and palabras[0] == "hacia":
            return _hacia(args[1])
        if len(args) == 3 and palabras[:2] == ["antes", "de"]:
            return date.min, leer_fecha(args[2])[0] - timedelta(1)
        if len(args) == 3 and palabras[:2] == ["despues", "de"]:
            return leer_fecha(args[2])[1] + timedelta(1), date.max
        if len(args) == 4 and palabras[0] == "entre" and palabras[2] == "y":
            desde, hasta = leer_fecha(args[1])[0], leer_fecha(args[3])[1]
            if desde > hasta:
                raise ErrorGhost(f"«entre {args[1]} y {args[3]}»: la primera fecha tiene que ir antes")
            return desde, hasta
    except (OverflowError, ValueError):
        raise ErrorGhost(f"esa fecha se sale del calendario: {' '.join(args)}") from None
    raise ErrorGhost(
        f"fecha no válida: {' '.join(args)} (usa AAAA, AAAA-MM o AAAA-MM-DD, «hacia AAAA», "
        "«antes de AAAA», «después de AAAA» o «entre AAAA y AAAA»)"
    )


def _hacia(fecha):
    """Dos años arriba o abajo; si se dice el mes, un mes; si se dice el día, tres días."""
    desde, hasta = leer_fecha(fecha)
    partes = fecha.count("-")
    if partes == 0:
        return date(max(1, desde.year - 2), 1, 1), date(min(9999, hasta.year + 2), 12, 31)
    if partes == 1:
        return date(*_mes(desde, -1), 1), _fin_de_mes(*_mes(hasta, 1))
    return desde - timedelta(3), hasta + timedelta(3)


def tomar_periodo(args):
    """Separa una fecha (aproximada o no) del principio de unas palabras: (palabras de la fecha, resto)."""
    largo = {"hacia": 2, "antes": 3, "despues": 3, "entre": 4}.get(sintaxis.llano(args[0]) if args else "", 1)
    return args[:largo], args[largo:]


def leer_duracion(texto):
    if not re.fullmatch(r"(\d+d)?(\d+h)?(\d+m)?", texto) or not texto:
        raise ErrorGhost(f"duración no válida: {texto} (ejemplos: 45m, 2h, 1d12h)")
    return sum(int(cuantos) * MINUTOS[unidad] for cuantos, unidad in re.findall(r"(\d+)([dhm])", texto))


def formato_duracion(minutos):
    partes = [(minutos // DIA, "d"), (minutos % DIA // 60, "h"), (minutos % 60, "m")]
    return " ".join(f"{cuantos}{unidad}" for cuantos, unidad in partes if cuantos) or "0m"


def dentro_de(dia, meses):
    """El mismo día, unos meses después; si ese mes es más corto, el último."""
    anio, mes = _mes(dia, meses)
    return date(anio, mes, min(dia.day, _fin_de_mes(anio, mes).day))


def hace_anios(dia, anios):
    if dia.year - anios < 1:
        return date.min
    try:
        return dia.replace(year=dia.year - anios)
    except ValueError:  # 29 de febrero
        return dia.replace(year=dia.year - anios, day=28)

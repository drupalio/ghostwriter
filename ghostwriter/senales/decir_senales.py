"""Las señales entre libros, dichas en español."""

from __future__ import annotations

import re
from itertools import zip_longest
from typing import NamedTuple

from ghostwriter.lenguaje import sintaxis

MESES = ("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre").split()


def decir(clave, antes, ahora, historia, vinculo=None):
    """Lo que cambió, en una frase para quien escribe el libro que lo usa. La clave dice de qué se trata:
    «vida|Refugio». `vinculo(quien, hacia, valores)` dice lo que siente uno por otro."""
    tipo, *de = clave.split("|")
    if tipo not in FRASES:
        return clave
    return FRASES[tipo](_Cambio(de, *_primera_diferencia(antes or [], ahora or []), historia, vinculo or _escueto))


class _Cambio(NamedTuple):
    de: list  # de quién o de qué, según la clave
    antes: object  # None: antes no se decía nada
    ahora: object
    historia: object
    vinculo: object


def _primera_diferencia(antes, ahora):
    """Las listas guardan cómo estaba algo cada vez que el libro lo usa: lo que se cuenta es la primera que cambia. Si
    una lista se acaba antes, vale lo último que decía."""
    ultimo_antes, ultimo_ahora = (lista[-1] if lista else None for lista in (antes, ahora))
    for era, es in zip_longest(antes, ahora):
        if era != es:
            return ultimo_antes if era is None else era, ultimo_ahora if es is None else es
    return None, None


# Las fechas


def fecha(texto):
    """«1902-09-14 16:00» → «el 14 de septiembre de 1902». Lo que no es una fecha suelta se queda como está."""
    m = re.fullmatch(r"(\d{4})(?:-(\d\d))?(?:-(\d\d))?(?: \d\d:\d\d)?", texto or "")
    if not m:
        return texto or ""
    anio, mes, dia = m.groups()
    if dia:
        return f"el {int(dia)} de {MESES[int(mes) - 1]} de {anio}"
    return f"en {MESES[int(mes) - 1]} de {anio}" if mes else f"en {anio}"


def _periodo(entre):
    desde, hasta = entre
    if desde == hasta:
        return fecha(desde)
    if desde[:7] == hasta[:7]:
        return fecha(desde[:7])
    return f"en {desde[:4]}" if desde[:4] == hasta[:4] else f"entre {desde[:4]} y {hasta[:4]}"


# Una función por cada cosa que puede cambiar


def _vida(cambio):
    quien = cambio.de[0]
    if cambio.ahora == "vive":
        return f"{quien} sigue con vida al llegar a este libro; antes ya había muerto"
    muere = fecha((cambio.ahora or "").partition("|")[2])
    if cambio.antes in (None, "vive"):
        return f"{quien} ya ha muerto al llegar a este libro" + (f": muere {muere}" if muere else "")
    moria = fecha(cambio.antes.partition("|")[2])
    return f"La muerte de {quien} cambia de fecha: antes, {moria or 'sin fecha'}; ahora, {muere or 'sin fecha'}"


def _heridas(cambio):
    if cambio.ahora:
        return f"{cambio.de[0]} llega con: {', '.join(cambio.ahora)}"
    return f"{cambio.de[0]} ya no llega con: {', '.join(cambio.antes or [])}"


def _objeto(cambio):
    return f"«{cambio.de[0]}»: antes lo llevaba {_gente(cambio.antes)}; ahora, {_gente(cambio.ahora)}"


def _gente(nombres):
    """El lector, que se apunta como un nombre vacío, va al final."""
    nombres = sorted(nombres or [], key=lambda nombre: nombre == "")
    return sintaxis.con_y([nombre or "el lector" for nombre in nombres]) or "nadie"


def _saber(cambio):
    antes, ahora = set(cambio.antes or []), set(cambio.ahora or [])
    partes = [
        f"{_gente(quienes)} {ya} {'sabe' if len(quienes) == 1 else 'saben'}"
        for quienes, ya in ((sorted(antes - ahora), "ya no"), (sorted(ahora - antes), "ya"))
        if quienes
    ]
    return _mayuscula(f"{' y '.join(partes)} que «{cambio.historia.secretos.get(cambio.de[0], cambio.de[0])}»")


def _mayuscula(texto):
    return texto[:1].upper() + texto[1:]


def _secreto(cambio):
    if cambio.ahora:
        return f"El secreto «{cambio.de[0]}» es otro: antes, «{cambio.antes}»; ahora, «{cambio.ahora}»"
    return f"El secreto «{cambio.de[0]}» ya no existe: era «{cambio.antes}»"


def _hilo(cambio):
    pregunta = cambio.historia.hilos.get(cambio.de[0], cambio.de[0])
    return f"La pregunta «{pregunta}» {'llega' if cambio.ahora else 'ya no llega'} abierta a este libro"


def _pregunta(cambio):
    return f"La pregunta «{cambio.de[0]}» es otra: antes, «{cambio.antes}»; ahora, «{cambio.ahora}»"


def _nace(cambio):
    if not cambio.ahora:
        return f"Ya no se dice cuándo nace {cambio.de[0]}"
    antes = f"; antes, {_periodo(cambio.antes)}" if cambio.antes else ""
    return f"{cambio.de[0]} nace ahora {_periodo(cambio.ahora)}{antes}"


def _relacion(cambio):
    uno, otro = cambio.de
    if not cambio.ahora:
        return f"{uno} ya no es {cambio.antes} {otro}"
    return f"{uno} es ahora {cambio.ahora} {otro}" + (f"; antes, {cambio.antes}" if cambio.antes else "")


def _vinculo(cambio):
    quien, hacia = cambio.de
    if not cambio.ahora:
        return f"Ya no se dice lo que {quien} siente por {hacia}"
    return "Cambia lo que siente: " + cambio.vinculo(quien, hacia, cambio.ahora)


def _escueto(quien, hacia, valores):
    return f"{quien} hacia {hacia}: " + ", ".join(f"{que} {cuanto}" for que, cuanto in valores.items())


def _dato(cambio):
    quien, que = cambio.de
    return f"{_mayuscula(que)} de {quien}: antes, {cambio.antes or 'sin decir'}; ahora, {cambio.ahora or 'sin decir'}"


FRASES = {
    "vida": _vida,
    "heridas": _heridas,
    "objeto": _objeto,
    "saber": _saber,
    "secreto": _secreto,
    "hilo": _hilo,
    "pregunta": _pregunta,
    "nace": _nace,
    "relacion": _relacion,
    "vinculo": _vinculo,
    "dato": _dato,
}

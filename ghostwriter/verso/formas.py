"""Las formas de un poema: cuántos versos, cuánto mide cada uno y con cuál rima.

Todas se escriben igual, y así puede escribir la suya quien quiera: «11A 11B 11B 11A» es un cuarteto. Cada verso es su
número de sílabas y la letra de su rima; «-» es un verso suelto y «*», uno que rima con algún otro «*». Las estrofas se
separan con «/».
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from itertools import cycle

from ghostwriter.verso.medida import ajustar, medir
from ghostwriter.verso.rima import ASONANTE, CONSONANTE, riman

SUELTO, LIBRE = "-", "*"
PIEZA = re.compile(r"(\d{1,2})([A-Za-zÑñ*-])$")
MEDIDAS = range(2, 21)
LETRAS = "abcdefghijklmnñopqrstuvwxyz"
MEDIDA, RIMA, FORMA = "medida", "rima", "forma"  # de qué se queja cada Fallo


@dataclass(frozen=True)
class Forma:
    clave: str
    nombre: str
    estrofas: tuple  # ((11, "a"), (11, "b"), …) por estrofa; la letra, siempre en minúscula
    rima: str = CONSONANTE
    # Cómo se alarga: «» no se puede; «estrofa», otra igual con rimas nuevas; «tirada», sigue con las mismas rimas;
    # «cadena», como los tercetos: la rima de en medio pasa a la estrofa siguiente
    sigue: str = ""
    dice: str = ""  # en una línea, para quien la elige
    propone: tuple = ()  # para escribirla, qué poner donde la forma deja elegir (los tercetos de un soneto)

    una_basta: bool = False  # se puede repetir, pero lo normal es una sola estrofa: un haiku, una décima

    @property
    def patron(self):
        return escribir(self.estrofas)


@dataclass(frozen=True)
class Pide:
    """Lo que la forma pide a un verso."""

    silabas: int
    rima: str  # una letra, SUELTO o LIBRE; en estrofas que se repiten, con su número: «a2»


@dataclass
class Fallo:
    clase: str  # MEDIDA, RIMA o FORMA
    motivo: str
    verso: int | None = None  # cuál, contando desde 0; None si es de todo el poema


@dataclass
class Repaso:
    """Un poema mirado con su forma."""

    pide: list  # un Pide por verso; se acaba antes si sobran versos
    fallos: list = field(default_factory=list)
    licencias: dict = field(default_factory=dict)  # verso -> lo que hay que hacer al decirlo para que mida


def leer(patron):
    """«11A 11B / 7a 7b» -> sus estrofas. ValueError si no se entiende."""
    estrofas = []
    for trozo in patron.split("/"):
        versos = []
        for pieza in trozo.split():
            m = PIEZA.match(pieza)
            if not m or int(m[1]) not in MEDIDAS:
                raise ValueError(f"«{pieza}» no es un verso: pon sus sílabas y la letra de su rima, como 11A, 8b o 7-")
            versos.append((int(m[1]), m[2].lower()))
        if versos:
            estrofas.append(tuple(versos))
    if not estrofas:
        raise ValueError("una forma necesita algún verso, como 11A 11B 11A")
    return tuple(estrofas)


def escribir(estrofas):
    """Al revés, con la costumbre de siempre: mayúscula en los versos de más de ocho sílabas."""
    return " / ".join(" ".join(f"{n}{letra.upper() if n > 8 else letra}" for n, letra in una) for una in estrofas)


def _forma(clave, nombre, patron, dice, rima=CONSONANTE, sigue="", propone="", una_basta=False):
    return Forma(clave, nombre, leer(patron), rima, sigue, dice, leer(propone) if propone else (), una_basta)


_CUARTETOS = "11A 11B 11B 11A / 11A 11B 11B 11A"
FORMAS = {
    forma.clave: forma
    for forma in (
        _forma(
            "soneto",
            "Soneto",
            f"{_CUARTETOS} / 11* 11* 11* / 11* 11* 11*",
            "14 versos de once: dos cuartetos y dos tercetos",
            propone=f"{_CUARTETOS} / 11C 11D 11C / 11D 11C 11D",
        ),
        _forma(
            "décima",
            "Décima",
            "8a 8b 8b 8a 8a 8c 8c 8d 8d 8c",
            "10 versos de ocho, abbaaccddc",
            sigue="estrofa",
            una_basta=True,
        ),
        _forma(
            "romance",
            "Romance",
            "8- 8a",
            "Versos de ocho; los pares riman en asonante",
            ASONANTE,
            "tirada",
            "8- 8a 8- 8a",
        ),
        _forma("redondilla", "Redondilla", "8a 8b 8b 8a", "4 versos de ocho, abba", sigue="estrofa"),
        _forma("cuarteta", "Cuarteta", "8a 8b 8a 8b", "4 versos de ocho, abab", sigue="estrofa"),
        _forma("copla", "Copla", "8- 8a 8- 8a", "4 versos de ocho; riman el 2 y el 4", ASONANTE, "estrofa"),
        _forma("cuarteto", "Cuarteto", "11A 11B 11B 11A", "4 versos de once, ABBA", sigue="estrofa"),
        _forma("serventesio", "Serventesio", "11A 11B 11A 11B", "4 versos de once, ABAB", sigue="estrofa"),
        _forma("tercetos", "Tercetos encadenados", "11A 11B 11A", "De once: ABA BCB CDC…", sigue="cadena"),
        _forma("lira", "Lira", "7a 11B 7a 7b 11B", "5 versos de siete y once, aBabB", sigue="estrofa"),
        _forma("octava", "Octava real", "11A 11B 11A 11B 11A 11B 11C 11C", "8 versos de once", sigue="estrofa"),
        _forma("alejandrinos", "Alejandrinos", "14A 14B 14A 14B", "4 versos de catorce (7 + 7)", sigue="estrofa"),
        _forma("seguidilla", "Seguidilla", "7- 5a 7- 5a", "4 versos, 7-5-7-5", ASONANTE, "estrofa"),
        _forma("haiku", "Haiku", "5- 7- 5-", "3 versos, 5-7-5, sin rima", sigue="estrofa", una_basta=True),
        _forma(
            "blancos", "Endecasílabos blancos", "11-", "Versos de once, sin rima", sigue="tirada", propone="11- " * 8
        ),
    )
}


# Lo que pide a cada verso


def de_sobra(forma, cuantos):
    """Lo que la forma pide a cada verso de un poema de `cuantos`: [[Pide, …] por estrofa]."""
    estrofas = [[Pide(n, letra) for n, letra in una] for una in forma.estrofas]
    if not forma.sigue:
        return estrofas
    if forma.sigue == "cadena":
        return _cadena(forma, cuantos)
    if forma.sigue == "tirada":
        base = cycle([pide for una in estrofas for pide in una])
        return [[next(base) for _ in range(max(cuantos, sum(map(len, estrofas))))]]
    rimas = sorted({pide.rima for una in estrofas for pide in una} - {SUELTO, LIBRE})
    salida, van = [], 0
    while not salida or van < cuantos:
        vuelta = len(salida) // len(estrofas)
        for una in estrofas:
            salida.append([_en_la_vuelta(pide, vuelta, rimas) for pide in una])
            van += len(una)
    return salida


def _en_la_vuelta(pide, vuelta, rimas):
    """Cada estrofa trae rimas nuevas: abba, cddc, effe… `rimas`: las letras distintas de la estrofa."""
    if pide.rima not in rimas:
        return pide
    return Pide(pide.silabas, _letra(rimas.index(pide.rima) + vuelta * len(rimas)))


def _letra(n):
    return LETRAS[n % len(LETRAS)] + (str(n // len(LETRAS) + 1) if n >= len(LETRAS) else "")


def _cadena(forma, cuantos):
    """ABA BCB CDC… y, al final, un verso más que cierra la rima que quedaba."""
    mide, tercetos = forma.estrofas[0][0][0], max(1, (cuantos - 1) // 3)
    salida = [[Pide(mide, _letra(n)), Pide(mide, _letra(n + 1)), Pide(mide, _letra(n))] for n in range(tercetos)]
    if cuantos % 3 == 1 and cuantos > 3:
        salida[-1].append(Pide(mide, _letra(tercetos)))
    return salida


def para_escribir(forma, versos=None):
    """Lo mismo, para un poema nuevo: sin huecos por decidir. `versos`: cuántos, más o menos, si se puede alargar."""
    base = Forma(forma.clave, forma.nombre, forma.propone or forma.estrofas, forma.rima, forma.sigue)
    cuantos = sum(map(len, base.estrofas))
    if versos and base.sigue:
        cuantos = max(cuantos, versos)
        if base.sigue == "cadena":
            cuantos = 3 * max(2, round((cuantos - 1) / 3)) + 1
        elif base.sigue == "estrofa":
            cuantos -= cuantos % sum(map(len, base.estrofas))
    return de_sobra(base, cuantos)


# Mirar un poema con su forma


def repasar(versos, forma):
    """El Repaso de un poema (una lista de textos, un verso cada uno)."""
    pide = [uno for estrofa in de_sobra(forma, len(versos)) for uno in estrofa]
    repaso = Repaso(pide)
    if len(versos) != len(pide):
        repaso.fallos.append(Fallo(FORMA, _cuantos(forma, len(versos), len(pide))))
    for n, (texto, uno) in enumerate(zip(versos, pide)):
        verso, licencia = ajustar(texto, uno.silabas)
        if licencia is None:
            repaso.fallos.append(Fallo(MEDIDA, _mide(verso, uno.silabas), n))
        elif licencia:
            repaso.licencias[n] = licencia
    repaso.fallos += _rimas(versos, pide, forma)
    return repaso


def _cuantos(forma, hay, van):
    if hay > van:
        cual = f"Un {forma.nombre.lower()}" if forma.clave in FORMAS else f"La forma «{forma.nombre}»"
        return f"{cual} tiene {van} versos y aquí hay {hay}"
    falta = van - hay
    para = "acabar la estrofa" if forma.sigue else f"los {van} de su forma"
    return f"Le {'falta' if falta == 1 else 'faltan'} {falta} verso{'s' * (falta > 1)} para {para}"


def _mide(verso, va):
    sobra = verso.silabas - va
    cuantas = f"{abs(sobra)} sílaba{'s' * (abs(sobra) > 1)}"
    return (
        f"Mide {verso.silabas} y va de {va}: le {'sobra' if sobra > 0 else 'falta'}{'n' * (abs(sobra) > 1)} {cuantas}"
    )


def _rimas(versos, pide, forma):
    """Cada verso, con el primero de su letra. Los que la forma deja elegir, con alguno de los suyos."""
    finales = [medir(texto).ultima for texto in versos[: len(pide)]]
    primeros, repetidas = {}, Counter()
    for n, final in enumerate(finales):
        letra = pide[n].rima
        if letra == SUELTO:
            continue
        if letra == LIBRE:
            suyos = [k for k, otro in enumerate(finales) if pide[k].rima == LIBRE and k != n]
            if suyos and len(finales) == len(pide) and not any(_vale(final, finales[k], forma.rima) for k in suyos):
                yield Fallo(RIMA, f"«{final}» no rima con ningún otro verso de los tercetos", n)
            continue
        if letra not in primeros:
            primeros[letra] = n
            continue
        otra = finales[primeros[letra]]
        if final.lower() == otra.lower():
            repetidas[final] += 1
            yield Fallo(RIMA, f"«{final}» rima consigo misma (verso {primeros[letra] + 1}): busca otra palabra", n)
        elif not _vale(final, otra, forma.rima):
            yield Fallo(RIMA, _no_rima(final, otra, primeros[letra] + 1, forma.rima), n)


def _vale(una, otra, rima):
    como = riman(una, otra)
    return como == CONSONANTE or como == ASONANTE == rima


def _no_rima(una, otra, verso, rima):
    if rima == CONSONANTE and riman(una, otra) == ASONANTE:
        return f"«{una}» solo rima en asonante con «{otra}» (verso {verso}), y aquí va la consonante"
    return f"«{una}» no rima con «{otra}» (verso {verso})"


# Reconocer la forma de un poema


def esquema(versos):
    """La letra de cada verso según lo que rima de verdad: (["a", "b", …], CONSONANTE o ASONANTE)."""
    finales = [medir(texto).ultima for texto in versos]
    letras, sueltos = _letras(finales, CONSONANTE)
    if sueltos * 2 > len(finales):  # con la consonante casi nada rima: se mira la asonante
        otras, quedan = _letras(finales, ASONANTE)
        if quedan < sueltos:
            return otras, ASONANTE
    return letras, CONSONANTE


def _letras(finales, rima):
    grupos = []
    for n, final in enumerate(finales):
        grupo = next((g for g in grupos if _vale(final, finales[g[0]], rima) or final == finales[g[0]]), None)
        if grupo is None:
            grupos.append([n])
        else:
            grupo.append(n)
    letras, van = [SUELTO] * len(finales), 0
    for grupo in grupos:
        if len(grupo) > 1:
            for n in grupo:
                letras[n] = LETRAS[van % len(LETRAS)]
            van += 1
    return letras, letras.count(SUELTO)


def reconocer(versos):
    """La forma que cumple un poema sin que nadie la haya dicho, o None."""
    if len(versos) < 3:
        return None
    return next((forma for forma in FORMAS.values() if not repasar(versos, forma).fallos), None)

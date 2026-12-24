"""Cuánto mide un verso: sus sílabas al decirlo, dónde caen los acentos y qué licencias admite.

Se cuenta como siempre se ha contado en español: las vocales de dos palabras seguidas se unen (sinalefa) y el final se
iguala, una sílaba más si acaba en aguda y una menos si acaba en esdrújula.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from functools import lru_cache

from ghostwriter.verso import silabas as palabras
from ghostwriter.verso.silabas import DEBILES, FUERTES, PALABRA, SIN_TILDE, VOCALES

ABIERTA = {"a": 3, "e": 2, "o": 2}  # las demás (i, u, y), 1
UNION = "‿"
DE_DOS_MITADES = {12: 6, 14: 7, 16: 8}  # versos largos: dos hemistiquios, cada uno con su final
FINALES = {0: "aguda", 1: "llana"}


@dataclass(frozen=True)
class Verso:
    texto: str
    silabas: int
    golpes: tuple  # cada sílaba tal como se dice: ("so", "bra‿el")
    acentos: tuple  # en qué sílabas suena fuerte, contando desde 1
    final: str  # aguda, llana o esdrújula
    ultima: str  # la palabra con la que rima
    abre: tuple = ()  # lo que se podría decir separado, de más a menos natural: («la | hora», …)
    cierra: tuple = ()  # lo que se podría decir junto: («poe-ta», …)
    corte: int | None = None  # en un verso de dos mitades, cuántas palabras tiene la primera


@dataclass
class _Golpe:
    texto: str
    vocales: str
    tonico: bool = False


@lru_cache(maxsize=20_000)
def medir(texto):
    """El Verso, dicho con naturalidad. None si no tiene palabras."""
    dichas = PALABRA.findall(texto)
    if not dichas:
        return None
    golpes, abre = [], []
    for n, palabra in enumerate(dichas):
        _anadir(golpes, abre, palabra, dichas[n - 1] if n else "")
    ultima = dichas[-1]
    detras = len(palabras.silabas(ultima)) - 1 - palabras.tonica(ultima)  # sílabas tras el último acento
    fuerte = len(golpes) - detras
    golpes[fuerte - 1].tonico = True  # aunque sea átona: al final del verso, suena
    return Verso(
        texto,
        fuerte + 1,
        tuple(golpe.texto for golpe in golpes),
        tuple(n for n, golpe in enumerate(golpes, 1) if golpe.tonico),
        FINALES.get(detras, "esdrújula"),
        ultima,
        (*sorted(abre, key=lambda union: not union[1]), *((d, False) for d in _dieresis(dichas))),
        tuple(_sineresis(dichas)),
    )


def _anadir(golpes, abre, palabra, anterior):
    partes, fuertes = palabras.silabas(palabra), palabras.acentos(palabra)
    for k, parte in enumerate(partes):
        vocales, tonico = _sus_vocales(palabra, k), k in fuertes
        if k == 0 and golpes and _se_unen(anterior, palabra, golpes[-1].vocales, vocales):
            golpe = golpes[-1]
            golpe.texto += UNION + parte
            golpe.vocales += vocales
            golpe.tonico = golpe.tonico or tonico
            abre.append((f"{anterior} | {palabra}", tonico))
        else:
            golpes.append(_Golpe(parte, vocales, tonico))


def _sus_vocales(palabra, k):
    parte = palabras.silabas(palabra)[k].lower()
    muda = parte.lstrip("bcdfgjklmnñpqrstvwxz").startswith("u") and parte[:2] in ("qu", "gu") and parte[2:3] in "eiéí"
    letras = [letra for letra in parte if letra in VOCALES or letra == "y"]
    if parte[:1] == "y" and len(parte) > 1:  # «yo»: ahí es consonante
        letras = letras[1:]
    return "".join(letras[1:] if muda and parte[2:3] else letras).translate(SIN_TILDE)


def _se_unen(anterior, palabra, antes, vocales):
    """¿Hay sinalefa? Las vocales tienen que abrirse y luego cerrarse: en «sal y agua» la «y» va con lo que sigue."""
    a, b = anterior[-1:].lower(), palabra.lower()
    if a not in VOCALES and anterior.lower() != "y" or not vocales:
        return False
    b = b[1:] if b[0] == "h" else b
    if b[:1] not in VOCALES and b != "y":
        return False
    if len(b) > 1 and b[0] in DEBILES and b[1] in FUERTES:  # «la hierba», «la huerta»: suena a consonante
        return False
    abertura = [ABIERTA.get(vocal, 1) for vocal in antes + vocales]
    cima = abertura.index(max(abertura))
    return abertura == sorted(abertura[: cima + 1]) + sorted(abertura[cima + 1 :], reverse=True)


NUNCA_SE_ABREN = ("ie", "ue")  # «tierra», «puerta»: vienen de una sola vocal, y separadas suenan mal
SI_SE_ABREN = re.compile(r"cruel|fiel|quiet|\bpie")  # salvo estas, que siempre se han abierto


def _dieresis(dichas):
    """Palabras que un poeta puede alargar: «su-a-ve», «vi-a-je», «ru-i-do»."""
    for palabra in dichas:
        for k, parte in enumerate(palabras.silabas(palabra)):
            vocales = [letra for letra in _sus_vocales(palabra, k)]
            if (
                len(vocales) < 2
                or vocales[0] + vocales[1] in NUNCA_SE_ABREN
                and not SI_SE_ABREN.search(palabra.lower())
            ):
                continue
            if vocales[0] in "iu" and k == palabras.tonica(palabra):
                corte = parte.lower().translate(SIN_TILDE).rindex(vocales[0] + vocales[1]) + 1
                yield f"{parte[:corte]} | {parte[corte:]}, en «{palabra}»"


def _sineresis(dichas):
    """Palabras que un poeta puede acortar: «poe-ta», «ao-ra», «lí-nea»."""
    for palabra in dichas:
        partes = palabras.silabas(palabra)
        for una, otra in zip(partes, partes[1:]):
            juntas = una[-1:].lower() + otra.lower().lstrip("h")[:1]
            if len(juntas) == 2 and set(juntas) <= FUERTES and not set(juntas) <= set("áéó"):
                yield f"{una}{otra}, en «{palabra}»"
                break


def ajustar(texto, silabas):
    """(el Verso dicho de forma que mida eso, la licencia que hace falta). Sin licencia, "". Si no llega, el Verso como
    es y None."""
    if silabas in DE_DOS_MITADES and (partido := _en_mitades(texto, DE_DOS_MITADES[silabas])):
        return partido
    verso = medir(texto)
    if verso.silabas == silabas:
        return verso, ""
    if verso.silabas == silabas - 1 and verso.abre:
        return verso, f"si se dice separado «{verso.abre[0][0]}»"
    if verso.silabas == silabas + 1 and verso.cierra:
        return verso, f"si se dice junto «{verso.cierra[0]}»"
    return verso, None


def _en_mitades(texto, mitad):
    """Un verso largo dicho en dos mitades iguales, cada una con su final y sin sinalefa entre ellas; None si no se deja."""
    salida = None
    sueltas = list(PALABRA.finditer(texto))
    for corte in range(1, len(sueltas)):
        donde = sueltas[corte].start()
        (una, licencia), (otra, suya) = ajustar(texto[:donde], mitad), ajustar(texto[donde:], mitad)
        if licencia is None or suya is None or not palabras.acentos(una.ultima):  # no se corta detrás de un «de»
            continue
        if salida is None or not (licencia or suya):
            salida = _unir(texto, una, otra, mitad, corte), licencia or suya
        if not (licencia or suya):
            break
    return salida


def _unir(texto, una, otra, mitad, corte):
    return replace(
        otra,
        texto=texto,
        silabas=2 * mitad,
        golpes=una.golpes + otra.golpes,
        acentos=una.acentos + tuple(mitad + n for n in otra.acentos),
        corte=corte,
    )


# Cómo suena un endecasílabo, por sus acentos
RITMOS = (
    ("heroico", {2, 6}),
    ("melódico", {3, 6}),
    ("enfático", {1, 6}),
    ("sáfico", {4, 8}),
    ("sáfico", {4, 6}),
    ("dactílico", {4, 7}),
    ("de un solo acento", {6}),
)


def ritmo(verso):
    """Cómo se llama el ritmo de un verso de once; None si le falta el acento que lo sostiene o no es de once."""
    if verso.silabas != 11:
        return None
    return next((nombre for nombre, pide in RITMOS if pide <= set(verso.acentos)), None)

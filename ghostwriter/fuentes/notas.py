"""Las notas: frases copiadas de un documento, con su nombre."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import sintaxis

EN_MINUSCULA = frozenset(
    "el la los las un una unos unas en se no con por para si cada desde ninguna ningún ambas".split()
)

_DICE = (  # solo lo que hace alguien: «cree», y no «crece»; «sostiene», y no «sostenible»
    r"(?:(?:señal|afirm|asegur|explic|consider|opin|denunci|recomiend|recomend)(?:an?|ó|aron|aban?)"
    r"|(?:añad|sostien|adviert|advirt|cre|expon|insist|defiend|defend|dic|dec|conclu)(?:en?|y?en?|ió|yó|[iy]eron|ían?)"
    r"|(?:sostuv|expus)(?:o|ieron)|dij(?:o|eron))"
)
DICE_QUE = re.compile(rf"\b{_DICE}\s+que\b", re.I)
_SEGUN = r"\b(?:según|de acuerdo con|a juicio de|en palabras de|en opinión de)\b"
LO_ATRIBUYE = re.compile(rf"{_SEGUN}|\b{_DICE}\b", re.I)  # «según el acta», «el técnico explica»
A_UN_DOCUMENTO = re.compile(  # «los autores consideran», «según el estudio»
    r"\b(?:autor(?:es|as?)?|expert[oa]s?|investigador(?:es|as?)?|estudios?|informes?|investigaci(?:ón|ones)|actas?)\b",
    re.I,
)
VACIAS = set("a al con de del el en es la las lo los más no para por que se su sus the un una y".split())


def limpia(texto):
    """Una frase del documento, lista para escribirla entre comillas en el .ghost y para citarla en el texto."""
    return sintaxis.limpio(texto).replace("]]", "] ]")


def solo_lo_dice_alguien(texto):
    """«Señala que se pierde más agua»: el documento cuenta lo que dijo una persona, no que sea verdad."""
    return bool(DICE_QUE.search(texto))


def se_lo_atribuye_a_un_documento(frase):
    """«Los autores consideran que ahorra»: si no se cita, nadie sabe si lo han dicho."""
    return bool(LO_ATRIBUYE.search(frase) and A_UN_DOCUMENTO.search(frase))


def con_quien_lo_dice(frase, fuentes):
    """«El trasvase no reduce…» -> «Según «Acta del pleno», el trasvase no reduce…». Si ya lo dice, se queda como está."""
    if LO_ATRIBUYE.search(frase):
        return frase
    dicho = frase.lstrip()
    primera = dicho.split(" ", 1)[0]
    if primera.lower() in EN_MINUSCULA:
        dicho = dicho[0].lower() + dicho[1:]
    de_quien = sintaxis.con_y(f"«{fuente}»" for fuente in dict.fromkeys(fuentes))
    return f"{frase[: len(frase) - len(frase.lstrip())]}Según {de_quien}, {dicho}"


def nombre(fuente, notas):
    """El de la siguiente nota de esa fuente: plan-1, plan-2…"""
    return next(libre for n in range(1, len(notas) + 2) if (libre := f"{fuente}-{n}") not in notas)


def clave(texto, usadas, si_no="fuente"):
    """«Plan del agua 2019» → plan-agua: corta y que se reconozca."""
    palabras = [palabra for palabra in re.findall(r"[^\W_]+", texto.lower()) if palabra not in VACIAS]
    base = "-".join(palabras[:2]) or si_no
    finales = ("", *"bcdefghijklmnopqrstuvwxyz", *map(str, range(2, len(usadas) + 3)))
    return next(libre for final in finales if (libre := base + final) not in usadas)

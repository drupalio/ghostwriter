"""Las notas: frases copiadas de un documento, con su nombre."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import sintaxis

VACIAS = set("a al con de del el en es la las lo los más no para por que se su sus the un una y".split())


def limpia(texto):
    """Una frase del documento, lista para escribirla entre comillas en el .ghost y para citarla en el texto."""
    return sintaxis.limpio(texto).replace("]]", "] ]")


def nombre(fuente, notas):
    """El de la siguiente nota de esa fuente: plan-1, plan-2…"""
    return next(libre for n in range(1, len(notas) + 2) if (libre := f"{fuente}-{n}") not in notas)


def clave(texto, usadas, si_no="fuente"):
    """«Plan del agua 2019» → plan-agua: corta y que se reconozca."""
    palabras = [palabra for palabra in re.findall(r"[^\W_]+", texto.lower()) if palabra not in VACIAS]
    base = "-".join(palabras[:2]) or si_no
    finales = ("", *"bcdefghijklmnopqrstuvwxyz", *map(str, range(2, len(usadas) + 3)))
    return next(libre for final in finales if (libre := base + final) not in usadas)

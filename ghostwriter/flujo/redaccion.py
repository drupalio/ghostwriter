"""Frases cortas para las cajas del diagrama."""

from __future__ import annotations


def corta(t, n=70):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


MINUSCULA = set(
    """el la lo los las un una unos unas a al de del en con por para sin se su sus no ni hay nadie alguien nada algo
todo todos toda todas este esta estos estas ese esa esos esas que quien cuando donde si ya también tampoco""".split()
)


def baja(t):
    """Una frase dentro de otra: sin la mayúscula inicial, salvo que empiece por lo que puede ser un nombre."""
    return t[:1].lower() + t[1:] if t.split(" ")[0].lower() in MINUSCULA else t


def nombre(x):
    return x if x.isalnum() else f'"{x}"'

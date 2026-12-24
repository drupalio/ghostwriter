"""Con qué rima una palabra: lo que suena desde su última vocal acentuada.

En la consonante coincide todo («vida», «herida»); en la asonante, solo las vocales («vida», «mina»). Se compara cómo
suena, no cómo se escribe: «cayó» rima con «calló», y «sabe» con «nave».
"""

from __future__ import annotations

import re
from functools import lru_cache

from ghostwriter.verso.silabas import DEBILES, PALABRA, SIN_TILDE, VOCALES, silabas, tonica

CONSONANTE, ASONANTE = "consonante", "asonante"
# De las letras a los sonidos, en este orden
SONIDOS = [
    (re.compile(patron), suena)
    for patron, suena in (
        ("ch", "č"),
        ("qu", "k"),
        ("gü", "gw"),
        ("gu(?=[eiéí])", "g"),
        ("g(?=[eiéí])|j", "x"),
        ("sc(?=[eiéí])", "θ"),
        ("c(?=[eiéí])|z", "θ"),
        ("c", "k"),
        ("ll|y(?=[aeiouáéíóú])", "ʝ"),
        ("y", "i"),
        ("rr", "R"),
        ("x", "ks"),  # la «j» ya es otra letra: aquí solo queda la de «examen»
        ("h", ""),
        ("n(?=[vbp])", "m"),
        ("v", "b"),
        ("w", "u"),
        ("ü", "u"),
    )
]
COMO_JOTA = re.compile(r"m[eé]xic|texa|oaxa")  # la x de «México» no es la de «examen»
CERRADAS = {"i": "e", "u": "o"}  # sin acento, al final, suenan casi igual: «fácil» y «ave», «Venus» y «velos»


def _desde_el_acento(palabra):
    """«canción» -> «ón»; «aire» -> «aire»; «cuento» -> «ento»."""
    partes, k = silabas(palabra.lower()), tonica(palabra)
    parte = partes[k]
    vocales = [i for i, letra in enumerate(parte) if letra in VOCALES or letra == "y" and i]
    if parte[:2] in ("qu", "gu") and parte[2:3] and parte[2] in "eiéí":
        vocales = [i for i in vocales if i != 1]
    if not vocales:
        return "".join(partes[k:])
    fuertes = [i for i in vocales if parte[i] not in DEBILES and parte[i] != "y"]
    return parte[(fuertes or vocales[-1:])[0] :] + "".join(partes[k + 1 :])


@lru_cache(maxsize=200_000)
def como_suena(palabra, seseo=True):
    """Los sonidos que cuentan para la rima consonante. Con seseo, «casa» y «caza» suenan igual."""
    sonido = _desde_el_acento(palabra)
    if COMO_JOTA.search(palabra.lower()):
        sonido = sonido.replace("x", "j")
    for patron, suena in SONIDOS:
        sonido = patron.sub("j" if suena == "x" else suena, sonido)
    sonido = sonido.translate(SIN_TILDE)
    return sonido.replace("θ", "s") if seseo else sonido


@lru_cache(maxsize=200_000)
def vocales(palabra):
    """Las que cuentan para la asonante: la del acento y la de la última sílaba. «pájaro» -> «ao»."""
    trozo = _desde_el_acento(palabra).translate(SIN_TILDE)
    detras = len(silabas(palabra)) - 1 - tonica(palabra)
    acento = trozo[:1]
    if not detras:
        return acento
    final = [letra for letra in silabas(palabra.lower())[-1].translate(SIN_TILDE) if letra in "aeiou"]
    fuertes = [letra for letra in final if letra in "aeo"]
    ultima = (fuertes or final[-1:] or [""])[0]
    return acento + CERRADAS.get(ultima, ultima)


def riman(una, otra):
    """CONSONANTE, ASONANTE o None. Una palabra no rima consigo misma: eso es repetirla."""
    if como_suena(una) == como_suena(otra):
        return CONSONANTE
    return ASONANTE if vocales(una) == vocales(otra) else None


def ultima_palabra(texto):
    palabras = PALABRA.findall(texto)
    return palabras[-1] if palabras else None

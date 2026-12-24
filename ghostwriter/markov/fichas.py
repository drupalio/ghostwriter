"""Del texto a sus fichas (palabras y signos), y de vuelta."""

from __future__ import annotations

import re

from ghostwriter.manuscrito.prosa import frases, prosa
from ghostwriter.markov.gramatica import CLASE

FICHA = re.compile(r"\w+(?:[-’']\w+)*|…|\.{3}|[^\w\s]")
PEGADOS_ANTES = set(".,;:…?!»”)")  # van pegados a la palabra de antes
PEGADOS_DESPUES = set("¿¡«“(")  # van pegados a la de después
FINALES = set(".?!…")


def parrafos(texto):
    """Los párrafos de un texto sin anotaciones, títulos ni separadores. Cada réplica es uno."""
    return [p for p in (" ".join(p.split()) for p in re.split(r"\n+", prosa(texto))) if re.search(r"\w", p)]


def propios(texto, nombres=()):
    """Las palabras que llevan mayúscula sin ir al principio de una frase, y las de los nombres dados."""
    dados = {palabra for nombre in nombres for palabra in nombre.split() if palabra[:1].isupper()}
    suyas, corrientes = set(), set(CLASE)
    for parrafo in parrafos(texto):
        for frase in frases(parrafo):
            fichas = FICHA.findall(frase)
            empieza = True
            for ficha in fichas:
                if ficha[0].isalpha():
                    if ficha[0].islower():
                        corrientes.add(ficha)
                    elif not empieza:
                        suyas.add(ficha)
                    empieza = False
                elif ficha in "—¿¡«“":
                    empieza = True  # «—Clara, ¿Vienes?»: ahí la mayúscula no dice nada
    return dados | {palabra for palabra in suyas if palabra.lower() not in corrientes}


def de_frase(frase, propios=frozenset()):
    """Sus fichas. La primera palabra pierde la mayúscula si no es un nombre propio."""
    fichas, empieza = [], True
    for ficha in FICHA.findall(frase.replace("*", "").replace("_", "")):
        if ficha[0].isalpha():
            fichas.append(ficha if not empieza or ficha in propios else ficha[0].lower() + ficha[1:])
            empieza = False
        else:
            fichas.append("…" if ficha == "..." else ficha)
            empieza = empieza or ficha in "—¿¡«“"
    return fichas


def de_texto(texto, propios=frozenset()):
    """[[fichas de cada frase]] de cada párrafo."""
    return [[de_frase(frase, propios) for frase in frases(parrafo)] for parrafo in parrafos(texto)]


def unir(fichas, empieza=True):
    """El texto, con sus espacios y su mayúscula al principio (si `empieza` una frase)."""
    texto, pegar, en_inciso = "", True, False
    for ficha, sigue in zip(fichas, [*fichas[1:], ""]):
        if ficha == "—" and texto:  # la primera abre la réplica; las demás abren y cierran los incisos
            cierra = en_inciso or not sigue or sigue in PEGADOS_ANTES
            texto += ficha if cierra else " " + ficha
            pegar, en_inciso = not cierra, not cierra
            continue
        if ficha == "—":
            texto, pegar = ficha, True
            continue
        if empieza and ficha[0].isalpha():
            ficha, empieza = ficha[0].upper() + ficha[1:], False
        texto += ficha if pegar or ficha in PEGADOS_ANTES else " " + ficha
        pegar = ficha in PEGADOS_DESPUES
        empieza = empieza or ficha in FINALES
    return texto


def equilibrada(fichas):
    """¿Cierra lo que abre? («, ¿, ¡ y paréntesis.)"""
    return all(fichas.count(a) == fichas.count(b) for a, b in ("«»", "“”", "()", "¿?", "¡!"))

"""Qué hace cada frase en el texto: los estados de la cadena discursiva (M4)."""

from __future__ import annotations

from collections import Counter

from ghostwriter.markov import gramatica

PARRAFO = "¶"
CORTA, MEDIA = 8, 20  # palabras
SIN_VERBO = "sin verbo"
MASCULINOS = ("diálogo", "pensamiento", "salto de tiempo")
PIENSA = set(
    """pensó pensaba creyó creía recordó recordaba supo sabía imaginó imaginaba dudó dudaba temió temía comprendió
    entendió preguntaba sospechaba sospechó quería deseaba""".split()
)
CUANDO = set(
    """después luego entonces antes ayer hoy mañana mientras cuando esa aquella aquel al a desde durante por""".split()
)
DE_TIEMPO = set(
    """día días noche tarde mañana hora horas semana semanas mes meses año años rato minuto minutos verano invierno otoño
    primavera domingo lunes martes miércoles jueves viernes sábado después luego entonces""".split()
)


def forma(fichas, clases=None):
    """Qué hace la frase y cómo de larga es: «acción corta», «diálogo medio», «sin verbo, larga»…"""
    palabras = [ficha.lower() for ficha in fichas if ficha[0].isalpha()]
    largo = "corta" if len(palabras) <= CORTA else "media" if len(palabras) <= MEDIA else "larga"
    hace = _que_hace(fichas, palabras, clases or gramatica.etiquetar(fichas))
    if hace in MASCULINOS:
        return f"{hace} {largo[:-1]}o"
    return f"{hace}, {largo}" if hace == SIN_VERBO else f"{hace} {largo}"


def sin_largo(forma):
    """«diálogo corto» -> «diálogo»."""
    return forma.rpartition(" ")[0].rstrip(",")


def _que_hace(fichas, palabras, clases):
    if fichas[0] in "—«“":
        return "diálogo"
    if PIENSA & set(palabras):
        return "pensamiento"
    if palabras and palabras[0] in CUANDO and DE_TIEMPO & set(palabras[:5]):
        return "salto de tiempo"
    verbos = Counter(clase for clase in clases if clase in gramatica.VERBOS)
    if not verbos:
        return SIN_VERBO
    return "acción" if verbos["VPAS"] >= verbos["VIMP"] + (verbos["AUX"] + verbos["VPRE"]) / 2 else "descripción"


def de_texto(parrafos):
    """La secuencia de una escena: la forma de cada frase, con ¶ entre párrafos. `parrafos`: [[fichas de la frase]]."""
    estados = []
    for parrafo in parrafos:
        estados += [PARRAFO] if estados else []
        estados += [forma(frase) for frase in parrafo if frase]
    return estados


def de_escena(estados):
    """Cómo es una escena entera: cómo empieza, qué abunda y cómo acaba. Es el estado de la cadena entre escenas."""
    hace = [sin_largo(estado) for estado in estados if estado != PARRAFO]
    if not hace:
        return None
    abunda = min(Counter(hace).items(), key=lambda uno: (-uno[1], uno[0]))[0]
    return f"{hace[0]} → {abunda} → {hace[-1]}"

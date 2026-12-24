"""Qué pasa en una escena, como estados de la cadena semántica (M3), y qué podría pasar después.

Los estados salen de las anotaciones: «descubre», «abre», «da»… Para proponer un desarrollo, la cadena dice qué clase de
hecho suele venir, y el contexto narrativo (quién está, quién sabe qué, qué hilos siguen abiertos), con quién puede ser.
"""

from __future__ import annotations

from collections import Counter

from ghostwriter.lenguaje import frases
from ghostwriter.lenguaje.sintaxis import entrecomillar

DE_LA_TRAMA = {
    "descubre", "revela", "menciona", "version", "soliloquio", "aparte", "mismo", "muere", "sufre", "sana", "coge",
    "usa", "da", "deja", "destruye", "muestra", "ocurre", "evita", "abre", "avanza", "cierra", "presenta", "emocion",
    "vinculo", "supera", "contradice", "cambia", "trata", "lector",
}  # fmt: skip
TRAMOS = ("principio", "medio", "final")  # en qué parte del libro va la escena


def tramo(puesto, total):
    return TRAMOS[min(2, 3 * puesto // max(1, total))]


def de_escena(escena):
    """Los verbos de la escena, en el orden en que pasan."""
    return [verbo for verbo, _, _ in escena.lineas if verbo in DE_LA_TRAMA]


def asociaciones(escena):
    """Counter{(entidad, lo que hace o con quién coincide)} de una escena."""
    suyas = Counter()
    for verbo, args, _ in escena.lineas:
        if verbo in DE_LA_TRAMA:
            for arg in args:
                suyas[arg, verbo] += 1
            for tema, _hecho in escena.temas:
                suyas[tema, verbo] += 1
    for uno in escena.presentes:
        for otro in escena.presentes:
            if uno != otro:
                suyas[uno, otro] += 1
    return suyas


# Qué puede pasar: por cada verbo, los argumentos que tienen sentido en este punto de la historia


def _revela(c):
    for quien in c["present"]:
        for secreto in c["knows"].get(quien, ()):
            for oyente in c["present"]:
                if oyente != quien and secreto not in c["knows"].get(oyente, ()):
                    yield quien, secreto, "a", oyente


def _descubre(c):
    return ((quien, s) for quien in c["present"] for s in c["secrets"] if s not in c["knows"].get(quien, ()))


def _a_solas(c):
    return ((quien, s) for quien in c["present"] for s in c["knows"].get(quien, ()) if s not in c["reader_knows"])


def _da(c):
    for objeto, quien in c["holds"].items():
        if quien in c["present"]:
            yield from ((quien, objeto, "a", otro) for otro in c["present"] if otro != quien)


def _lleva(c):
    return ((quien, objeto) for objeto, quien in c["holds"].items() if quien in c["present"])


def _coge(c):
    return ((quien, objeto) for objeto, donde in c["holds"].items() if donde == c["place"] for quien in c["present"])


PUEDE = {
    "revela": _revela,
    "descubre": _descubre,
    "soliloquio": lambda c: _a_solas(c) if len(c["present"]) == 1 else (),
    "aparte": lambda c: _a_solas(c) if len(c["present"]) > 1 else (),
    "da": _da,
    "usa": _lleva,
    "deja": _lleva,
    "coge": _coge,
    "muestra": lambda c: ((objeto,) for _, objeto in _lleva(c)),
    "abre": lambda c: ((hilo,) for hilo in c["unopened_threads"]),
    "avanza": lambda c: ((hilo,) for hilo in c["open_threads"]),
    "cierra": lambda c: ((hilo,) for hilo in c["open_threads"]),
    "sana": lambda c: ((quien, mal) for quien in c["present"] for mal in c["wounds"].get(quien, ())),
    "ocurre": lambda c: ((suceso,) for suceso in c["expected_events"]),
    "trata": lambda c: ((tema,) for tema in c["themes"]),
}


def posibles(verbo, contexto, asocia):
    """[(argumentos, peso)] que caben con ese verbo; los pesos suman 1. `asocia(entidad, otra)`: cuántas veces han ido
    juntas en lo leído."""
    casos = list(dict.fromkeys(PUEDE[verbo](contexto))) if verbo in PUEDE else []
    pesos = [1 + sum(asocia(arg, verbo) for arg in caso) for caso in casos]
    return [(caso, peso / sum(pesos)) for caso, peso in zip(casos, pesos)]


def linea(verbo, args):
    return " ".join([verbo, *map(entrecomillar, args)])


def decir(verbo, args):
    return frases.frase([verbo, *args])

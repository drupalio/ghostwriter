"""Lo que comparten los libros de una saga."""

from __future__ import annotations

from collections import defaultdict

from ghostwriter.grafo.elementos import COMPARTE


def nodos_de_libro(grafo):
    """{número de libro: los personajes, lugares, objetos… que salen en sus escenas}."""
    salen_en = defaultdict(set)
    for arista in grafo.aristas:
        numero = grafo.libro_de(arista.get("escena"))
        if numero:
            salen_en[numero] |= {i for i in (arista["de"], arista["a"]) if grafo.nodos[i]["tipo"] in COMPARTE}
    return salen_en


def decir_mundo(grafo, numero):
    """« · mundo Valdemora», si la saga tiene más de uno."""
    if len(grafo.saga.saga.mundos()) < 2:
        return ""
    return f" · mundo {grafo.nodos[f'libro:{numero}']['mundo']}"

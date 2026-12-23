"""Un capítulo y sus escenas."""

from __future__ import annotations

from ghostwriter.grafo import frases, palabras, tiempo
from ghostwriter.grafo.elementos import ErrorGrafo


def ver(grafo, titulo, filtro):
    capitulos = [otro for otro, _ in grafo.historia.capitulos]
    if titulo not in capitulos:
        raise ErrorGrafo(f"no hay capítulo «{titulo}»")
    escenas = [escena for escena in grafo.libro.escenas.values() if escena.capitulo == titulo]
    visibles = [escena for escena in escenas if tiempo.en_periodo(grafo, escena.id, filtro)]
    primera = escenas[0].id if escenas else None
    return {
        "titulo": titulo,
        "subtitulo": palabras.cuantos(len(escenas), "escena"),
        "bloques": [{"h": "Escenas", "lineas": [_linea(grafo, escena) for escena in visibles]}],
        "_grafo": _grafo(grafo, "capitulo:" + titulo, visibles),
        "enlaces": _vecinos(capitulos, titulo),
        "migas": [frases.ir(grafo, "historia", grafo.titulo)] + frases.miga_libro(grafo, primera),
    }


def _linea(grafo, escena):
    """«3. La subasta · Taller · 2004-04-02 · Clara, Inés»"""
    fila = [frases.ir(grafo, grafo.id_escena(escena.id))]
    if escena.lugar:
        fila += [" · ", frases.ir(grafo, "lugar:" + escena.lugar[0])]
    cuando = tiempo.cuando(grafo, escena.id)
    if cuando:
        fila.append(f" · {cuando}")
    if escena.presentes:
        fila += [" · ", *frases.de_clase(grafo, "personaje", escena.presentes)]
    return fila


def _grafo(grafo, capitulo, escenas):
    nodos, aristas = {capitulo: frases.breve(grafo, capitulo, foco=True)}, []
    for escena in escenas:
        nodo = grafo.id_escena(escena.id)
        nodos[nodo] = frases.breve(grafo, nodo)
        for a in grafo.aristas:
            if a["de"] == nodo and a["capa"] in ("estructura", "espacio", "personajes"):
                aristas.append(a)
                nodos[a["a"]] = frases.breve(grafo, a["a"])
            elif a["a"] == nodo and a["de"] == capitulo:
                aristas.append(a)
    return list(nodos.values()), aristas


def _vecinos(capitulos, titulo):
    i = capitulos.index(titulo)
    enlaces = []
    if i:
        enlaces.append({"t": f"← {capitulos[i - 1]}", "ir": f"capitulo:{capitulos[i - 1]}"})
    if i + 1 < len(capitulos):
        enlaces.append({"t": f"{capitulos[i + 1]} →", "ir": f"capitulo:{capitulos[i + 1]}"})
    return enlaces

"""Un libro de la saga."""

from __future__ import annotations

import re

from ghostwriter.grafo import compartido, frases, palabras, para_ia, tiempo
from ghostwriter.grafo.elementos import TIPOS, ErrorGrafo
from ghostwriter.grafo.vistas import historia
from ghostwriter.lenguaje import sintaxis


def ver(grafo, numero, filtro):
    ident = f"libro:{numero}"
    if not grafo.saga or ident not in grafo.nodos:
        raise ErrorGrafo(f"no hay libro «{numero}»")
    numero = int(numero)
    numeros = [libro.numero for libro in grafo.saga.libros]
    escenas = [escena for escena in grafo.lectura if grafo.libro_de(escena) == numero]
    salen_en = compartido.nodos_de_libro(grafo)
    suyos = salen_en[numero]
    antes = {ident for otro in numeros if otro < numero for ident in salen_en[otro]}
    despues = {ident for otro in numeros if otro > numero for ident in salen_en[otro]}
    epoca = tiempo.epoca(grafo, numero)
    capitulos = historia.lineas_de_capitulos(
        grafo, escenas, filtro, lambda titulo: re.sub(r"^L\d+ · ", "", titulo), para_ia.saga_local
    )
    bloques = [{"h": "Cuándo pasa", "lineas": [[para_ia.decir_epoca(epoca)]]}] if epoca else []
    bloques.append({"h": "Capítulos", "lineas": capitulos})
    bloques += _grupo(grafo, "Viene de libros anteriores", suyos & antes)
    bloques += _grupo(grafo, "Sigue en libros posteriores", suyos & despues)
    bloques += _grupo(grafo, "Solo en este libro", suyos - antes - despues)
    cuantas = palabras.cuantos(len(escenas), "escena")
    return {
        "titulo": grafo.nodos[ident]["nombre"],
        "subtitulo": f"Libro {numero} de {len(numeros)} · {cuantas}{compartido.decir_mundo(grafo, numero)}",
        "bloques": bloques,
        "_grafo": _grafo(grafo, numero, suyos & (antes | despues), salen_en),
        "enlaces": _vecinos(numeros, numero),
        "migas": [frases.ir(grafo, "historia", grafo.titulo)],
        "foco": ident,
        "abrir": {
            "archivo": grafo.nodos[ident].get("archivo"),
            "escena": para_ia.saga_local(escenas[0]) if escenas else None,
        },
    }


def _grupo(grafo, titulo, idents):
    if not idents:
        return []
    tipos = list(TIPOS)
    orden = lambda ident: (tipos.index(grafo.nodos[ident]["tipo"]), sintaxis.llano(grafo.nodos[ident]["nombre"]))
    enlaces = [frases.ir(grafo, ident) for ident in sorted(idents, key=orden)]
    return [{"h": f"{titulo} · {len(idents)}", "lineas": [frases.en_fila(enlaces, "  ")]}]


def _grafo(grafo, numero, compartidos, salen_en):
    """El libro, lo que contiene y, para lo que comparte, los otros libros en los que sale."""
    libro = f"libro:{numero}"
    sale_en = lambda de, a: {"de": de, "a": a, "tipo": "sale en", "capa": "estructura", "simetrica": True}
    aristas = [a for a in grafo.aristas if a["de"] == libro]
    idents = [a["a"] for a in aristas]
    for ident in sorted(compartidos):
        otros = [f"libro:{x.numero}" for x in grafo.saga.libros if x.numero != numero and ident in salen_en[x.numero]]
        aristas += [sale_en(libro, ident), *(sale_en(ident, otro) for otro in otros)]
        idents += [ident, *otros]
    nodos = [frases.breve(grafo, libro, foco=True)]
    return nodos + [frases.breve(grafo, ident) for ident in dict.fromkeys(idents)], aristas


def _vecinos(numeros, numero):
    i = numeros.index(numero)
    enlaces = []
    if i:
        enlaces.append({"t": f"← libro {numeros[i - 1]}", "ir": f"libro:{numeros[i - 1]}"})
    if i + 1 < len(numeros):
        enlaces.append({"t": f"libro {numeros[i + 1]} →", "ir": f"libro:{numeros[i + 1]}"})
    return enlaces

"""Una capa del grafo."""

from __future__ import annotations

from collections import defaultdict

from ghostwriter.grafo import frases, tiempo
from ghostwriter.grafo.elementos import CAPAS, EXPLICA_CAPA, TIPOS, ErrorGrafo
from ghostwriter.lenguaje import sintaxis


def nodo_de_capa(grafo, capa):
    """Las capas no son nodos de la historia: se enlazan con un id propio que la interfaz sabe abrir."""
    ident = f"capa:{capa}"
    grafo.nodos.setdefault(
        ident, {"id": ident, "tipo": "capa", "clave": capa, "nombre": CAPAS[capa], "capa": capa, "capas": {capa}}
    )
    return ident


def ver(grafo, capa, filtro):
    if capa not in CAPAS:
        raise ErrorGrafo(f"no hay capa «{capa}»: hay {', '.join(CAPAS)}")
    aristas = [a for a in grafo.aristas if a["capa"] == capa]
    unidos = {extremo for a in aristas for extremo in (a["de"], a["a"])}
    idents = [
        ident
        for ident, nodo in grafo.nodos.items()
        if ident in unidos or nodo["capa"] == capa and nodo["tipo"] != "capa"
    ]
    return {
        "titulo": CAPAS[capa],
        "subtitulo": EXPLICA_CAPA[capa],
        "bloques": _bloques(grafo, idents, filtro),
        "_grafo": ([frases.breve(grafo, ident) for ident in idents], aristas),
        "migas": [frases.ir(grafo, "historia", grafo.titulo)],
    }


def _bloques(grafo, idents, filtro):
    """Un bloque por tipo de nodo: Escenas, Lugares…"""
    por_tipo = defaultdict(list)
    for ident in idents:
        nodo = grafo.nodos[ident]
        es_escena = nodo["tipo"] in ("escena", "trasfondo")
        if nodo["tipo"] not in filtro.ocultar and not (
            es_escena and not tiempo.en_periodo(grafo, nodo["clave"], filtro)
        ):
            por_tipo[nodo["tipo"]].append(nodo)
    orden = lambda nodo: (nodo.get("numero") or 0, sintaxis.llano(nodo["nombre"]))
    plural = lambda tipo: {"lugar": "Lugares", "lector": "Lector"}.get(tipo, TIPOS[tipo].capitalize() + "s")
    return [
        {
            "h": plural(tipo),
            "lineas": [frases.en_fila((frases.ir(grafo, n["id"]) for n in sorted(por_tipo[tipo], key=orden)), "  ")],
        }
        for tipo in TIPOS
        if por_tipo[tipo]
    ]

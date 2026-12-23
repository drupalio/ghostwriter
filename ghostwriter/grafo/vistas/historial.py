"""Cómo ha cambiado lo que se dice de algo, versión a versión."""

from __future__ import annotations

from ghostwriter.grafo import dependencias, frases, palabras
from ghostwriter.grafo.dependencias import ORDEN
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.grafo.vistas import ficha
from ghostwriter.grafo.vistas.revisar import MAX_LINEAS

SIN_VERSIONES = "Aún no hay versiones guardadas: guarda una en Archivo → Versiones y aquí verás cómo cambia."


def historial(ident, versiones, ahora, filtro):
    """Cómo cambió lo que la historia dice de `ident`, de la versión más vieja a lo de ahora.
    `versiones`: [(título, cuándo, grafo)] de la más vieja a la más nueva."""
    if ident not in ahora.nodos or ahora.nodos[ident]["tipo"] in ("capa", "historia"):
        raise ErrorGrafo(f"no hay nada que se llame «{ident}»; búscalo por su nombre")
    pasos = [*versiones, ("Ahora", "sin guardar como versión", ahora)]
    bloques, previo = [], None
    for titulo, cuando, grafo in pasos:
        lineas = _cambios(ident, previo, grafo, ahora) if previo else _estreno(ident, grafo)
        if lineas:
            bloques.append({"h": f"{titulo} · {cuando}", "lineas": lineas[:MAX_LINEAS]})
        previo = grafo
    if not versiones:
        bloques.insert(0, {"h": "Sin versiones", "lineas": [[SIN_VERSIONES]]})
    elif len(bloques) <= 1:
        bloques.append({"h": "Sin cambios", "lineas": [["No ha cambiado en ninguna versión."]]})
    return {
        "titulo": f"Historia de {ahora.nodos[ident]['nombre']}",
        "subtitulo": f"En {palabras.cuantos(len(versiones), 'versión', 'versiones')}",
        "bloques": bloques[::-1],
        "_grafo": ficha.vecindad(ahora, ident, filtro),
        "migas": [frases.ir(ahora, "historia", ahora.titulo), frases.ir(ahora, ident)],
        "foco": ident,
    }


def _hechos(grafo, ident):
    """{firma: arista} de lo que se dice del nodo."""
    return {dependencias.firma(a): a for a in grafo.aristas if ident in (a["de"], a["a"]) and a["tipo"] not in ORDEN}


def _estreno(ident, grafo):
    if ident not in grafo.nodos:
        return []
    return [["Aparece con " + palabras.cuantos(len(_hechos(grafo, ident)), "hecho")]]


def _cambios(ident, previo, grafo, ahora):
    antes, despues = _hechos(previo, ident), _hechos(grafo, ident)
    lineas = []
    if (ident in grafo.nodos) != (ident in previo.nodos):
        lineas.append(["Aparece" if ident in grafo.nodos else "Desaparece"])
    for firma, arista in despues.items():
        if firma not in antes:
            trozos = frases.linea_arista(grafo, arista, ident)
            lineas.append(["+ ", *frases.solo_lo_que_existe(ahora, trozos, editar=grafo is ahora)])
    for firma, arista in antes.items():
        if firma not in despues:
            lineas.append(["− ", *frases.solo_lo_que_existe(ahora, frases.linea_arista(previo, arista, ident))])
    return lineas

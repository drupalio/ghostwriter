"""Qué habría que releer si algo cambia."""

from __future__ import annotations

from ghostwriter.grafo import dependencias, frases, palabras, tiempo
from ghostwriter.grafo.dependencias import ORDEN
from ghostwriter.grafo.vistas.revisar import MAX_LINEAS

MAX_MOTIVOS = 4


def impacto(grafo, ident, filtro):
    """La vista «¿Qué depende de esto?» de un nodo."""
    motivos = dependencias.dependientes(grafo, ident)
    nodo = grafo.nodos[ident]
    escena = nodo["clave"] if dependencias.es_escena(grafo, ident) else None
    releer = sorted(
        (e for e in motivos if tiempo.en_periodo(grafo, e, filtro)), key=dependencias.orden_del_libro(grafo)
    )
    bloques = _lo_que_fija(grafo, ident, escena) if escena is not None else []
    if escena is None:
        bloques.append(_releer(grafo, "Relee", releer, motivos))
    else:
        va_despues = lambda e: grafo.puesto.get(e, -1) > grafo.puesto.get(escena, -1)
        despues, antes = [e for e in releer if va_despues(e)], [e for e in releer if not va_despues(e)]
        bloques.append(_releer(grafo, "Relee después", despues, motivos))
        bloques.append(_releer(grafo, "Relee también (antes en la historia)", antes, motivos))
    if not releer:
        bloques.append({"h": "Relee", "lineas": [["Nada depende de esto en otras escenas."]]})
    cuantas = f"{palabras.cuantos(len(releer), 'escena')} que releer"
    return {
        "titulo": f"Si cambias {nodo['nombre']}",
        "subtitulo": cuantas if releer else "Nada más depende de esto",
        "bloques": [bloque for bloque in bloques if bloque["lineas"]],
        "_grafo": _grafo(grafo, ident, escena, releer, motivos),
        "migas": [frases.ir(grafo, "historia", grafo.titulo), frases.ir(grafo, ident)],
        "foco": ident,
        "escena": escena if escena in grafo.libro.escenas else None,
    }


def _lo_que_fija(grafo, ident, escena):
    suyas = [arista for arista in grafo.aristas if arista.get("escena") == escena and arista["tipo"] not in ORDEN]
    suyas.sort(key=lambda arista: arista.get("linea", 0))
    antes = [arista for arista in grafo.aristas if arista["tipo"] == "antes de" and arista["a"] == ident]
    return [
        {
            "h": "Lo que fija esta escena",
            "lineas": [frases.linea_escena(grafo, arista, ident) for arista in suyas[:MAX_LINEAS]],
        },
        {"h": "Va después de", "lineas": [[frases.ir(grafo, arista["de"]), *_plazo(arista)] for arista in antes]},
    ]


def _plazo(arista):
    """« (al menos 1d, como mucho 3d)»"""
    limites = [f"al menos {arista['minimo']}"] if arista.get("minimo") else []
    limites += [f"como mucho {arista['maximo']}"] if arista.get("maximo") else []
    return [f" ({', '.join(limites)})"] if limites else []


def _releer(grafo, titulo, escenas, motivos):
    lineas = []
    for escena in escenas:
        sobran = len(motivos[escena]) - MAX_MOTIVOS
        dicho = "; ".join(motivos[escena][:MAX_MOTIVOS]) + (f" y {sobran} más" if sobran > 0 else "")
        lineas.append([frases.ir(grafo, grafo.id_escena(escena)), f": {dicho}"])
    return {"h": f"{titulo} · {palabras.cuantos(len(escenas), 'escena')}", "lineas": lineas}


def _grafo(grafo, ident, escena, releer, motivos):
    """El nodo, las escenas que dependen de él y lo que las une."""
    de_hechos = [arista for arista in grafo.aristas if arista["tipo"] not in ORDEN]
    propias = [
        arista
        for arista in de_hechos
        if escena is not None and arista.get("escena") == escena or ident in (arista["de"], arista["a"])
    ]
    tocados = {extremo for arista in propias for extremo in (arista["de"], arista["a"])} | {ident}
    unen = [arista for arista in de_hechos if arista.get("escena") in motivos and {arista["de"], arista["a"]} & tocados]
    aristas = {id(arista): arista for arista in propias + unen}
    visibles = tocados | {grafo.id_escena(e) for e in releer}
    nodos = {ident: frases.breve(grafo, ident, foco=True)}
    for arista in aristas.values():
        for extremo in (arista["de"], arista["a"]):
            if extremo in visibles and extremo not in nodos:
                nodos[extremo] = frases.breve(grafo, extremo)
    return list(nodos.values()), [
        arista for arista in aristas.values() if arista["de"] in nodos and arista["a"] in nodos
    ]

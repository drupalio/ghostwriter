"""Lo que une a dos nodos."""

from __future__ import annotations

from ghostwriter.grafo import frases, palabras, tiempo
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.lenguaje import sintaxis


def ver(grafo, args, filtro):
    """`args`: los dos nodos, separados por una barra: «personaje:Clara|personaje:Inés»."""
    uno, _, otro = (args or "").partition("|")
    for ident in (uno, otro):
        if ident not in grafo.nodos:
            raise ErrorGrafo(f"no hay nada que se llame «{ident or None}»")
    entre = [
        arista
        for arista in grafo.aristas
        if {arista["de"], arista["a"]} == {uno, otro} and tiempo.en_periodo(grafo, arista.get("escena"), filtro)
    ]
    juntos = [e for e in _escenas_con_los_dos(grafo, uno, otro) if tiempo.en_periodo(grafo, e, filtro)]
    otras = [arista for arista in entre if arista["tipo"] != "vínculo"]
    enlaces = [frases.ir(grafo, grafo.id_escena(e), e) for e in juntos]
    bloques = [
        {"h": "Lo que los une", "lineas": [frases.linea_arista(grafo, arista) for arista in otras]},
        {"h": "Lo que sienten y cómo cambia", "lineas": _lo_que_sienten(grafo, entre)},
        {
            "h": f"Juntos en {palabras.cuantos(len(juntos), 'escena')}",
            "lineas": [frases.en_fila(enlaces)] if enlaces else [],
        },
    ]
    bloques = [bloque for bloque in bloques if bloque["lineas"]]
    return {
        "titulo": sintaxis.con_y([grafo.nodos[uno]["nombre"], grafo.nodos[otro]["nombre"]]),
        "subtitulo": "Lo que une a los dos",
        "bloques": bloques or [{"h": "Nada todavía", "lineas": [["No hay nada que los una directamente."]]}],
        "_grafo": _grafo(grafo, uno, otro, entre, juntos),
        "migas": [frases.ir(grafo, "historia", grafo.titulo)],
    }


def _escenas_con_los_dos(grafo, uno, otro):
    """Las escenas del libro en las que se dice algo de cada uno, en orden de lectura."""
    de = lambda ident: {arista.get("escena") for arista in grafo.aristas if ident in (arista["de"], arista["a"])}
    de_los_dos = de(uno) & de(otro)
    return [escena for escena in grafo.lectura if escena in de_los_dos]


def _lo_que_sienten(grafo, entre):
    """Paso a paso: «Clara hacia Inés. Al principio: devoción… → Desde la escena 13: simpatía…»"""
    sienten = [arista for arista in entre if arista["tipo"] == "vínculo"]
    puesto = {escena: i for i, escena in enumerate(grafo.lectura)}
    lineas = []
    for de, hacia in dict.fromkeys((arista["de"], arista["a"]) for arista in sienten):
        pasos = sorted(
            (arista for arista in sienten if arista["de"] == de),
            key=lambda arista: puesto.get(arista.get("escena"), -1),
        )
        fila = [frases.ir(grafo, de), " hacia ", frases.ir(grafo, hacia), ". "]
        for i, arista in enumerate(pasos):
            fila += [" → "] if i else []
            fila += (
                ["Desde ", frases.a_escena(grafo, arista["escena"], True)]
                if arista.get("escena") is not None
                else ["Al principio"]
            )
            fila.append(": " + frases.decir_sentimiento(arista))
            fila += [f" (porque {arista['porque']})"] if arista.get("porque") else []
        lineas.append(fila)
    return lineas


def _grafo(grafo, uno, otro, entre, juntos):
    nodos = [frases.breve(grafo, uno, foco=True), frases.breve(grafo, otro, foco=True)]
    nodos += [frases.breve(grafo, grafo.id_escena(e)) for e in juntos]
    estan = [
        arista
        for arista in grafo.aristas
        if arista["tipo"] == "está"
        and arista["a"] in (uno, otro)
        and arista["escena"] in juntos
        and arista["de"] == grafo.id_escena(arista["escena"])
    ]
    return nodos, entre + estan

"""El grafo como lo leen los tres motores: el contrato «modelo-narrativo».

Cada nodo y cada relación lleva un ID que no cambia mientras siga siendo lo mismo, de qué línea sale, qué frase del
manuscrito lo respalda y cuánto se puede fiar uno de ello.
"""

from __future__ import annotations

import hashlib
from collections import Counter

from ghostwriter.contratos import contratos
from ghostwriter.lenguaje import lazos
from ghostwriter.lenguaje.modelo import CONFIRMADO, INFERIDO, SIN_RESOLVER

TIPO = {
    "historia": "work",
    "libro": "book",
    "capitulo": "chapter",
    "escena": "scene",
    "trasfondo": "background",
    "personaje": "character",
    "lugar": "place",
    "objeto": "object",
    "institucion": "institution",
    "secreto": "secret",
    "hilo": "thread",
    "suceso": "event",
    "tema": "theme",
    "lector": "reader",
}
# De qué clase es cada relación. Las que no están: por su capa.
CLASE = {
    "contiene": "structure",
    "sigue": "structure",
    "pasa en": "location",
    "dentro de": "location",
    "queda en": "location",
    "viaje": "location",
    "en": "location",
    "vínculo": "bond",
    "es la misma persona que": "identity",
    "causa": "causality",
    "puede": "causality",
    "impide": "causality",
    "abre": "dependency",
    "avanza": "dependency",
    "cierra": "dependency",
    "trata de": "reference",
    "la cuenta": "reference",
}
CLASE_DE_CAPA = {
    "estructura": "structure",
    "tiempo": "sequence",
    "espacio": "location",
    "personajes": "participation",
    "objetos": "possession",
    "saber": "knowledge",
    "trama": "participation",
}
DE_LA_ARISTA = {"de", "a", "tipo", "capa", "escena", "linea", "cita", "certeza", "deducida"}
DEL_NODO = {"id", "tipo", "clave", "nombre", "capa", "capas", "numero", "capitulo", "libro"}


def exportar(grafo, historial=None):
    """`historial`: {id: [cambios]}, si se quiere que cada elemento lleve el suyo."""
    historial, declarado = historial or {}, _donde_se_declara(grafo)
    con_historial = lambda uno: {**uno, "history": historial.get(uno["id"], [])} if historial else uno
    return contratos.sellar(
        "modelo-narrativo",
        {
            "work": {
                "id": grafo.archivo or "historia",
                "title": grafo.titulo,
                "kind": "saga" if grafo.saga else "story",
            },
            "nodes": [
                con_historial(_nodo(grafo, nodo, declarado.get(nodo["id"])))
                for nodo in grafo.nodos.values()
                if nodo["tipo"] in TIPO
            ],
            "relations": [con_historial(una) for una in _relaciones(grafo)],
            "order": {
                "reading": [grafo.id_escena(ident) for ident in grafo.lectura],
                "story": [grafo.id_escena(ident) for ident in grafo.cronologia],
            },
        },
    )


def _donde_se_declara(grafo):
    """{nodo: el hecho que lo declara}"""
    historia = grafo.historia
    donde = {f"{clase}:{nombre}": hecho for (clase, nombre), hecho in historia.fichas.items()}
    donde.update({grafo.id_escena(escena.id): escena.hecho for escena in historia.escenas.values()})
    donde.update({f"capitulo:{titulo}": hecho for titulo, hecho in historia.capitulos})
    donde.update({f"personaje:{nombre}": nace[2] for nombre, nace in historia.personajes.items() if nace})
    return donde


def _nodo(grafo, nodo, hecho):
    escena = nodo["clave"] if nodo["tipo"] in ("escena", "trasfondo") else None
    return {
        "id": nodo["id"],
        "type": TIPO[nodo["tipo"]],
        "name": nodo["nombre"],
        "attributes": {campo: valor for campo, valor in nodo.items() if campo not in DEL_NODO and valor is not None},
        "certainty": hecho.certeza if hecho else CONFIRMADO,
        "position": _posicion(grafo, escena),
        "sources": [_fuente(grafo, hecho.linea, hecho.escena, hecho.cita)] if hecho else [],
    }


def _relaciones(grafo):
    """Las relaciones no tienen nombre: su ID sale de lo que dicen, y de cuántas iguales van antes."""
    vistas = Counter()
    for arista in grafo.aristas:
        clave = "|".join(str(arista.get(campo)) for campo in ("de", "tipo", "a", "escena"))
        vistas[clave] += 1
        huella = hashlib.sha256(f"{clave}|{vistas[clave]}".encode()).hexdigest()[:12]
        linea = arista.get("linea")
        yield {
            "id": f"relacion:{huella}",
            "from": arista["de"],
            "to": arista["a"],
            "type": arista["tipo"],
            "kind": _clase(arista),
            "attributes": {campo: valor for campo, valor in arista.items() if campo not in DE_LA_ARISTA},
            # lo que el grafo deduce (qué escena va antes de cuál) no lo ha escrito nadie
            "certainty": INFERIDO if arista.get("deducida") else arista.get("certeza", CONFIRMADO),
            "position": _posicion(grafo, arista["escena"]),
            "sources": [_fuente(grafo, linea, arista["escena"], arista.get("cita"))] if linea else [],
        }


def _clase(arista):
    if arista["tipo"] in CLASE:
        return CLASE[arista["tipo"]]
    entre_personas = arista["de"].startswith("personaje:") and arista["a"].startswith("personaje:")
    if arista["capa"] == "personajes" and entre_personas:
        return lazos.clase(arista["tipo"])
    return (
        "bond"
        if arista["de"].startswith("institucion:") or arista["a"].startswith("institucion:")
        else (CLASE_DE_CAPA[arista["capa"]])
    )


def _posicion(grafo, escena):
    if escena not in grafo.historia.escenas:
        return {}
    return {
        "book": grafo.libro_de(escena),
        "chapter": grafo.historia.escenas[escena].capitulo,
        "reading": grafo.lectura.index(escena) if escena in grafo.lectura else None,
        "story": grafo.puesto.get(escena),
    }


def _fuente(grafo, linea, escena, cita):
    return {"line": linea, "scene": escena, "quote": cita, "file": grafo.en_libro(escena)[0] or grafo.archivo}


def pendientes(grafo):
    """Lo que el escritor ha dejado apuntado como sin resolver, para que ningún motor lo dé por sabido."""
    return [
        {"text": texto, "certainty": SIN_RESOLVER, "source": _fuente(grafo, hecho.linea, hecho.escena, hecho.cita)}
        for texto, hecho in grafo.historia.pendientes
    ]

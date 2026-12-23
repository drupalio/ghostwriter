"""El grafo en Mermaid, DOT, GraphML, JSON-LD y texto."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

from ghostwriter.grafo.elementos import CAPAS, ErrorGrafo

DE_MERMAID = {"#": "#35;", '"': "#quot;", "<": "#lt;", ">": "#gt;", "&": "#amp;"}


def _texto(valor):
    return "" if valor is None else str(valor)


def _por_capas(grafo):
    """[(capa, sus nodos)]"""
    grupos = defaultdict(list)
    for nodo in grafo["nodos"]:
        grupos[nodo.get("capa") or ""].append(nodo)
    return grupos.items()


def _otros_datos(arista, menos):
    return {campo: valor for campo, valor in arista.items() if campo not in menos}


def texto_mermaid(valor):
    return "".join(DE_MERMAID.get(letra, letra) for letra in re.sub(r"\s+", " ", _texto(valor)))


def _id_mermaid(ident):
    """Mermaid solo admite letras sin tilde, números y «_»: lo demás va con su código."""
    return "n_" + "".join(
        letra if letra.isascii() and (letra.isalnum() or letra == "_") else f"_{ord(letra):x}_" for letra in ident
    )


def a_mermaid(vista):
    lineas = ["flowchart LR"]
    for capa, nodos in _por_capas(vista["grafo"]):
        lineas.append(f'  subgraph g_{capa}["{texto_mermaid(CAPAS.get(capa, capa))}"]')
        lineas += [f'    {_id_mermaid(nodo["id"])}["{texto_mermaid(nodo["nombre"])}"]' for nodo in nodos]
        lineas.append("  end")
    for arista in vista["grafo"]["aristas"]:
        de, hacia = _id_mermaid(arista["de"]), _id_mermaid(arista["a"])
        lineas.append(f'  {de} -->|"{texto_mermaid(arista["tipo"])}"| {hacia}')
    return "\n".join(lineas) + "\n"


def _dot(valor):
    return '"' + _texto(valor).replace("\\", "\\\\").replace('"', '\\"') + '"'


def a_dot(vista):
    lineas = [
        f"digraph {_dot(vista.get('titulo', 'grafo'))} {{",
        "  rankdir=LR;",
        "  newrank=true;",  # sin él, Graphviz pierde aristas entre grupos («trouble in init_rank»)
        "  node [shape=box, fontname=Helvetica];",
    ]
    for n, (capa, nodos) in enumerate(_por_capas(vista["grafo"])):
        lineas += [f"  subgraph cluster_{n} {{", f"    label={_dot(CAPAS.get(capa, capa))};"]
        lineas += [f"    {_dot(nodo['id'])} [label={_dot(nodo['nombre'])}];" for nodo in nodos]
        lineas.append("  }")
    for arista in vista["grafo"]["aristas"]:
        lineas.append(f"  {_dot(arista['de'])} -> {_dot(arista['a'])} [label={_dot(arista['tipo'])}];")
    lineas.append("}")
    return "\n".join(lineas) + "\n"


def _xml(valor):
    return xml_escape(_texto(valor), {'"': "&quot;"})


def _datos_xml(**campos):
    return "".join(f'<data key="{clave}">{_xml(valor)}</data>' for clave, valor in campos.items())


def a_graphml(vista):
    lineas = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<graphml xmlns="http://graphml.graphdrawing.org/xmlns">',
        '  <key id="tipo" for="node" attr.name="tipo" attr.type="string"/>',
        '  <key id="nombre" for="node" attr.name="nombre" attr.type="string"/>',
        '  <key id="ncapa" for="node" attr.name="capa" attr.type="string"/>',
        '  <key id="etipo" for="edge" attr.name="tipo" attr.type="string"/>',
        '  <key id="ecapa" for="edge" attr.name="capa" attr.type="string"/>',
        '  <key id="datos" for="edge" attr.name="datos" attr.type="string"/>',
        f'  <graph id="{_xml(vista.get("vista", "grafo"))}" edgedefault="directed">',
    ]
    for nodo in vista["grafo"]["nodos"]:
        datos = _datos_xml(tipo=nodo["tipo"], nombre=nodo["nombre"], ncapa=nodo.get("capa"))
        lineas.append(f'    <node id="{_xml(nodo["id"])}">{datos}</node>')
    for n, arista in enumerate(vista["grafo"]["aristas"]):
        otros = json.dumps(_otros_datos(arista, ("de", "a", "tipo", "capa")), ensure_ascii=False, sort_keys=True)
        datos = _datos_xml(etipo=arista["tipo"], ecapa=arista.get("capa"), datos=otros)
        lineas.append(f'    <edge id="e{n}" source="{_xml(arista["de"])}" target="{_xml(arista["a"])}">{datos}</edge>')
    lineas += ["  </graph>", "</graphml>"]
    return "\n".join(lineas) + "\n"


CONTEXTO_JSONLD = {
    "@vocab": "urn:ghostwriter:vocab#",
    "gw": "urn:ghostwriter:vocab#",
    "id": "@id",
    "type": "@type",
    "nombre": "gw:nombre",
    "tipo": "gw:tipo",
    "capa": "gw:capa",
    "sujeto": {"@id": "gw:sujeto", "@type": "@id"},
    "objeto": {"@id": "gw:objeto", "@type": "@id"},
    "predicado": "gw:predicado",
}


def a_jsonld(vista):
    """La vista como JSON-LD: cada nodo con su URN y cada arista como una afirmación con sus datos (escena, línea,
    cita). El contexto va dentro: no hay que descargar nada."""
    urn = lambda ident: "urn:ghostwriter:" + quote(str(ident), safe="")
    datos = [
        {
            "id": urn(nodo["id"]),
            "type": "Nodo",
            "gw:identificador": nodo["id"],
            "nombre": nodo["nombre"],
            "tipo": nodo["tipo"],
            "capa": nodo.get("capa"),
        }
        for nodo in vista["grafo"]["nodos"]
    ]
    for n, arista in enumerate(vista["grafo"]["aristas"]):
        otros = _otros_datos(arista, ("de", "a", "tipo"))
        datos.append(
            {
                "id": f"urn:ghostwriter:afirmacion:{vista.get('vista', 'grafo')}:{n}",
                "type": "Afirmacion",
                "sujeto": urn(arista["de"]),
                "predicado": arista["tipo"],
                "objeto": urn(arista["a"]),
                **{f"gw:{campo}": valor for campo, valor in otros.items() if valor is not None},
            }
        )
    return json.dumps({"@context": CONTEXTO_JSONLD, "@graph": datos}, ensure_ascii=False, indent=2) + "\n"


def a_texto(vista):
    lineas = [vista["titulo"], vista.get("subtitulo", "")]
    for bloque in vista.get("bloques", []):
        lineas += ["", bloque["h"]]
        for linea in bloque["lineas"]:  # hecha de texto y de enlaces
            lineas.append("  " + "".join(trozo if isinstance(trozo, str) else trozo["t"] for trozo in linea))
    return "\n".join(linea for linea in lineas if linea is not None) + "\n"


EXPORTADORES = {
    "mermaid": a_mermaid,
    "dot": a_dot,
    "graphml": a_graphml,
    "jsonld": a_jsonld,
    "texto": a_texto,
    "json": lambda vista: json.dumps(vista, ensure_ascii=False, indent=2, default=sorted) + "\n",
}
EXTENSION = {"mermaid": "mmd", "dot": "dot", "graphml": "graphml", "jsonld": "jsonld", "json": "json", "texto": "txt"}


def exportar(vista, formato):
    if formato not in EXPORTADORES:
        raise ErrorGrafo(f"no sé exportar a «{formato}»: {', '.join(EXPORTADORES)}")
    return EXPORTADORES[formato](vista)

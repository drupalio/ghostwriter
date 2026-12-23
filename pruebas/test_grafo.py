"""El grafo de grafos de Ghostwriter: capas, vistas, filtros, exportaciones y rutas del servidor."""

from __future__ import annotations

import http.client
import json
import threading
import xml.etree.ElementTree as ET

import pytest
from comun import RAIZ

from ghostwriter.grafo import abrir, formatos, tiempo
from ghostwriter.grafo.elementos import CAPAS, ErrorGrafo
from ghostwriter.grafo.filtro import Filtro
from ghostwriter.grafo.formatos import EXPORTADORES
from ghostwriter.lenguaje import lectura
from ghostwriter.manuscrito import anotaciones
from ghostwriter.web.servidor import Servidor


@pytest.fixture(scope="module")
def valdemora():
    return abrir.de_archivo(RAIZ / "valdemora.ghost")


def textos(bloque):
    """Las líneas de un bloque como texto plano."""
    return ["".join(t if isinstance(t, str) else t["t"] for t in linea) for linea in bloque["lineas"]]


def bloque(vista, titulo):
    return next(b for b in vista["bloques"] if b["h"] == titulo)


def test_historia_es_un_grafo_de_capas(valdemora):
    v = valdemora.ver("historia")
    assert v["titulo"] == "Las horas de Valdemora"
    ids = {n["id"] for n in v["grafo"]["nodos"]}
    assert ids == {"capa:" + c for c in CAPAS}
    puentes = v["grafo"]["aristas"]
    assert puentes and all(a["simetrica"] and a["peso"] == a["comunes"] > 0 for a in puentes)
    # cada escena del libro sale en la lista de capítulos
    escenas = {
        t["t"]
        for linea in bloque(v, "Capítulos")["lineas"]
        for t in linea
        if isinstance(t, dict) and t["ir"].startswith("escena:")
    }
    assert escenas == set(valdemora.libro.escenas)


def test_escena_con_estado_y_salto_al_texto(valdemora):
    v = valdemora.ver("escena", "12")
    assert v["escena"] == "12" and v["titulo"] == "12. La helada"
    pasa = textos(bloque(v, "Qué pasa"))
    assert any("escape se destruye" in linea for linea in pasa)
    # cada cosa que pasa lleva al editor, a una línea de esa escena
    editar = [
        t["editar"] for linea in bloque(v, "Qué pasa")["lineas"] for t in linea if isinstance(t, dict) and "editar" in t
    ]
    assert editar and all(e == "12" for e, _ in editar)
    texto, _ = anotaciones.combinar(
        lectura.leer_archivo(RAIZ / "valdemora.ghost"), (RAIZ / "valdemora.md").read_text(encoding="utf-8")
    )
    lineas = texto.splitlines()
    assert any(lineas[linea - 1].strip().startswith("destruye escape") for _, linea in editar)
    al_empezar = " ".join(textos(bloque(v, "Al empezar la escena")))
    assert "Julia: ha muerto" in al_empezar
    assert {e["t"] for e in v["enlaces"]} == {"← escena 11", "escena 13 →"}


def test_el_estado_coincide_con_el_nucleo(valdemora):
    for eid in valdemora.libro.escenas:
        sit = valdemora.nucleo.situacion.get(eid, {})
        est = tiempo.estado(valdemora, eid)["personajes"]
        for p in valdemora.historia.personajes:
            assert bool(sit.get(p, {}).get("muerto")) == bool(est.get(p, {}).get("muerto")), (eid, p)
            if est.get(p, {}).get("muerto"):
                assert "sabe" not in est[p]  # un muerto no sabe nada nuevo


def test_ficha_de_un_personaje(valdemora):
    v = valdemora.ver("ficha", "personaje:Clara")
    nombres = [b["h"] for b in v["bloques"]]
    assert "Por dentro" in nombres and any(h.startswith("Sale en ") for h in nombres)
    assert any(n.get("foco") and n["id"] == "personaje:Clara" for n in v["grafo"]["nodos"])
    # en la ficha de un personaje no se repite «está» en cada escena: eso va en «Sale en»
    assert not any("está" in linea for b in v["bloques"] if b["h"] == "Personajes" for linea in textos(b))
    lejos = valdemora.ver("ficha", "personaje:Clara", Filtro(profundidad=2))
    assert len(lejos["grafo"]["nodos"]) > len(v["grafo"]["nodos"])


@pytest.mark.parametrize(
    "vista,args",
    [
        ("capa", "saber"),
        ("capitulo", "IV. La finca"),
        ("ficha", "objeto:cuaderno"),
        ("ficha", "hilo:maquinaria"),
        ("ficha", "lugar:Torre"),
        ("relacion", "personaje:Clara|personaje:Inés"),
    ],
)
def test_vistas(valdemora, vista, args):
    v = valdemora.ver(vista, args)
    assert v["bloques"] and v["grafo"]["nodos"]
    ids = {n["id"] for n in v["grafo"]["nodos"]}
    assert all(a["de"] in ids and a["a"] in ids for a in v["grafo"]["aristas"])
    for b in v["bloques"]:  # todo enlace lleva a algo que existe
        for linea in b["lineas"]:
            for t in linea:
                if isinstance(t, dict) and "ir" in t:
                    assert t["ir"] in valdemora.nodos, t


def test_periodo_y_capas_ocultas(valdemora):
    todo = valdemora.ver("capa", "personajes")
    corto = valdemora.ver("capa", "personajes", Filtro("2025-12-05", "2025-12-06"))
    escenas = lambda v: {n["id"] for n in v["grafo"]["nodos"] if n["tipo"] == "escena"}
    assert escenas(corto) < escenas(todo)
    for n in escenas(corto):  # lo que queda puede pasar en esas fechas
        a, b = tiempo.fechas_escritas(valdemora, n.split(":", 1)[1]) or (None, None)
        assert a is None or (a.isoformat() <= "2025-12-06" and b.isoformat() >= "2025-12-05")
    sin = valdemora.ver("ficha", "personaje:Clara", Filtro(ocultar="saber,objetos"))
    assert not {a["capa"] for a in sin["grafo"]["aristas"]} & {"saber", "objetos"}
    assert sin["filtros"]["ocultar"] == ["objetos", "saber"]


@pytest.mark.parametrize(
    "filtro",
    [
        dict(desde="hola"),
        dict(ocultar="nada"),
        dict(profundidad=9),
        dict(profundidad="dos"),
        dict(desde="2025-12-08", hasta="2025-12-01"),
    ],
)
def test_filtros_invalidos(filtro):
    with pytest.raises(ErrorGrafo):
        Filtro(**filtro)


def test_errores_claros(valdemora):
    with pytest.raises(ErrorGrafo, match="búscalo"):
        valdemora.ver("ficha", "personaje:Nadie")
    with pytest.raises(ErrorGrafo, match="no hay vista"):
        valdemora.ver("universo")


def test_buscar_sin_acentos(valdemora):
    assert "personaje:Tomás" in [x["id"] for x in valdemora.buscar("tomas")]
    assert [x["id"] for x in valdemora.buscar("MAQUI")][:2] == ["objeto:maquinaria", "hilo:maquinaria"]
    assert valdemora.buscar("") == []


@pytest.mark.parametrize("formato", list(EXPORTADORES))
def test_exportar(valdemora, formato):
    v = valdemora.ver("escena", "12")
    t = formatos.exportar(v, formato)
    if formato in ("json", "jsonld"):
        d = json.loads(t)
        assert ("@context" in d) == (formato == "jsonld")
    elif formato == "graphml":
        raiz = ET.fromstring(t)
        assert raiz.tag.endswith("graphml")
    elif formato == "mermaid":
        assert t.startswith("flowchart")
    elif formato == "dot":
        assert t.startswith("digraph")
    else:
        assert "12. La helada" in t


def test_es_determinista():
    a, b = abrir.de_archivo(RAIZ / "valdemora.ghost"), abrir.de_archivo(RAIZ / "valdemora.ghost")
    for vista, args in [("historia", None), ("ficha", "personaje:Clara"), ("escena", "19")]:
        assert json.dumps(a.ver(vista, args), sort_keys=True) == json.dumps(b.ver(vista, args), sort_keys=True)


def test_historia_minima_sin_manuscrito(tmp_path):
    (tmp_path / "h.ghost").write_text('personaje A\nlugar X\nescena 1 "uno"\n  en X\n  presentes A\n', encoding="utf-8")
    gr = abrir.de_archivo(tmp_path / "h.ghost")
    v = gr.ver("escena", "1")
    assert v["titulo"] == "1. uno" and {n["id"] for n in v["grafo"]["nodos"]} >= {"escena:1", "lugar:X", "personaje:A"}
    assert gr.ver("historia")["grafo"]["nodos"]


def test_rutas_del_grafo(tmp_path):
    for nombre in ("valdemora.ghost", "valdemora.md"):
        (tmp_path / nombre).write_bytes((RAIZ / nombre).read_bytes())
    s = Servidor(tmp_path, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    p = s.server_address[1]

    def pedir(ruta, cabeceras=None):
        c = http.client.HTTPConnection("127.0.0.1", p, timeout=30)
        c.request("GET", ruta, headers=cabeceras or {})
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()

    try:
        st, _, cuerpo = pedir("/api/grafo?archivo=valdemora.ghost&vista=ficha&args=personaje:Clara&ocultar=saber")
        d = json.loads(cuerpo)
        assert st == 200 and d["titulo"] == "Clara" and d["filtros"]["ocultar"] == ["saber"]
        st, _, cuerpo = pedir("/api/grafo_buscar?archivo=valdemora.ghost&q=ines")
        assert st == 200 and json.loads(cuerpo)[0]["id"] == "personaje:Inés"
        st, cab, cuerpo = pedir("/api/grafo_exportar?archivo=valdemora.ghost&vista=escena&args=12&formato=graphml")
        assert st == 200 and "valdemora-escena.graphml" in cab["Content-Disposition"]
        ET.fromstring(cuerpo)
        st, _, cuerpo = pedir("/api/grafo?archivo=valdemora.ghost&desde=ayer")
        assert st == 400 and "fecha no válida" in json.loads(cuerpo)["error"]
        st, _, cuerpo = pedir("/api/grafo_exportar?archivo=valdemora.ghost&formato=exe")
        assert st == 400
        st, _, _ = pedir("/api/grafo?archivo=../fuera.ghost")
        assert st == 400
        st, _, _ = pedir("/api/grafo?archivo=valdemora.ghost", {"Host": "otro.ejemplo"})
        assert st == 403
    finally:
        s.shutdown()


def test_la_relacion_dice_como_cambia_lo_que_sienten(valdemora):
    d = valdemora.ver("relacion", "personaje:Clara|personaje:Inés")
    assert d["titulo"] == "Clara e Inés"
    lineas = next(b["lineas"] for b in d["bloques"] if b["h"] == "Lo que sienten y cómo cambia")
    texto = "".join(t if isinstance(t, str) else t["t"] for t in lineas[0])
    assert texto == (
        "Clara hacia Inés. Al principio: devoción, confianza ciega → Desde la escena 13: simpatía, confianza "
        "muy poca (porque le ocultó la venta veinte años) → Desde la escena 19: cariño, confianza neutra "
        "(porque trabajan juntas toda la noche)"
    )

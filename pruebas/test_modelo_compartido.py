"""Lo que comparten los tres motores: el grafo con su certeza y su procedencia, los contratos y el almacén."""

from __future__ import annotations

import json

import pytest
from comun import RAIZ

from ghostwriter.almacen import grafos
from ghostwriter.almacen.base import Almacen
from ghostwriter.contratos import contratos, esquema
from ghostwriter.grafo import abrir, modelo
from ghostwriter.grafo.grafo import Grafo
from ghostwriter.lenguaje import lazos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.nucleo.nucleo import Nucleo

BASE = """personaje Ana
personaje Eva
lugar Casa
institucion Banco "el banco del pueblo"
tema culpa "lo que se hereda"
secreto carta "la carta es falsa"
relacion Ana "hermana de" Eva
relacion Ana "trabaja en" Banco
narra Ana
escena 1 "Uno"
  en Casa
  presentes Ana, Eva
  trata culpa
  descubre Ana carta | "La carta era falsa."
escena 2 "Dos"
  presentes Eva  #?
  sufre Eva "fiebre" #??
  pendiente "¿Quién escribió la carta?"
"""


def grafo(texto):
    return Grafo(Nucleo(lectura.leer(texto)), None, "prueba.ghost")


def por(modelo, **campos):
    (una,) = [r for r in modelo["relations"] if all(r[campo.rstrip("_")] == valor for campo, valor in campos.items())]
    return una


def test_cada_elemento_dice_de_donde_sale_y_cuanto_fiarse():
    m = modelo.exportar(grafo(BASE))
    nodos = {nodo["id"]: nodo for nodo in m["nodes"]}
    assert {nodos[i]["type"] for i in ("institucion:Banco", "tema:culpa")} == {"institution", "theme"}
    assert por(m, from_="personaje:Ana", to="personaje:Eva")["kind"] == "kinship"
    assert por(m, from_="personaje:Ana", to="institucion:Banco")["kind"] == "bond"
    sabe = por(m, type="descubre")
    assert sabe["certainty"] == "CONFIRMED" and sabe["position"]["story"] == 0
    assert sabe["sources"] == [{"line": 14, "scene": "1", "quote": "La carta era falsa.", "file": "prueba.ghost"}]
    assert por(m, type="está", from_="escena:2")["certainty"] == "INFERRED"  # lo propuso la IA
    assert por(m, type="sufre")["certainty"] == "UNCERTAIN"  # el escritor no lo tiene decidido
    (falta,) = modelo.pendientes(grafo(BASE))
    assert falta["certainty"] == "UNRESOLVED" and falta["source"]["line"] == 18


def test_los_id_no_cambian_al_mover_lineas():
    m, otro = modelo.exportar(grafo(BASE)), modelo.exportar(grafo("# un comentario\n\n" + BASE))
    assert [r["id"] for r in m["relations"]] == [r["id"] for r in otro["relations"]]
    assert len({r["id"] for r in m["relations"]}) == len(m["relations"])


def test_los_ejemplos_cumplen_el_contrato():
    for archivo in ("valdemora.ghost", "novela/triaca.ghost"):
        m = modelo.exportar(abrir.de_archivo(RAIZ / archivo))
        assert contratos.comprobar("modelo-narrativo", json.loads(json.dumps(m))) == m


def test_un_mensaje_que_no_cumple_el_contrato_no_pasa():
    m = modelo.exportar(grafo(BASE))
    with pytest.raises(contratos.ContratoRoto, match="se esperaba un mensaje"):
        contratos.comprobar("modelo-narrativo", {**m, "contract": "otro"})
    with pytest.raises(contratos.ContratoRoto, match="versión 2"):
        contratos.comprobar("modelo-narrativo", {**m, "version": "2.0"})
    m["nodes"][0]["certainty"] = "quizá"
    with pytest.raises(contratos.ContratoRoto, match=r"nodes\[0\].certainty: 'quizá' no es uno de"):
        contratos.comprobar("modelo-narrativo", m)
    forma = {"type": "object", "required": ["a"], "properties": {"a": {"type": "number", "maximum": 1}}}
    assert esquema.errores({}, forma) == ["$: falta «a»"]
    assert esquema.errores({"a": 2}, forma) == ["$.a: es mayor que 1"]
    assert esquema.errores({"a": True}, forma) == ["$.a: se esperaba number"]


def test_todos_los_contratos_tienen_su_esquema():
    for nombre, version in contratos.VERSION.items():
        forma = contratos.esquema(nombre, version.partition(".")[0])
        assert forma["properties"]["contract"]["const"] == nombre


def test_el_grafo_guardado_recuerda_que_ha_cambiado(tmp_path):
    almacen = Almacen(tmp_path)
    total = grafos.recordar(almacen, "h.ghost", modelo.exportar(grafo(BASE)), "2026-01-01")
    assert total > 10 and grafos.recordar(almacen, "h.ghost", modelo.exportar(grafo(BASE)), "2026-01-02") == 0
    # mover la línea no es un cambio; llamarla de otra manera, sí
    otro = "# nada\n" + BASE.replace("el banco del pueblo", "una caja de ahorros").replace("  trata culpa\n", "")
    grafos.recordar(almacen, "h.ghost", modelo.exportar(grafo(otro)), "2026-01-03")
    banco = grafos.historial(almacen, "h.ghost", "institucion:Banco")["institucion:Banco"]
    assert [(c["when"], c["what"]) for c in banco] == [("2026-01-01", "added"), ("2026-01-03", "changed")]
    assert banco[1]["after"]["attributes"]["que"] == "una caja de ahorros"
    que = [cambio["what"] for cambios in grafos.historial(almacen, "h.ghost").values() for cambio in cambios[1:]]
    assert sorted(que) == ["changed", "removed"]
    con_historial = modelo.exportar(grafo(otro), grafos.historial(almacen, "h.ghost"))
    assert next(n for n in con_historial["nodes"] if n["id"] == "institucion:Banco")["history"] == banco


def test_que_clase_de_lazo_es():
    assert [lazos.clase(x) for x in ("hermana de", "Cuñada de", "enemigo de", "amiga de", "socia de")] == [
        "kinship",
        "kinship",
        "enmity",
        "friendship",
        "bond",
    ]
    assert (lazos.papel("madre de"), lazos.papel("hija mayor de"), lazos.papel("jefa de")) == ("parent", "child", None)


def test_quien_narra_solo_cuenta_lo_que_vive():
    n = Nucleo(lectura.leer(BASE))
    avisos = [texto for texto, _ in n.sin_explicar]
    assert any("Ana cuenta la escena 2 y no está en ella" in texto for texto in avisos)
    adrede = Nucleo(lectura.leer(BASE + '  intencional narrador "lo imagina"\n'))
    assert not any("cuenta la escena" in texto for texto, _ in adrede.sin_explicar)
    de_eva = Nucleo(lectura.leer(BASE + "  narra Eva\n"))  # en esta escena, otra narradora
    assert not any("cuenta la escena" in texto for texto, _ in de_eva.sin_explicar)
    piensa = Nucleo(lectura.leer(BASE.replace("  trata culpa\n", "  aparte Eva\n")))
    assert any("Eva dice un aparte en la escena 1, que cuenta Ana" in texto for texto, _ in piensa.sin_explicar)
    assert any("El tema «culpa»" in texto for texto, _ in piensa.abiertos)  # se declaró y no aparece


def test_errores_de_las_palabras_nuevas():
    for linea, motivo in (("trata odio", "tema sin declarar"), ("narra Banco", "personaje sin declarar")):
        with pytest.raises(ErrorGhost, match=motivo):
            lectura.leer(BASE + f"  {linea}\n")
    with pytest.raises(ErrorGhost, match="un solo «narra"):
        lectura.leer(BASE + "  narra Eva\n  narra Ana\n")

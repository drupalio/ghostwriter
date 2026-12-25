"""Una tesis se escribe como un ensayo, con las mismas pruebas, y va por capítulos."""

from __future__ import annotations

import copy
from dataclasses import replace

import pytest
from test_ensayo import GHOST, PLAN, TEMA, banco, ensayista, idea, leida, texto  # noqa: F401  (es el decorado)

from ghostwriter.arnes import texto as manuscrito
from ghostwriter.arnes.plan import con_lo_del_autor
from ghostwriter.escritor.tesis import INVESTIGADOR, Traduccion
from ghostwriter.lenguaje import lectura

UNA, OTRA = PLAN["secciones"]
POR_CAPITULOS = {
    "titulo": PLAN["titulo"],
    "tesis": PLAN["tesis"],
    "capitulos": [
        {"titulo": "La pregunta", "secciones": [UNA]},
        {"titulo": "El trasvase", "secciones": [OTRA]},
        {"titulo": "Vacío", "secciones": []},
    ],
}


def con_tres():
    """El mismo plan con otra sección, para que haya los capítulos que hacen falta."""
    plan = copy.deepcopy(POR_CAPITULOS)
    plan["capitulos"][2] = {"titulo": "La respuesta", "secciones": [{**copy.deepcopy(UNA), "titulo": "Qué falta"}]}
    plan["capitulos"][2]["secciones"][0]["ideas"][0]["idea"] = "Arreglar la red sale mejor que traer agua"
    return plan


def test_el_plan_va_por_capitulos(idea):  # noqa: F811
    leido = leida(Traduccion(con_tres(), idea, "m", 2), idea)
    assert [escena.capitulo for escena in leido.escenas.values()] == ["La pregunta", "El trasvase", "La respuesta"]


def test_un_capitulo_vacio_no_cuenta_y_se_dice(idea):  # noqa: F811
    errores = " ".join(Traduccion(POR_CAPITULOS, idea, "m", 2).errores)
    assert "tiene 2 capítulos con secciones" in errores


def test_dos_capitulos_no_se_llaman_igual(idea):  # noqa: F811
    plan = con_tres()
    plan["capitulos"][2]["titulo"] = "la pregunta"
    assert any("Hay dos capítulos" in error for error in Traduccion(plan, idea, "m", 2).errores)


@pytest.mark.parametrize("pedidas, vale", [(2, True), (5, True), (6, False)])
def test_puede_haber_alguna_seccion_de_mas_o_de_menos(idea, pedidas, vale):  # noqa: F811
    errores = Traduccion(con_tres(), idea, "m", pedidas).errores
    assert vale != any("secciones y tienen que ser" in error for error in errores)


def test_al_modelo_se_le_dice_cuantos_capitulos(idea):  # noqa: F811
    assert "repartidas en 3 capítulos" in INVESTIGADOR.encargar(replace(idea, escenas=4))
    assert "repartidas en 5 capítulos" in INVESTIGADOR.encargar(replace(idea, escenas=10))


def test_del_encargo_a_la_tesis(banco):  # noqa: F811
    (banco.carpeta / "agua.ghost").write_text(GHOST.replace("genero ensayo", "genero tesis"), encoding="utf-8")
    f = ensayista(banco, con_tres(), prosas=())
    vista = banco.pide("empezar", idea=TEMA, escenas=3)
    assert vista["plan"]["problemas"] == []
    assert [uno["titulo"] for uno in vista["plan"]["plan"]["capitulos"]] == [
        "La pregunta",
        "El trasvase",
        "La respuesta",
    ]
    banco.pide("aprobar")
    ghost = texto(banco, "ghost")
    assert ghost.index('capitulo "La pregunta"') < ghost.index("escena 1") < ghost.index('capitulo "El trasvase"')
    pedido = f.recibidos[-1]["mensajes"][-1]["content"]
    assert "Capítulo «La pregunta»" in pedido and "del capítulo «La pregunta»" in pedido


def test_al_publicar_cada_capitulo_lleva_su_titulo(banco, idea):  # noqa: F811
    ghost = con_lo_del_autor(Traduccion(con_tres(), idea, "m", 2).ghost, GHOST.replace("genero ensayo", "genero tesis"))
    con_su_texto = ghost.replace("genero tesis", 'genero tesis\nmanuscrito "agua.md"')
    (banco.carpeta / "agua.ghost").write_text(con_su_texto, encoding="utf-8")
    prosas = {"1": "Uno.", "2": "Dos.", "3": "Tres."}
    (banco.carpeta / "agua.md").write_text(manuscrito.montar(lectura.leer(con_su_texto), prosas), encoding="utf-8")
    publicado = banco.taller.historias.publicable({"archivo": "agua.ghost"})[1]
    titulos = [linea for linea in publicado.split("\n") if linea.startswith("#")]
    assert titulos[1:4] == ["## La pregunta", f"### {UNA['titulo']}", "## El trasvase"]

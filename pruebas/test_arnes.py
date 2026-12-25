"""El arnés: el plan como obligaciones, y las herramientas con las que un modelo escribe una novela."""

from __future__ import annotations

import io
import json
import re
import shutil

import pytest
from comun import RAIZ

from ghostwriter.arnes import mcp
from ghostwriter.arnes.arnes import Arnes
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.terminal import principal
from ghostwriter.versiones import repositorio


def bloques():
    """La teoría y las dos escenas del ejemplo de ARNES.md: si la guía cambia, la prueba la sigue."""
    return re.findall(r"```\n(.*?)```", (RAIZ / "ARNES.md").read_text(encoding="utf-8"), re.S)[:3]


@pytest.fixture
def proyecto(tmp_path):
    a = Arnes(tmp_path)
    a.nuevo("carta", "La última carta")
    teoria, _, _ = bloques()
    assert a.declarar("carta", teoria)["aceptada"]
    return a


BASE = """historia "x"
personaje Ana
personaje Luis
lugar Casa
objeto llave en Casa
hilo carta "¿Quién mandó la carta?"
"""


def test_debe_es_una_obligacion_y_no_un_hecho():
    h = lectura.leer(BASE + 'escena 1 "Uno"\n  debe muere Luis\nescena 2 "Dos"\n  presentes Luis\n')
    n = Nucleo(h)
    assert not n.conflictos  # «debe muere» no mata a nadie todavía
    assert [(e, t) for e, t, _ in n.por_escribir] == [("1", "muere Luis")]


def test_debe_se_cumple_con_una_linea_que_empieza_igual():
    t = (
        BASE
        + """escena 1 "Uno"
  debe coge Ana llave
  debe presentes Ana, Luis
  debe abre carta
  en Casa
  presentes Ana
  presentes Luis
  coge Ana llave porque "estaba en la mesa"
"""
    )
    assert [x[1] for x in Nucleo(lectura.leer(t)).por_escribir] == ["abre carta"]


def test_debe_avisa_de_una_errata_en_el_plan():
    with pytest.raises(ErrorGhost, match="personaje sin declarar: Pepe"):
        lectura.leer(BASE + 'escena 1 "Uno"\n  debe muere Pepe\n')
    with pytest.raises(ErrorGhost, match="debe HECHO"):
        lectura.leer(BASE + 'escena 1 "Uno"\n  debe hola\n')
    with pytest.raises(ErrorGhost, match="dentro de una escena"):
        lectura.leer(BASE + "debe muere Luis\n")


def test_el_ejemplo_de_la_guia_compila(proyecto):
    _, e1, e2 = bloques()
    r = proyecto.escribir("carta", "1", e1)
    assert r["guardado"] and r["compila"] and all(x["cumplido"] for x in r["plan"]) and not r["pistas"]
    assert r["siguiente"] == "2"
    r = proyecto.escribir("carta", 2, e2)
    assert r["compila"] and all(x["cumplido"] for x in r["plan"]) and not r["en_esta_escena"]
    c = proyecto.comprobar("carta")
    assert c["compila"] and not c["completa"] and c["escritas"] == 2
    assert [p["clase"] for p in c["pendiente"]] == ["abierto"]  # el hilo de la firma queda sin cerrar


def test_el_plan_es_la_lista_de_lo_pendiente(proyecto):
    c = proyecto.comprobar("carta")
    faltan = [p["falta"] for p in c["pendiente"] if p["clase"] == "plan"]
    assert "revela Marcos venta a Elena" in faltan and c["escritas"] == 0


def test_estado_dice_como_esta_todo_y_que_pide_el_plan(proyecto):
    _, e1, _ = bloques()
    proyecto.escribir("carta", "1", e1)
    s = proyecto.estado("carta", "2")
    assert s["anterior"]["escena"] == "1" and "nueve años" in s["anterior"]["final"]
    assert {x["hecho"] for x in s["plan"]} >= {"en Casa", "coge Elena sobre"}
    marcos = next(x for x in s["gente"] if x["personaje"] == "Marcos")
    assert "Marcos ha vendido la casa" in marcos["sabe"]


def test_las_lineas_de_escena_del_principio_siguen_siendo_anotaciones(proyecto):
    _, e1, _ = bloques()
    assert e1.startswith("::")
    proyecto.escribir("carta", "1", e1)
    limpio = proyecto.leer("carta", "1")["texto"]
    assert "::" not in limpio and limpio.startswith("El tren")
    assert not proyecto.escribir("carta", "1", e1)["pistas"]  # el «cuando» cuenta


def test_una_contradiccion_se_guarda_y_se_dice(proyecto):
    _, e1, e2 = bloques()
    proyecto.escribir("carta", "1", e1)
    r = proyecto.escribir("carta", "2", e2 + "\nTenía cincuenta años[[edad Elena 50]].")
    assert r["guardado"] and not r["compila"]
    choque = r["en_esta_escena"][0]
    assert choque["clase"] == "contradiccion" and "50 años" in choque["motivo"]
    assert any(x["donde"] == "teoria" and "nace 1990" in x["hecho"] for x in choque["hechos"])


def test_el_ensayo_no_guarda(proyecto, tmp_path):
    _, e1, _ = bloques()
    antes = (tmp_path / "carta.md").read_text(encoding="utf-8")
    r = proyecto.escribir("carta", "1", e1, ensayo=True)
    assert not r["guardado"] and r["compila"]
    assert (tmp_path / "carta.md").read_text(encoding="utf-8") == antes


def test_una_anotacion_ilegible_no_se_guarda_y_dice_donde(proyecto, tmp_path):
    antes = (tmp_path / "carta.md").read_text(encoding="utf-8")
    r = proyecto.escribir("carta", "1", "Elena llegó.\nLo cogió[[coge Elena]].")
    assert not r["guardado"] and r["escena"] == "1" and r["anotacion"] == "[[coge Elena]]"
    assert r["linea_en_escena"] == 2 and "coge PERSONAJE OBJETO" in r["error"]
    assert (tmp_path / "carta.md").read_text(encoding="utf-8") == antes


def test_la_prosa_no_lleva_estructura_ni_escenas_fuera_del_plan(proyecto):
    for mala in ("Hola.\n## Capítulo", "Hola.\n***\nAdiós.", "**3.** Hola."):
        with pytest.raises(ErrorGhost, match="no lleva títulos"):
            proyecto.escribir("carta", "1", mala)
    with pytest.raises(ErrorGhost, match="no está en el plan"):
        proyecto.escribir("carta", "7", "Hola.")


def test_declarar_no_pierde_texto_ni_acepta_errores(proyecto):
    teoria, e1, _ = bloques()
    proyecto.escribir("carta", "1", e1)
    sin_1 = re.sub(r'(?s)escena 1 ".*?(?=escena 2)', "", teoria)
    r = proyecto.declarar("carta", sin_1)
    assert not r["aceptada"] and "ya tienen texto" in r["error"]
    r = proyecto.declarar("carta", teoria + "  debe muere Pepe\n")
    assert not r["aceptada"] and r["donde"] == "teoria" and "Pepe" in r["error"]


def test_declarar_cambia_capitulos_y_conserva_el_texto(proyecto, tmp_path):
    teoria, e1, e2 = bloques()
    proyecto.escribir("carta", "1", e1)
    proyecto.escribir("carta", "2", e2)
    nueva = teoria.replace('escena 2 "La casa"', 'capitulo "II. La casa"\nescena 2 "La casa"')
    assert proyecto.declarar("carta", nueva)["aceptada"]
    md = (tmp_path / "carta.md").read_text(encoding="utf-8")
    assert "## II. La casa" in md and "Vendí la casa en mayo" in md
    assert 'manuscrito "carta.md"' in (tmp_path / "carta.ghost").read_text(encoding="utf-8")


def test_quitar_el_texto_y_deshacer(proyecto):
    _, e1, _ = bloques()
    proyecto.escribir("carta", "1", e1)
    assert proyecto.escribir("carta", "1", "")["guardado"]
    assert proyecto.comprobar("carta")["escritas"] == 0
    assert proyecto.deshacer("carta")["escritas"] == 1


def test_las_pistas_ven_lo_que_el_nucleo_no_ve(proyecto):
    r = proyecto.escribir(
        "carta", "2", "Marcos y Elena hablaron en la casa[[en Casa]]. Marcos fregaba.\n:: presentes Elena"
    )
    pistas = " ".join(r["pistas"])
    assert "Sin anotar: cuando" in pistas and "nombra varias veces a Marcos" in pistas


def test_las_pistas_no_cuentan_a_quien_solo_sale_en_los_dialogos(proyecto):
    r = proyecto.escribir(
        "carta",
        "2",
        ":: presentes Elena\n—Marcos vendió la casa —dijo Elena—. Marcos, siempre "
        "Marcos.\nLeyó «para Marcos» en el sobre[[en Casa]].",
    )
    assert not any("Marcos" in p for p in r["pistas"])


def test_meter_y_mover_escenas_renumera_y_el_texto_sigue_a_su_escena(proyecto, tmp_path):
    teoria, e1, e2 = bloques()
    proyecto.escribir("carta", "1", e1)
    proyecto.escribir("carta", "2", e2)
    nueva = teoria.replace('escena 2 "La casa"', 'escena 1b "El andén"\n  debe en Estación\nescena 2 "La casa"')
    r = proyecto.declarar("carta", nueva)
    assert r["aceptada"] and r["renumeradas"] == {"1b": "2", "2": "3"}
    assert "Vendí la casa" in proyecto.leer("carta", "3")["texto"]
    assert "tras 1" in proyecto.leer("carta", "3", anotado=True)["texto"]  # la referencia a la 1 no cambia
    assert r["escenas"][1] == {
        "escena": "2",
        "titulo": "El andén",
        "capitulo": "I. La vuelta",
        "escrita": False,
        "palabras": 0,
        "falta": ["en Estación"],
    }
    # A mano, no: el texto de la 3 («La casa») quedaría debajo de otro título.
    a_mano = (
        proyecto.teoria("carta")["teoria"]
        .replace('escena 3 "La casa"', 'escena 4 "La casa"')
        .replace('escena 2 "El andén"', 'escena 3 "El andén"\nescena 2 "Otra"')
    )
    r = proyecto.declarar("carta", a_mano)
    assert not r["aceptada"] and "No renumeres a mano" in r["error"]


def test_renumerar_no_pierde_los_trasfondos_ni_lo_anotado_en_el_texto(proyecto):
    teoria, e1, e2 = bloques()
    pasado = 'trasfondo firma "Marcos firma"\n  cuando 2001-05-01\n\ncapitulo "I. La vuelta"'
    teoria = teoria.replace('capitulo "I. La vuelta"', pasado, 1)
    assert proyecto.declarar("carta", teoria)["aceptada"]
    proyecto.escribir("carta", "1", ":: tras firma\n" + e1)
    proyecto.escribir("carta", "2", e2)
    r = proyecto.declarar("carta", teoria.replace('escena 1 "', 'escena 0b "Antes"\nescena 1 "', 1))
    assert r["aceptada"] and r["renumeradas"] == {"0b": "1", "1": "2", "2": "3"}
    assert ":: tras firma" in proyecto.leer("carta", "2", anotado=True)["texto"]
    assert ":: tras 2" in proyecto.leer("carta", "3", anotado=True)["texto"]


def test_el_servidor_mcp_habla_json_rpc(proyecto):
    mensajes = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "comprobar", "arguments": {"proyecto": "carta"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "escribir", "arguments": {"proyecto": "carta", "escena": "9", "prosa": "x"}},
        },
        {"jsonrpc": "2.0", "id": 5, "method": "nada"},
    ]
    salida = io.StringIO()
    mcp.servidor_mcp(proyecto, io.StringIO("\n".join(map(json.dumps, mensajes)) + "\n"), salida)
    r = [json.loads(linea) for linea in salida.getvalue().splitlines()]
    assert [x["id"] for x in r] == [1, 2, 3, 4, 5]  # la notificación no se contesta
    assert r[0]["result"]["capabilities"] == {"tools": {}}
    assert {t["name"] for t in r[1]["result"]["tools"]} >= {"declarar", "escribir", "estado", "comprobar"}
    assert json.loads(r[2]["result"]["content"][0]["text"])["compila"]
    assert r[3]["result"]["isError"] and "no está en el plan" in r[3]["result"]["content"][0]["text"]
    assert r[4]["error"]["code"] == -32601


def test_la_guia_incluye_el_lenguaje(proyecto):
    guia = proyecto.guia()["guia"]
    assert "## Cómo se trabaja" in guia and "## Lenguaje `.ghost`" in guia and "soliloquio" in guia


def test_estado_de_una_escena_sin_fecha_se_calcula_tras_la_anterior_o_cuando_se_pida(proyecto):
    _, e1, _ = bloques()
    proyecto.escribir("carta", "1", e1)
    s = proyecto.estado("carta", "2")
    assert "justo después de la escena 1" in s["supuesto"]
    elena = next(x for x in s["gente"] if x["personaje"] == "Elena")
    assert elena["edad"] == "entre 33 y 34 años"  # nace 1990, sin día
    s = proyecto.estado("carta", "2", cuando="2034-11-02 20:00")
    assert next(x for x in s["gente"] if x["personaje"] == "Elena")["edad"] == "entre 43 y 44 años"
    assert "2034-11-02 20:00" in s["supuesto"]
    with pytest.raises(ErrorGhost, match="ya dice cuándo pasa"):
        proyecto.estado("carta", "1", cuando="2030-01-01")


def test_en_una_fabula_el_animal_se_nombra_en_minuscula(proyecto):
    r = proyecto.escribir(
        "carta", "2", ":: tras 1 al menos 1d\n:: presentes Elena\nLa elena abrió la puerta[[en Casa]]."
    )
    assert not [pista for pista in r["pistas"] if "no lo nombra" in pista]


def test_las_pistas_no_piden_presentes_a_los_muertos(proyecto):
    _, e1, _ = bloques()
    proyecto.escribir("carta", "1", e1 + "\nMarcos murió esa noche[[muere Marcos]].")
    r = proyecto.escribir("carta", "2", ":: tras 1 al menos 1d\n:: presentes Elena\nElena enterró a Marcos[[en Casa]].")
    assert not any("nombra a Marcos" in p for p in r["pistas"])


def test_los_ejemplos_de_leyes_y_trasfondo_de_la_guia_compilan():
    leyes, trasfondo = re.findall(r"```\n(.*?)```", (RAIZ / "ARNES.md").read_text(encoding="utf-8"), re.S)[3:5]
    h = lectura.leer('historia "x"\nlugar Torre\n' + leyes)
    assert [linea.nombre for linea in h.leyes] == ["filtro", "amuleto", "corte", "receta"]
    h = lectura.leer(
        'historia "x"\npersonaje Ramón\npersonaje Teresa\nobjeto albarelo de Ramón\nsecreto venta "la vendió"\n'
        + trasfondo
    )
    n = Nucleo(h)
    assert "venta" in h.trasfondos and not n.conflictos


def test_el_trasfondo_no_lleva_texto(proyecto):
    a = proyecto
    teoria = a.teoria("carta")["teoria"].replace(
        'capitulo "I. La vuelta"',
        'trasfondo antes "Marcos firma"\n  cuando 2024-05\n  presentes Marcos\n\ncapitulo "I. La vuelta"',
    )
    assert a.declarar("carta", teoria)["aceptada"]
    with pytest.raises(ErrorGhost, match="es un trasfondo"):
        a.escribir("carta", "antes", "Texto.")
    assert [e["escena"] for e in a.comprobar("carta")["escenas"]] == ["1", "2"]


@pytest.fixture
def ejemplos(tmp_path):
    for n in ("valdemora.ghost", "valdemora.md", "maquinaria.ghost", "maquinaria.md", "cronicas.saga"):
        shutil.copy(RAIZ / n, tmp_path / n)
    return Arnes(tmp_path)


def test_el_grafo_se_recorre_con_los_identificadores_que_devuelve(ejemplos):
    a = ejemplos
    inicio = a.grafo("valdemora")["texto"]
    assert "[capa:tiempo]" in inicio and "8 [escena:8]" in inicio
    for ident in sorted(set(re.findall(r"\[([a-z]+:[^\]]+)\]", inicio))):
        assert a.grafo("valdemora", ident)["texto"].strip(), ident  # todo enlace lleva a algún sitio
    assert "Julia [personaje:Julia] muere" in a.grafo("valdemora", "escena:8")["texto"]
    marzo = a.grafo("valdemora", "capa:tiempo", desde="2004", hasta="2004")["texto"]
    assert "escena:8" in marzo and "escena:12" not in marzo


def test_buscar_impacto_y_errores_del_grafo(ejemplos):
    a = ejemplos
    assert a.buscar("valdemora", "LLAVE")["resultados"] == [{"id": "objeto:llave", "tipo": "objeto", "nombre": "llave"}]
    assert "20. El sueño [escena:20]" in a.impacto("valdemora", "escena:8")["texto"]
    for falla, dice in (
        (lambda: a.grafo("valdemora", "Clara"), "tipo:nombre"),
        (lambda: a.grafo("valdemora", "personaje:Clra"), "búscalo por su nombre"),
        (lambda: a.grafo("nada"), "no existe el proyecto"),
        (lambda: a.grafo("nada.saga"), "no existe la saga"),
        (lambda: a.grafo("../x.saga"), "no existe la saga"),
        (lambda: a.cambios("cronicas.saga"), "de cada libro"),
    ):
        with pytest.raises(ErrorGhost, match=dice):
            falla()


def test_cambios_desde_la_ultima_version(ejemplos):
    a = ejemplos
    if repositorio.sin_git():
        pytest.skip("sin git no hay versiones")
    with pytest.raises(ErrorGhost, match="ninguna versión guardada"):
        a.cambios("valdemora")
    a.taller.versionado.guardar({"archivo": "valdemora.ghost", "titulo": "Primera"})
    ruta = a.carpeta / "valdemora.md"
    texto = ruta.read_text(encoding="utf-8")
    assert "[[muere Julia" in texto
    ruta.write_text(re.sub(r"\[\[muere Julia[^\]]*\]\]", "", texto), encoding="utf-8")
    assert "Julia" in a.cambios("valdemora")["texto"]


def test_una_saga_y_sus_libros(ejemplos):
    a = ejemplos
    for nombre in ("cronicas", "cronicas.saga"):
        r = mcp.llamar(a, "saga", {"saga": nombre})
        assert [x["titulo"] for x in r["libros"]] == ["Las horas de Valdemora", "La maquinaria de Valdemora"]
        assert len(r["avisos"]) == 3 and not r["encajan"]
    assert "Libro 2 de 2" in a.grafo("cronicas.saga", "libro:2")["texto"]
    assert "[escena:L2-3]" in a.grafo("cronicas.saga", "personaje:Julia")["texto"]


def test_las_consultas_por_mcp(ejemplos):
    def pedir(nombre, **args):
        salida = io.StringIO()
        m = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": nombre, "arguments": args}}
        mcp.servidor_mcp(ejemplos, io.StringIO(json.dumps(m) + "\n"), salida)
        return json.loads(salida.getvalue())["result"]

    for nombre, args in (
        ("grafo", {"proyecto": "valdemora", "ver": "escena:8"}),
        ("buscar", {"proyecto": "valdemora", "que": "Clara"}),
        ("impacto", {"proyecto": "cronicas.saga", "que": "personaje:Julia"}),
        ("saga", {"saga": "cronicas"}),
    ):
        assert not pedir(nombre, **args)["isError"], nombre
    r = pedir("impacto", proyecto="valdemora", que="escena:99")
    assert r["isError"] and "99" in r["content"][0]["text"]


def test_las_consultas_desde_la_terminal(ejemplos, capsys):
    def orden(*args):
        assert principal.main(["arnes", str(ejemplos.carpeta), *args]) == 0, args
        return capsys.readouterr().out

    assert json.loads(orden("grafo", "valdemora", "escena:8"))["texto"].startswith("8. ")
    assert json.loads(orden("grafo", "valdemora"))["texto"].startswith("Las horas de Valdemora")
    assert "escena:12" not in orden("grafo", "valdemora", "capa:tiempo", "--desde=2004", "--hasta=2004")
    assert json.loads(orden("buscar", "valdemora", "llave"))["resultados"][0]["id"] == "objeto:llave"
    assert "escena:20" in orden("impacto", "valdemora", "escena:8")
    assert len(json.loads(orden("saga", "cronicas"))["libros"]) == 2
    assert principal.main(["arnes", str(ejemplos.carpeta), "impacto", "valdemora"]) == 2  # le falta de qué
    assert "error" in json.loads(capsys.readouterr().out)

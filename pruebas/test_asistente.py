"""El asistente contesta con el modelo local consultando el grafo: solo lee, mira lo que cuenta y no deja pasar lo que no
existe. Aquí el modelo es fingido: lo que se prueba es lo que hace el programa con lo que diga.
"""

from __future__ import annotations

import json
import shutil
import threading
import time
import urllib.request

import pytest
from comun import RAIZ

from ghostwriter.grafo import para_ia, tiempo
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.ia import ollama
from ghostwriter.ia.asistente import asistente, menciones, saber
from ghostwriter.ia.asistente.asistente import Asistente, Parada
from ghostwriter.ia.asistente.pistas import Pistas
from ghostwriter.ia.asistente.textos import CONSULTA, PASOS, QUITADA
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller.taller import Taller
from ghostwriter.web.servidor import Servidor

EJEMPLOS = ("valdemora.ghost", "valdemora.md", "maquinaria.ghost", "maquinaria.md", "cronicas.saga")


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    c = tmp_path_factory.mktemp("historias")
    for n in EJEMPLOS:
        shutil.copy(RAIZ / n, c / n)
    return c


@pytest.fixture(scope="module")
def taller(carpeta):
    return Taller(carpeta)


def usa(nombre, **args):
    return {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": nombre, "arguments": args}}]}


def dice(texto):
    return {"role": "assistant", "content": texto}


class Modelo:
    """Contesta lo que se le diga, en orden, y guarda lo que ha recibido."""

    def __init__(self, *guion):
        self.guion, self.recibido, self.opciones = list(guion), [], []

    def __call__(self, mensajes, modelo, tope, herramientas=None, pensar=False, **_):
        self.recibido.append([dict(m) for m in mensajes])
        self.opciones.append({"herramientas": herramientas, "pensar": pensar})
        return {"message": self.guion.pop(0)}


@pytest.fixture
def con(monkeypatch):
    def poner(*guion):
        m = Modelo(*guion)
        monkeypatch.setattr(ollama, "charlar", m)
        return m

    return poner


def test_consulta_y_contesta(taller, con):
    m = con(usa("avisos"), dice("Hay una contradicción en la escena 24."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Hay alguna contradicción?")
    assert r == {"texto": "Hay una contradicción en la escena 24.", "dudas": [], "consultas": ["Mira los avisos"]}
    resultado = m.recibido[1][-1]
    assert resultado["role"] == "tool" and "Clara no puede estar en Estación" in resultado["content"]


def test_ninguna_herramienta_escribe(taller, carpeta, con):
    antes = {n: (carpeta / n).read_bytes() for n in EJEMPLOS}
    a = Asistente(taller, "valdemora.ghost")
    nombres = {h["function"]["name"] for h in a.consultas.herramientas}
    assert nombres == {"ver", "buscar", "leer", "estado", "impacto", "avisos", "cambios"}
    for n, args in (
        ("ver", {"que": "historia"}),
        ("buscar", {"nombre": "llave"}),
        ("leer", {"escena": "8"}),
        ("estado", {"escena": "8"}),
        ("impacto", {"que": "escena:8"}),
        ("avisos", {}),
        ("cambios", {}),
    ):
        a.consultas.consultar(n, args)
    for n in ("declarar", "escribir", "guardar", "cambiar", "_vista", "preguntar"):
        assert "No existe la herramienta" in a.consultas.consultar(n, {"proyecto": "valdemora", "teoria": "x"})
    assert {n: (carpeta / n).read_bytes() for n in EJEMPLOS} == antes


def test_le_da_ya_mirado_lo_que_nombra_la_pregunta(taller, con):
    m = con(dice("Lo descubre en la escena 11."), dice("Lo descubre en la escena 11, por la carta."))
    r = Asistente(taller, "valdemora.ghost").preguntar(
        "¿Cuándo descubre Clara que Inés vendió la maquinaria y cómo cambia su relación?"
    )
    assert r["consultas"][0] == "Mira la relación entre Clara e Inés"
    primera = m.recibido[0][-1]["content"]
    assert "confianza muy poca (porque le ocultó la venta" in primera  # cómo cambia su relación
    assert "descubre venta [secreto:venta] · escena 11" in primera  # y el secreto, aunque no lo llame así
    assert primera.endswith("Pregunta: ¿Cuándo descubre Clara que Inés vendió la maquinaria y cómo cambia su relación?")


def test_en_un_porque_lee_donde_se_cuenta(taller, con):
    m = con(dice("Porque no quiere morir con ella."))
    r = Asistente(taller, "cronicas.saga").preguntar("¿Por qué Vidal devuelve la maquinaria?")
    assert r["consultas"][-1] == "Lee la escena 2 del libro 2 y la escena 4 del libro 2"
    assert "No quiero morirme con esto ahí dentro" in m.recibido[0][-1]["content"]
    m = con(dice("Por la carta."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Cómo se entera Clara de la venta?")
    assert r["consultas"][-1] == "Lee las escenas 10 y 11"  # la que descubre Clara, no la de Julia


def test_si_habla_de_una_escena_que_no_ha_mirado_se_la_ensena(taller, con):
    m = con(dice("En la escena 11, Inés se lo confiesa."), dice("En la escena 11, por la carta que le da Lucía."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Cuándo se entera Clara de la venta?")
    assert "carta" in r["texto"] and "confiesa" not in r["texto"]
    assert r["consultas"][-1] == "Comprueba la escena 11 antes de contestar"
    ultima = m.recibido[-1]
    assert "Lucía llegó al taller con un sobre" in ultima[-1]["content"]  # con su texto
    assert not any("se lo confiesa" in x["content"] for x in ultima)  # y sin el borrador delante
    assert m.opciones[-1]["herramientas"] is None


def test_lo_que_sale_en_los_avisos_no_hay_que_volver_a_mirarlo(taller, con):
    m = con(usa("avisos"), dice("Clara no puede estar en la escena 23 y en la escena 24."))
    Asistente(taller, "valdemora.ghost").preguntar("¿Algo que revisar?")
    assert len(m.recibido) == 2


def test_si_contesta_sin_consultar_nada_se_le_pide_que_consulte(taller, con):
    m = con(dice("Seguro que no."), usa("avisos"), dice("Sí, una."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Hay algo que no cuadre?")
    assert r["texto"] == "Sí, una."
    assert m.recibido[1][-1]["content"] == CONSULTA


def test_lo_que_no_existe_se_corrige_y_si_insiste_se_avisa(taller, con):
    con(usa("avisos"), dice("Pasa en la escena 99."), dice("No consta."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Dónde pasa?")
    assert (r["texto"], r["dudas"]) == ("No consta.", [])
    con(usa("avisos"), dice("Lo hace [personaje:Ramón]."), dice("Lo hace [personaje:Ramón] en la escena 99."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Quién lo hace?")
    assert r["dudas"] == ["personaje:Ramón", "escena 99"]


def test_los_errores_del_modelo_vuelven_como_texto(taller):
    a = Asistente(taller, "valdemora.ghost")
    assert a.consultas.consultar("ver", {}) == "Error: a «ver» le falta «que»."
    assert "búscalo por su nombre" in a.consultas.consultar("ver", {"que": "personaje:Clra"})
    assert "no son JSON" in a.consultas.consultar("ver", "{mal")
    assert "no existe" in a.consultas.consultar("leer", {"escena": "99"}) or "Error" in a.consultas.consultar(
        "leer", {"escena": "99"}
    )
    assert a.consultas.consultar("ver", {"que": ["x"]}).startswith("Error")
    assert a.consultas.consultar("ver", None).startswith("Error")


def test_entiende_como_nombra_el_modelo(taller):
    a, s = (Asistente(taller, f) for f in ("valdemora.ghost", "cronicas.saga"))
    for que in ("8", "escena 8", "escena:8", "la escena 8"):
        assert menciones.como_escena(a.novela, que) == "8"
    assert (
        menciones.identificador(a.novela, "clara")
        == menciones.identificador(a.novela, "[personaje:Clara]")
        == "personaje:Clara"
    )
    assert (
        menciones.como_escena(s.novela, "3 del libro 2")
        == menciones.como_escena(s.novela, "escena 3 del libro 2")
        == menciones.como_escena(s.novela, "escena:L2-3")
        == "L2-3"
    )


def test_acaba_aunque_no_pare_de_consultar(taller, con):
    m = con(*[usa("avisos")] * PASOS, dice("Con lo visto: una."))
    r = Asistente(taller, "valdemora.ghost").preguntar("¿Hay algo que revisar?")
    assert r["texto"] == "Con lo visto: una."
    assert m.opciones[-1]["herramientas"] is None


def test_una_charla_larga_suelta_lo_mas_viejo(taller, con, monkeypatch):
    monkeypatch.setattr(asistente, "TOPE_CHARLA", 9000)
    m = con(*[usa("ver", que="personaje:Clara")] * 5, dice("Ya."))
    Asistente(taller, "valdemora.ghost").preguntar("¿Algo?")
    resultados = [x["content"] for x in m.recibido[-1] if x["role"] == "tool"]
    assert resultados[0] == QUITADA and QUITADA not in resultados[-2:]


def test_recuerda_las_preguntas_anteriores(taller, con):
    m = con(usa("avisos"), dice("Sí."))
    antes = [{"pregunta": f"p{i}", "respuesta": f"r{i}"} for i in range(6)]
    Asistente(taller, "valdemora.ghost").preguntar("¿Y ahora?", antes)
    dicho = [x["content"] for x in m.recibido[0][1:]]
    assert dicho == ["p2", "r2", "p3", "r3", "p4", "r4", "p5", "r5", "¿Y ahora?"]


def test_se_puede_parar_y_pensar_mas(taller, con):
    m = con(usa("avisos"), dice("Sí."))
    Asistente(taller, "valdemora.ghost", pensar=True).preguntar("¿Algo?")
    assert all(o["pensar"] for o in m.opciones)
    con(dice("nunca llega"))
    with pytest.raises(Parada):
        Asistente(taller, "valdemora.ghost", sigue=lambda: False).preguntar("¿Algo?")


def test_pregunta_o_respuesta_vacia(taller, con):
    with pytest.raises(ErrorGhost, match="escribe una pregunta"):
        Asistente(taller, "valdemora.ghost").preguntar("   ")
    con(dice(""), dice(""), dice(""), dice(""))
    with pytest.raises(ErrorGhost, match="no ha contestado"):
        Asistente(taller, "valdemora.ghost").preguntar("¿Algo?")


def enlaces(trozos):
    return [(t["t"], t["ir"]) for fila in trozos for t in fila if isinstance(t, dict)]


def plano(trozos):
    return "\n".join("".join(t if isinstance(t, str) else t["t"] for t in fila) for fila in trozos)


def test_enlaces_de_la_respuesta(taller):
    a = Asistente(taller, "valdemora.ghost")
    t = menciones.trozos(
        a.novela,
        "**Clara** relee las escenas 7, 8 y 20 en el Taller.\n\nClara [personaje:Clara], escena 13 [escena:13].",
    )
    assert plano(t) == "Clara relee las escenas 7, 8 y 20 en el Taller.\nClara, escena 13."
    assert enlaces(t) == [
        ("Clara", "personaje:Clara"),
        ("7", "escena:7"),
        ("8", "escena:8"),
        ("20", "escena:20"),
        ("Taller", "lugar:Taller"),
        ("Clara", "personaje:Clara"),
        ("escena 13", "escena:13"),
    ]
    assert (
        plano(menciones.trozos(a.novela, "Sabe el secreto [secreto:olvido]."))
        == "Sabe el secreto «Tomás está perdiendo la memoria»."
    )
    assert enlaces(menciones.trozos(a.novela, "La escena 3 de «Otro libro» y la escena 99")) == []


def test_enlaces_de_una_saga(taller):
    s = Asistente(taller, "cronicas.saga")
    t = menciones.trozos(
        s.novela,
        "Sale en la escena 3 del libro 2, pero murió en la escena 8 de «Las horas de Valdemora» [escena:L1-8]. "
        "También en L2-5.",
    )
    assert enlaces(t) == [
        ("escena 3 del libro 2", "escena:L2-3"),
        ("escena 8 de «Las horas de Valdemora»", "escena:L1-8"),
        ("escena 5 del libro 2", "escena:L2-5"),
    ]
    assert menciones.citadas(s.novela, "En el libro 1, en las escenas 7 y 8. En el libro 2, la escena 3.") == [
        "L1-7",
        "L1-8",
        "L2-3",
    ]


def test_una_saga_se_consulta_por_libros(taller):
    s = Asistente(taller, "cronicas.saga")
    assert {h["function"]["name"] for h in s.consultas.herramientas} == {"ver", "buscar", "leer", "impacto", "avisos"}
    assert "Julia ponía la mesa" in s.consultas.consultar("leer", {"escena": "3 del libro 2"})
    avisos = s.consultas.consultar("avisos", {})
    assert avisos.count("\n- ") == 3 and "ya ha muerto en la 8 de «Las horas de Valdemora»" in avisos
    assert "- Contradicción dentro del libro 1, «Las horas de Valdemora»: Clara no puede estar en Estación" in avisos
    assert "Avisos" in s.consultas.resumen("L2-3")  # al comprobar una escena, también ve lo que choca en ella


def test_historias_con_cualquier_nombre(tmp_path):
    (tmp_path / "sub").mkdir()
    shutil.copy(RAIZ / "valdemora.md", tmp_path / "sub" / "valdemora.md")
    shutil.copy(RAIZ / "valdemora.ghost", tmp_path / "sub" / "Mi novela (2).ghost")
    a = Asistente(Taller(tmp_path), "sub/Mi novela (2).ghost")
    assert "Julia" in a.consultas.consultar("estado", {"escena": "8"}) and "Lucía llegó" in a.consultas.consultar(
        "leer", {"escena": "11"}
    )


def test_destino_de_un_identificador():
    for ident, d in (
        (None, ("historia", None)),
        ("revisar", ("revisar", None)),
        ("capa:tiempo", ("capa", "tiempo")),
        ("escena:8", ("escena", "8")),
        ("impacto:escena:8", ("impacto", "escena:8")),
        ("personaje:Clara", ("ficha", "personaje:Clara")),
    ):
        assert para_ia.destino(ident) == d
    with pytest.raises(ErrorGrafo, match="tipo:nombre"):
        para_ia.destino("Clara")


def test_la_vista_para_un_modelo_dice_a_donde_lleva_cada_nombre(taller):
    t = para_ia.a_ia(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "ficha", "args": "secreto:venta"}))
    assert "Clara [personaje:Clara] descubre venta [secreto:venta] · escena 11 [escena:11]" in t
    assert "ver en el texto" not in t


def test_un_hilo_sin_cerrar_lo_dice(taller):
    def ficha(archivo, i):
        return para_ia.a_ia(taller.grafos.ver({"archivo": archivo, "vista": "ficha", "args": i}))

    assert "No se resuelve en esta historia: queda abierto" in ficha("valdemora.ghost", "hilo:vidal")
    assert "No se resuelve" not in ficha("valdemora.ghost", "hilo:carta")
    assert "No se resuelve" not in ficha("cronicas.saga", "hilo:vidal")  # se cierra en el segundo libro


def test_con_y():
    assert [
        sintaxis.con_y(x) for x in (["Ana"], ["Clara", "Inés"], ["a", "Hilario"], ["agua", "hielo"], ["a", "b", "c"])
    ] == ["Ana", "Clara e Inés", "a e Hilario", "agua y hielo", "a, b y c"]


@pytest.fixture
def app(carpeta, monkeypatch):
    s = Servidor(carpeta, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(ollama, "comprobar_ia", lambda m: None)
    url = f"http://127.0.0.1:{s.server_address[1]}/api/"

    def pedir(ruta, cuerpo=None):
        q = urllib.request.Request(
            url + ruta,
            json.dumps(cuerpo).encode() if cuerpo is not None else None,
            {"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(q, timeout=10) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            return json.load(e)

    yield pedir
    s.shutdown()
    s.server_close()


def esperar(pedir):
    for _ in range(200):
        r = pedir("respuesta")
        if r["estado"] != "pensando":
            return r
        time.sleep(0.02)
    raise AssertionError("no ha contestado")


def test_preguntar_en_la_app(app, con):
    con(usa("avisos"), dice("Sí: la escena 24."))
    assert app("preguntar", {"archivo": "valdemora.ghost", "pregunta": "¿Algo?"})["estado"] == "pensando"
    r = esperar(app)
    assert r["estado"] == "listo" and r["pasos"] == ["Mira los avisos"]
    assert {"t": "escena 24", "ir": "escena:24"} in r["trozos"][0]


def test_la_app_dice_lo_que_falla(app, con, monkeypatch):
    assert app("preguntar", {"archivo": "valdemora.ghost", "pregunta": " "}) == {"error": "escribe una pregunta"}
    assert "no encuentro" in app("preguntar", {"archivo": "../otra.ghost", "pregunta": "¿?"})["error"]

    def sin_ia(m):
        raise ErrorGhost("La IA no está disponible")

    monkeypatch.setattr(ollama, "comprobar_ia", sin_ia)
    assert app("preguntar", {"archivo": "valdemora.ghost", "pregunta": "¿?"}) == {"error": "La IA no está disponible"}


def test_mientras_piensa_se_sigue_trabajando_y_se_puede_parar(app, monkeypatch):
    sigue = threading.Event()

    def lento(*a, **k):
        sigue.wait(5)
        return {"message": dice("tarde")}

    monkeypatch.setattr(ollama, "charlar", lento)
    r = app("preguntar", {"archivo": "valdemora.ghost", "pregunta": "¿Algo?"})
    assert app("historia?archivo=valdemora.ghost")["titulo"] == "Las horas de Valdemora"
    assert (
        app("preguntar", {"archivo": "valdemora.ghost", "pregunta": "¿Otra?"})["error"]
        == "ya hay una pregunta en marcha"
    )
    assert app("parar_pregunta", {"id": r["id"] + 5})["estado"] == "pensando"  # la de otro no se para
    assert app("parar_pregunta", {"id": r["id"]})["estado"] == "parada"
    sigue.set()
    time.sleep(0.1)
    assert app("respuesta")["estado"] == "parada"


def test_quien_sabe_un_secreto_lo_calcula_el_programa(taller):
    """El modelo se deja nombres en las listas largas: se le da la respuesta hecha, y tiene que ser la del núcleo."""
    a, gr = Asistente(taller, "valdemora.ghost"), taller.grafos.de_historia("valdemora.ghost", None)
    for i in [i for i in a.novela.nodos if i.startswith("secreto:")]:
        for e in a.novela.lectura:
            suyos = {
                p
                for x in saber.los_que_saben(a.novela, i, e)
                if x != "lector"
                for p in gr.nucleo.nombres(x.partition(":")[2])
            }
            assert suyos == {p for p, s in tiempo.saber_antes(gr, e).items() if i.partition(":")[2] in s}, (i, e)
    pistas = Pistas("¿Quién sabe lo de la venta antes de la escena 13?", a.novela, a.consultas, lambda que: None)
    x = pistas.texto()
    assert (
        "5 personajes: Inés (desde el principio)" in x
        and "Clara (desde la escena 11). El lector lo sabe desde la escena 6" in x
    )
    assert "Clara" not in saber.quien_sabe(a.novela, "secreto:venta", "11", False) and "Clara" in saber.quien_sabe(
        a.novela, "secreto:venta", "11", True
    )

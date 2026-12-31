"""El que intenta echar abajo lo que defiende un ensayo: no bloquea, no inventa y deja que decida el autor. Con un modelo de
mentira; si las objeciones son buenas se mide con `python -m pruebas.medir_objeciones`."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from test_ensayo import DOS, GHOST, PLAN, TEMA, UNA, ensayista, texto
from test_ensayo import banco as banco

from ghostwriter.escritor.adversario import Adversario, _de_una_vez, del_texto, en_la_prosa
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.fuentes import respaldo
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import frases, generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision import segunda_opinion
from ghostwriter.terminal import principal

PLAZO = {
    "contra": 1,
    "por_donde": "olvido",
    "objecion": "Arreglar la red entera llevaría décadas y mientras tanto la gente seguirá sin agua en verano",
    "pruebas": [1],
}
PRECIO = {
    "contra": 3,
    "por_donde": "salto",
    "objecion": "Que el trasvase no cierre agujeros no demuestra que sobre: puede hacer falta por la sequía",
    "pruebas": [],
}
RESPUESTA = (
    "Quien pide el trasvase dirá que arreglar la red lleva décadas, y es verdad que no se acaba en un año. Pero el 31 % se pierde "
    "hoy [1], y cada tramo renovado se nota desde el primer día."
)
CIERRE = (
    "Lo que queda demostrado es que se tira mucha agua y que el trasvase no lo evita. No se puede asegurar que baste con las obras "
    "si llega una sequía larga, y habrá que medirlo barrio a barrio."
)


def sin_tesis(historia_ghost):
    return historia_ghost.replace("genero ensayo", "genero informe")


# El lenguaje


NOTAS = 'nota acta-1 de acta "El trasvase costaría 95 millones de euros."\nidea caro "El trasvase cuesta mucho" con acta-1\n'


def test_una_objecion_se_lee_y_se_cuenta_en_espanol():
    fichas = GHOST + 'objecion sequia a caro "Sin trasvase no habrá agua en verano" con acta-1\n' + NOTAS
    historia = lectura.leer(fichas + 'escena 1 "Uno"\n  debe contesta sequia\n')
    assert historia.objeciones["sequia"][:3] == ("caro", "Sin trasvase no habrá agua en verano", ["acta-1"])
    assert "a quien dice que «Sin trasvase" in frases.de_linea("contesta sequia", historia)


@pytest.mark.parametrize(
    "linea, motivo",
    [
        ('objecion a "x"', "se esperaba: objecion NOMBRE a tesis|IDEA"),
        ('objecion x a nada "y"', "idea sin declarar: nada"),
        ('objecion x a tesis "y" con acta-9', "nota sin declarar: acta-9"),
        ('objecion x a tesis "y"\nobjecion x a tesis "z"', "objecion repetido: x"),
        ('escena 1 "Uno"\n  debe contesta x', "objecion sin declarar: x"),
    ],
)
def test_una_objecion_mal_escrita(linea, motivo):
    with pytest.raises(ErrorGhost, match=motivo.replace("|", r"\|")):
        lectura.leer(GHOST + NOTAS + linea + "\n")


def test_solo_se_objeta_a_lo_que_defiende_algo():
    assert generos.ENSAYO.admite("objecion") and not generos.GENEROS["informe"].admite("objecion")
    assert "contesta" not in (generos.NOVELA.ordenes or ())


def test_la_objecion_que_nadie_contesta_queda_suelta(tmp_path):
    ghost = GHOST + NOTAS + 'tesis "Hay que arreglar las fugas"\nobjecion sequia a tesis "No bastará"\nescena 1 "Uno"\n'
    motivos = lambda suyo: [aviso.motivo for aviso in respaldo.comprobar(lectura.leer(suyo), "", tmp_path)]
    assert any("Ninguna escena contesta a esta objeción: «No bastará»" in motivo for motivo in motivos(ghost))
    assert not any("objeción" in motivo for motivo in motivos(ghost + "  debe contesta sequia\n"))


# En la terminal


def test_en_la_terminal_se_pone_a_prueba_al_acabar(banco, capsys):
    ensayista(banco, objeciones=[], prosas=(UNA, DOS))
    pedido = ["escribir", str(banco.carpeta), "agua", "--idea", TEMA, "--escenas", "2", "--modelo", "m"]
    otras = [
        PLAZO,
        {**PRECIO, "contra": 2},
        {**PRECIO, "contra": 3, "objecion": "Nadie ha dicho cuánto se recuperaría"},
    ]
    de_verdad = Adversario.contra_un_texto

    def al_acabar(self, historia, escritas, semilla=1):
        ensayista(banco, objeciones=otras, prosas=(RESPUESTA, CIERRE), tesis=TEMA + ", aunque tarde")
        return de_verdad(self, historia, escritas, semilla)

    banco.monkeypatch.setattr(Adversario, "contra_un_texto", al_acabar)
    principal.main(pedido)
    dicho = capsys.readouterr().out
    assert "Rehago la conclusión" in dicho and "aguanta mejor dicho así" in dicho
    assert dicho.count("Te pueden discutir") == 1  # contesta a dos y enseña la otra
    assert "Lo que queda demostrado" in texto(banco, "md") and "Quien pide el trasvase dirá" in texto(banco, "md")


# El adversario


def adversario(banco, objeciones, **mas):
    ensayista(banco, objeciones=objeciones, **mas)
    notas = [{"fuente": "acta", "texto": "El trasvase costaría 95 millones de euros."}]
    return Adversario(Modelo("falso"), notas)


def con_ideas():
    return lectura.leer(GHOST + NOTAS + 'tesis "Hay que arreglar las fugas"\nescena 1 "Uno"\n  debe sostiene caro\n')


@pytest.mark.parametrize(
    "mal",
    [
        {"contra": 9},  # no existe
        {"contra": "la tesis"},
        {"objecion": "No me convence"},  # no dice nada
        {"objecion": "El trasvase costaría en realidad 340 millones de euros y no lo cuenta nadie"},  # se lo inventa
        {"objecion": "Ya se intentó en 1987 y hubo que abandonarlo a mitad de la obra"},
    ],
)
def test_tira_las_objeciones_que_no_valen(banco, mal):
    assert adversario(banco, [{**PLAZO, **mal}]).contra_un_plan(con_ideas()) == []


def test_se_queda_con_las_que_hacen_dano_y_sin_repetir(banco):
    banco.monkeypatch.setattr(
        segunda_opinion, "hace_dano", lambda _afirma, _pruebas, objecion, _m: 0.95 if "sequía" in objecion else 0.6
    )
    otra = {**PLAZO, "objecion": PLAZO["objecion"] + " y en invierno"}
    halladas = adversario(banco, [PLAZO, otra, {**PRECIO, "contra": 2}]).contra_un_plan(con_ideas())
    assert [una.texto for una in halladas] == [PRECIO["objecion"], PLAZO["objecion"]]
    assert (halladas[0].contra.contra, halladas[0].contra.escena, halladas[1].contra.contra) == ("caro", "1", "tesis")

    banco.monkeypatch.setattr(segunda_opinion, "hace_dano", lambda *_: 0.2)
    assert adversario(banco, [PLAZO]).contra_un_plan(con_ideas()) == []


def test_lo_que_el_texto_ya_contesta_no_se_objeta(banco):
    escritas = {"1": "El trasvase cuesta mucho dinero a la ciudad y tarda años en llegar.\n\n:: sostiene caro"}
    objecion = {**PRECIO, "contra": 2}  # la 1 es siempre lo que defiende el texto
    halladas = adversario(banco, [objecion]).contra_un_texto(con_ideas(), escritas)
    assert [(una.contra.escena, una.contra.contra, una.contra.cita) for una in halladas] == [
        ("1", "caro", "El trasvase cuesta mucho dinero a la ciudad y tarda años en llegar.")
    ]
    banco.monkeypatch.setattr(segunda_opinion, "ya_contesta", lambda *_: 0.9)
    assert adversario(banco, [objecion]).contra_un_texto(con_ideas(), escritas) == []


def test_lee_el_texto_de_una_vez_y_empieza_por_la_replica(banco):
    con_dos = con_ideas()
    con_dos.escenas["2"] = replace(con_dos.escenas["1"], id="2")
    escritas = {"1": "El trasvase cuesta mucho dinero a la ciudad.", "2": "La red vieja pierde agua todos los días."}
    f = ensayista(banco, objeciones=[], replica={"objecion": PLAZO["objecion"], "pruebas": [1]})
    una = Adversario(Modelo("falso"), [{"fuente": "acta", "texto": "El trasvase costaría 95 millones de euros."}])
    [hallada] = una.contra_un_texto(con_dos, escritas)
    assert (hallada.contra.contra, hallada.contra.cita, hallada.texto) == ("tesis", None, PLAZO["objecion"])
    lee = f.recibidos[1]["mensajes"][-1]["content"]
    assert "2. El trasvase cuesta" in lee and "3. La red vieja" in lee  # las dos partes, en la misma petición
    assert _de_una_vez({"1": "a " * 900, "2": "b " * 900, "3": "c " * 100}) == [["1"], ["2", "3"]]


def test_no_vale_una_objecion_que_tergiversa_ni_dos_con_las_mismas_pruebas(banco):
    una, otra = {**PRECIO, "contra": 2, "pruebas": [1]}, PLAZO
    assert len(adversario(banco, [una, otra]).contra_un_plan(con_ideas())) == 1
    banco.monkeypatch.setattr(segunda_opinion, "cita_bien", lambda objecion, *_: 0.1 if "sequía" in objecion else 0.9)
    [queda] = adversario(banco, [una, otra]).contra_un_plan(con_ideas())
    assert queda.texto == PLAZO["objecion"]


def test_la_replica_no_se_cambia_de_bando(banco):
    """«Quien prefiere el trasvase dirá que agravaría las averías»: con eso le daba la razón al autor. Se le pide otra."""
    dice = "Quien prefiere el trasvase dirá que, aunque traiga más agua, agravaría las averías de las tuberías viejas"
    quien = adversario(banco, [], replica={"objecion": dice, "pruebas": [1]})
    assert [una.texto for una in quien.contra_un_plan(con_ideas())] == [dice]
    preguntadas = []
    lado = lambda razon, tesis, _modelo: preguntadas.append((razon, tesis)) or 0.02
    banco.monkeypatch.setattr(segunda_opinion, "lleva_la_contraria", lado)
    assert quien.contra_un_plan(con_ideas()) == [] and len(preguntadas) == 3
    assert preguntadas[0][0].startswith("Aunque traiga más agua")  # sin decir quién la da


def test_al_contestarla_no_se_copia_ni_se_cuenta_al_reves():
    """La sección la copiaba palabra por palabra, como si fuera suya, o hacía decir al otro lo que defiende el autor."""
    objecion = "Arreglar la red entera llevaría décadas y mientras tanto la gente seguirá sin agua en verano."
    ghost = (
        GHOST
        + f'tesis "Primero las fugas"\nobjecion plazo a tesis "{objecion}"\nescena 1 "Uno"\n  debe contesta plazo\nescena 2 "Dos"\n'
    )
    al_reves = "Se dirá que hay que reparar antes la red [1]."
    bien = "Quienes prefieren el trasvase podrían decir que las obras van para largo."
    preguntadas = []
    lado = SimpleNamespace(
        lleva_la_contraria=lambda razon, _: preguntadas.append(razon) or (0.0 if "reparar" in razon else 0.3)
    )
    halladas = lambda parte: en_la_prosa.mal_contadas(
        lectura.leer(ghost), parte, f"{al_reves} {bien}\n\n{objecion} Pero el agua se pierde hoy.", lado
    )
    (copia, tal_cual), (otra, cambiada) = halladas("1")
    assert (copia, otra) == (objecion, al_reves) and "otras palabras" in tal_cual and objecion in cambiada
    assert preguntadas == ["Hay que reparar antes la red.", "Las obras van para largo."]  # sin decir quién lo dice
    assert halladas("2") == []  # esa no contesta a nadie


def test_la_tesis_que_aguanta_no_trae_datos_nuevos(banco):
    una = adversario(banco, [PLAZO]).contra_un_plan(con_ideas())
    dice = lambda tesis: adversario(banco, [], tesis=tesis).tesis_que_aguanta("Hay que arreglar las fugas", una)
    assert dice("Conviene arreglar primero las fugas, aunque lleve años")["que_cambia"] == "Reconoce el plazo"
    assert dice("Conviene arreglar las fugas antes de 2035 en todos los barrios") is None  # la fecha se la inventa
    assert dice("Hay que arreglar las fugas") is None  # la misma


# Al planear


def test_el_plan_llega_con_lo_que_le_van_a_discutir(banco):
    ensayista(banco, objeciones=[PLAZO, PRECIO])
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert vista["como"] == "espera" and vista["plan"]["problemas"] == []
    una, otra = vista["plan"]["plan"]["objeciones"]
    assert (una["contra"], una["contestar"], una["seccion"]) == ("", True, None)
    assert (otra["contra"], otra["seccion"]) == ("El trasvase no arregla las tuberías rotas", 2)

    plan = vista["plan"]["plan"]
    plan["objeciones"][0]["contestar"] = False  # el autor no quiere contestar a esa
    banco.pide("aprobar", plan=plan, sigue=False)
    historia = lectura.leer(texto(banco, "ghost"))
    ((nombre, suya),) = historia.objeciones.items()
    assert suya.texto == PRECIO["objecion"] and historia.ideas[suya.contra].texto == otra["contra"]
    assert ("contesta", nombre) in [piezas for piezas, _ in historia.escenas["2"].debe]


def test_la_seccion_la_contesta_y_la_ultima_cierra_con_ella(banco):
    f = ensayista(banco, objeciones=[{**PLAZO, "contra": 2}])
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("aprobar")
    banco.pide("aprobar")
    pedidos = [r["mensajes"][-1]["content"] for r in f.recibidos if r["formato"] is None]
    assert "Alguien le va a responder esto" in pedidos[0] and PLAZO["objecion"] in pedidos[0]
    assert "Alguien le va a responder esto" not in pedidos[1]
    assert "cierra el texto" in pedidos[1] and "(se contesta en la sección 1)" in pedidos[1]


def test_si_no_puede_objetar_el_plan_sigue(banco):
    ensayista(banco, objeciones=[PLAZO])

    def se_corta(*_):
        raise ollama.Cortada("se ha cortado")

    banco.monkeypatch.setattr(segunda_opinion, "hace_dano", se_corta)
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert vista["como"] == "espera" and "objeciones" not in vista["plan"]["plan"]
    assert any("Sigo sin ellas" in dicho for dicho in vista["diario"])


def test_un_informe_no_defiende_nada_y_no_se_discute(banco):
    ruta = banco.carpeta / "agua.ghost"
    ruta.write_text(sin_tesis(GHOST), encoding="utf-8")
    ensayista(banco, objeciones=[PLAZO])
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert "objeciones" not in vista["plan"]["plan"] and vista["discusion"] is None
    with pytest.raises(ErrorGhost, match="no defiende nada"):
        banco.pide("refutar")


# Con el texto entero


@pytest.fixture
def entero(banco):
    """Un ensayo acabado, con todo aprobado, y lo que contesta la pantalla después."""
    f = ensayista(banco, objeciones=[], tesis="Conviene arreglar primero las fugas, aunque lleve muchos años")
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("aprobar")
    banco.pide("aprobar", sigue=True)
    f.objeciones = [{**PLAZO, "contra": 3}]  # la 1 es siempre lo que defiende el texto
    banco.falso = f
    banco.vista = banco.pide("aprobar")
    return banco


def test_al_aprobar_la_ultima_seccion_intenta_echarlo_abajo(entero):
    vista = entero.vista
    assert vista["como"] == "espera" and all(parte["como"] == "escrita" for parte in vista["partes"])
    dicha = vista["discusion"]
    assert dicha["hecha"] and not dicha["cambiado"]
    assert dicha["objeciones"][0]["objecion"] == PLAZO["objecion"]
    assert dicha["objeciones"][0]["cita"] == "El 31 % se pierde por fugas."
    assert dicha["tesis"]["tesis"].startswith("Conviene arreglar primero")
    assert "objecion" not in texto(entero, "ghost")  # no ha cambiado nada


def test_contestar_anade_un_parrafo_y_rehace_la_conclusion(entero):
    antes = texto(entero, "md")
    entero.falso.prosas = [RESPUESTA, CIERRE]
    cual = entero.vista["discusion"]["objeciones"][0]["id"]
    nueva = entero.vista["discusion"]["tesis"]["tesis"]
    vista = entero.pide("contestar", cuales=[cual], tesis=nueva)
    assert vista["error"] is None and [parte["escena"] for parte in vista["por_aprobar"]] == ["1", "2"]
    assert texto(entero, "md") == antes  # espera a que lo apruebe
    una, dos = vista["por_aprobar"]
    assert "ya está pagada, tratada" in una["texto"] and una["texto"].rstrip().endswith("desde el primer día.")
    assert dos["texto"].startswith("Lo que queda demostrado")
    assert vista["discusion"]["objeciones"] == []

    entero.falso.objeciones = []
    vista = entero.pide("aprobar")
    historia, md = lectura.leer(texto(entero, "ghost")), texto(entero, "md")
    assert historia.tesis == nueva and "lleva décadas" in md and ":: contesta" in md and md.count("**1.**") == 1
    assert vista["discusion"]["hecha"] and not vista["discusion"]["cambiado"]  # la versión nueva, también discutida


def test_lo_que_no_quiere_contestar_no_vuelve_a_salir(entero):
    cual = entero.vista["discusion"]["objeciones"][0]["id"]
    vista = entero.pide("no_hace_falta", objecion=cual)
    assert vista["discusion"]["objeciones"] == []
    assert entero.pide("refutar")["discusion"]["objeciones"] == []


def test_descartar_las_respuestas_deja_el_texto_como_estaba(entero):
    antes = texto(entero, "md")
    entero.falso.prosas = [RESPUESTA, CIERRE]
    entero.pide("contestar", cuales=[entero.vista["discusion"]["objeciones"][0]["id"]])
    vista = entero.pide("descartar")
    assert texto(entero, "md") == antes and vista["por_aprobar"] == []
    entero.falso.prosas = [RESPUESTA, CIERRE]  # lo que quería contestar sigue pendiente: se puede seguir
    assert [parte["escena"] for parte in entero.pide("seguir")["por_aprobar"]] == ["1", "2"]


def test_si_el_autor_cambia_la_seccion_mientras_tanto_manda_lo_suyo(entero):
    entero.falso.prosas = [RESPUESTA, CIERRE]
    entero.pide("contestar", cuales=[entero.vista["discusion"]["objeciones"][0]["id"]])
    ruta = entero.carpeta / "agua.md"
    ruta.write_text(texto(entero, "md").replace("De cada cien litros", "De cada mil litros"), encoding="utf-8")
    vista = entero.pasos.ver(entero.archivo)
    assert [parte["escena"] for parte in vista["por_aprobar"]] == ["2"] and vista["discusion"]["cambiado"]


def test_el_que_aun_no_ha_escrito_nada_la_deja_apuntada(banco):
    (banco.carpeta / "agua.ghost").write_text(GHOST + 'tesis "Hay que arreglar las fugas"\n', encoding="utf-8")
    ensayista(banco, PLAN, objeciones=[PLAZO])
    vista = banco.pide("refutar")
    una = vista["discusion"]["objeciones"][0]
    assert una["contra"] == "tesis" and not vista["discusion"]["entero"]
    vista = banco.pide("contestar", cuales=[una["id"]])
    (nombre,) = lectura.leer(texto(banco, "ghost")).objeciones
    assert vista["por_aprobar"] == []

    banco.falso = ensayista(banco)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("aprobar", sigue=False)
    debe = [piezas for parte in lectura.leer(texto(banco, "ghost")).escenas.values() for piezas, _ in parte.debe]
    assert ("contesta", nombre) in debe  # al planear, ya tiene su sección


def test_las_notas_que_trae_la_objecion_se_declaran():
    ghost = GHOST + NOTAS + 'tesis "Hay que arreglar las fugas"\nescena 1 "Uno"\n  debe sostiene caro\nescena 2 "Dos"\n'
    una = {
        "escena": "1", "contra": "caro", "objecion": "No bastará en verano", "pruebas": [
            {"fuente": "informe", "texto": "La red tiene 1.240 kilómetros de tubería."},
            {"fuente": "acta", "texto": "El trasvase costaría 95 millones de euros."},
        ],
    }  # fmt: skip
    historia = lectura.leer(del_texto.con_objeciones(ghost, [una, {**una, "escena": "9", "contra": "ya no está"}]))
    primera, segunda = historia.objeciones.values()
    assert primera.notas == ["informe-1", "acta-1"] and segunda.contra == "tesis"
    assert [piezas[0] for piezas, _ in historia.escenas["2"].debe] == ["contesta"]  # sin sitio, a la última

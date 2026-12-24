"""Versiones de un hecho (mentiras, errores, narradores poco fiables) y nombres que resultan ser la misma persona."""

from __future__ import annotations

import json

import pytest
from comun import RAIZ

from ghostwriter.escritor import encargo
from ghostwriter.grafo import dependencias, formatos
from ghostwriter.grafo.grafo import Grafo
from ghostwriter.ia.asistente import saber
from ghostwriter.ia.asistente.asistente import Asistente
from ghostwriter.ia.asistente.pistas import Pistas
from ghostwriter.ia.lectura import leer_escenas
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.revision import auditor, segunda_opinion
from ghostwriter.saga import formato, union
from ghostwriter.taller.taller import Taller

BASE = """
personaje Clara nace 1990-01-01
personaje Tomás nace 1960-01-01
personaje Inés nace 1958-01-01
personaje Andrés nace 1955-01-01
personaje Viajero
lugar Madrid
lugar Valdemora
viaje Valdemora Madrid 2h30m
secreto venta "Inés vendió la maquinaria"
sabe Tomás venta
"""


def nucleo(cuerpo, base=BASE):
    return Nucleo(lectura.leer(base + cuerpo))


def textos(n):
    return [t for t, _ in n.sin_explicar]


def motivos(n):
    return [c.regla.motivo for c in n.conflictos]


def test_version_quien_sabe_la_verdad_miente_y_quien_no_se_equivoca():
    n = nucleo("""escena 1 "a"
version Tomás venta "la robaron" a Clara
escena 2 "b"
tras 1
version Clara venta "la robaron" a Inés
escena 3 "c"
tras 2
""")
    assert [(v["quien"], v["miente"]) for v in n.versiones] == [("Tomás", True), ("Clara", False)]
    assert n.situacion["1"]["Clara"].get("cree") is None
    assert n.situacion["2"]["Clara"]["cree"]["venta"]["texto"] == "la robaron"
    assert n.situacion["3"]["Inés"]["cree"]["venta"]["quien"] == "Clara"
    assert "cree" not in n.situacion["3"]["Tomás"]  # él sabe la verdad
    assert not n.conflictos and not n.sin_explicar


def test_oir_una_version_no_es_saber_la_verdad():
    n = nucleo("""escena 1 "a"
version Tomás venta "la robaron" a Clara
escena 2 "b"
tras 1
menciona Clara venta
""")
    assert textos(n) == [
        "Clara habla de «Inés vendió la maquinaria» en la escena 2, pero no consta cómo lo supo; "
        "solo consta lo que le contó Tomás en la escena 1: «la robaron»"
    ]


def test_al_descubrir_la_verdad_deja_de_creer_la_version():
    n = nucleo("""escena 1 "a"
version Tomás venta "la robaron" a Clara
escena 2 "b"
tras 1
descubre Clara venta
escena 3 "c"
tras 2
version Tomás venta "la robaron" a Clara
escena 4 "d"
tras 3
""")
    assert "cree" in n.situacion["2"]["Clara"] and "cree" not in n.situacion["3"]["Clara"]
    assert "cree" not in n.situacion["4"]["Clara"]
    assert n.versiones[1]["ya"] == ["Clara"]
    assert not n.sin_explicar and not n.conflictos


def test_dentro_de_una_escena_cuenta_el_orden():
    n = nucleo("""escena 1 "a"
version Tomás venta "la robaron" a Clara
revela Tomás venta a Clara
escena 2 "b"
tras 1
""")
    assert "cree" not in n.situacion["2"]["Clara"] and n.versiones[0]["ya"] == []


def test_dos_versiones_a_la_misma_persona():
    dos = """escena 1 "a"
version Tomás venta "la robaron" a Clara
escena 2 "b"
tras 1
version Tomás venta "{}" a {}
{}"""
    n = nucleo(dos.format("está en el museo", "Clara", ""))
    assert textos(n) == [
        "Tomás le cuenta a Clara «está en el museo» en la escena 2, pero en la 1 le había contado «la robaron»"
    ]
    assert not textos(nucleo(dos.format("La robaron", "Clara", "")))  # la misma, con otra mayúscula
    assert not textos(nucleo(dos.format("está en el museo", "Inés", "")))  # a otra persona
    assert not textos(nucleo(dos.format("está en el museo", "Clara", 'intencional conocimiento "se lía"')))


def test_el_lector_cree_la_version_hasta_que_sabe_la_verdad():
    n = nucleo("""escena 1 "a"
version Clara venta "la robaron"
escena 2 "b"
lector sabe venta
escena 3 "c"
""")
    assert "cree" not in n.lector["1"]
    assert n.lector["2"]["cree"]["venta"]["quien"] == "Clara"
    assert "cree" not in n.lector["3"] and n.lector["3"]["sabe"] == ["venta"]


def test_una_version_no_le_cuenta_la_verdad_al_lector():
    n = nucleo('escena 1 "a"\nversion Tomás venta "la robaron" a Clara\n')
    assert "El lector nunca se entera de «Inés vendió la maquinaria»" in [t for t, _ in n.abiertos]


def test_la_version_contada_fuera_del_libro_no_la_oye_el_lector():
    n = nucleo("""trasfondo cena "En la cena"
cuando 2004
version Tomás venta "la robaron" a Clara
escena 1 "a"
cuando 2005
escena 2 "b"
""")
    assert "cree" in n.situacion["1"]["Clara"] and "cree" not in n.lector["2"]


@pytest.mark.parametrize(
    "linea, dice",
    [
        ("version Tomás venta", "se esperaba: version"),
        ('version Tomás venta "la robaron" Clara', "se esperaba: version"),
        ('version Tomás venta "la robaron" a', "se esperaba: version"),
        ('version Tomás venta "la robaron" a Tomás', "a sí mismo"),
        ('version Tomás venta "Inés vendió la maquinaria" a Clara', "es la verdad del secreto"),
        ('version Tomás robo "x" a Clara', "secreto sin declarar"),
        ("mismo Clara", "se esperaba: mismo"),
        ("mismo Clara Clara", "dos nombres distintos"),
        ("mismo Clara Pepe", "personaje sin declarar"),
    ],
)
def test_version_y_mismo_mal_escritos(linea, dice):
    with pytest.raises(ErrorGhost, match=dice):
        nucleo('escena 1 "a"\n' + linea)


@pytest.mark.parametrize("linea", ['version Tomás venta "x" a Clara', "mismo Clara Tomás"])
def test_version_y_mismo_van_en_una_escena(linea):
    with pytest.raises(ErrorGhost, match="va dentro de la escena"):
        nucleo(linea)


def test_mismo_no_va_en_un_trasfondo_y_una_version_dice_a_quien():
    with pytest.raises(ErrorGhost, match="no va en un trasfondo"):
        nucleo('trasfondo x "x"\ncuando 2004\nmismo Clara Tomás')
    with pytest.raises(ErrorGhost, match="di a quién"):
        nucleo('trasfondo x "x"\ncuando 2004\nversion Tomás venta "la robaron"')


REVELA = """escena 9 "Se quita el sombrero"
cuando 2010-01-01
mismo Andrés Viajero
"""


def test_la_misma_persona_no_esta_en_dos_sitios_a_la_vez():
    dos = """escena 1 "a"
cuando 2009-05-01 10:00
en Madrid
presentes Andrés
escena 2 "b"
cuando 2009-05-01 11:00
en Valdemora
presentes Viajero
"""
    assert not nucleo(dos).conflictos  # mientras nadie diga que son la misma, no hay choque
    n = nucleo(dos + REVELA)
    assert motivos(n) == [
        "Andrés está en Madrid (escena 1) y Viajero en Valdemora (escena 2), y son la misma persona; "
        "el viaje dura al menos 2h 30m"
    ]
    assert any("mismo Andrés Viajero" in f.texto for f in n.conflictos[0].hechos)  # la prueba sale en el aviso


def test_la_misma_persona_dos_veces_en_una_escena():
    n = nucleo('escena 1 "a"\npresentes Andrés, Viajero\n' + REVELA)
    assert motivos(n) == ["Andrés y Viajero están a la vez en la escena 1, y son la misma persona"]
    n = nucleo('escena 1 "a"\npresentes Andrés, Viajero\nintencional identidad "un espejo"\n' + REVELA)
    assert not n.conflictos and len(n.intencionales) == 1
    assert not nucleo(REVELA + "presentes Andrés, Viajero\n").conflictos  # en la escena que lo descubre, sí


def test_la_misma_persona_no_vuelve_de_la_muerte_con_otro_nombre():
    n = nucleo(
        """escena 1 "a"
cuando 2008
muere Andrés
escena 2 "b"
cuando 2009
presentes Viajero
"""
        + REVELA
    )
    assert motivos(n) == ["Viajero está en la escena 2, pero es Andrés, y ya ha muerto en la 1"]
    assert "version" in n.conflictos[0].regla.pista
    n = nucleo('escena 1 "a"\ncuando 2008\nmuere Andrés\nescena 2 "b"\ncuando 2009\nmuere Viajero\n' + REVELA)
    assert "Viajero muere en la escena 2, pero ya muere en la 1 como Andrés" in motivos(n)


def test_la_misma_persona_tiene_una_edad():
    n = nucleo('escena 1 "a"\ncuando 2009\nedad Viajero 30\n' + REVELA)
    assert motivos(n) == ["Viajero no puede tener 30 años en la escena 1"]
    assert not nucleo('escena 1 "a"\ncuando 2009-02-01\nedad Viajero 54\n' + REVELA).conflictos
    n = nucleo('escena 1 "a"\ncuando 2009\nmismo Clara Inés\n')
    assert motivos(n) == ["Clara e Inés no pueden ser la misma persona: no nacieron a la vez"]


def test_la_misma_persona_sabe_lo_mismo():
    antes = 'escena 1 "a"\ncuando 2008\ndescubre Andrés venta\nescena 2 "b"\ncuando 2009\n'
    assert textos(nucleo(antes + "menciona Viajero venta\n"))  # sin «mismo», no consta cómo lo supo
    n = nucleo(antes + "menciona Viajero venta\n" + REVELA)
    assert not n.sin_explicar and not n.conflictos
    n = nucleo(antes + "descubre Viajero venta\n" + REVELA)
    assert motivos(n) == ["Viajero descubre «Inés vendió la maquinaria» en la escena 2, pero ya lo sabía"]
    n = nucleo(antes + 'version Viajero venta "la robaron" a Clara\n' + REVELA)
    assert n.versiones[0]["miente"]


def test_la_misma_persona_lleva_lo_mismo_y_tiene_los_mismos_datos():
    base = BASE + 'objeto maleta de Andrés\ndato Andrés "ojos" "negros"\n'
    usa = 'escena 1 "a"\ncuando 2009\nmuestra maleta\nusa Viajero maleta\n'
    assert textos(nucleo(usa, base)) == ["Viajero usa «maleta» en la escena 1, pero lo tiene Andrés"]
    assert not nucleo(usa + REVELA, base).sin_explicar
    n = nucleo('escena 1 "a"\ncuando 2009\ndato Viajero "ojos" "azules"\n' + REVELA, base)
    assert motivos(n) == [
        "Ojos de Andrés: «negros» en su ficha, pero «azules» en la escena 1 como Viajero, y son la misma persona"
    ]


def test_el_lector_no_sabe_que_son_la_misma_hasta_la_escena_que_lo_cuenta():
    n = nucleo('escena 1 "a"\ncuando 2009\n' + REVELA + 'escena 10 "fin"\n')
    assert "mismos" not in n.lector["1"] and "mismos" not in n.lector["9"]
    assert n.lector["10"]["mismos"] == [("Andrés", "Viajero")]


def test_tres_nombres_encadenados():
    base = BASE + "personaje Máscara\n"
    n = nucleo(
        'escena 1 "a"\ncuando 2009\npresentes Clara, Andrés\nescena 2 "b"\ncuando 2010\nmismo Máscara Viajero\n'
        'escena 3 "c"\ncuando 2011\nmismo Viajero Andrés\nescena 4 "d"\npresentes Andrés, Máscara\n',
        base,
    )
    assert motivos(n) == ["Andrés y Máscara están a la vez en la escena 4, y son la misma persona"]
    assert n.nombres("Máscara") == ["Máscara", "Andrés", "Viajero"]


def test_las_leyes_ven_una_sola_persona():
    base = (
        BASE
        + "objeto filtro\nley una : ∀ p, coge p filtro → ¬ usa p filtro\nley solo : ∀ p, usa p filtro → ¬ presente p\n"
    )
    dos = 'escena 1 "a"\ncuando 2008\ncoge Andrés filtro\nescena 2 "b"\ncuando 2009\nusa Viajero filtro porque "x"\n'
    solo = nucleo(dos, base)
    assert not solo.sin_explicar and not solo.conflictos
    leyes = [c.regla.motivo for c in nucleo(dos + REVELA, base).conflictos if c.regla.tipo == "ley"]
    assert len(leyes) == 1 and "«una»" in leyes[0] and "Andrés" in leyes[0]  # una vez, no una por nombre


def test_el_plan_puede_pedir_versiones_e_identidades():
    n = nucleo('escena 1 "a"\ndebe version Tomás venta\ndebe mismo Viajero Andrés\n')
    assert len(n.por_escribir) == 2
    n = nucleo(
        'escena 1 "a"\ndebe version Tomás venta\ndebe mismo Viajero Andrés\n'
        'version Tomás venta "la robaron" a Clara\nmismo Andrés Viajero\n'
    )
    assert not n.por_escribir


@pytest.fixture(scope="module")
def taller():
    return Taller(RAIZ)


def plano(v):
    return formatos.a_texto(v)


def test_en_el_grafo_se_ve_quien_miente_y_quien_se_lo_cree(taller):
    v = plano(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "escena", "args": "9"}))
    assert "Vidal miente sobre" in v and "(a Clara; «la pieza es de un reloj cualquiera»)" in v
    assert v.count("Vidal dice en un aparte") == 1  # antes salía dos veces
    v = plano(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "escena", "args": "10"}))
    assert "de venta cree otra cosa: «la pieza es de un reloj cualquiera» (se lo contó Vidal, escena 9)" in v
    v = plano(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "escena", "args": "12"}))
    assert "cree otra cosa" not in v  # en la 11 se entera de la verdad


def test_en_el_grafo_una_persona_con_dos_nombres_es_una_fila(taller):
    v = plano(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "escena", "args": "1"}))
    assert "Forastero (también Vidal): " in v and "\n  Vidal" not in v  # con el nombre que lleva en la escena
    assert "son la misma persona" not in v
    v = plano(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "escena", "args": "23"}))
    assert "El lector ya sabe que Vidal y Forastero son la misma persona" in v
    v = plano(taller.grafos.ver({"archivo": "valdemora.ghost", "vista": "ficha", "args": "personaje:Forastero"}))
    assert "Es la misma persona que Vidal; el lector lo descubre en la escena 22" in v and "Lleva: maquinaria" in v


def test_la_app_recibe_las_versiones_y_las_identidades(taller):
    h = taller.historias.ver("valdemora.ghost")
    json.dumps(h)  # tiene que poder viajar al navegador
    (v,) = h["cuentan"]
    assert (v["quien"], v["a"], v["escena"], v["miente"]) == ("Vidal", ["Clara"], "9", True)
    assert next(f for f in h["hechos"] if f["linea"] == v["linea"])["verbo"] == "version"
    assert [(x["a"], x["b"], x["escena"]) for x in h["mismos"]] == [("Vidal", "Forastero", "22")]
    frases = {f["verbo"]: f["frase"] for f in h["hechos"]}
    assert frases["version"] == (
        "Vidal cuenta a Clara otra versión de «venta», que no es la verdad: «la pieza es de un reloj cualquiera»"
    )
    assert frases["mismo"] == "Se descubre que Vidal y Forastero son la misma persona"
    assert len([a for a in h["avisos"] if a["clase"] in ("choque", "hueco")]) == 3  # los tres puestos a propósito


def test_el_editor_dice_lo_que_cree_cada_uno(taller):
    d = {"archivo": "valdemora.ghost", "ghost": (RAIZ / "valdemora.ghost").read_text(encoding="utf-8")}
    e = taller.editor.estado_en({**d, "escena": "10"})
    gente = {p["personaje"]: p for p in e["gente"]}
    assert "la pieza es de un reloj cualquiera" in gente["Clara"]["cree"][0] and "cree" not in gente["Tomás"]
    assert gente["Vidal"]["tambien"] == ["Forastero"] and "Forastero" not in gente
    assert "mismos" not in e["lector"]
    assert taller.editor.estado_en({**d, "escena": "24"})["lector"]["mismos"] == [
        "Vidal y Forastero son la misma persona"
    ]


def test_el_estado_de_un_muerto_con_dos_nombres():
    n = nucleo('escena 1 "a"\ncuando 2008\nmuere Andrés\n' + REVELA + 'escena 10 "fin"\ncuando 2011\n')
    estado = {f[0]: f[1] for f in n.estado("10")}
    assert estado["Viajero"] == estado["Andrés"] == "murió en la escena 1"


def test_dos_libros_y_un_nombre_que_se_descubre_en_el_segundo():
    uno = (
        BASE.replace("\npersonaje", 'historia "Uno"\npersonaje', 1)
        + """escena 1 "a"
cuando 2008
muere Andrés
"""
    )
    dos = """historia "Dos"
personaje Andrés nace 1955-01-01
personaje Viajero
escena 1 "a"
cuando 2009
presentes Viajero
escena 2 "b"
cuando 2010
mismo Andrés Viajero
"""
    textos_ = {"uno.ghost": uno, "dos.ghost": dos}
    s = formato.leer('saga "S"\nlibro "uno.ghost"\nlibro "dos.ghost"\n')
    u = union.unir(s, textos_)
    n = Nucleo(union.leer_unida(u))
    assert any("Viajero está en la escena L2-1, pero es Andrés, y ya ha muerto en la L1-1" in m for m in motivos(n))
    # si la saga ya los junta con «mismo», la línea del libro no estorba
    s = formato.leer('saga "S"\nlibro "uno.ghost"\nlibro "dos.ghost"\nmismo Andrés Viajero\n')
    assert not Nucleo(union.leer_unida(union.unir(s, textos_))).historia.identidades


def test_el_auditor_no_pide_anotar_lo_que_ya_es_una_mentira(monkeypatch):
    h = lectura.leer(BASE + 'escena 1 "a"\n')
    monkeypatch.setattr(
        leer_escenas,
        "leer_escena",
        lambda *a, **k: (None, ['revela Tomás venta a Clara | "x"', 'descubre Clara venta | "x"'], None),
    )
    monkeypatch.setattr(segunda_opinion, "lo_cuenta", lambda *a, **k: 1.0)
    texto = "Tomás le dijo a Clara que la maquinaria la habían robado."
    assert len(auditor.auditar_omisiones("1", texto, h, [])) == 2
    assert not auditor.auditar_omisiones("1", texto, h, [('version Tomás venta "la robaron, dicen" a Clara', 1)])


def test_cambiar_una_mentira_es_un_cambio():
    antes, ahora = (
        Nucleo(lectura.leer(BASE + f'escena 1 "a"\nversion Tomás venta "{t}" a Clara\n'))
        for t in ("la robaron", "está en Lima")
    )
    firmas = [{dependencias.firma(a) for a in Grafo(n).aristas} for n in (antes, ahora)]
    assert len(firmas[0] - firmas[1]) == 2  # quien miente y quien se lo cree


def test_el_plan_se_cuenta_al_modelo_que_escribe():
    h = lectura.leer(BASE)
    assert "no es la verdad: «la robaron»" in encargo.explicar(
        ["version", "Tomás", "venta", "la robaron", "a", "Clara"], h, {}
    )
    assert "Inés vendió la maquinaria" in encargo.explicar(["version", "Tomás", "venta"], h, {})
    assert "Andrés y Viajero son la misma persona" in encargo.explicar(["mismo", "Andrés", "Viajero"], h, {})


def test_al_asistente_se_le_dan_las_mentiras_ya_contadas(taller):
    a = Asistente(taller, "valdemora.ghost")
    entrada = lambda pregunta: Pistas(pregunta, a.novela, a.consultas, lambda que: None).texto()
    mienten = entrada("¿Quién le miente a Clara y qué le dice?")
    assert (
        "- En la escena 9, Vidal miente a Clara: dice que «la pieza es de un reloj cualquiera». La verdad: Inés vendió "
        "la maquinaria original a Vidal"
    ) in mienten
    assert "no es verdad, y a quién" not in entrada("¿Quién es Clara?")
    assert "Clara se entera de la verdad en la escena 11." in mienten
    assert saber.mentiras(a.novela, ["personaje:Mateo"]) == []


def test_al_asistente_se_le_dice_si_miente_o_se_equivoca(tmp_path):
    (tmp_path / "x.ghost").write_text(
        BASE
        + """escena 1 "a"
presentes Clara, Viajero
version Viajero venta "la robaron" a Clara
version Inés venta "nunca existió"
""",
        encoding="utf-8",
    )
    a = Asistente(Taller(tmp_path), "x.ghost")
    t = saber.contar_mentiras(a.novela, saber.mentiras(a.novela, []))
    assert "Viajero le cuenta, sin saber la verdad, a Clara: dice que «la robaron»" in t
    assert "No consta que Clara se entere de la verdad." in t
    assert "al lector: dice que «nunca existió»" in t and "No consta que el lector se entere" in t

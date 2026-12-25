"""El catálogo: qué hereda cada clase de texto, qué se puede cambiar y qué pasa cuando dos cosas no caben juntas."""

from __future__ import annotations

import pytest

from ghostwriter.catalogo.arbol import ARGUMENTAR, CATALOGO, CITAR, NARRAR
from ghostwriter.catalogo.configuracion import configurar
from ghostwriter.catalogo.piezas import CRITICAR, ESCRIBIR, Capacidad, Catalogo, Clase, Entre, Regla
from ghostwriter.lenguaje import generos, lectura, versos
from ghostwriter.terminal import principal
from ghostwriter.verso import formas

# El de verdad


def claves(suya):
    return [clase.clave for clase in suya.linaje]


@pytest.mark.parametrize("clave", CATALOGO.clases)
def test_cada_clase_se_puede_configurar_y_no_se_contradice(clave):
    suya = configurar(clave)
    assert claves(suya)[0] == "texto" and suya.choques == []
    assert suya.parte and suya.clase.nombre


@pytest.mark.parametrize("clave", [clave for clave in CATALOGO.clases if not CATALOGO.hijas(clave)])
def test_una_clase_sin_hijas_tiene_algo_propio(clave):
    clase = CATALOGO.clases[clave]
    assert clase.usa or clase.valores or clase.fija or clase.reglas or clase.parte, f"«{clave}» solo es una etiqueta"


def test_un_soneto_hereda_de_poema_y_de_literario():
    suya = configurar("soneto")
    assert claves(suya) == ["texto", "literario", "poema", "soneto"]
    assert suya.capacidades == {"versificar": "Poema o poemario"}
    assert (suya.parte, suya.masculino) == (("poema", "poemas"), True)
    assert (suya.valores["versos"].es, suya.valores["versos"].obliga) == (Entre(14, 14, 1), True)


def test_un_ensayo_cita_porque_es_academico():
    assert configurar("ensayo").capacidades == {CITAR: "Académico", ARGUMENTAR: "Ensayo"}


def test_cada_forma_de_poema_es_una_clase_y_el_lenguaje_la_conoce():
    del_catalogo = {clase.clave for clase in CATALOGO.hijas("poema") if "forma" in clase.fija}
    assert del_catalogo == {*formas.FORMAS, versos.LIBRE}
    poemario = lectura.leer('genero poema\nhistoria "?"\n')
    for clave in del_catalogo:
        forma = versos.buscar(poemario, configurar(clave).valores["forma"].es)
        assert (forma.clave if forma else versos.LIBRE) == clave


@pytest.mark.parametrize("forma", [forma for forma in formas.FORMAS.values() if forma.sigue != "cadena"])
def test_los_versos_que_admite_una_clase_son_los_que_admite_su_forma(forma):
    admite = configurar(forma.clave).valores["versos"].es
    for cuantos in range(1, 45):
        van = sum(map(len, formas.de_sobra(forma, cuantos)))
        assert admite.cabe(cuantos) == (van == cuantos), cuantos


def test_los_generos_salen_del_catalogo():
    solo_reunen = {"texto", "literario", "no-ficcion", "academico", "profesional", "periodistico"}
    assert set(CATALOGO.clases) - set(generos.GENEROS) == solo_reunen
    for clave, genero in generos.GENEROS.items():
        suya = configurar(clave)
        assert (genero.nombre, genero.parte, genero.para) == (suya.clase.nombre, suya.parte, suya.clase.dice)
        assert genero.cuenta == (NARRAR in suya.capacidades) and genero.argumenta == (CITAR in suya.capacidades)


# Lo que pide el autor


def test_lo_que_pide_el_autor_gana_a_lo_que_viene_de_serie_y_se_sabe_que_habia():
    otro = CATALOGO.con(Clase("lamento", "Lamento", "poema", valores={"tono": "melancólico"}))
    suyo = configurar("lamento", {"tono": "sereno"}, catalogo=otro).valores["tono"]
    assert (suyo.es, suyo.de, suyo.tapa) == ("sereno", "tú", (("melancólico", "Lamento"),))


def test_lo_que_se_pide_para_una_parte_gana_a_lo_que_se_pide_para_todo():
    assert configurar("novela", {"voz": "tercera persona"}, {"voz": "primera persona"}).valores["voz"].es == (
        "primera persona"
    )


def test_un_soneto_de_veinte_versos_choca_y_se_dicen_las_salidas():
    suya = configurar("soneto", {"versos": 20, "tono": "burlón"})
    (choque,) = suya.choques
    assert choque.motivo == "Versos: pides 20, y «Soneto» exige 14"
    assert choque.salidas[:2] == ("dejar 14", "cambiar a «Verso libre»")
    assert suya.valores["versos"].es == Entre(14, 14, 1) and suya.valores["tono"].es == "burlón"


def test_no_se_propone_cambiar_a_una_clase_en_la_que_tampoco_cabe():
    (choque,) = configurar("soneto", {"versos": 9}).choques
    assert "cambiar a «Décima»" not in choque.salidas and "cambiar a «Haiku»" not in choque.salidas


def test_lo_obligatorio_sigue_obligando_despues_de_elegir_dentro_de_sus_limites():
    suya = configurar("décima", {"versos": 20}, {"versos": 5})
    assert [choque.motivo for choque in suya.choques] == [
        "Versos: pides 5, y «Décima» exige 10 o más, de 10 en 10"
    ] and suya.valores["versos"].es == 20


def test_solo_se_pide_lo_que_se_puede_elegir():
    with pytest.raises(ValueError, match="«color» no se puede elegir"):
        configurar("soneto", {"color": "rojo"})
    for mal in ("veinte", 0):
        with pytest.raises(ValueError, match="versos tiene que ser un número"):
            configurar("soneto", {"versos": mal})


# Las reglas, con un catálogo de mentira

SIN_MORALEJA = Regla("sin-moraleja", "No acabes con una moraleja.", (ESCRIBIR, CRITICAR))
SOLO_EL_TEXTO = Regla("solo-el-texto", "Devuelve solo el texto.", obliga=True)
MORALEJA = Regla("moraleja", "Acaba con la moraleja.", obliga=True, anula=("sin-moraleja",))
RAZONA = Regla("razona", "Di por qué cada prueba lleva a la idea.")
DE_MENTIRA = Catalogo(
    [
        Clase("texto", "Texto", reglas=(SIN_MORALEJA, SOLO_EL_TEXTO), parte=("parte", "partes")),
        Clase("relato", "Relato", "texto"),
        Clase("fabula", "Fábula", "relato", reglas=(MORALEJA,)),
        Clase("ensayo", "Ensayo", "texto", usa=("argumentar",)),
        Clase("tesis", "Tesis", "texto", usa=("argumentar",), reglas=(Regla("metodo", "Di cómo se ha investigado."),)),
    ],
    [Capacidad("argumentar", (RAZONA,)), Capacidad("resumir", (SIN_MORALEJA,))],
)


def reglas(clave, momento=ESCRIBIR, **mas):
    return [puesta.es.clave for puesta in configurar(clave, catalogo=DE_MENTIRA, **mas).para(momento)]


def test_las_obligatorias_van_primero_y_despues_lo_particular_antes_que_lo_general():
    assert reglas("relato") == ["solo-el-texto", "sin-moraleja"]
    assert reglas("tesis") == ["solo-el-texto", "razona", "metodo", "sin-moraleja"]


def test_una_fabula_quita_la_regla_general_que_la_estropea():
    assert reglas("fabula") == ["moraleja", "solo-el-texto"]
    assert reglas("fabula", CRITICAR) == []  # y el crítico tampoco se queja de la moraleja
    assert configurar("fabula", catalogo=DE_MENTIRA).anuladas == {"sin-moraleja": "Fábula"}


def test_lo_que_anula_una_regla_no_vuelve_a_entrar_por_otro_lado():
    assert reglas("fabula", capacidades=("resumir",)) == ["moraleja", "solo-el-texto"]


def test_una_capacidad_sirve_a_varias_clases_sin_copiarla():
    ensayo, tesis = (configurar(clave, catalogo=DE_MENTIRA) for clave in ("ensayo", "tesis"))
    assert ensayo.reglas["razona"].es is tesis.reglas["razona"].es
    assert "ensayo" not in claves(tesis)  # comparten capacidad; una tesis no es un ensayo


def test_el_autor_puede_anadir_una_capacidad():
    suya = configurar("relato", capacidades=("argumentar",), catalogo=DE_MENTIRA)
    assert suya.capacidades == {"argumentar": "tú"} and suya.reglas["razona"].de == "tú, al argumentar"


def test_dos_reglas_obligatorias_que_se_excluyen_chocan():
    abierta = Regla("final-abierto", "Deja el final abierto.", obliga=True, anula=("moraleja",))
    otro = DE_MENTIRA.con(Clase("rara", "Fábula rara", "fabula", reglas=(abierta,)))
    suya = configurar("rara", catalogo=otro)
    assert suya.choques[0].entre == ("Fábula rara", "Fábula") and "moraleja" in suya.reglas


def test_una_regla_que_choca_no_quita_nada_por_el_camino():
    ninguna = Regla("a-tu-aire", "Escribe como quieras.", anula=("sin-moraleja", "solo-el-texto"))
    otro = DE_MENTIRA.con(Clase("suelto", "Relato suelto", "relato", reglas=(ninguna,)))
    suya = configurar("suelto", catalogo=otro)
    assert len(suya.choques) == 1 and set(suya.reglas) == {"sin-moraleja", "solo-el-texto"} and suya.anuladas == {}


def test_dos_reglas_distintas_no_pueden_llamarse_igual():
    otro = DE_MENTIRA.con(Clase("raro", "Raro", "relato", reglas=(Regla("sin-moraleja", "Otra cosa."),)))
    with pytest.raises(ValueError, match="dos reglas distintas que se llaman «sin-moraleja»"):
        configurar("raro", catalogo=otro)


def test_una_hija_no_puede_saltarse_lo_que_fija_su_madre():
    otro = CATALOGO.con(Clase("raro", "Soneto raro", "soneto", fija={"versos": Entre(10, 10)}))
    assert configurar("raro", catalogo=otro).choques[0].motivo == "Versos: «Soneto raro» pone 10, y «Soneto» exige 14"


def test_el_arbol_no_tiene_vueltas_ni_repetidas():
    with pytest.raises(ValueError, match="desciende de sí misma"):
        Catalogo([Clase("a", "A", "b"), Clase("b", "B", "a")], []).linaje("a")
    with pytest.raises(ValueError, match="está dos veces"):
        CATALOGO.con(Clase("soneto", "Otro", "poema"))


# En la terminal


def test_la_terminal_ensena_el_arbol_y_cada_clase(capsys):
    assert principal.main(["genero"]) == 0
    assert "\n      soneto " in capsys.readouterr().out
    assert principal.main(["genero", "decima", "--pide", "tono=burlón"]) == 0
    dicho = capsys.readouterr().out
    assert "Texto › Literario › Poema o poemario › Décima" in dicho and "Tono: burlón  (tú)" in dicho


def test_la_terminal_dice_los_choques_y_los_errores(capsys):
    assert principal.main(["genero", "soneto", "--pide", "versos=20"]) == 1
    assert "✗ Versos: pides 20, y «Soneto» exige 14\n  Puedes: dejar 14 · " in capsys.readouterr().out
    assert principal.main(["genero", "sonetto"]) == 2
    assert principal.main(["genero", "soneto", "--pide", "versos"]) == 2
    assert "¿querías decir soneto?" in capsys.readouterr().err

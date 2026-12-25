"""El verso medido con reglas: sílabas, rima, formas y diccionario. Los versos son de autores de dominio público."""

from __future__ import annotations

import pytest

from ghostwriter.verso import diccionario, formas
from ghostwriter.verso.medida import ajustar, medir, ritmo
from ghostwriter.verso.rima import ASONANTE, CONSONANTE, riman
from ghostwriter.verso.silabas import silabas, tonica

VIOLANTE = """Un soneto me manda hacer Violante
que en mi vida me he visto en tal aprieto;
catorce versos dicen que es soneto;
burla burlando van los tres delante.
Yo pensé que no hallara consonante,
y estoy a la mitad de otro cuarteto;
mas si me veo en el primer terceto,
no hay cosa en los cuartetos que me espante.
Por el primer terceto voy entrando,
y parece que entré con pie derecho,
pues fin con este verso le voy dando.
Ya estoy en el segundo, y aun sospecho
que voy los trece versos acabando;
contad si son catorce, y está hecho.""".split("\n")
MAYO = """Que por mayo era, por mayo,
cuando hace la calor,
cuando los trigos encañan
y están los campos en flor,
cuando canta la calandria
y responde el ruiseñor""".split("\n")


@pytest.mark.parametrize(
    "partida",
    "a-bra-zo po-e-ta dí-a ahu-mar prohi-bir cons-truc-ción pe-que-ño ci-güe-ña rey trans-por-te ca-ye-ron hue-so "
    "huér-fa-no a-cha-que in-na-to pa-ís Pa-ra-guay ins-pi-rar o-í-do".split(),
)
def test_silabas(partida):
    assert "-".join(silabas(partida.replace("-", ""))) == partida


def test_el_acento():
    assert [tonica(palabra) for palabra in ("canción", "árbol", "reloj", "casa", "pájaro", "rápidamente")] == [
        1, 0, 1, 0, 0, 3,
    ]  # fmt: skip


@pytest.mark.parametrize(
    "verso, mide",
    [
        ("Un soneto me manda hacer Violante", 11),  # sinalefa
        ("En tanto que de rosa y azucena", 11),  # Garcilaso
        ("cuando los trigos encañan", 8),
        ("y están los campos en flor", 8),  # aguda: una más
        ("Érase un hombre a una nariz pegado", 11),  # Quevedo
        ("caminito de los pájaros", 8),  # esdrújula: una menos
        ("Hombres necios que acusáis", 8),  # sor Juana
        ("la hierba", 3),  # suena a consonante: no hay sinalefa
    ],
)
def test_cuanto_mide(verso, mide):
    assert medir(verso).silabas == mide


def test_sin_palabras_no_hay_verso():
    assert medir("— …") is None


def test_una_licencia_se_dice():
    verso, licencia = ajustar("cuando hace la calor", 8)
    assert (verso.silabas, licencia) == (7, "si se dice separado «cuando | hace»")
    assert ajustar("cuando hace muchísima calor", 8)[1] is None


def test_un_alejandrino_va_en_dos_mitades():
    verso, licencia = ajustar("La princesa está triste… ¿Qué tendrá la princesa?", 14)  # Darío
    assert (verso.silabas, verso.corte, licencia) == (14, 4, "")


def test_el_ritmo_de_un_endecasilabo():
    assert ritmo(medir("En tanto que de rosa y azucena")) == "heroico"
    assert ritmo(medir("cuando los trigos encañan")) is None


@pytest.mark.parametrize(
    "una, otra, como",
    [
        ("vida", "herida", CONSONANTE),
        ("cayó", "calló", CONSONANTE),
        ("sabe", "nave", CONSONANTE),  # se compara cómo suena
        ("casa", "taza", CONSONANTE),  # seseo
        ("vida", "mina", ASONANTE),
        ("México", "léxico", ASONANTE),  # la x de México es una j
        ("vida", "sombra", None),
    ],
)
def test_la_rima(una, otra, como):
    assert riman(una, otra) == como


# Las formas


def test_un_soneto_de_verdad_cumple_la_forma():
    repaso = formas.repasar(VIOLANTE, formas.FORMAS["soneto"])
    assert repaso.fallos == []
    assert repaso.licencias == {13: "si se dice separado «está | hecho»"}
    assert formas.reconocer(VIOLANTE).clave == "soneto"


def test_un_romance_se_alarga_lo_que_haga_falta():
    assert formas.reconocer(MAYO).clave == "romance"
    assert formas.repasar(MAYO * 5, formas.FORMAS["romance"]).pide[-1] == formas.Pide(8, "a")


def test_un_soneto_estropeado():
    malo = [*VIOLANTE[:3], "burla burlando van los tres despacito", *VIOLANTE[4:13]]
    fallos = formas.repasar(malo, formas.FORMAS["soneto"]).fallos
    assert [(fallo.clase, fallo.verso) for fallo in fallos] == [("forma", None), ("medida", 3), ("rima", 3)]
    assert fallos[0].motivo == "Le falta 1 verso para los 14 de su forma"
    assert fallos[1].motivo == "Mide 12 y va de 11: le sobra 1 sílaba"
    assert formas.repasar([*VIOLANTE, "uno de más"], formas.FORMAS["soneto"]).fallos[0].motivo == (
        "Un soneto tiene 14 versos y aquí hay 15"
    )


def test_repetir_la_palabra_no_es_rimar():
    versos = [
        "Hombres necios que acusáis",
        "a la mujer sin razón",
        "sin ver que sois la razón",
        "de lo mismo que culpáis",
    ]
    fallo = formas.repasar(versos, formas.FORMAS["redondilla"]).fallos[0]
    assert fallo.motivo == "«razón» rima consigo misma (verso 2): busca otra palabra"


def test_una_forma_propia():
    assert formas.escribir(formas.leer("7a 11B / 7a 11b")) == "7a 11B / 7a 11B"
    with pytest.raises(ValueError, match="«once» no es un verso"):
        formas.leer("once 11A")


def test_los_tercetos_se_encadenan():
    pide = formas.para_escribir(formas.FORMAS["tercetos"], 10)
    assert ["".join(uno.rima for uno in estrofa) for estrofa in pide] == ["aba", "bcb", "cdcd"]


def test_todas_las_formas_se_dejan_escribir():
    for forma in formas.FORMAS.values():
        pide = [uno for estrofa in formas.para_escribir(forma, 12) for uno in estrofa]
        assert pide and formas.LIBRE not in {uno.rima for uno in pide}, forma.clave


# El diccionario


def test_las_comunes_salen_primero():
    grupos = diccionario.rimas("vida")
    todas = [palabra for grupo in grupos for palabra in grupo]
    assert "herida" in grupos[0] and "vida" not in todas
    assert all(riman("vida", palabra) == CONSONANTE for palabra in todas)


def test_un_nombre_raro_sale_antes_que_un_verbo_raro():
    _, _, nombres, verbos = diccionario.rimas("aprieto")
    assert "boleto" in nombres and "agrieto" in verbos


def test_la_asonante_no_repite_las_consonantes():
    comunes = diccionario.rimas("vida", ASONANTE)[0]
    assert "día" in comunes and "herida" not in comunes


def test_las_que_caben():
    assert "herida" in diccionario.caben("y en el jardín callado de tu", ["herida", "despedida"], 11)
    assert "despedida" not in diccionario.caben("y en el jardín callado de tu", ["herida", "despedida"], 11)


def test_una_palabra_que_no_existe():
    for palabra in "sombra quiere dedos lugares canciones decirlo compruébalo lentamente imposible bajaremos".split():
        assert diccionario.existe(palabra), palabra
    for palabra in "asdrombra porla enla hiello seadura amare comiéremos hiriere".split():
        assert not diccionario.existe(palabra), palabra

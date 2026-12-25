"""Biografías: las fechas cuadran, cada cosa se cuenta una vez y nada se inventa. Con un modelo de mentira."""

from __future__ import annotations

import copy

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor import oficios, retoques
from ghostwriter.escritor.biografia import BIOGRAFO
from ghostwriter.escritor.biografia.traduccion import QUIEN_LO_CUENTA, Traduccion
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.escritor.prosa import reparto
from ghostwriter.escritor.prosa.pedido import pedido
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision import auditor_de_datos, segunda_opinion
from ghostwriter.textos import avisos, cronologia, lo_pedido, los_datos, repartidos

GHOST = """genero biografia
historia "Carmen Ruiz"
vida "Carmen Ruiz" nace 1931-04-02 muere 2009-10
escena 1 "El taller de doña Pilar"
  dato "En 1945 entró en el taller de doña Pilar"
  dato "En 1952 se casó con Tomás Lara"
escena 2 "La Aguja"
  dato "En 1960 abrió una mercería en Jaén"
  dato "En 1974 murió Tomás"
"""


def historia(ghost=GHOST):
    return lectura.leer(ghost)


def avisa(texto, clase=cronologia.NO_CUADRA, parte=1):
    md = f"**{parte}.** {texto}\n"
    todos = [*cronologia.comprobar(historia(), md), *repartidos.comprobar(historia(), md)]
    return [uno.motivo for uno in todos if uno.clase == clase]


# El lenguaje


def test_vida_dice_de_quien_es_y_cuando_nacio():
    vida = historia().vida
    assert vida.quien == "Carmen Ruiz" and vida.nace[0].year == 1931 and vida.muere[1].month == 10
    assert [hecho.escena for _, hecho in historia().aportado] == ["1", "1", "2", "2"]


@pytest.mark.parametrize(
    "linea, dice",
    [
        ('vida "Otra"', "va una sola vez"),
        ("vida", "vida"),
    ],
)
def test_vida_va_una_vez_y_dice_de_quien(linea, dice):
    ghost = GHOST.replace("escena 1", f"{linea}\nescena 1", 1)
    with pytest.raises(ErrorGhost, match=dice):
        historia(ghost)


def test_solo_en_lo_que_cuenta_una_vida():
    with pytest.raises(ErrorGhost, match="«vida» no se usa en este género"):
        lectura.leer('genero carta\nvida "Ana"\n')


# Las cuentas las hace el programa


@pytest.mark.parametrize(
    "texto, dice",
    [
        ("En 1945, a los 20 años, entró en el taller.", "tenía 13 o 14"),
        ("Murió a los 60 años.", "tenía 78"),
        ("En 1952 se casó. Doce años después, en 1960, abrió la mercería.", "de 1952 a 1960 van 8"),
        ("En 1960 abrió la tienda y la llevó durante más de veinte años, hasta que en 1974 murió Tomás.", "van 14"),
        ("En 1960 abrió la tienda. La llevó durante más de veinte años, hasta 1974.", "de 1960 a 1974 van 14"),
    ],
)
def test_una_fecha_que_no_cuadra(texto, dice):
    assert any(dice in motivo for motivo in avisa(texto))


@pytest.mark.parametrize(
    "texto",
    [
        "En 1945, a los 14 años, entró en el taller.",
        "En 1952 se casó. Ocho años después, en 1960, abrió la mercería.",
        "A los tres años de casarse se mudaron.",  # no es una edad
        "En 1960 abrió la tienda. La llevó con él durante catorce años, hasta 1974.",
    ],
)
def test_las_que_cuadran_no_se_avisan(texto):
    assert avisa(texto) == []


def test_una_etapa_no_vuelve_a_contar_lo_de_otra():
    [motivo] = avisa("En 1945 entró en el taller.", repartidos.YA_CONTADO, parte=2)
    assert motivo == "Esto ya lo cuenta «El taller de doña Pilar»"
    assert avisa("En 1960 abrió la mercería.", repartidos.YA_CONTADO, parte=2) == []


def test_los_avisos_llegan_a_la_app():
    dichos = avisos.comprobar(historia(), "**1.** En 1945, a los 20 años, entró en el taller.\n", None)
    assert cronologia.NO_CUADRA in [uno.clase for uno in dichos]


# El plan: el modelo reparte números; el texto lo pone el programa


CUENTA = (
    "La vida de mi abuela Carmen Ruiz. Nació en 1931 en Úbeda. En 1945 entró en un taller. En 1960 abrió una mercería."
)
PLAN = {
    "quien": "Carmen Ruiz",
    "nace": "1931",
    "muere": "",
    "titulo": "Carmen Ruiz",
    "partes": [{"datos": [2, 3], "titulo": "Un taller en Úbeda"}, {"datos": [4], "titulo": "La mercería"}],
    "fuera": [1],
}


def idea(cuenta=CUENTA):
    return Idea(cuenta, 2, "", ghost='genero biografia\nhistoria "?"\n')


def traduce(**cambios):
    plan = reparto.asentar({**copy.deepcopy(PLAN), **cambios}, idea())
    return Traduccion(plan, idea(), "m", 2)


def test_cada_dato_va_en_su_etapa_con_las_palabras_del_autor():
    traducido = traduce()
    leida = historia(f"genero biografia\n{traducido.ghost}")
    assert traducido.errores == [] and leida.vida.quien == "Carmen Ruiz"
    assert [(dato, hecho.escena) for dato, hecho in leida.aportado] == [
        ("Nació en 1931 en Úbeda.", "1"),
        ("En 1945 entró en un taller.", "1"),
        ("En 1960 abrió una mercería.", "2"),
    ]


@pytest.mark.parametrize(
    "cambios, dice",
    [
        ({"quien": "Lola Díaz"}, "no ha hablado de «Lola Díaz»"),
        ({"nace": "1930"}, "no dice «1930»"),
        ({"partes": PLAN["partes"][:1]}, "No está en ninguna parte: «En 1960 abrió una mercería.»"),
        ({"partes": PLAN["partes"][::-1]}, "ponlas en el orden en que pasaron"),
    ],
)
def test_lo_que_esta_mal_en_el_plan(cambios, dice):
    assert any(dice in error for error in traduce(**cambios).errores)


def test_un_titulo_que_vale_para_cualquiera_es_una_duda_y_no_un_error():
    partes = [{**PLAN["partes"][0], "titulo": "Infancia y juventud"}, PLAN["partes"][1]]
    traducido = traduce(partes=partes)
    assert traducido.errores == [] and "le vale a cualquiera" in traducido.dudas[0]


def test_unas_memorias_pueden_no_decir_el_nombre():
    assert f'vida "{QUIEN_LO_CUENTA}" nace 1931' in traduce(quien="").ghost


def test_la_etapa_que_se_queda_sin_datos_no_se_escribe():
    partes = [*PLAN["partes"], {"datos": [4], "titulo": "Otra vez la mercería"}]  # el 4 ya está contado
    assert "Otra vez" not in traduce(partes=partes).ghost


def test_a_cada_etapa_se_le_dan_solo_sus_datos():
    ghost = f"# idea: {CUENTA}\n{GHOST}"
    pide = pedido(historia(), ghost, "2", {}, 200)
    assert "- En 1960 abrió una mercería en Jaén" in pide and "1945" not in pide
    assert "Es la vida de Carmen Ruiz, que nació en 1931." in pide


def test_una_vida_la_escribe_su_oficio():
    assert all(
        oficios.de(generos.GENEROS[clave]) is BIOGRAFO for clave in ("biografia", "memorias", "semblanza", "diario")
    )


# Lo que no ha dicho el autor no se queda


def test_un_nombre_al_empezar_la_frase_tambien_es_un_dato():
    assert los_datos.sale_en("En Jaén abrió la tienda. Tomás Lara la ayudó.", "Jaén, con Tomás Lara")
    assert not los_datos.sale_en("En Granada abrió la tienda.", "En Jaén abrió la tienda.")
    assert not los_datos.sale_en("Luis Pérez la ayudó.", "Tomás la ayudó.")
    assert los_datos.sale_en("Entonces llegó.", "Llegó.")


@pytest.mark.parametrize(
    "frase, cortas",
    [
        ("Murió en Jaén, donde vivió siempre.", ["Murió en Jaén."]),
        ("Su padre, Anselmo, era zapatero, y en casa había de todo.", ["Su padre, Anselmo, era zapatero."]),
        ("Era zapatero y trabajaba en el taller familiar.", ["Era zapatero."]),
        ("En la mercería, con doña Pilar, aprendió.", []),  # lo que queda no es una frase
        ("Las nietas, a quienes enseñó a coser, conservaron su método.", []),  # ni esto: el verbo es de la explicación
    ],
)
def test_a_una_frase_se_le_puede_quitar_la_cola(frase, cortas):
    assert retoques.sin_la_cola(frase) == cortas


class Cree:
    """Hace del modelo que compara con los datos: solo se cree las frases que se le digan."""

    def __init__(self, *frases):
        self.frases = frases

    def lo_ha_dicho(self, frase, _datos):
        return frase in self.frases


class Borrador:
    escena = "1"

    def __init__(self, prosa):
        self.prosa = prosa


def _quita(prosa, *frases, datos_que_faltan=lambda prosa: []):
    """Lo que queda de una prosa cuando se quita lo que el auditor no encuentra en los datos."""

    class Mudo(Escritor):
        def __init__(self):
            self.modelo, self.decir, self.proyecto, self.arnes = Cree(*frases), lambda _: None, "p", self

        def _historia(self):
            return historia()

        def libro(self, _proyecto):
            return self

        def no_lleva(self, _escena):
            return datos_que_faltan(self.puesta)

        def poner(self, _borrador, nueva):
            self.puesta = nueva

        def _que_puede_arreglar(self, _escena):
            return []

    escritor, borrador = Mudo(), Borrador(prosa)
    escritor.puesta = prosa
    hallazgos = [{"tipo": los_datos.NO_LO_HAS_DICHO, "cita": retoques.en_frases(prosa)[-1][1]}]
    escritor._quitar_lo_inventado(borrador, hallazgos)
    return borrador.prosa


def test_se_quita_solo_lo_inventado():
    prosa = "Nació en Úbeda. Murió en Jaén, donde vivió siempre."
    assert _quita(prosa, "Murió en Jaén.") == "Nació en Úbeda. Murió en Jaén."
    assert _quita(prosa) == "Nació en Úbeda."


def test_si_al_quitarlo_se_pierde_un_dato_se_queda_y_lo_decide_el_autor():
    prosa = "Nació en Úbeda. Murió en Jaén, donde vivió siempre."
    assert _quita(prosa, datos_que_faltan=lambda prosa: [] if "Jaén" in prosa else ["Jaén"]) == prosa


def test_en_una_vida_se_es_mas_exigente_que_en_una_carta(monkeypatch):
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "no_anade_nada", lambda frase, *_: 0.0 if "valores" in frase else 1.0)
    texto = "Enseñó a coser a sus nietas, y les transmitió valores."
    [hallazgo] = auditor_de_datos.auditar(texto, historia())
    assert hallazgo["cita"] == texto and hallazgo["tipo"] == los_datos.NO_LO_HAS_DICHO
    carta = lectura.leer('genero carta\nhistoria "T"\ndato "Enseñó a coser a sus nietas"\nescena 1 "T"\n')
    assert list(auditor_de_datos.auditar(texto, carta)) == []


@pytest.mark.parametrize("escribe, queda", [("Cose y imparte clases.", "Cose e imparte clases."), ("Plata o oro.", "Plata u oro."), ("Agua y hielo.", "Agua y hielo.")])  # fmt: skip
def test_e_y_u_donde_toca(escribe, queda):
    assert retoques.limpiar_prosa(escribe) == queda


def test_lo_que_falta_de_un_dato_tambien_se_ve():
    ghost = GHOST + '  dato "Volvió a Úbeda en 1990, para el entierro de su abuelo"\n'
    escrito = "**2.** En 1960 abrió una mercería en Jaén. En 1974 murió Tomás. "
    [aviso] = repartidos.comprobar(historia(ghost), f"{escrito}Volvió a Úbeda en 1990.\n")
    assert (aviso.clase, aviso.motivo) == (
        los_datos.SIN_USAR,
        "No has contado «el entierro de su abuelo», que está en tus datos",
    )
    assert repartidos.comprobar(historia(ghost), f"{escrito}En 1990 enterraron a su abuelo en Úbeda.\n") == []


@pytest.mark.parametrize(
    "frase, otra",
    [
        ("Se unió a Tomás Lara, un ferroviario, en 1952.", "1"),  # con otras palabras
        ("Murió Tomás en 1974.", None),  # es suyo
        ("Carmen Ruiz siguió adelante.", None),  # su nombre sale en todas
    ],
)
def test_una_frase_que_es_de_otra_etapa(frase, otra):
    assert repartidos.de_otra(historia(), "2", frase) == otra


def test_lo_que_ya_cuenta_otra_etapa_se_quita_solo(tmp_path, monkeypatch):
    suyo = "En 1960 abrió una mercería en Jaén y la llenó de botones y de cintas de colores. En 1974 murió Tomás de repente."
    monkeypatch.setattr(Modelo, "prosa", lambda *a, **k: f"En 1952 se casó con Tomás Lara. {suyo}")
    arnes = Arnes(tmp_path)
    arnes.nuevo("carmen", "Carmen Ruiz")
    arnes.declarar("carmen", GHOST)
    genero = generos.GENEROS["biografia"]
    escribiendo = Escritor(arnes, "carmen", Modelo(), rondas=0, revisar=False, decir=lambda _: None, genero=genero)
    escribiendo.escribir_escena("2")
    assert escribiendo.prosas()["2"].strip() == suyo


def test_al_que_escribe_no_se_le_ensena_la_etapa_anterior():
    """Con su final delante, un modelo pequeño la vuelve a contar."""
    pide = pedido(historia(), GHOST, "2", {"anterior": {"titulo": "El taller", "final": "Se casó en 1952."}}, 100)
    assert "Se casó en 1952" not in pide


@pytest.mark.parametrize(
    "genero, frase, fuera",
    [
        ("semblanza", "La biografía de una ingeniera para la web de un congreso.", [1]),
        ("video", "Un vídeo de un minuto para enseñar a hacer pan.", [1]),
        ("biografia", "La biografía de mi abuela Carmen Ruiz.", []),  # dice quién es
        ("alquiler", "El contrato dura dos años.", []),
    ],
)
def test_la_frase_que_pide_el_texto_no_se_cuenta_en_el(genero, frase, fuera):
    idea = Idea(f"{frase} Nació en Teruel.", 1, "", ghost=f'genero {genero}\nhistoria "?"\n')
    plan = {"titulo": "T", "partes": [{"datos": [1, 2], "titulo": "U"}], "fuera": []}
    plan = reparto.asentar(plan, idea)
    assert plan["fuera"] == fuera
    assert plan["partes"][0]["datos"] == [n for n in (1, 2) if n not in fuera]


# Un vídeo se reparte igual: cada cosa, en su bloque


VIDEO = 'genero video\nhistoria "Pan"\nescena 1 "La masa"\n  dato "Lleva 400 gramos de harina"\n'


def test_un_video_cuenta_cada_cosa_en_su_bloque():
    encargo_ = Idea("Lleva 400 gramos de harina. Se hornea 40 minutos.", 2, "", ghost='genero video\nhistoria "?"\n')
    plan = {"titulo": "Pan", "partes": [{"datos": [1], "titulo": "La masa"}, {"datos": [2], "titulo": "El horno"}]}
    oficio = oficios.de(generos.GENEROS["video"])
    traducido = oficio.traducir(oficio.asentar(plan, encargo_), encargo_, "m", 2)
    assert traducido.errores == [] and oficios.de(generos.GENEROS["podcast"]) is oficio
    leida = historia(f"genero video\n{traducido.ghost}")
    assert [hecho.escena for _, hecho in leida.aportado] == ["1", "2"]


@pytest.mark.parametrize(
    "texto, falta",
    [
        ("Se ve: un cuenco.\nEchas 400 gramos de harina.", False),
        ("Echas 400 gramos de harina.\nSe ve: un cuenco.", True),
        ("Se ve: 400 gramos de harina.", True),  # y no se dice nada
    ],
)
def test_en_un_video_lo_que_se_ve_va_delante(texto, falta):
    dichos = [uno.motivo for uno in lo_pedido.comprobar(historia(VIDEO), f"**1.** {texto}\n")]
    assert any("Se ve:" in motivo for motivo in dichos) is falta


def test_en_un_video_cada_linea_acaba_con_su_punto():
    """Sin él no se repasa sola, y se colaba «ni precalentar el horno»."""
    oficio = oficios.de(generos.GENEROS["video"])
    escrito = "Se ve:\nUna olla\n\nSe hornea 40 minutos\n¿A que es fácil?"
    puesto = oficio.anotar(historia(VIDEO), "1", escrito)
    assert puesto == "Se ve:\nUna olla.\n\nSe hornea 40 minutos.\n¿A que es fácil?"
    assert oficio.anotar(historia(VIDEO), "1", escrito, del_autor=True) == escrito


def test_se_encuentra_aunque_el_punto_se_lo_haya_puesto_el_programa():
    escrito = "Se ve: una olla\nSe hornea 40 minutos\nNo hace falta precalentar el horno"
    assert retoques.localizar(escrito, "No hace falta precalentar el horno.") == [2]


def test_una_frase_cambiada_no_se_pega_a_la_siguiente():
    assert retoques.sustituir("Lleva harina. El agua es la base.", {0: "Lleva harina y sal"}) == (
        "Lleva harina y sal. El agua es la base."
    )


def test_en_un_podcast_no_se_ve_nada():
    dichos = lo_pedido.comprobar(historia(VIDEO.replace("video", "podcast")), "**1.** Echas 400 gramos de harina.\n")
    assert not [uno for uno in dichos if "Se ve" in uno.motivo]

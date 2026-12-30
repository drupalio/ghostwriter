"""Artículos y manuales: tus datos, cada uno en su parte, y lo demás lo explica la IA. Con un modelo de mentira."""

from __future__ import annotations

import pytest

from ghostwriter.escritor import oficios, retoques
from ghostwriter.escritor.articulo import ARTICULISTA, Traduccion
from ghostwriter.escritor.corrector import Corrector, Problema
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.escritor.prosa import reparto
from ghostwriter.escritor.prosa.pedido import pedido
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.revision import auditor_de_datos, segunda_opinion
from ghostwriter.revision.cuaderno import _del_tema
from ghostwriter.textos import los_datos

CUENTA = (
    "Un artículo para el blog de mi bar, sobre por qué cerramos los lunes. El bar se llama La Espuela. "
    "Lo llevamos mi mujer y yo desde 2011. Hemos contratado a Dani para los sábados."
)
PARTES = [
    {"titulo": "Los siete días", "que_cuenta": "Cómo era el bar cuando abría todos los días.", "datos": [1, 2]},
    {"titulo": "Los sábados", "que_cuenta": "Cómo han repartido el trabajo desde que descansan.", "datos": [3]},
]


def idea(cuenta=CUENTA, clave="articulo", partes=2):
    return Idea(cuenta, partes, "", ghost=f'genero {clave}\nhistoria "?"\n')


def traducido(partes=PARTES, suya=None):
    suya = suya or idea()
    plan = {"titulo": "Los lunes cerramos", "partes": [dict(parte) for parte in partes], "fuera": []}
    return Traduccion(reparto.asentar(plan, suya), suya, "m", 2)


@pytest.fixture(autouse=True)
def hay_uno_que_sabe(monkeypatch):
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: "uno que sabe")
    monkeypatch.setattr(segunda_opinion, "que_falla", lambda *_: "Es al revés.")


def historia(ghost, clave="articulo"):
    return lectura.leer(f"genero {clave}\n{ghost}")


# El plan


def test_lo_escribe_su_oficio():
    for clave in ("articulo", "divulgativo", "opinion", "manual", "receta"):
        assert oficios.de(generos.GENEROS[clave]) is ARTICULISTA


def test_lo_que_se_pide_no_se_reparte_pero_vale_para_todas_las_partes():
    assert reparto.lo_contado(idea())[0] == "El bar se llama La Espuela."
    assert "Lo que quiere el autor: Un artículo para el blog de mi bar" in reparto.encargar(idea())
    plan = traducido()
    assert not plan.errores
    assert 'dato "Va de: Un artículo para el blog de mi bar, sobre por qué cerramos los lunes"' in plan.ghost


def test_sin_datos_tuyos_tambien_hay_plan():
    suya = idea("Un artículo que explique por qué hay mareas.", "divulgativo")
    assert "No ha contado nada más" in reparto.encargar(suya)
    plan = traducido([{**parte, "datos": []} for parte in PARTES], suya)
    assert not plan.errores and plan.ghost.count("escena ") == 2


def test_lo_que_el_modelo_se_deja_va_con_lo_de_antes():
    plan = traducido([PARTES[0], {**PARTES[1], "datos": []}])
    assert not plan.errores
    primera = plan.ghost.split("escena 2")[0]
    assert 'dato "Hemos contratado a Dani para los sábados."' in primera


@pytest.mark.parametrize(
    "que_cuenta, clave, dice",
    [
        ("El cierre.", "articulo", "no dice qué cuenta"),
        ("Que desde entonces vende un 30 % más que antes.", "articulo", "30 %"),
        ("Que hay que dejar 30 centímetros hasta la pared.", "manual", None),
    ],
)
def test_que_dice_cada_parte(que_cuenta, clave, dice):
    errores = traducido([PARTES[0], {**PARTES[1], "que_cuenta": que_cuenta}], idea(clave=clave)).errores
    assert any(dice in error for error in errores) if dice else not errores


# Lo que se le pide en cada parte


def test_cada_parte_lleva_lo_suyo_y_sabe_lo_que_ya_se_ha_dicho():
    ghost = traducido().ghost
    dicho = pedido(historia(ghost), ghost, "2", {"anterior": "Y así acababa la primera."}, 250)
    assert "Dani" in dicho and "La Espuela" not in dicho
    assert "Los siete días: Cómo era el bar cuando abría todos los días." in dicho
    assert "Y así acababa" not in dicho  # con el final delante, el modelo lo vuelve a escribir


def test_si_el_autor_habla_de_lo_suyo_se_escribe_en_primera_persona():
    ghost = traducido().ghost
    assert "primera persona" in pedido(historia(ghost), ghost, "1", {}, 250)
    suya = idea("Un artículo sobre las mareas. En Galicia suben cuatro metros. En Málaga no se notan.")
    ghost = traducido([{**PARTES[0], "datos": [1]}, {**PARTES[1], "datos": [2]}], suya).ghost
    assert "primera persona" not in pedido(historia(ghost), ghost, "1", {}, 250)


def test_lo_que_ni_la_ia_se_cree_no_se_queda_en_el_plan(monkeypatch):
    preguntado = []

    def es_verdad(frase, _modelo, titulo, plan):
        assert frase in plan and "- Los siete días: " in plan  # suelta, le parece falso casi todo
        preguntado.append((frase, titulo))
        return 0.1 if "imán" in frase else 0.9

    monkeypatch.setattr(segunda_opinion, "es_verdad", es_verdad)
    falsa = "La Luna atrae el mar igual que un imán."
    ghost = traducido([{**PARTES[0], "que_cuenta": f"{falsa} Y así sube el agua en la costa."}, PARTES[1]]).ghost
    [duda] = ARTICULISTA.dudar(historia(ghost), ghost, None, Modelo("m"))
    assert falsa in duda and "parece falso: Es al revés. Dilo como es" in duda
    assert (falsa, "Los lunes cerramos") in preguntado and len(preguntado) == 3
    noticia = historia(ghost, "noticia")  # ahí la IA no explica nada: solo cuenta lo que le han dicho
    assert ARTICULISTA.dudar(noticia, ghost, None, Modelo("m")) == [] and len(preguntado) == 3


# Lo que se comprueba


def test_de_lo_que_explica_la_ia_sale_primero_lo_que_menos_se_cree(monkeypatch):
    creible = {"Uno": 0.9, "Dos": 0.2, "Tres": 0.95, "Cuatro": 0.4, "Cinco": 0.7, "Seis": 0.8}
    texto = " ".join(f"{n} de cada tres mareas la provoca otra cosa distinta." for n in creible)
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *_: 0.0)
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda frase, *_: creible[frase.split()[0]])
    hallazgos = list(auditor_de_datos.auditar(texto, historia('historia "Las mareas"\n', "divulgativo")))
    assert [(uno["cita"].split()[0], uno["tipo"]) for uno in hallazgos] == [
        ("Dos", "parece falso"),
        ("Cuatro", "parece falso"),
        ("Cinco", "compruébalo"),
        ("Seis", "compruébalo"),
    ]


def test_si_no_hay_ninguno_que_sepa_no_se_pregunta(monkeypatch):
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: None)
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *_: 0.0)
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda *_: pytest.fail("Qwen 3 llama falso a casi todo"))
    texto = "Zaragoza está llena de mareas muy altas. Asturias tiene las mareas más altas."
    hallazgos = list(auditor_de_datos.auditar(texto, historia('historia "Las mareas"\n', "divulgativo")))
    assert [(uno["cita"][:3], uno["tipo"]) for uno in hallazgos] == [("Zar", "compruébalo"), ("Ast", "compruébalo")]
    assert Modelo("falso").que_falla("Las mareas las causa el magnetismo.", "Las mareas", "") == ""


def test_antes_de_llamar_falsa_a_una_frase_tiene_que_decir_que_falla(monkeypatch):
    """Señalaba «Localiza la llave en la parte de arriba»: al pedirle qué estaba mal, contestaba que nada."""
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda *_: 0.1)
    monkeypatch.setattr(
        segunda_opinion, "que_falla", lambda paso, *_: "Ábrela solo un poco." if "Quita" in paso else ""
    )
    pasos = "1. Localiza la llave en la parte de arriba.\n2. Quita del todo el tornillo."
    [uno] = auditor_de_datos.auditar(pasos, historia('historia "Purgar un radiador"\n', "manual"))
    assert uno["cita"] == "Quita del todo el tornillo." and "falso: Ábrela solo un poco. Dilo como es" in uno["motivo"]


@pytest.mark.parametrize("falla, mal, queda", [("Es la gravedad", True, "Es la gravedad."), ("Nada.", True, ""), ("Es confusa.", False, "")])  # fmt: skip
def test_lo_que_falla_se_dice_en_una_frase(monkeypatch, falla, mal, queda):
    monkeypatch.undo()
    monkeypatch.setattr(ollama, "pedir", lambda *_: {"que_falla": falla, "esta_mal": mal})
    assert segunda_opinion.que_falla("Las mareas las causa el magnetismo.", "m", "Las mareas") == queda


def test_si_la_ia_no_acaba_de_decir_que_falla_se_sigue_escribiendo(monkeypatch):
    def pedir(*_):
        raise ollama.Cortada("la respuesta de la IA quedó cortada")

    monkeypatch.undo()
    monkeypatch.setattr(ollama, "pedir", pedir)
    assert segunda_opinion.que_falla("Las mareas las causa el magnetismo.", "m", "Las mareas") == ""


def test_en_un_manual_se_mira_cada_paso(monkeypatch):
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda frase, *_: 0.1 if "horizontal" in frase else 0.9)
    pasos = "1. Apaga la caldera.\n2. Ponlo en horizontal.\n3. Abre la válvula."
    hallazgos = list(auditor_de_datos.auditar(pasos, historia('historia "Purgar un radiador"\n', "manual")))
    assert [(uno["cita"], uno["tipo"]) for uno in hallazgos] == [("Ponlo en horizontal.", "parece falso")]


def test_un_paso_se_juzga_con_los_de_antes_delante(monkeypatch):
    """Suelto, «enciende la caldera» le parecía falso; y lo que hace falta es una lista de cosas, que no afirma nada."""
    vistos = {}
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: pytest.fail("una lista de cosas no es un hecho"))
    monkeypatch.setattr(
        segunda_opinion, "es_verdad", lambda frase, _modelo, _titulo, entero: vistos.setdefault(frase, entero) and 0.9
    )
    antes, pasos = "1. Apaga la caldera.", "- Un cubo de plástico de los grandes.\n1. Enciende la caldera."
    manual = historia('historia "Purgar un radiador"\n', "manual")
    assert list(auditor_de_datos.auditar(pasos, manual, antes=antes)) == []
    assert vistos == {"Enciende la caldera.": f"{antes}\n\n{pasos}"}


def test_al_repasar_solo_se_pregunta_por_las_frases_nuevas(monkeypatch):
    preguntado = []
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *_: 0.0)
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda frase, *_: preguntado.append(frase) or 0.1)
    una, falsa, otra = (f"{n} mareas al día las provoca la Luna." for n in ("Dos", "Nueve", "Cuatro"))
    lectura = {"texto": f"{una} {falsa}", "hallazgos": [{"tipo": "parece falso", "motivo": "m", "cita": falsa}]}
    suya = historia('historia "Las mareas"\n', "divulgativo")
    assert auditor_de_datos.repasar(lectura, f"{una} {falsa}", suya) == lectura["hallazgos"] and not preguntado
    [nuevo] = auditor_de_datos.repasar(lectura, f"{una} {otra}", suya)
    assert nuevo["cita"] == otra and preguntado == [otra]


def avisa(texto, clase, clave="divulgativo"):
    suya = historia('historia "Las mareas"\ndato "Va de: por qué hay mareas en Vigo"\nescena 1 "Qué son"\n', clave)
    return [uno.motivo for uno in los_datos.comprobar(suya, f"**1.** {texto}\n") if uno.clase == clase]


def test_los_nombres_que_conoce_todo_el_mundo_no_son_un_aviso():
    for clase in (los_datos.NO_LO_HAS_DICHO, los_datos.POR_COMPROBAR):
        assert not avisa("En Vigo, la Luna tira del agua y la Tierra gira.", clase)


def test_un_nombre_de_la_ia_se_comprueba_y_uno_entero_sobra():
    assert "Newton" in avisa("Lo explicó Newton hace mucho.", los_datos.POR_COMPROBAR)[0]
    assert "Marta Gil" in avisa("Lo explica Marta Gil en su libro.", los_datos.NO_LO_HAS_DICHO)[0]


def test_de_que_va_no_hay_que_contarlo():
    assert not avisa("El agua sube y baja dos veces.", los_datos.SIN_USAR)


@pytest.mark.parametrize(
    "frase, tipo",
    [
        ("Mi mujer trabaja en el bar desde los quince años.", los_datos.NO_LO_HAS_DICHO),
        ("Un local pequeño pierde dinero los días flojos.", auditor_de_datos.COMPRUEBALO),
    ],
)
def test_de_quien_firma_solo_lo_que_ha_dicho(monkeypatch, frase, tipo):
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda *_: 0.9)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *_: 0.0)
    assert [uno["tipo"] for uno in auditor_de_datos.auditar(frase, historia(traducido().ghost))] == [tipo]


# Al arreglar


def test_por_como_suena_no_se_borra_una_frase(monkeypatch):
    prosa = "Las mareas son el subir y bajar del mar. La Luna tira del agua. Eso es todo."
    monkeypatch.setattr(Modelo, "frases", lambda *_: [{"n": 0, "nueva": ""}, {"n": 2, "nueva": ""}])
    corrector = Corrector(Modelo(), 200, ARTICULISTA, generos.GENEROS["articulo"])
    ritmo = Problema("Las frases miden casi lo mismo", "Las mareas son el subir y bajar del mar.", se_queda=True)
    sobra = Problema("Esto ya lo cuenta otra", "Eso es todo.")
    nueva, como = corrector.arreglar([{}, {}], prosa, [ritmo, sobra], 1)
    assert (nueva, como) == ("Las mareas son el subir y bajar del mar. La Luna tira del agua.", "Pulida")


MANUAL, ARTICULO = historia('historia "?"\n', "manual"), historia('historia "?"\n')


@pytest.mark.parametrize(
    "de, prosa, queda",
    [
        (MANUAL, "3. Los zorros entran de noche.", "Los zorros entran de noche."),  # el número de la parte
        (MANUAL, "3. Corta la tabla.\n4. Lija el canto.", "1. Corta la tabla.\n2. Lija el canto."),
        (MANUAL, "Mide.\nCorta.\nLija.\n\nDeja que seque.", "1. Mide.\n2. Corta.\n3. Lija.\n\nDeja que seque."),
        (MANUAL, "- Una sierra.\n- Una lija.\n- Cola.", "- Una sierra.\n- Una lija.\n- Cola."),
        (ARTICULO, "Mide.\nCorta.\nLija.", "Mide.\nCorta.\nLija."),
    ],
)
def test_los_pasos_van_numerados(de, prosa, queda):
    assert ARTICULISTA.anotar(de, "3", prosa) == queda
    assert ARTICULISTA.anotar(de, "3", prosa, del_autor=True) == prosa


def test_una_frase_que_la_siguiente_senala_no_se_puede_quitar():
    prosa = "La Luna es un imán. Esta atracción ocurre por la gravedad. La Tierra gira."
    assert [retoques.se_echaria_en_falta(prosa, n) for n in range(3)] == [True, False, False]
    assert not retoques.se_echaria_en_falta("La Luna es un imán. Estela lo sabía.", 0)
    assert not retoques.se_echaria_en_falta("La Luna es un imán. Por eso sube el mar.", 0)


def test_las_palabras_del_tema_se_repiten_y_las_demas_no_se_cambian_por_otra():
    suya = historia('historia "?"\nescena 1 "La marea y la corriente"\n')
    assert "La marea y la corriente" in _del_tema(suya)
    hallazgo = {"tipo": "repetición", "motivo": "«agua» sale 3 veces", "cita": "El agua"}
    assert "que no sea exacta" in retoques.para_el_modelo(hallazgo, suya)["motivo"]

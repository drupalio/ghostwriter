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


# Lo que se comprueba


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


def test_las_palabras_del_tema_se_repiten_y_las_demas_no_se_cambian_por_otra():
    suya = historia('historia "?"\nescena 1 "La marea y la corriente"\n')
    assert "La marea y la corriente" in _del_tema(suya)
    hallazgo = {"tipo": "repetición", "motivo": "«agua» sale 3 veces", "cita": "El agua"}
    assert "que no sea exacta" in retoques.para_el_modelo(hallazgo, suya)["motivo"]

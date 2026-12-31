"""Lo que hizo alguien y nadie dice quién fue: en el plan, y en el texto."""

from __future__ import annotations

import copy

import pytest

from ghostwriter.escritor import retoques
from ghostwriter.escritor.novela import cabos_sueltos, repaso
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.revision import misterios, segunda_opinion

PAGINA = "¿Quién arrancó la página?"
ESCENA = "Amparo abrió la bitácora.\n\n—Alguien arrancó esta página —dijo Chucho—. No sé quién. Ella la cerró."
PLAN = {
    "personajes": [{"nombre": "Amparo"}, {"nombre": "Chucho"}],
    "secretos": [{"clave": "lancha", "que": "La lancha llegó al puerto."}],
    "objetos": [{"clave": "bitácora"}],
    "preguntas": [],
    "capitulos": [
        {
            "titulo": "I",
            "escenas": [
                {"titulo": "La bitácora", "que_pasa": "Amparo ve que han arrancado una página."},
                {"titulo": "La fonda", "que_pasa": "Chucho se lo cuenta todo a Amparo."},
                {"titulo": "El final", "que_pasa": "Han abierto la caja."},
            ],
        }
    ],
}


@pytest.fixture
def contesta(monkeypatch):
    """Lo que encuentra el modelo en cada texto, y qué textos contestan a algo."""

    def poner(encuentra, contestan=()):
        monkeypatch.setattr(ollama, "pedir_o", lambda *_: {"misterios": encuentra})
        for nombre in ("contesta", "lo_dice_el_plan"):
            monkeypatch.setattr(segunda_opinion, nombre, lambda _que, texto, _m: float(texto in contestan))

    return poner


def test_un_misterio_se_senala_si_nadie_lo_contesta(contesta):
    frase = {"pregunta": PAGINA, "frase": "—Alguien arrancó esta página —dijo Chucho—."}
    contesta([frase, frase, {"pregunta": PAGINA, "frase": "Esto no está en el texto."}])
    (uno,) = misterios.auditar(ESCENA, "el plan", ["Llovía."], ["Chucho"], "m")
    assert (uno["tipo"], uno["cita"]) == (misterios.EN_EL_AIRE, frase["frase"]) and PAGINA in uno["motivo"]
    para = retoques.para_el_modelo(uno, None)
    assert PAGINA in para["motivo"] and "sin «alguien»" in para["motivo"] and not para["se_queda"]
    assert misterios.siguen([uno], ESCENA) == [uno] and misterios.siguen([uno], "Faltaba una página.") == []
    assert misterios.auditar(ESCENA, "el plan", [], ["Chucho"], None) == []


@pytest.mark.parametrize("donde", ["El plan: la arrancó Chucho.", "Chucho le dijo que la página la arrancó él."])
def test_si_lo_dice_el_plan_o_se_sabe_mas_tarde_no_es_un_cabo_suelto(contesta, donde):
    contesta([{"pregunta": PAGINA, "frase": "—Alguien arrancó esta página —dijo Chucho—."}], [donde])
    assert (
        misterios.auditar(
            ESCENA, "El plan: la arrancó Chucho.", ["Chucho le dijo que la página la arrancó él."], [], "m"
        )
        == []
    )


def test_lo_que_hizo_uno_no_lo_hace_otro():
    """Inés arrancaba la página en la escena 11, en la 17 preguntaba quién la había arrancado y en la 18 había sido Anselmo."""
    historia = lectura.leer('historia "X"\npersonaje Inés\npersonaje Anselmo\n')
    plan = "Anselmo: el cura\nrespuesta a página: Anselmo arrancó la página para que nadie supiera del niño."
    mira = lambda texto: misterios.auditar_quien_fue(texto, historia, plan)
    (uno,) = mira("Fermín se acercó. Inés arrancó la página con cuidado y se la dio.")
    assert (uno["tipo"], uno["cita"]) == (
        misterios.FUE_OTRO,
        "Inés arrancó la página",
    ) and "según el plan fue Anselmo" in uno["motivo"]
    for bien in (
        "Anselmo arrancó la página.",
        "Inés arrancó la hoja del calendario.",
        "Inés miró la página.",
        "Nadie arrancó la página.",
    ):
        assert mira(bien) == []
    assert misterios.auditar_quien_fue("Inés arrancó la página.", historia, "respuesta a página: Fue el cura.") == []


def test_el_plan_son_los_secretos_y_los_comentarios():
    ghost = 'historia "X"\npersonaje Ana\n# Ana: la hija\nsecreto robo "Ana robó el reloj"\nescena 1 "Una"\n  # qué pasa: Ana sale.\n'
    assert misterios.lo_planeado(lectura.leer(ghost), ghost) == "Ana robó el reloj\nAna: la hija\nqué pasa: Ana sale."


def test_lo_que_una_escena_dice_que_responde_tiene_que_saberse(contesta):
    """El plan respondía «¿Qué hay en el rollo?» en la escena 8, y hasta la 16 no se contaba."""
    historia = lectura.leer('historia "X"\nhilo rollo "¿Qué hay en el rollo?"\nhilo viaje "El viaje"\nescena 1 "Una"\n')
    lineas = [("cierra rollo", 7), ("cierra viaje", 8), ("abre rollo", 9)]
    contesta([], ["Era la lancha."])
    (uno,) = misterios.auditar_respuestas("No se veía nada.", lineas, historia, "", "m")
    assert (uno["tipo"], uno["linea"]) == (misterios.SIN_RESPONDER, 7) and "«¿Qué hay en el rollo?»" in uno["motivo"]
    assert retoques.para_el_modelo(uno, historia)["motivo"].endswith("no queda claro: ¿Qué hay en el rollo?")
    (uno,) = misterios.auditar_respuestas("No se veía nada.", lineas, historia, "respuesta a rollo: La lancha.", "m")
    assert "Según el plan: «La lancha.»" in uno["motivo"]
    assert retoques.para_el_modelo(uno, historia)["motivo"].endswith("no queda claro: La lancha.")
    assert misterios.auditar_respuestas("Era la lancha.", lineas, historia, "", "m") == []


class Decide:
    """Encuentra un misterio donde se dice «han arrancado» o «han abierto», y lo resuelve."""

    def __init__(self, respuesta="Chucho la arrancó para que nadie la viera.", sabido=False):
        self.respuesta, self.sabido, self.pedido = respuesta, sabido, []

    def misterios(self, texto):
        return [PAGINA] if "Han a" in texto or "han a" in texto else []

    def lo_dice_el_plan(self, _pregunta, plan):
        assert "La lancha llegó al puerto." in plan and "La idea." in plan
        return self.sabido or "Chucho la arrancó" in plan

    def cabe_en(self, dicho, _idea):
        return "imposible" not in dicho

    def datos(self, _mensajes, forma, *_):
        if "escena" in forma["properties"]:
            return {"escena": "2"}
        self.pedido.append(forma["properties"]["quien"]["enum"])
        return {"quien": "Chucho", "respuesta": self.respuesta, "cosa": "Bitácora"}


def test_a_cada_misterio_del_plan_se_le_pone_respuesta_y_una_escena_donde_se_sepa():
    plan, modelo = copy.deepcopy(PLAN), Decide()
    cabos_sueltos.atar(plan, "La idea.", modelo)
    repaso._responder(plan, modelo)
    (ficha,) = plan["preguntas"]  # el de la última escena no: ya no hay dónde responderlo
    assert ficha == {"clave": "quien_bitácora", "pregunta": PAGINA, "respuesta": modelo.respuesta}
    primera, segunda, _ = plan["capitulos"][0]["escenas"]
    assert primera["plantea"] == segunda["responde"] == ["quien_bitácora"]
    assert modelo.pedido == [["Amparo", "Chucho"]]


@pytest.mark.parametrize("modelo", [Decide(sabido=True), Decide("Fue él."), Decide("Chucho, y es imposible.")])
def test_si_ya_se_sabe_o_la_respuesta_no_vale_el_plan_se_queda_como_estaba(modelo):
    plan = copy.deepcopy(PLAN)
    cabos_sueltos.atar(plan, "La idea.", modelo)
    assert plan == PLAN

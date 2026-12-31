"""Lo que cuenta una escena, contra lo que ya cuentan las de antes."""

from __future__ import annotations

import pytest

from ghostwriter.escritor.novela.pedido import pedido
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.revision import auditor, continuidad, critico, misterios, ortografia, segunda_opinion
from ghostwriter.revision.cuaderno import Cuaderno

GENTE = ["Amparo", "Nicanor", "Mateo"]
LA_DIO = "Nicanor entregó la llave de hierro a Amparo."
LA_TIENE = "Nicanor conservó la llave de hierro."
GHOST = (
    'historia "El rollo"\npersonaje Amparo\npersonaje Nicanor\npersonaje Mateo\n'
    'escena 1 "La cabina"\n  cuando 1957-08-20 10:00\n'
    'escena 2 "El muelle"\n  cuando 1957-08-21 10:00\n'
    'escena 3 "Antes de todo"\n  cuando 1957-08-01 10:00\n'
)
TEXTOS = {
    "1": "Nicanor abrió la caja. Le puso la llave de hierro en la mano a Amparo. Ella no dijo nada.",
    "2": "Mateo miraba el mar. Nicanor se guardó la llave de hierro en el saco. Hacía viento.",
    "3": "Nicanor compró la llave de hierro. Era pesada. Nadie lo vio.",
}


@pytest.fixture
def sabe(monkeypatch):
    """Un modelo que ve choque entre dar la llave y seguir teniéndola, y que deduce lo que está escrito igual."""
    parejas = []

    def no_puede_seguir(antes, despues, _modelo):
        parejas.append((antes, despues))
        return 0.97 if (antes, despues) == (LA_DIO, LA_TIENE) else 0.0

    monkeypatch.setattr(segunda_opinion, "no_puede_seguir", no_puede_seguir)
    monkeypatch.setattr(segunda_opinion, "se_deduce", lambda que, de, _modelo: float(que in de))
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: "uno que sabe")
    return parejas


def test_quien_ya_la_dio_no_puede_seguir_teniendola(sabe):
    antes = {"13": ["Mateo entregó unas latas a Nicanor."], "14": [LA_DIO]}
    (uno,) = continuidad.comprobar(TEXTOS["2"], [LA_TIENE], antes, GENTE, "m")
    assert uno["cita"] == "Nicanor se guardó la llave de hierro en el saco."
    assert "escena 14" in uno["motivo"] and "Nicanor entregó la llave de hierro a Amparo" in uno["motivo"]
    assert sabe == [(LA_DIO, LA_TIENE)]  # solo se pregunta por lo que habla de lo mismo
    assert continuidad.comprobar(TEXTOS["2"], [LA_TIENE], antes, GENTE, None) == []


def test_nadie_se_entera_dos_veces_de_lo_mismo(sabe):
    antes = {"3": ["Nicanor se enteró de que la lancha llegó al muelle."], "6": ["Mateo se marchó."]}
    texto = "—La lancha llegó al muelle —dijo Mateo. Nicanor se quedó pálido."
    (uno,) = continuidad.comprobar(texto, ["Nicanor supo que la lancha llegó al muelle."], antes, GENTE, "m")
    assert uno["motivo"].startswith("Nicanor ya sabía desde la escena 3 que la lancha llegó al muelle")
    assert not continuidad.comprobar(texto, ["Mateo supo que la lancha llegó al muelle."], antes, GENTE, "m")


def test_lo_que_no_se_encuentra_en_el_texto_no_se_senala(sabe):
    assert continuidad.comprobar("Mateo miraba el mar.", [LA_TIENE], {"1": [LA_DIO]}, GENTE, "m") == []


def test_al_pulir_la_frase_su_apunte_ya_no_vale():
    (malo,) = [{"tipo": continuidad.NO_SIGUE, "cita": "Se guardó la llave.", "motivo": "m", "apunte": LA_TIENE}]
    lectura_de_antes = {"apuntes": ["Mateo se marchó.", LA_TIENE], "hallazgos": [malo, {"tipo": "relleno"}]}
    assert continuidad.repasar(lectura_de_antes, "Se guardó\nla llave.") == (["Mateo se marchó.", LA_TIENE], [malo])
    assert continuidad.repasar(lectura_de_antes, "Se guardó las manos.") == (["Mateo se marchó."], [])


def test_a_quien_escribe_se_le_recuerda_lo_que_viene_a_cuento():
    antes = {str(n): [f"Mateo vio pasar el barco número {n}." for n in range(n, n + 3)] for n in range(3, 9)}
    antes = {"1": [LA_DIO, "Amparo vendió un cuadro."], **antes}
    dichos = continuidad.recordar(antes, "Nicanor abre la caja con la llave.", GENTE)
    assert dichos[0] == LA_DIO and "Amparo vendió un cuadro." not in dichos
    assert dichos[1:] == [*antes["7"], *antes["8"]]
    assert continuidad.recordar({}, "Nicanor abre la caja.", GENTE) == []


def test_el_cuaderno_apunta_cada_escena_y_la_compara_con_las_que_pasan_antes(tmp_path, monkeypatch, sabe):
    historia = lectura.leer(GHOST)
    nucleo, dejan = Nucleo(historia), {"1": [LA_DIO], "2": [LA_TIENE], "3": ["Nicanor compró la llave de hierro."]}
    leidas = []

    def apuntar(prosa, _modelo):
        leidas.append(prosa)
        return next(dejan[escena] for escena, suya in TEXTOS.items() if suya == prosa)

    monkeypatch.setattr(continuidad, "apuntar", apuntar)
    monkeypatch.setattr(ollama, "comprobar_ia", lambda _modelo: None)
    for modulo, nombre in ((auditor, "auditar_anotaciones"), (auditor, "auditar_omisiones"), (critico, "criticar")):
        monkeypatch.setattr(modulo, nombre, lambda *_: [])
    monkeypatch.setattr(ortografia, "dudosas", lambda *_: [])
    monkeypatch.setattr(misterios, "buscar", lambda *_: [])
    cuaderno = Cuaderno(tmp_path, "x", historia, TEXTOS)
    for escena in TEXTOS:
        assert cuaderno.revisar(escena, nucleo, {}) == []
    suyos = [uno for uno in cuaderno.abiertos()[0] if uno["tipo"] == continuidad.NO_SIGUE]
    assert [uno["escena"] for uno in suyos] == ["2"]  # la 3 pasa antes que las otras dos: no se compara con ellas
    assert list(cuaderno.apuntes_de_antes("2", nucleo)) == ["3", "1"]
    # el autor cambia la escena 1 entera: lo que decía ya no vale
    otro = Cuaderno(tmp_path, "x", historia, {**TEXTOS, "1": "Llovió toda la noche. Nadie salió. Cerraron el cine."})
    assert list(otro.apuntes_de_antes("2", nucleo)) == ["3"]
    # y al arreglar la frase, ni se vuelve a leer la escena ni queda el aviso
    arreglada = TEXTOS["2"].replace("Nicanor se guardó la llave de hierro en el saco.", "Nicanor no llevaba nada.")
    leidas.clear()
    otro = Cuaderno(tmp_path, "x", historia, {**TEXTOS, "2": arreglada})
    otro.revisar("2", nucleo, {}, repaso=True)
    assert not leidas and not [uno for uno in otro.abiertos()[0] if uno["tipo"] == continuidad.NO_SIGUE]


def test_se_le_dice_a_quien_escribe_la_escena():
    ghost = GHOST.replace("21 10:00\n", "21 10:00\n  # que_pasa: Nicanor abre la caja con la llave.\n")
    estado = {"ya_hecho": {"1": [LA_DIO]}}
    dicho = pedido(lectura.leer(ghost), ghost, "2", estado, 600)
    assert "Lo que ya está hecho en el texto" in dicho and f"- {LA_DIO}" in dicho
    assert "Lo que ya está hecho" not in pedido(lectura.leer(ghost), ghost, "2", {}, 600)

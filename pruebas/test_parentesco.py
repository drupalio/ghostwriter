"""Quién puede decir «mi tío»: solo quien lo tiene."""

from __future__ import annotations

from ghostwriter.lenguaje import lectura
from ghostwriter.textos import parentesco

HISTORIA = lectura.leer("""historia "El rollo"
personaje Amparo
personaje Chucho
personaje Hilario
relacion Amparo "sobrina de" Hilario
""")


def _corregida(prosa, es_el=True):
    return parentesco.con_su_nombre(prosa, HISTORIA, lambda *_: es_el)


def test_quien_no_es_su_sobrino_le_llama_por_su_nombre():
    """El proyeccionista decía «mi tío Hilario me dio la orden», y el tío era de Amparo."""
    assert _corregida("—Mi tío Hilario me dio la orden —confesó Chucho.") == "—Hilario me dio la orden —confesó Chucho."
    de_amparo = "—Mi tío Hilario lo filmó —dijo Amparo."
    assert _corregida(de_amparo) == de_amparo


def test_sin_acotacion_habla_el_que_hace_algo_justo_antes():
    antes = "Chucho dio un paso.\n\n—No la toco desde que mi tío murió."
    assert _corregida(antes) == "Chucho dio un paso.\n\n—No la toco desde que Hilario murió."
    calla = "Chucho no respondió.\n\n—Mi tío lo filmó."
    assert _corregida(calla) == calla


def test_puede_hablar_de_un_tio_suyo_que_no_sale():
    """«Mi tío», sin más, se pregunta; y con otro nombre detrás, ni eso."""
    suyo = "—Mi tío me enseñó a proyectar —dijo Chucho."
    assert _corregida(suyo, es_el=False) == suyo
    con_nombre = "—Mi tío Ramón me enseñó —dijo Chucho."
    assert _corregida(con_nombre) == con_nombre


def test_en_el_plan_no_se_duda_de_quien_es_tio():
    dicho = "Chucho le confiesa que su tío Hilario dio la orden, y ella recuerda a su tío."
    assert (
        parentesco.sin_duda(dicho, ["Hilario"])
        == "Chucho le confiesa que Hilario dio la orden, y ella recuerda a su tío."
    )

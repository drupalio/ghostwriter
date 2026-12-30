"""El momento del día, la luz que no es de esa hora y quien hace algo sin estar en la escena."""

from __future__ import annotations

import pytest

from ghostwriter.lenguaje import horas
from ghostwriter.revision import auditor


@pytest.mark.parametrize(
    "hora, dicho",
    [
        ("07:30", "a primera hora de la mañana"),
        ("10:15", "por la mañana"),
        ("23:00", "de noche"),
        ("", ""),
        ("tarde", ""),
    ],
)
def test_como_se_dice_una_hora(hora, dicho):
    assert horas.momento(hora) == dicho


@pytest.mark.parametrize(
    "frase, hora, luz",
    [
        ("Lo acercó a la luz del mediodía y observó las fibras.", "07:30", "luz del mediodía"),
        ("Dobló el papel mientras el sol de julio empezaba a declinar.", "10:15", "sol de julio empezaba a declinar"),
        ("El sol de la mañana proyectaba las sombras como dedos largos.", "14:45", "sol de la mañana"),
        ("El sol de la tarde bañaba el metal.", "17:45", ""),
        ("El pueblo dormía bajo el peso del mediodía.", "10:30", "peso del mediodía"),
        ("El pueblo dormía bajo el peso del mediodía.", "13:30", ""),
        ("La luna iluminaba el andén.", "02:00", ""),
        ("La luna iluminaba el andén.", "12:00", "luna iluminaba"),
        ("Recordó la luz del mediodía en aquel patio.", "07:30", ""),
        ("Era fría como la luz de la mañana.", "22:00", ""),
        ("Lo acercó a la luz del mediodía.", "", ""),
    ],
)
def test_la_luz_es_la_de_su_hora(frase, hora, luz):
    assert horas.otra_luz(frase, hora) == luz


def test_lo_que_dice_alguien_no_es_la_luz_de_la_escena():
    texto = "—Me gusta la luz del mediodía —dijo Irene.\n\nLevantó la tela hacia la luz del mediodía."
    (uno,) = auditor.auditar_la_hora(texto, "07:30")
    assert uno["tipo"] == "hora" and uno["cita"] == "Levantó la tela hacia la luz del mediodía."
    assert "a las 07:30, a primera hora de la mañana" in uno["motivo"]


def test_quien_no_esta_no_hace_nada():
    """La escena de la vía empezaba con Damián en su despacho."""
    texto = (
        "Damián sacó un fajo de papeles del sobre. Irene recordó que Damián pagó la búsqueda. Damián había mentido.\n\n"
        "—Damián dijo que no —contestó ella."
    )
    (uno,) = auditor.auditar_ausentes(texto, ["Damián", "Pedro"])
    assert uno["tipo"] == "no está" and uno["cita"] == "Damián sacó un fajo de papeles del sobre."
    assert auditor.auditar_ausentes(texto, []) == []

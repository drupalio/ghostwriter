"""Lo que pasó antes del libro lleva siempre la misma fecha."""

from __future__ import annotations

import pytest

from ghostwriter.lenguaje import lectura
from ghostwriter.textos import lo_de_antes

GHOST = """historia "El faro"
personaje Nieves
trasfondo naufragio "Naufraga el Santa Olaya frente a Punta Brea"
  cuando 1951-11-14
trasfondo boda "Se casan los padres de Nieves"
  cuando 1951
escena 1 "La hoja"
  cuando 1998-03-02
"""


def dice(prosa, ghost=GHOST):
    return [aviso.motivo for aviso in lo_de_antes.comprobar(lectura.leer(ghost), f"# El faro\n\n**1.** {prosa}\n")]


@pytest.mark.parametrize(
    "prosa, bien",
    [
        ("—Hubo un robo de suministros en el sesenta —soltó Damián.", False),
        ("—El robo de suministros fue en el sesenta y tres.", False),
        ("—El robo de suministros fue en el sesenta y dos.", True),
        ("—En el sesenta me casé yo.", True),
        ("—En el setenta compró otros suministros.", True),
        ("—El robo de los suministros, en el sesenta por ciento de los casos…", True),
    ],
)
def test_el_ano_a_ojo_tambien_es_el_suyo(prosa, bien):
    """El robo de 1962 pasaba a ser «en el sesenta»."""
    robo = 'secreto robo "Hubo un robo de suministros en la harinera en 1962"'
    ghost = GHOST.replace("personaje Nieves\n", f"personaje Nieves\n{robo}\n")
    assert dice(prosa, ghost) == [] if bien else "es de 1962" in dice(prosa, ghost)[0]


@pytest.mark.parametrize(
    "prosa",
    [
        "El naufragio fue el 12 de marzo de 1951.",
        "Leyó en voz alta: «12 de marzo de 1951. Se pierde el Santa Olaya».",
        "El doce de marzo naufragó el Santa Olaya.",
        "En marzo de 1951 el Santa Olaya se fue contra las rocas.",
        "El naufragio, el doce de marzo de mil novecientos cincuenta y uno, no salió en el periódico.",
    ],
)
def test_avisa_de_otra_fecha(prosa):
    (motivo,) = dice(prosa)
    assert "marzo" in motivo and "es del 14 de noviembre de 1951" in motivo


@pytest.mark.parametrize(
    "prosa",
    [
        "El naufragio fue el 14 de noviembre de 1951.",
        "En noviembre de 1951 naufragó el Santa Olaya.",
        "El catorce de noviembre se perdió el Santa Olaya.",
        "El 12 de marzo de 1951 nació su hermana.",  # habla de otra cosa
        "El 12 de marzo volvió a Punta Brea.",  # sin año, y solo comparte el nombre del pueblo
        "El 2 de marzo de 1998 encontró el libro del naufragio.",  # el día de una escena
        "El 3 de mayo de 1960 levantaron una cruz por el naufragio.",  # otro año: es otro suceso
        "En marzo recordaban siempre el naufragio del Santa Olaya.",
    ],
)
def test_calla_si_cuadra_o_habla_de_otra_cosa(prosa):
    assert dice(prosa) == []


def test_si_la_fecha_no_es_exacta_no_dice_nada():
    assert dice("Sus padres se casaron en marzo de 1951.") == []
    assert dice("El naufragio fue el 12 de marzo de 1951.", GHOST.replace("1951-11-14", "hacia 1951-11-14")) == []

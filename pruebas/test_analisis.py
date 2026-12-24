"""El análisis de la prosa: contar, sin IA. Los números se comprueban con textos cortos, contados a mano."""

from __future__ import annotations

import pytest

from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision import analisis
from ghostwriter.taller.taller import Taller

CORTA = "Ana llegó. Llovía mucho en la plaza."
TAMBOR = "El tren salió tarde. El bar cerró pronto. La luz faltó siempre."


def medidas(texto, nombres=()):
    return analisis.analizar({"1": texto}, "1", nombres)["medidas"]


def test_frases_y_palabras():
    suyas = medidas(CORTA)
    assert (suyas["palabras"], suyas["frases"], suyas["media_frase"]) == (7, 2, 3.5)
    assert [frase["palabras"] for frase in analisis.analizar({"1": CORTA}, "1")["frases"]] == [2, 5]


def test_el_ritmo_se_nota_en_lo_que_cambian_las_frases():
    assert medidas(TAMBOR)["variacion"] == 0
    assert medidas(CORTA)["variacion"] > 0.35


def test_lo_que_se_anota_no_cuenta():
    assert medidas("**1.** Ana llegó. [[presentes Ana]]\n:: lugar Casa\n")["palabras"] == 2


def test_el_dialogo_en_tanto_por_ciento():
    assert medidas("—Ven aquí ahora mismo.\n\nAna no se movió.")["dialogo"] == 50


def test_la_claridad_baja_con_frases_y_palabras_largas():
    facil = medidas("El sol cae. La mar es gris. Se va la luz.")
    dificil = medidas(
        "La institucionalización administrativa imposibilitaba consideraciones extraordinariamente particulares."
    )
    assert facil["claridad"] > 80 and facil["se_lee"] == "muy fácil"
    assert dificil["claridad"] < 40 and dificil["se_lee"] == "muy difícil"


def test_las_palabras_que_se_repiten_juntan_singular_y_plural_y_no_los_nombres():
    texto = "La sombra de Clara creció. Las sombras llegaron. Otra sombra. Clara miró. Clara calló."
    assert analisis.mas_usadas(texto, ["Clara"]) == [{"palabra": "sombra", "veces": 3}]


def test_gerundios_adverbios_y_verbos_comodin():
    suyas = medidas("Corriendo, salió rápidamente cuando había luz.")
    assert suyas["gerundios"] > 0 and suyas["mente"] > 0 and suyas["comodines"] > 0
    assert medidas("Cuando el blando bando llegó.")["gerundios"] == 0


@pytest.mark.parametrize(
    "frase, dice",
    [
        ("La canción de la estación era una invitación.", "Riman sin querer"),
        ("Compró una boca casada.", "Tropieza al leerlo en voz alta: «boca casada»"),
    ],
)
def test_como_suena(frase, dice):
    assert any(dice in uno["motivo"] for uno in analisis.analizar({"1": frase}, "1")["sonido"])


def test_un_texto_vacio_no_rompe_nada():
    vacio = medidas("")
    assert (vacio["palabras"], vacio["claridad"], vacio["distintas"]) == (0, None, None)


@pytest.fixture
def cuento(tmp_path):
    (tmp_path / "c.ghost").write_text(
        'historia "Cuento"\nmanuscrito "c.md"\npersonaje Ana\nescena 1 "Llega"\nescena 2 "Se va"\n', encoding="utf-8"
    )
    (tmp_path / "c.md").write_text(f"# Cuento\n\n**1.** {CORTA}\n\n**2.** {TAMBOR}\n", encoding="utf-8")
    return Taller(tmp_path)


def test_una_escena_al_lado_del_texto_entero(cuento):
    dice = cuento.analisis.ver({"archivo": "c.ghost", "escena": "2"})
    assert (dice["titulo"], dice["medidas"]["palabras"], dice["de_todo"]["palabras"]) == ("Se va", 12, 19)
    assert [una["escena"] for una in dice["escenas"]] == ["1", "2"]


def test_se_analiza_lo_que_hay_en_el_editor_aunque_no_se_haya_guardado(cuento):
    dice = cuento.analisis.ver({"archivo": "c.ghost", "escena": "1", "md": "**1.** Nieva.\n"})
    assert dice["medidas"]["palabras"] == 1


def test_sin_texto_lo_dice(cuento):
    with pytest.raises(ErrorGhost, match="no hay texto"):
        cuento.analisis.ver({"archivo": "c.ghost", "escena": "9"})


def test_de_un_poema_salen_sus_versos_medidos(tmp_path):
    (tmp_path / "p.ghost").write_text('genero poema\nhistoria "P"\nmanuscrito "p.md"\nescena 1 "P"\n', encoding="utf-8")
    (tmp_path / "p.md").write_text("**1.** Caminante, no hay camino,\nse hace camino al andar.\n", encoding="utf-8")
    dice = Taller(tmp_path).analisis.ver({"archivo": "p.ghost", "escena": "1"})
    assert [verso["silabas"] for verso in dice["poema"]["versos"]] == [8, 8]
    assert dice["mas_usadas"] == [{"palabra": "camino", "veces": 2}]

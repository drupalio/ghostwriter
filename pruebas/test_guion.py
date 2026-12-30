"""Guiones: solo existe lo que se ve y lo que se dice. La historia la comprueba el núcleo, como en una novela."""

from __future__ import annotations

import copy
import zipfile
from io import BytesIO

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor import oficios, retoques
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.guion import GUIONISTA
from ghostwriter.escritor.guion.pedido import pedido
from ghostwriter.escritor.guion.traduccion import Traduccion
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.novela.textos import EJEMPLO
from ghostwriter.escritor.planificador import Idea
from ghostwriter.lenguaje import cantidades, generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import dialogos
from ghostwriter.textos import avisos, guion, publicar

GHOST = """genero corto
historia "Sin billete"
personaje Luis
personaje Ana
personaje Eva
lugar Tren
escena 1 "El vagón"
  encabezado "INT. TREN – NOCHE"
  debe en Tren
  debe presentes Luis, Ana
"""
ESCENA = """Luis recorre el vagón vacío.

LUIS: ¿Billete?

ANA: (sin mirarlo) No tengo."""


def historia(ghost=GHOST):
    return lectura.leer(ghost)


def avisa(texto, ghost=GHOST):
    return [(uno.clase, uno.motivo) for uno in guion.comprobar(historia(ghost), f"**1.** {texto}\n")]


# El lenguaje


def test_el_encabezado_dice_donde_y_cuando_y_es_de_una_escena():
    assert historia().escenas["1"].encabezado == "INT. TREN – NOCHE"
    with pytest.raises(ErrorGhost, match="va dentro de una escena"):
        lectura.leer('genero corto\nencabezado "INT. TREN – NOCHE"\n')
    with pytest.raises(ErrorGhost, match="«encabezado» no se usa en este género"):
        lectura.leer(GHOST.replace("genero corto", "genero relato"))


@pytest.mark.parametrize(
    "hora, dentro, dice",
    [
        (9, True, "INT. TREN – DÍA"),
        (22, False, "EXT. TREN – NOCHE"),
        (9, None, "TREN – DÍA"),
        (None, True, "INT. TREN"),
    ],
)
def test_el_encabezado_lo_hace_el_programa(hora, dentro, dice):
    assert guion.hacer_encabezado("Tren", hora, dentro) == dice


# Cómo se escribe: «NOMBRE: lo que dice»


def test_se_lee_quien_habla_como_y_que_dice():
    accion, uno, otro = dialogos.leer(ESCENA)
    assert (accion.quien, accion.dice) == ("", "Luis recorre el vagón vacío.")
    assert uno == ("LUIS", "", "¿Billete?") and otro == ("ANA", "sin mirarlo", "No tengo.")
    assert dialogos.escribir(dialogos.leer(ESCENA)) == ESCENA


@pytest.mark.parametrize(
    "del_modelo",
    [
        "INT. TREN – NOCHE\nLuis recorre el vagón vacío.\nLUIS: ¿Billete?\nANA: (sin mirarlo) No tengo.",
        "Luis recorre el vagón vacío.\nLuis: ¿Billete?\nAna (sin mirarlo): No tengo.",
        "Luis recorre el vagón vacío.\n\nLUIS\n¿Billete?\n\nANA\n(sin mirarlo)\nNo tengo.",
        "Luis recorre el vagón vacío.\nLUIS.— ¿Billete?\nANA (sin mirarlo).— No tengo.",
    ],
)
def test_lo_escriba_como_lo_escriba_el_modelo_queda_igual(del_modelo):
    assert dialogos.ordenar(del_modelo, ["Luis", "Ana"]) == ESCENA


def test_una_accion_larga_se_parte_en_lo_que_se_ve_de_una_vez():
    planos = dialogos.ordenar("Entra. Mira. Se sienta. Espera. Se va.", []).split("\n\n")
    assert planos == ["Entra. Mira. Se sienta.", "Espera. Se va."]


def test_quien_no_dice_nada_hace_algo():
    escrito = "ANA: (se queda callada, mira el piano) \nLUIS: Ya."
    assert dialogos.ordenar(escrito, ["Ana", "Luis"]) == "Ana se queda callada, mira el piano.\n\nLUIS: Ya."


QUIETO = "Luis se queda quieto en mitad del pasillo y mira por la ventanilla del vagón vacío.\n" * 3
DA_VUELTAS = QUIETO + "ANA: Lo sabía.\nLUIS: No lo dejó.\nANA: Lo sabía.\nLUIS: No lo dejó."
AVANZA = QUIETO + "ANA: Lo sabía.\nLUIS: ¿Desde cuándo?\nANA: Desde el lunes.\nLUIS: Bájate en la próxima."


def test_una_replica_se_puede_repetir_una_vez():
    assert dialogos.vueltas(DA_VUELTAS) == 2
    assert dialogos.vueltas("ANA: Lo sabía.\nLUIS: No.\nANA: Lo sabía.\nLUIS: No.\nANA: No.") == 0


@pytest.mark.parametrize("escribe", [[DA_VUELTAS, AVANZA], [DA_VUELTAS, ""], [AVANZA, DA_VUELTAS]])
def test_si_la_escena_da_vueltas_se_escribe_otra_vez(tmp_path, monkeypatch, escribe):
    prosas = list(escribe)
    monkeypatch.setattr(Modelo, "prosa", lambda *a, **k: prosas.pop(0))
    arnes = Arnes(tmp_path)
    arnes.nuevo("corto", "Sin billete")
    arnes.declarar("corto", GHOST)
    genero = generos.GENEROS["corto"]
    escribiendo = Escritor(arnes, "corto", Modelo(), rondas=0, revisar=False, decir=lambda _: None, genero=genero)
    escribiendo.escribir_escena("1")
    esperada = "¿Desde cuándo?" if AVANZA in escribe else "No lo dejó."  # si la otra sale vacía, vale la primera
    assert esperada in escribiendo.prosas()["1"]


@pytest.mark.parametrize(
    "que_pasa, esta",
    [
        ("Ana va a la plaza a pensar. Lola la sigue.", True),
        ("Ana encuentra un cuaderno de Lola.", False),
        ("Ana está sola. Lola no está.", False),
    ],
)
def test_quien_hace_algo_en_una_escena_esta_en_ella(que_pasa, esta):
    """Si no, no podría hablar: en la obra de prueba, Lola hablaba «en off» estando delante."""
    assert guion.hace_algo("Lola", que_pasa) == esta


def test_un_nombre_partido_se_arregla():
    """Si se le frena para que no se repita, el modelo parte los nombres, que son lo que más se repite."""
    escrito = "LO,LA: (bajo) Lo tocaba.\nLO.\nANA: Sí.\nLO\nLola mira.\nFIN"
    assert dialogos.ordenar(escrito, ["Ana", "Lola"]) == "LOLA: (bajo) Lo tocaba.\n\nANA: Sí.\n\nLola mira.\n\nFIN"


def test_en_mayusculas_solo_quien_habla():
    assert dialogos.ordenar("ANA mira el suelo.\nANA: No.", ["Ana"]) == "Ana mira el suelo.\n\nANA: No."


def test_lo_que_deja_el_autor_no_se_toca():
    suyo = "INT. TREN\nLuis entra. Mira. Calla. Se va."
    assert GUIONISTA.anotar(historia(), "1", suyo, del_autor=True) == suyo


def test_al_cambiar_una_replica_sigue_siendo_del_mismo():
    assert retoques.sustituir(ESCENA, {2: "Lo he perdido."}).endswith("ANA: (sin mirarlo) Lo he perdido.")


def test_lo_que_se_revisa_como_prosa_no_lleva_los_nombres():
    assert dialogos.sin_nombres(ESCENA) == "Luis recorre el vagón vacío.\n¿Billete?\nNo tengo."
    assert dialogos.solo_la_accion(ESCENA) == "Luis recorre el vagón vacío."


# Lo que se comprueba


def test_quien_habla_existe_y_esta():
    assert avisa(ESCENA) == []
    [(clase, motivo)] = avisa("EVA: Hola.")
    assert clase == guion.QUIEN_HABLA and "Eva, y no está en la escena" in motivo and "(en off)" in motivo
    assert avisa("EVA: (al teléfono) Hola.") == []
    [(clase, motivo)] = avisa("PEPE: Hola.\n\nPEPE: Adiós.")
    assert clase == guion.QUIEN_HABLA and "no es ningún personaje" in motivo


def test_una_escena_dice_donde_pasa():
    sin_nada = GHOST.replace('  encabezado "INT. TREN – NOCHE"\n  debe en Tren\n', "")
    assert avisa(ESCENA, sin_nada)[0][0] == guion.SIN_ENCABEZADO
    assert avisa(ESCENA, GHOST.replace('  encabezado "INT. TREN – NOCHE"\n', "")) == []  # vale el lugar


def test_los_avisos_del_guion_llegan_a_la_app():
    dichos = avisos.comprobar(historia(), "**1.** PEPE: Hola.\n", None)
    assert guion.QUIEN_HABLA in [uno.clase for uno in dichos]


# Publicarlo


def test_publicado_lleva_el_nombre_encima_y_en_word_su_forma():
    texto = publicar.publicable(historia(), f"**1.** {ESCENA}\n", ".")
    assert "## 1. INT. TREN – NOCHE" in texto and "**ANA**  \n(sin mirarlo)  \nNo tengo." in texto
    datos = publicar.a_word(historia(), texto)
    with zipfile.ZipFile(BytesIO(datos)) as word:
        cuerpo = word.read("word/document.xml").decode()
    assert all(
        f'w:val="{estilo}"' in cuerpo for estilo in ("Encabezado", "Personaje", "Acotacion", "Dialogo", "Accion")
    )


# Lo largo: en un minuto caben menos que en un discurso, porque también se ve


def test_los_minutos_de_un_guion():
    minutos = {
        clave: cantidades.en_un_minuto(generos.GENEROS[clave]) for clave in ("corto", "video", "discurso", "carta")
    }
    assert minutos == {
        "corto": cantidades.EN_ESCENA,
        "video": cantidades.POR_MINUTO,
        "discurso": cantidades.POR_MINUTO,
        "carta": None,
    }


# El plan y lo que se le pide


def plan(**de_la_segunda):
    p = copy.deepcopy(EJEMPLO)
    for escena, donde in zip(p["capitulos"][0]["escenas"], ("exterior", "interior")):
        escena["donde_es"] = donde
    p["capitulos"][0]["escenas"][1].update(de_la_segunda)
    return p


def traduce(p, clave="corto"):
    return Traduccion(p, Idea("Una carta sin firma", 2, "", ghost=f'genero {clave}\nhistoria "?"\n'), "m", 2)


def test_cada_escena_del_plan_lleva_su_encabezado():
    traducido = traduce(plan())
    assert traducido.errores == [] and "capitulo" not in traducido.ghost
    assert [una.encabezado for una in historia(f"genero corto\n{traducido.ghost}").escenas.values()] == [
        "EXT. ESTACIÓN – DÍA",
        "INT. CASA – DÍA",
    ]


def test_quien_hace_algo_en_una_escena_se_apunta_solo():
    p = plan()
    otro = p["personajes"][1]["nombre"]
    escena = p["capitulos"][0]["escenas"][0]
    assert otro not in escena["presentes"]
    escena["que_pasa"] += f" {otro} la espera."
    primera = historia(f"genero corto\n{traduce(p).ghost}").escenas["1"]
    assert otro in guion.presentes(primera)


def test_en_el_teatro_no_hay_interiores():
    assert 'encabezado "CASA – DÍA"' in traduce(plan(), "teatro").ghost


def test_lo_que_ya_sabe_o_le_cuentan_no_lo_descubre():
    """El modelo lo apunta de las dos maneras, y el núcleo no acepta el plan."""
    las_dos = plan(descubrimientos=[{"quien": "Elena", "secreto": "venta"}, {"quien": "Marcos", "secreto": "venta"}])
    ghost = traduce(las_dos).ghost
    assert "revela Marcos venta a Elena" in ghost and "descubre" not in ghost


def test_al_que_escribe_se_le_cuenta_que_ha_pasado_y_no_que_se_han_dicho():
    """Con las frases delante, un modelo pequeño vuelve a escribir la misma conversación."""
    ghost = GHOST.replace("  encabezado", "  # qué pasa: Luis pide el billete a Ana.\n  encabezado")
    ghost += 'escena 2 "La estación"\n  debe presentes Luis\n'
    estado = {"anterior": {"titulo": "El vagón", "final": "LUIS: ¿Billete?"}}
    pide = pedido(historia(ghost), ghost, "2", estado, 100)
    assert "- Luis pide el billete a Ana." in pide and "¿Billete?" not in pide
    assert "Luis está solo: nadie habla." in pide and pide.endswith("de unas 100 palabras.")
    assert "nadie habla" not in pedido(historia(ghost), ghost, "1", {}, 100)
    en_el_teatro = ghost.replace("genero corto", "genero teatro")
    assert "nadie habla" not in pedido(historia(en_el_teatro), en_el_teatro, "2", {}, 100)


def test_quien_sale_y_no_esta_apuntado_es_una_duda():
    ghost = GHOST.replace("debe presentes Luis, Ana", "debe presentes Luis")
    ghost = ghost.replace("lugar Tren", 'relacion Ana "hermana de" Luis\nlugar Tren')
    con = {
        dice: ghost.replace("  encabezado", f"  # qué pasa: {dice}\n  encabezado")
        for dice in ("Luis encuentra a su hermana.", "Luis mira a Eva.", "Luis cierra la puerta.")
    }
    modelo = Modelo("m")  # aquí no hay ninguno que sepa: no se le pregunta si cabe en la idea
    dudas = {
        dice: GUIONISTA.dudar(historia(uno), uno, Idea("Luis busca a su hermana"), modelo) for dice, uno in con.items()
    }
    assert ["Ana" in dudas["Luis encuentra a su hermana."][0], "Eva" in dudas["Luis mira a Eva."][0]] == [True, True]
    assert dudas["Luis cierra la puerta."] == []
    pide = {dice: pedido(historia(uno), uno, "1", {}, 100) for dice, uno in con.items()}
    assert ["nadie habla" in uno for uno in pide.values()] == [False, False, True]


def test_un_guion_lo_escribe_su_oficio():
    assert all(oficios.de(generos.GENEROS[clave]) is GUIONISTA for clave in ("guion", "corto", "serie", "teatro"))

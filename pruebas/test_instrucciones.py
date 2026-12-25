"""Lo que se le dice al modelo sale de las reglas del catálogo: las que hereda cada clase, y ninguna más."""

from __future__ import annotations

import re

import pytest
from comun import CODIGO
from test_escritor import plan
from test_por_pasos import banco  # noqa: F401  (es el decorado)

from ghostwriter.catalogo import reglas
from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.configuracion import configurar
from ghostwriter.catalogo.piezas import CORTAR, CRITICAR, ESCRIBIR, FRASEAR, PLANEAR, PULIR, REESCRIBIR, Regla
from ghostwriter.escritor import oficios
from ghostwriter.escritor.corrector import Corrector, Problema
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.oficio import Parte
from ghostwriter.lenguaje import generos, instrucciones, lectura
from ghostwriter.lenguaje.generos import ENSAYO, NOVELA, POEMA
from ghostwriter.revision import critico

CASI_TODAS = 13  # reglas en un mensaje: con más, un modelo pequeño se pierde
MOMENTOS = {PLANEAR, ESCRIBIR, CORTAR, FRASEAR, PULIR, REESCRIBIR, CRITICAR}
TODAS = [regla for regla in vars(reglas).values() if isinstance(regla, Regla)]


def al_escribir(genero):
    return instrucciones.con_reglas(oficios.de(genero).escribe, genero, ESCRIBIR, FRASEAR)


def al_corregir(genero, como):
    """Lo que se le pide al modelo para arreglar una frase o la parte entera."""
    pedidos = []

    class Apunta(Modelo):
        def frases(self, mensajes, semilla=1):
            pedidos.append(mensajes[-1]["content"])
            return []

        def prosa(self, mensajes, palabras, semilla=1):
            pedidos.append(mensajes[-1]["content"])
            return ""

    corrector = Corrector(Apunta(), 100, oficios.de(genero), genero)
    corrector.arreglar([{}, {}], "Ana llegó tarde.", [Problema("suena mal", "Ana llegó" if como == PULIR else None)], 1)
    return pedidos[0]


# De dónde salen


def test_cada_regla_la_usa_alguien_y_sirve_para_algo():
    usadas = {
        clave
        for clase in CATALOGO.clases
        for clave in [*configurar(clase).reglas, *configurar(clase).anuladas]
    }  # fmt: skip
    for regla in TODAS:
        assert regla.clave in usadas, regla.clave
        assert regla.para and set(regla.para) <= MOMENTOS, regla.clave
        assert not re.search(r"[{}]", regla.dice), f"«{regla.clave}» rompería el texto donde se pone"
        assert not regla.falta or CRITICAR in regla.para, regla.clave


def test_lo_comun_esta_escrito_una_sola_vez():
    for ruta in [*(CODIGO / "escritor").rglob("*.py"), CODIGO / "revision" / "critico.py"]:
        codigo = " ".join(ruta.read_text(encoding="utf-8").split())
        repetidas = [regla.clave for regla in TODAS if regla.dice in codigo]
        assert not repetidas and "moraleja" not in codigo, (ruta.name, repetidas)


def test_una_regla_de_todos_los_textos_llega_a_los_tres_con_sus_palabras():
    assert "- Sigue donde acabó la escena anterior, sin repetir lo que ya dice." in al_escribir(NOVELA)
    assert "- Sigue donde acabó la sección anterior, sin repetir lo que ya dice." in al_escribir(ENSAYO)
    for genero, su_parte in ((NOVELA, "la escena"), (ENSAYO, "la sección"), (POEMA, "el poema")):
        assert f"No acabes con una moraleja ni resumiendo {su_parte}." in instrucciones.reglas(genero, ESCRIBIR)


def test_un_poema_no_sigue_donde_acabo_el_anterior():
    assert "sigue" in configurar("poema").anuladas
    assert not any(dicha.startswith("Sigue donde") for dicha in instrucciones.reglas(POEMA, ESCRIBIR))


def test_cada_uno_lleva_lo_que_sabe_hacer_y_no_lo_de_otro():
    assert "secretos" in al_escribir(NOVELA) and "pruebas numeradas" not in al_escribir(NOVELA)
    assert "pruebas numeradas" in al_escribir(ENSAYO) and "raya" not in al_escribir(ENSAYO)


def test_lo_obligatorio_va_delante():
    dichas = instrucciones.reglas(ENSAYO, ESCRIBIR, FRASEAR)
    assert dichas[0].startswith("Los datos salen SOLO de las pruebas")


@pytest.mark.parametrize("clave", CATALOGO.clases)
def test_caben_en_la_cabeza_de_un_modelo_pequeno(clave):
    suya = configurar(clave)
    for momentos in ((PLANEAR,), (ESCRIBIR, FRASEAR), (PULIR,), (REESCRIBIR,), (CRITICAR,)):
        assert len(suya.para(*momentos)) <= CASI_TODAS


def test_no_queda_ningun_hueco_ni_se_cuela_la_palabra_de_otro_genero():
    for genero in (NOVELA, ENSAYO, POEMA):
        oficio = oficios.de(genero)
        dichos = [instrucciones.con_reglas(oficio.planea, genero, PLANEAR), critico.instrucciones_de(genero)]
        if oficio.escribe:
            dichos += [al_escribir(genero), al_corregir(genero, PULIR), al_corregir(genero, REESCRIBIR)]
        for dicho in dichos:
            assert not re.search(r"\{\w+\}", dicho), dicho
            assert genero is NOVELA or "escena" not in dicho, dicho


def test_sin_reglas_no_queda_el_renglon_vacio():
    texto = "Haz esto:\n{reglas}\nY nada más."
    assert instrucciones.con_reglas(texto, NOVELA, "bailar") == "Haz esto:\nY nada más."
    assert instrucciones.en_lista(["Una.", "Otra."]) == "- Una.\n- Otra."


# Corregir y criticar


@pytest.mark.parametrize("genero", [NOVELA, ENSAYO])
def test_el_critico_oye_al_final_lo_que_vale_para_todos_los_textos(genero):
    """Con «final que resume» el primero, el modelo se agarra a él y deja de ver los demás: medido."""
    assert "final que resume" in list(instrucciones.faltas(genero))[-2:]


def test_al_corregir_un_ensayo_se_cuidan_sus_citas():
    assert "Conserva los números entre corchetes" in al_corregir(ENSAYO, PULIR)
    assert "corchetes" not in al_corregir(NOVELA, PULIR)
    assert "sin cambiar lo que sostiene" in al_corregir(ENSAYO, REESCRIBIR)
    assert "un objeto que cambia de manos" in al_corregir(NOVELA, REESCRIBIR)


def test_el_critico_mira_lo_mismo_que_se_pidio_al_escribir():
    assert set(instrucciones.faltas(NOVELA)) == {
        "final que resume",
        "relleno",
        "dice en vez de mostrar",
        "imagen gastada",
        "explica de más",
        "diálogo artificial",
    }
    assert set(instrucciones.faltas(ENSAYO)) == {
        "final que resume",
        "repite",
        "vago",
        "se contradice",
        "dato sin explicar",
        "no se sigue",
    }
    dicho = critico.instrucciones_de(ENSAYO)
    assert '- "repite": dice otra vez, con otras palabras, algo que la sección ya ha dicho.' in dicho
    assert dicho.endswith("no propongas datos nuevos.") and "Que ninguna frase sobre" not in dicho


# Una clase nueva, sin tocar nada más


def test_una_fabula_se_escribe_y_se_critica_con_lo_suyo():
    fabula = generos.GENEROS["fabula"]
    dichas = instrucciones.reglas(fabula, ESCRIBIR, FRASEAR)
    assert dichas[0].startswith("Acaba con la moraleja")  # obliga: va la primera
    assert not any("No acabes con una moraleja" in dicha for dicha in dichas)
    assert any("Diálogos con raya" in dicha for dicha in dichas)  # lo demás lo hereda
    faltas = instrucciones.faltas(fabula)
    assert "final que resume" not in faltas  # el crítico no protesta de ella
    assert "Lees UNA escena de una fábula." in critico.instrucciones_de(fabula)


# Y llegan de verdad al modelo


def test_el_plan_y_la_escena_se_piden_con_esas_reglas(banco):  # noqa: F811
    f = banco.modelo(plan())
    banco.con_plan()
    assert "- Pocos elementos y bien usados" in f.recibidos[0]["mensajes"][0]["content"]
    assert al_escribir(NOVELA) in [mensaje["content"] for pedido in f.recibidos for mensaje in pedido["mensajes"]]


POEMARIO = """genero poema
historia "P"
forma mia "7a 7a"

escena 1 "Uno"
escena 2 "Dos"
  forma soneto
escena 3 "Tres"
  forma mia
"""


def test_cada_poema_lleva_las_reglas_de_su_forma():
    historia, poeta = lectura.leer(POEMARIO), oficios.de(POEMA).autor
    suyos = [poeta(Modelo(), Parte(historia, POEMARIO, parte, 8), print, 1) for parte in ("1", "2", "3")]
    assert [suyo.genero.configuracion().valores["forma"].es for suyo in suyos] == ["libre", "soneto", "mia"]
    corta = "Cada verso se corta donde uno respira o donde el corte sorprende. Una frase puede ocupar varios."
    assert [corta in instrucciones.reglas(suyo.genero, ESCRIBIR, CORTAR) for suyo in suyos] == [True, False, False]
    for suyo in suyos:
        assert "El sentimiento no se nombra: se nota." in suyo.papel

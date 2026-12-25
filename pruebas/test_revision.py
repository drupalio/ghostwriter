"""Estilo (sin IA), auditor y crítico (con una IA de mentira) y cómo se cierran en el arnés."""

from __future__ import annotations

import json

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.ia import ollama
from ghostwriter.ia.lectura import leer_escenas
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.generos import NOVELA
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision import auditor, critico, estilo, segunda_opinion

MALA = """Elena estaba muy triste. Un escalofrío le recorrió la espalda cuando entró en la cocina y vio la carta. Sintió una mezcla de miedo y alivio.

—Como ya sabes, Marcos, mamá murió hace diez años —susurró Elena.

—Lo sé —murmuró él.

—Entonces quédate —espetó ella. Elena caminó hacia la puerta. Elena abrió la puerta. Elena miró el pasillo."""


def test_estilo_encuentra_lo_que_delata_la_prosa_en_serie():
    hallados, medida = estilo.revisar(MALA, ["Elena", "Marcos"])
    tipos = {h["tipo"] for h in hallados}
    assert {"frase hecha", "diálogo", "repetición", "ritmo"} <= tipos
    assert any("«un escalofrío le recorrió»" in h["motivo"] for h in hallados)
    assert any("como ya sabes" in h["motivo"] for h in hallados)
    assert any("verbos de habla rebuscados" in h["motivo"] for h in hallados)
    assert all(h["cita"] for h in hallados)
    assert 0 < medida["dialogo"] < 1


def test_estilo_no_marca_prosa_limpia_ni_nombres_ni_dialogo():
    limpia = (
        "Pilar dejó la llave en el mostrador. Irene la miró sin tocarla.\n\n"
        "—Es tuya —dijo Pilar—. Tuya, tuya, tuya.\n\nFuera seguía nevando sobre Cerrolobo."
    )
    hallados, _ = estilo.revisar(limpia, ["Pilar", "Irene", "Cerrolobo"])
    assert hallados == []


def test_ecos_entre_escenas():
    escenas = {str(i): f"Llegó con el abrigo puesto y se sentó. Escena {i}." for i in range(1, 4)}
    ecos = estilo.ecos(escenas)
    assert len(ecos) == 1 and "con el abrigo puesto" in ecos[0]["motivo"] and ecos[0]["escenas"] == ["1", "2", "3"]
    assert estilo.ecos({"1": escenas["1"], "2": escenas["2"]}) == []


@pytest.fixture
def ia(monkeypatch):
    """Una IA de mentira: devuelve lo que la prueba le diga según las instrucciones que reciba."""
    respuestas = {}

    def pedir(instrucciones, texto, esquema, modelo, pensar=False):
        for clave, r in respuestas.items():
            if clave in instrucciones:
                return r(texto) if callable(r) else r
        raise AssertionError("instrucciones inesperadas")

    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(ollama, "pedir", pedir)
    monkeypatch.setattr(
        ollama,
        "sondear",
        lambda *a, **k: [[0.0, -5.0], [0.0, -5.0]] if respuestas.get("_si") else [[-5.0, 0.0], [-5.0, 0.0]],
    )
    return respuestas


TEXTO = "Andrés subió al coche y se marchó de Cerrolobo sin despedirse.[[muere Andrés]] Teresa lo vio irse."


def test_auditor_entiende_los_nombres_de_varias_palabras(monkeypatch):
    """Con «Don Juan» se creía que faltaba anotar lo que ya estaba anotado."""
    h = lectura.leer('personaje "Don Juan"\npersonaje "Doña Inés"\nsecreto carta "La carta es falsa"\nescena 1 "Uno"\n')
    propuesto = 'revela "Don Juan" carta a "Doña Inés"'
    monkeypatch.setattr(leer_escenas, "leer_escena", lambda *a, **k: (None, [propuesto + ' | "se lo dijo"'], None))
    monkeypatch.setattr(segunda_opinion, "lo_cuenta", lambda *a, **k: 1.0)
    prosa = "Don Juan se lo dijo a Doña Inés."
    assert len(auditor.auditar_omisiones("1", prosa, h, [])) == 1
    assert not auditor.auditar_omisiones("1", prosa, h, [(propuesto, 5)])
    assert not auditor.auditar_omisiones("1", prosa, h, [], sabian={("Doña Inés", "carta"), ("Don Juan", "carta")})


def test_auditor_marca_la_anotacion_que_el_texto_no_cuenta(ia):
    ia["auditor"] = {"hechos": [{"n": 1, "veredicto": "no lo cuenta", "cita": ""}]}
    hallados = auditor.auditar_anotaciones(TEXTO, [("muere Andrés", 3), ("cuando 2020", 1)])
    assert len(hallados) == 1 and "«muere Andrés»" in hallados[0]["motivo"] and hallados[0]["linea"] == 3
    ia["auditor"] = {"hechos": [{"n": 1, "veredicto": "lo contradice", "cita": "una frase que no está"}]}
    assert auditor.auditar_anotaciones(TEXTO, [("muere Andrés", 3)]) == []  # acusar sin cita, no
    ia["auditor"] = {"hechos": [{"n": 1, "veredicto": "lo cuenta", "cita": "se marchó"}]}
    assert auditor.auditar_anotaciones(TEXTO, [("muere Andrés", 3)]) == []


def test_critico_exige_cita_literal_y_segunda_opinion(ia):
    texto = " ".join(["Elena estaba muy triste aquella mañana de invierno."] * 12)
    ia["editor"] = {
        "problemas": [
            {
                "tipo": "dice en vez de mostrar",
                "cita": "Elena estaba muy triste",
                "por_que": "Nombra la emoción.",
                "propuesta": "Un gesto.",
            },
            {"tipo": "relleno", "cita": "algo que no está en el texto", "por_que": "x", "propuesta": "y"},
        ]
    }
    assert critico.criticar(texto, NOVELA) == []  # la segunda opinión dice que no
    ia["_si"] = True
    hallados = critico.criticar(texto, NOVELA)
    assert [h["cita"] for h in hallados] == ["Elena estaba muy triste"]


def proyecto(tmp_path):
    a = Arnes(tmp_path)
    a.nuevo("p", "Prueba")
    assert a.declarar(
        "p",
        """personaje Ana
personaje Luis
lugar Casa
escena 1 "Uno"
  cuando 2020-01-01
  en Casa
  presentes Ana, Luis
""",
    )["aceptada"]
    return a


def test_revision_en_el_arnes_se_cierra_reescribiendo_o_descartando(tmp_path, ia):
    a = proyecto(tmp_path)
    r = a.escribir("p", "1", "Un escalofrío le recorrió la espalda a Ana. Luis no dijo nada.")
    assert r["compila"] and r["estilo"] and r["estilo"][0]["tipo"] == "frase hecha"
    c = a.comprobar("p")
    assert c["completa"] and not c["terminado"] and c["revision"]["sin_revisar"] == ["1"]

    ia["auditor"] = {"hechos": []}
    ia["Lees UNA escena de una novela y anotas"] = {
        "lugar": None,
        "presentes": ["Ana", "Luis"],
        "fecha": None,
        "edades": [],
        "saberes": [],
        "titulo": "Uno",
    }
    ia["editor"] = {"problemas": []}
    r = a.revisar("p", "1")
    assert r["sin_revisar"] == [] and [x["tipo"] for x in r["abiertos"]] == ["frase hecha"]
    ident = r["abiertos"][0]["id"]
    with pytest.raises(ErrorGhost, match="por qué"):
        a.descartar("p", ident, "no")
    a.descartar("p", ident, "Es la voz de Ana: la narradora habla así a propósito.")
    assert a.comprobar("p")["terminado"]
    guardado = json.loads((tmp_path / ".ghostwriter" / "p.revision.json").read_text(encoding="utf-8"))
    assert guardado["descartadas"][ident]["motivo"].startswith("Es la voz de Ana")

    # Reescribir la escena deja sin valor la revisión con IA: hay que volver a pasarla.
    a.escribir("p", "1", "Ana se frotó los brazos. Luis no dijo nada.")
    c = a.comprobar("p")
    assert c["revision"]["sin_revisar"] == ["1"] and not c["terminado"]

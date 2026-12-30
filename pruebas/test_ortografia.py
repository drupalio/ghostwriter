"""Las palabras que no existen: «chiruiera», «lasitorres»."""

from __future__ import annotations

from ghostwriter.escritor import retoques
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.revision import ortografia, segunda_opinion
from ghostwriter.revision.cuaderno import Cuaderno

TEXTO = "Damián abrió la puerta para que chiruiera. —Nadie lo negara —dijo la maestra. El viento seguía en Santorres."


def test_se_buscan_sueltas_y_solo_las_nuevas(monkeypatch):
    pedidas = []

    def pedir_o(si_falla, instrucciones, texto, *_):
        pedidas.append(texto)
        return {"palabras": ["chiruiera", "negara", "inventada"]}

    monkeypatch.setattr(ollama, "pedir_o", pedir_o)
    monkeypatch.setattr(ortografia, "POCAS", 3)
    assert ortografia.dudosas(TEXTO, {"puerta", "viento"}, "m") == ["chiruiera", "negara"]
    (pedida,) = pedidas
    assert "puerta" not in pedida and "antorres" not in pedida  # ya vista, y un nombre
    assert ortografia.dudosas("La puerta chirría.", {"puerta"}, "m") == ["chirría"] and len(pedidas) == 1


def test_decide_el_que_sabe_con_la_frase_delante(monkeypatch):
    preguntado = []

    def esta_bien_escrita(palabra, frase, modelo):
        preguntado.append((palabra, frase))
        return 0.01 if palabra == "chiruiera" else 0.99

    monkeypatch.setattr(segunda_opinion, "esta_bien_escrita", esta_bien_escrita)
    (una,) = ortografia.auditar(TEXTO, ["chiruiera", "negara"], "m")
    assert una["tipo"] == "errata" and una["cita"] == "Damián abrió la puerta para que chiruiera."
    assert "«chiruiera»" in una["motivo"]
    assert preguntado[1] == ("negara", "—Nadie lo negara —dijo la maestra.")
    al_modelo = retoques.para_el_modelo(una, None)
    assert al_modelo["cita"] == una["cita"] and al_modelo["se_queda"]  # se corrige la palabra, no se quita la frase


def test_las_letras_de_otro_alfabeto_sobran():
    """En el plan de un libro, Mateo tachaba un nombre «con un炭 lápiz»."""
    (una,) = ortografia.auditar("Mateo lo tachó con un炭 lápiz. No había nadie.", [], "m")
    assert una["cita"] == "Mateo lo tachó con un炭 lápiz." and "炭" in una["motivo"]
    assert ortografia.auditar("Escribió 山, luego 川, y al final 木.", [], "m") == []  # a propósito
    assert ortografia.auditar("El ángulo α mide 30°, según «Le Monde»… —dijo.", [], "m") == []


def test_la_que_salio_mal_se_vuelve_a_mirar():
    mala = {"tipo": "errata", "motivo": ortografia.NO_EXISTE.format("chiruiera"), "cita": ""}
    miradas = ortografia.ya_miradas({"texto": TEXTO, "hallazgos": [mala]})
    assert "puerta" in miradas and "chiruiera" not in miradas
    assert ortografia.ya_miradas(None) == set()


def test_sin_un_modelo_que_sepa_no_se_miran(tmp_path, monkeypatch):
    historia = lectura.leer('historia "X"\npersonaje Ana\nescena 1 "Una"\n')
    cuaderno = Cuaderno(tmp_path, "x", historia, {"1": TEXTO})
    pasos = [("crítico", list)]
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: None)
    assert cuaderno._con_las_erratas(pasos, "1", "m", None) == pasos
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: "sabe")
    monkeypatch.setattr(ortografia, "dudosas", lambda *_: ["chiruiera"])
    monkeypatch.setattr(segunda_opinion, "esta_bien_escrita", lambda *_: 0)
    con_ellas = cuaderno._con_las_erratas(pasos, "1", "m", None)
    assert cuaderno._leer_con(con_ellas, "1") == []
    assert [uno["tipo"] for uno in cuaderno.abiertos("1")[0]].count("errata") == 1

"""El evaluador dentro de la app: en segundo plano, por la red local y desde la terminal."""

from __future__ import annotations

import http.client
import json
import shutil
import threading
import time
import urllib.parse

import pytest
from comun import RAIZ

from ghostwriter.contratos import contratos
from ghostwriter.evaluador import repaso
from ghostwriter.formal import lean
from ghostwriter.ia import ollama
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.revision import segunda_opinion
from ghostwriter.taller import evaluaciones
from ghostwriter.taller.taller import Taller
from ghostwriter.terminal import principal
from ghostwriter.web.servidor import Servidor

GHOST = """historia "La vuelta"
manuscrito "vuelta.md"
personaje María
personaje Luis
lugar Pueblo
lugar Madrid
viaje Pueblo Madrid 5h
secreto carta "Luis escondió la carta de su madre"
hilo perdon "¿Perdonará Luis a María?"

escena 1 "La marcha"
  cuando 2024-03-01 10:00
  en Pueblo
  presentes María, Luis
  abre perdon

escena 2 "El entierro"
  cuando 2024-03-12 10:00
  en Pueblo
  presentes María
  muere Luis
"""
MD = "# La vuelta\n\n**1.** María cerró la puerta y no miró atrás.\n\n**2.** Enterraron a Luis por la mañana.\n"
VIVO = {"texto": "Luis llega a Madrid", "escena": "2", "hechos": ["en Madrid", "presentes Luis"]}


def test_un_libro_aprende_tambien_de_los_demas_de_su_saga(monkeypatch, tmp_path):
    monkeypatch.setattr(evaluaciones, "_hay_ia", lambda: False)
    shutil.copytree(RAIZ / "dos-caminos", tmp_path / "dos-caminos", ignore=shutil.ignore_patterns(".*"))
    taller = Taller(tmp_path)
    libro = "dos-caminos/1-patio.ghost"
    saga, otros = taller.sagas.companeros(libro)
    assert (saga, len(otros)) == ("dos-caminos/dos-caminos.saga", 6)
    salen = [
        uno for uno in taller.evaluaciones.frases(libro, "continuar", "")["candidates"] if uno["form"] == "sentence"
    ]
    assert len(salen) >= 3
    (tmp_path / "dos-caminos/3-muelle.ghost").write_text("esto no es una historia", encoding="utf-8")
    assert taller.evaluaciones.frases(libro, "continuar", "")["status"] == "ok"  # uno a medio escribir no estorba


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    def sin_ollama(*_):
        raise ErrorGhost("Ollama está cerrado")

    monkeypatch.setattr(ollama, "comprobar_ia", sin_ollama)
    (tmp_path / "vuelta.ghost").write_text(GHOST, encoding="utf-8")
    (tmp_path / "vuelta.md").write_text(MD, encoding="utf-8")
    return tmp_path


@pytest.fixture
def servicio(carpeta):
    return Taller(carpeta).evaluaciones


def acabar(taller):
    for _ in range(400):
        if not taller.tareas.leyendo:
            return taller.tareas.actual
        time.sleep(0.05)
    raise AssertionError("la evaluación no acaba")


def test_se_evalua_en_segundo_plano_y_queda_guardada(carpeta):
    taller = Taller(carpeta)
    tarea = taller.evaluaciones.evaluar({"archivo": "vuelta.ghost", **VIVO})
    fin = acabar(taller)
    assert fin["estado"] == "listo" and fin["total"] == len(tarea["pasos"])
    (guardada,) = Taller(carpeta).evaluaciones.lista("vuelta.ghost")["evaluaciones"]  # otra sesión de la app
    assert guardada["sesion"] == tarea["evaluacion"] and guardada["estado"] == "REQUIRES_REVISION"
    assert guardada["texto"] == VIVO["texto"] and guardada["decision"] is None


def test_lo_que_se_ensena_esta_en_espanol(servicio):
    sesion = servicio.evaluar_ahora({"archivo": "vuelta.ghost", **VIVO})["session"]
    dicho = servicio.ver("vuelta.ghost", sesion)
    assert dicho["hechos"] == [
        {"texto": "en Madrid", "frase": "Ocurre en Madrid"},
        {"texto": "presentes Luis", "frase": "Está Luis"},
    ]
    pruebas = [prueba for uno in dicho["findings"] for prueba in uno["evidence"] if prueba["kind"] == "fact"]
    assert "Luis muere" in {prueba["frase"] for prueba in pruebas}


def test_evaluar_no_toca_la_novela(carpeta, servicio):
    servicio.evaluar_ahora({"archivo": "vuelta.ghost", **VIVO})
    servicio.que_podria_venir("vuelta.ghost", "1")
    assert servicio.arranques("vuelta.ghost", "1")["status"] == "insufficient_data"  # dos frases no bastan
    assert (carpeta / "vuelta.ghost").read_text(encoding="utf-8") == GHOST
    assert (carpeta / "vuelta.md").read_text(encoding="utf-8") == MD


def test_otra_version_dice_lo_que_ha_resuelto(servicio):
    antes = servicio.evaluar_ahora({"archivo": "vuelta.ghost", **VIVO})["session"]
    cambiada = {"texto": "María llega a Madrid", "escena": "2", "hechos": ["en Madrid", "presentes María"]}
    ahora = servicio.evaluar_ahora({"archivo": "vuelta.ghost", **cambiada, "version_de": antes})["session"]
    cambio = servicio.ver("vuelta.ghost", ahora)["cambio"]
    assert (cambio["from"], cambio["to"]) == ("REQUIRES_REVISION", servicio.ver("vuelta.ghost", ahora)["status"])
    assert any("Luis" in dice and "muerto" in dice for dice in cambio["solved"])
    servicio.borrar({"archivo": "vuelta.ghost", "sesion": antes})
    assert servicio.ver("vuelta.ghost", ahora)["cambio"] is None


def test_la_decision_es_del_escritor_y_se_recuerda(servicio):
    sesion = servicio.evaluar_ahora({"archivo": "vuelta.ghost", **VIVO})["session"]
    pide = {"archivo": "vuelta.ghost", "sesion": sesion}
    (guardada,) = servicio.decidir({**pide, "decision": "accepted"})["evaluaciones"]  # aunque choque
    assert guardada["decision"] == "accepted" and guardada["estado"] == "REQUIRES_REVISION"
    with pytest.raises(ErrorGhost):
        servicio.decidir({**pide, "decision": "quizá"})
    assert servicio.borrar(pide)["evaluaciones"] == []


def test_lo_que_podria_venir_cabe_en_la_historia(servicio):
    dicho = servicio.que_podria_venir("vuelta.ghost", "2")
    assert dicho["base"] == ["presentes María"]
    for uno in dicho["alternatives"]:
        assert "Luis" not in uno["notation"]  # ya ha muerto
        assert 0 < uno["probability"] <= 1


def test_por_la_red_local(carpeta):
    s = Servidor(carpeta, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def pedir(metodo, ruta, **datos):
        c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=20)
        datos = {"archivo": "vuelta.ghost", **datos}
        if metodo == "GET":
            c.request("GET", f"/api/{ruta}?{urllib.parse.urlencode(datos)}")
        else:
            c.request("POST", f"/api/{ruta}", json.dumps(datos), {"Content-Type": "application/json"})
        respuesta = c.getresponse()
        return respuesta.status, json.loads(respuesta.read())

    try:
        assert pedir("GET", "evaluaciones")[1]["evaluaciones"] == []
        estado, tarea = pedir("POST", "evaluar", **VIVO)
        assert estado == 200
        for _ in range(400):
            if pedir("GET", "archivos")[1]["tarea"]["estado"] != "leyendo":
                break
            time.sleep(0.05)
        sesion = tarea["evaluacion"]
        assert pedir("GET", "evaluacion", sesion=sesion)[1]["status"] == "REQUIRES_REVISION"
        assert pedir("GET", "posibles", escena="1")[1]["base"] == ["presentes María, Luis"]
        assert pedir("POST", "decidir", sesion=sesion, decision="discarded")[0] == 200
        assert pedir("POST", "borrar_evaluacion", sesion=sesion)[1]["evaluaciones"] == []
        assert pedir("GET", "evaluacion", sesion=sesion)[0] == 400
        assert pedir("GET", "evaluaciones", archivo="../otra.ghost")[0] == 400
    finally:
        s.shutdown()


@pytest.fixture
def con_valdemora(carpeta):
    for nombre in ("valdemora.ghost", "valdemora.md"):
        (carpeta / nombre).write_text((RAIZ / nombre).read_text(encoding="utf-8"), encoding="utf-8")
    return Taller(carpeta).evaluaciones


def test_el_modelo_local_solo_descarta_frases(con_valdemora, monkeypatch):
    de_markov = {uno["text"] for uno in con_valdemora.frases("valdemora.ghost", "continuar", "", 7)["candidates"]}
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(segunda_opinion, "tiene_sentido", lambda frase, modelo: "Clara" not in frase)
    dicho = con_valdemora.frases("valdemora.ghost", "continuar", "", 7)
    enteras = [uno["text"] for uno in dicho["candidates"] if uno["form"] == "sentence"]
    assert enteras and not any("Clara" in frase for frase in enteras)
    assert any("Clara" in frase for frase in de_markov)
    assert dicho["review"]["read"] == dicho["review"]["discarded"] + len(enteras)


def test_si_el_modelo_se_cierra_a_medias_quedan_las_de_markov(con_valdemora, monkeypatch):
    def se_cierra(*_):
        raise ollama.SinIA("se ha cerrado")

    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(segunda_opinion, "tiene_sentido", se_cierra)
    dicho = con_valdemora.frases("valdemora.ghost", "continuar", "", 7)
    assert "review" not in dicho and any(uno["form"] == "sentence" for uno in dicho["candidates"])


def test_se_juzga_la_frase_entera_con_lo_que_ya_estaba_escrito():
    assert (
        repaso._junta(repaso._a_medias("Se fue. Clara abrió la puerta del"), "taller.")
        == "Clara abrió la puerta del taller."
    )
    assert repaso._junta(repaso._a_medias("Clara abrió"), ", y miró.") == "Clara abrió, y miró."
    assert repaso._a_medias("Clara abrió la puerta.") == ""


def test_continuar_variar_y_comparar(con_valdemora):
    servicio = con_valdemora
    una, igual = (servicio.frases("valdemora.ghost", "continuar", "Clara abrió la puerta del", 3) for _ in "12")
    assert una["status"] == "ok" and una["candidates"] == igual["candidates"]
    otras = servicio.frases("valdemora.ghost", "variar", "Clara subió despacio la escalera de la torre.")
    assert "Clara subió despacio la escalera de la torre." not in [uno["text"] for uno in otras["candidates"]]
    libro = "La mar golpeaba los barcos del puerto. —¡Al agua! —gritaban todos los marineros, y nadie saltaba. " * 40
    servicio.director.corpus.aprender_texto("mar", libro)
    dicho = servicio.comparar("valdemora.ghost", "mar")
    assert dicho["status"] == "ok" and 0 < dicho["distance"] <= 1 and dicho["differences"]
    assert servicio.comparar("valdemora.ghost", "vuelta.ghost")["status"] == "insufficient_data"  # dos frases no bastan


# Desde la terminal


@pytest.fixture
def orden(carpeta, capsys):
    def correr(*args):
        codigo = principal.main([args[0], str(carpeta / "vuelta.ghost"), *args[1:]])
        return codigo, capsys.readouterr().out

    return correr


def test_evaluar_desde_la_terminal(orden):
    codigo, dice = orden(
        "evaluar", VIVO["texto"], "--escena", "2", "--hecho", "en Madrid", "--hecho", "presentes Luis", "--sin-ia"
    )
    assert codigo == 1 and "Luis" in dice and "escena 2" in dice
    codigo, dice = orden("evaluar", "María llega a Madrid", "--sin-ia", "--json")
    assert codigo == 0 and contratos.comprobar("evaluacion", json.loads(dice))


@pytest.mark.skipif(not lean.programa(), reason="el validador de Lean no está compilado")
def test_validar_desde_la_terminal(orden, carpeta):
    assert orden("validar")[0] == 0
    ruta = carpeta / "vuelta.ghost"
    ruta.write_text(GHOST + '\nescena 3 "Luis"\n  cuando 2024-03-20 10:00\n  presentes Luis\n', encoding="utf-8")
    codigo, dice = orden("validar")
    assert codigo == 1 and "(demostrado)" in dice


def test_predecir_y_aprender_desde_la_terminal(orden, carpeta):
    codigo, dice = orden("predecir", "--escena", "1", "--json")
    assert codigo == 0 and json.loads(dice)["base"] == ["presentes María, Luis"]
    libro = carpeta / "otro.txt"
    libro.write_text("La torre estaba sola. El viento subía por la escalera.\n" * 5, encoding="utf-8")
    assert not principal.main(["aprender", str(libro), "--carpeta", str(carpeta)])

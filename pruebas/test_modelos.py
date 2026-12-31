"""«La IA de este equipo»: qué falta y descargarlo, con un Ollama de mentira."""

from __future__ import annotations

import io
import json
import threading
import time

import pytest

from ghostwriter import sistema
from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import RED
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller import modelos
from ghostwriter.taller.modelos import MODELOS, Modelos

GEMMA = "gemma4:12b-it-qat"


class Respuesta(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


@pytest.fixture
def de_mentira(monkeypatch):
    """Un Ollama con estos modelos, que al descargar contesta estas líneas. Apunta lo que se le pide."""
    dice, pedido = {"hay": [], "lineas": []}, []

    def abrir(peticion, **_):
        if isinstance(peticion, str):
            return Respuesta(json.dumps({"models": [{"name": m} for m in dice["hay"]]}).encode())
        pedido.append((peticion.full_url, json.loads(peticion.data)))
        return Respuesta(b"".join(json.dumps(linea).encode() + b"\n" for linea in dice["lineas"]))

    monkeypatch.setattr(RED, "open", abrir)
    monkeypatch.setattr(sistema, "memoria", lambda: 16)
    dice["pedido"] = pedido
    return dice


def esperar(modelos):
    for _ in range(200):
        if not modelos.bajando:
            return
        time.sleep(0.01)
    raise AssertionError("no acaba")


def test_dice_que_hay_y_que_cabe(de_mentira, monkeypatch):
    de_mentira["hay"] = [ollama.MODELO]
    monkeypatch.setattr(sistema, "memoria", lambda: 7.8)
    ve = Modelos().ver()
    assert ve["ollama"] == "listo" and ve["memoria"] == 8
    assert [(m["modelo"], m["esta"], m["cabe"]) for m in ve["modelos"]] == [
        (ollama.MODELO, True, True),
        (GEMMA, False, False),
    ]


@pytest.mark.parametrize("sitio, estado", [("/Applications/Ollama.app", "cerrado"), (None, "falta")])
def test_sin_ollama(monkeypatch, sitio, estado):
    monkeypatch.setattr(modelos, "donde_esta_ollama", lambda: sitio)
    ve = Modelos().ver()
    assert ve["ollama"] == estado and not any(m["esta"] for m in ve["modelos"])


def test_descarga_y_suma_los_trozos(de_mentira):
    de_mentira["lineas"] = [
        {"status": "pulling manifest"},
        {"status": "pulling a", "digest": "a", "total": 100},
        {"status": "pulling a", "digest": "a", "total": 100, "completed": 60},
        {"status": "pulling b", "digest": "b", "total": 10, "completed": 10},
        {"status": "success"},
    ]
    va = []
    assert ollama.descargar(ollama.MODELO, lambda bajado, total: va.append((bajado, total)))
    assert va == [(0, 100), (60, 100), (70, 110)]
    # a Ollama, en este equipo, solo le llega el nombre del modelo
    assert de_mentira["pedido"] == [
        ("http://localhost:11434/api/pull", {"model": ollama.MODELO, "stream": True}),
    ]


@pytest.mark.parametrize(
    "lineas, dice",
    [([{"error": "no hay red"}], "no hay red"), ([{"status": "pulling a"}], "se ha cortado")],
)
def test_si_la_descarga_falla_se_dice_y_se_puede_repetir(de_mentira, lineas, dice):
    de_mentira["lineas"], m = lineas, Modelos()
    m.descargar({"modelo": GEMMA})
    esperar(m)
    assert dice in m.ver()["descarga"]["error"]
    de_mentira["lineas"] = [{"status": "success"}]
    m.descargar({"modelo": GEMMA})
    esperar(m)
    assert m.ver()["descarga"] is None


def test_parar_y_volver_a_empezar_no_deja_dos_descargas(de_mentira, monkeypatch):
    sigue, suelta = [], threading.Event()

    def bajar(modelo, avance, continua):
        sigue.append(continua)
        suelta.wait(2)
        return continua()

    monkeypatch.setattr(ollama, "descargar", bajar)
    m = Modelos()
    m.descargar({"modelo": GEMMA})
    with pytest.raises(ErrorGhost, match="ya se está descargando"):
        m.descargar({"modelo": ollama.MODELO})
    m.parar()
    assert not m.bajando
    m.descargar({"modelo": GEMMA})
    while len(sigue) < 2:
        time.sleep(0.01)
    assert [continua() for continua in sigue] == [False, True]  # la primera se ha enterado de que se paró
    suelta.set()
    esperar(m)


def test_solo_los_suyos_y_si_caben_en_el_disco(de_mentira, monkeypatch):
    with pytest.raises(ErrorGhost, match="no usa"):
        Modelos().descargar({"modelo": "otro:latest"})
    monkeypatch.setattr(modelos.shutil, "disk_usage", lambda _: type("Disco", (), {"free": 4 * modelos.GB}))
    with pytest.raises(ErrorGhost, match="haz sitio"):
        Modelos().descargar({"modelo": GEMMA})
    assert not de_mentira["pedido"]


def test_ofrece_todos_los_que_usa():
    assert set(MODELOS) == set(ollama.QUE_ESCRIBEN) | {ollama.MODELO}


def test_la_memoria_de_este_equipo():
    assert 0.5 < sistema.memoria() < 10_000

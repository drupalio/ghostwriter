"""El flujo de las escenas y los caminos posibles: qué une a cada una, qué cambiaría, y probarlo sin tocar la historia."""

from __future__ import annotations

import shutil

import pytest
from comun import CODIGO, ESTATICO, RAIZ

from ghostwriter.flujo import caminos, diagrama, enlaces, redaccion
from ghostwriter.grafo.grafo import Grafo
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.taller.taller import Taller
from ghostwriter.versiones import repositorio

BASE = """historia "Prueba"
personaje Ana
personaje Luis
personaje Eva
secreto robo "Luis robó el banco"
objeto llave
hilo culpa "¿Quién robó el banco?"
suceso helada "hiela de noche"
suceso parada "el reloj se para"
suceso marcha "alguien se marcha"
regla helada causa parada
regla parada puede marcha
"""


def mira(cuerpo, fichas=""):
    texto = BASE + fichas + cuerpo
    n = Nucleo(lectura.leer(texto))
    return n, texto, diagrama.flujo(n), lambda e: caminos.caminos(n, texto, e, Grafo(n, {}, "x.ghost"))


def flechas(f, tipo=None):
    return {(x["de"], x["a"]): x["texto"] for x in f["flechas"] if tipo in (None, x["tipo"])}


HISTORIA = """escena 1 "Uno"
  presentes Ana, Luis
  abre culpa
  coge Ana llave
escena 2 "Dos"
  presentes Eva
  ocurre helada
escena 3 "Tres"
  presentes Ana
  descubre Ana robo
  da Ana llave a Eva
escena 4 "Cuatro"
  presentes Ana, Eva
  revela Ana robo a Eva
  usa Eva llave
  cierra culpa
escena 5 "Cinco"
  presentes Eva
  ocurre parada
"""


def test_cada_flecha_sale_de_donde_viene_lo_que_se_usa():
    _, _, f, _ = mira(HISTORIA)
    porque = flechas(f, "porque")
    assert porque["e:1", "e:3"] == "llave"
    assert porque["e:3", "e:4"] == "Ana ya lo sabe y 1 más"  # y además le da la llave
    assert porque["e:2", "e:5"] == "por eso"


def test_las_preguntas_van_de_donde_se_abren_a_donde_se_responden():
    _, _, f, _ = mira(HISTORIA)
    assert flechas(f, "pregunta") == {("e:1", "p:culpa"): "", ("p:culpa", "e:4"): "se responde"}
    assert not any(x["tipo"] == "abierto" for x in f["nodos"])
    _, _, f, _ = mira(HISTORIA.replace("  cierra culpa\n", "  avanza culpa\n"))
    fin = next(x for x in f["nodos"] if x["tipo"] == "abierto")
    assert fin["texto"] == "Sin responder" and not fin["aposta"]
    assert flechas(f, "pregunta")["e:4", "x:culpa"] == "no"


def test_ninguna_escena_queda_suelta_y_todas_bajan_en_orden():
    for archivo in ["valdemora.ghost", "maquinaria.ghost", *map(str, sorted((RAIZ / "dos-caminos").glob("*.ghost")))]:
        ruta = RAIZ / archivo
        t = Taller(RAIZ)
        n = t.biblioteca.nucleo(t.biblioteca.todo(ruta)[0])
        f, orden = diagrama.flujo(n), enlaces.lectura(n)
        ids = {x["id"] for x in f["nodos"]}
        assert len(ids) == len(f["nodos"])
        assert all(x["de"] in ids and x["a"] in ids for x in f["flechas"]), archivo
        assert len({(x["de"], x["a"]) for x in f["flechas"]}) == len(f["flechas"])
        for e in orden[1:]:
            assert any(x["a"] == f"e:{e}" for x in f["flechas"]), (archivo, e)
        for x in f["flechas"]:
            if x["de"][:2] == x["a"][:2] == "e:" and x["de"][2:] in orden:
                assert orden.index(x["de"][2:]) < orden.index(x["a"][2:]), (archivo, x)


def test_quitar_un_giro_dice_que_escena_habria_que_cambiar():
    *_, caminos = mira(HISTORIA)
    c = next(c for c in caminos("3") if c["texto"].startswith("¿Y si Ana no se entera"))
    assert c["texto"] == "¿Y si Ana no se entera aquí de que Luis robó el banco?"
    assert [t["escena"] for t in c["toca"]] == ["4"]
    c = next(c for c in caminos("3") if "no le da" in c["texto"])
    assert [t["escena"] for t in c["toca"]] == ["4"] and "llave" in c["toca"][0]["motivos"][0]


def test_contar_antes_un_secreto_avisa_de_la_sorpresa_que_se_pierde():
    n, texto, _, caminos = mira(
        HISTORIA.replace("presentes Ana\n  descubre Ana robo", "presentes Ana, Eva\n  descubre Ana robo")
    )
    c = next(c for c in caminos("3") if c["clase"] == "secreto")
    assert c["texto"] == "¿Y si Ana le cuenta a Eva que Luis robó el banco?"
    assert c["pone"] == ["revela Ana robo a Eva"] and [t["escena"] for t in c["toca"]] == ["4"]


def test_una_muerte_siempre_se_puede_discutir_y_un_dato_sin_efecto_no():
    *_, caminos = mira('escena 1 "Uno"\n  presentes Ana, Luis\n  muere Luis\nescena 2 "Dos"\n  presentes Ana\n')
    (c,) = caminos("1")
    assert c["texto"] == "¿Y si Luis no muere?" and not c["toca"] and "volver a salir" in c["nota"]
    *_, caminos = mira(
        'escena 1 "Uno"\n  presentes Ana, Eva\n  coge Ana llave\n  da Ana llave a Eva\nescena 2 "Dos"\n  presentes Ana\n'
    )
    assert caminos("1") == []


def test_las_reglas_proponen_lo_que_no_llega_a_pasar():
    *_, caminos = mira('escena 1 "Uno"\n  ocurre helada\nescena 2 "Dos"\n  presentes Ana\n')
    c = next(c for c in caminos("1") if c["clase"] == "regla")
    assert c["texto"] == "Debería pasar: el reloj se para" and c["pone"] == ["ocurre parada"] and c["arregla"]


def test_al_final_propone_responder_lo_que_quedo_abierto():
    cuerpo = 'escena 1 "Uno"\n  presentes Ana\n  abre culpa\nescena 2 "Dos"\n  presentes Ana\n'
    *_, caminos = mira(cuerpo)
    assert not any(c["clase"] == "pregunta" for c in caminos("1"))
    c = next(c for c in caminos("2") if c["clase"] == "pregunta")
    assert c["pone"] == ["cierra culpa"] and c["arregla"] and not c["toca"]


def test_los_nombres_conservan_su_mayuscula():
    assert redaccion.baja("El reloj se para") == "el reloj se para"
    assert redaccion.baja("A Leandro le quedan meses") == "a Leandro le quedan meses"
    assert redaccion.baja("Don Fabián se esconde") == "Don Fabián se esconde"
    assert redaccion.baja("Elena miente") == "Elena miente"


def test_las_ideas_de_la_ia_vuelven_mas_o_menos_lejos():
    idea = {"que": "Algo pasa", "cita": "x", "escena": "1", "peso": 1, "hechos": []}
    ids = [str(i) for i in range(1, 7)]
    r = caminos.de_ia(
        {"2": {"plazos": {"corto": [idea], "medio": [idea], "largo": [idea]}}, "99": {"plazos": {"corto": [idea]}}}, ids
    )
    assert [(c["escena"], c["plazo"], c["vuelve"]) for c in r] == [
        ("2", "corto", "3"),
        ("2", "medio", "5"),
        ("2", "largo", None),
    ]
    assert len({c["id"] for c in r}) == 3


@pytest.fixture
def taller(tmp_path):
    for f in ("valdemora.ghost", "valdemora.md"):
        shutil.copy(RAIZ / f, tmp_path / f)
    return Taller(tmp_path)


V = "valdemora.ghost"


def camino(t, escena, trozo):
    return next(c for c in t.flujos.caminos(V, escena) if trozo in c["texto"])


def textos(t):
    return [(t.carpeta.raiz / f).read_text(encoding="utf-8") for f in ("valdemora.ghost", "valdemora.md")]


def test_la_app_da_el_flujo_y_mirar_caminos_no_cambia_nada(taller):
    antes = textos(taller)
    f = taller.flujos.ver(V)
    assert f["orden"] == [str(i) for i in range(1, 25)] and f["ia"] == []
    assert camino(taller, "9", "Vidal le cuenta a Clara")["toca"][0]["escena"] == "11"
    assert camino(taller, "18", "sigue siendo así")["toca"][0]["escena"] == "23"
    assert textos(taller) == antes
    with pytest.raises(ErrorGhost):
        taller.flujos.caminos(V, "99")


def test_apuntar_un_camino_lo_deja_pendiente_y_se_deshace(taller):
    antes = textos(taller)
    r = taller.flujos.seguir(
        {"archivo": V, "escena": "8", "id": camino(taller, "8", "no muere")["id"], "accion": "apuntar"}
    )
    assert r["borrador"] is None
    assert "¿Y si Julia no muere?" in [a["motivo"] for a in r["historia"]["avisos"] if a["clase"] == "pendiente"]
    assert textos(taller)[1] == antes[1]
    taller.cambios.cambiar({"archivo": V, "accion": "deshacer"})
    assert textos(taller) == antes


@pytest.mark.skipif(bool(repositorio.sin_git()), reason="sin git")
def test_probar_un_camino_abre_un_borrador_y_la_historia_no_se_toca(taller):
    antes = textos(taller)
    d = {"archivo": V, "escena": "8", "id": camino(taller, "8", "no muere")["id"], "accion": "probar"}
    r = taller.flujos.seguir(d)
    assert r["borrador"] == "Y si Julia no muere"
    ghost, md = textos(taller)
    assert ghost == antes[0] and "[[muere Julia]]" not in md  # quita la anotación, no el texto
    assert anotaciones.limpiar(md) == anotaciones.limpiar(antes[1])
    taller.versionado.borrador({"archivo": V, "accion": "cambiar", "id": "principal"})
    assert textos(taller) == antes
    assert taller.flujos.seguir(d)["borrador"] == "Y si Julia no muere 2"  # otra vez: otro borrador


@pytest.mark.skipif(bool(repositorio.sin_git()), reason="sin git")
def test_en_una_saga_los_otros_libros_se_enteran_solo_mientras_dura_el_borrador(tmp_path):
    shutil.copytree(RAIZ / "dos-caminos", tmp_path / "s", ignore=shutil.ignore_patterns(".*"))
    t, libro = Taller(tmp_path), "s/4-montealban.ghost"
    t.historias.ver("s/dos-caminos.saga")
    recibe = lambda: len(t.historias.ver("s/5-fabian.ghost")["senales"]["recibidas"])
    c = next(c for c in t.flujos.caminos(libro, "2") if c["texto"] == "¿Y si Refugio no muere?")
    assert recibe() == 0
    t.flujos.seguir({"archivo": libro, "escena": "2", "id": c["id"], "accion": "probar"})
    assert recibe() > 0
    t.versionado.borrador({"archivo": libro, "accion": "cambiar", "id": "principal"})
    assert recibe() == 0


def test_un_camino_que_ya_no_esta_se_dice(taller):
    ident = camino(taller, "8", "no muere")["id"]
    md = taller.carpeta.raiz / "valdemora.md"
    md.write_text(md.read_text(encoding="utf-8").replace("[[muere Julia]]", ""), encoding="utf-8")
    with pytest.raises(ErrorGhost, match="ha cambiado"):
        taller.flujos.seguir({"archivo": V, "escena": "8", "id": ident, "accion": "probar"})


def test_en_una_historia_que_solo_vive_en_el_texto_se_anota_alli(tmp_path):
    (tmp_path / "a.ghost").write_text(
        'historia "A"\nmanuscrito "a.md"\npersonaje Ana\npersonaje Luis\nsecreto robo "Luis robó"\n', encoding="utf-8"
    )
    (tmp_path / "a.md").write_text(
        "**1.** Ana y Luis hablan[[descubre Ana robo]].\n:: presentes Ana, Luis\n\n**2.** Ana calla.\n:: presentes Ana\n",
        encoding="utf-8",
    )
    t = Taller(tmp_path)
    c = t.flujos.caminos("a.ghost", "1")[0]
    t.flujos.seguir({"archivo": "a.ghost", "escena": "1", "id": c["id"], "accion": "apuntar"})
    md = (tmp_path / "a.md").read_text(encoding="utf-8")
    assert md.index(":: pendiente") < md.index("**2.**")
    assert any(a["clase"] == "pendiente" and a["escena"] == "1" for a in t.historias.ver("a.ghost")["avisos"])


def test_la_vista_esta_en_la_app_y_no_carga_nada_de_fuera():
    pagina = (ESTATICO / "index.html").read_text(encoding="utf-8")
    assert 'id="vflujo"' in pagina and 'id="fl-dib"' in pagina
    assert "stroke-dasharray: 0.1 6" in (ESTATICO / "css" / "flujo.css").read_text(
        encoding="utf-8"
    )  # los caminos, en puntos
    assert not any("http://" in f.read_text(encoding="utf-8") for f in (CODIGO / "flujo").glob("*.py"))

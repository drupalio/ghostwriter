"""Impacto, revisión tras un cambio, historia de un dato en las versiones, y fechas aproximadas o abiertas."""
import shutil
import time
from datetime import date
from pathlib import Path

import pytest

import cambios
import ghostwriter as g
import grafo
import interfaz
import versiones

AQUI = Path(__file__).parent


@pytest.fixture(scope="module")
def valdemora():
    return grafo.de_archivo(AQUI / "valdemora.ghost")


def texto(l):
    return "".join(t if isinstance(t, str) else t["t"] for t in l)


def bloque(v, empieza):
    return next(b for b in v["bloques"] if b["h"].startswith(empieza))


# --- impacto -------------------------------------------------------------------------------------------------------

def test_una_muerte_afecta_a_las_escenas_donde_vuelve_a_salir(valdemora):
    d = cambios.dependientes(valdemora, "escena:8")  # Julia muere
    assert set(d) == {"20"} and d["20"] == ["Julia sale"]


def test_un_objeto_afecta_a_quien_lo_tiene_despues(valdemora):
    d = cambios.dependientes(valdemora, "escena:5")  # Clara coge el cuaderno, se abre el hilo de la maquinaria
    assert {"10", "15", "19"} <= set(d) and {"9", "17"} <= set(d)
    assert "4" not in d and "1" not in d  # lo de antes no depende de esto
    assert any("cuaderno" in m for m in d["19"])


def test_estar_en_una_escena_no_hace_depender_a_las_demas(valdemora):
    d = cambios.dependientes(valdemora, "escena:8")
    assert "13" not in d  # Clara está en la 8 y en la 13, pero la 8 no cambia nada de Clara


def test_las_reglas_y_el_tiempo_tambien_cuentan(valdemora):
    d = cambios.dependientes(valdemora, "escena:12")
    assert any(m.startswith("la regla") for m in d["14"])
    d5 = cambios.dependientes(valdemora, "escena:5")
    assert any("su fecha va respecto" in m for m in d5["6"])


def test_impacto_de_un_personaje_y_vista(valdemora):
    d = cambios.dependientes(valdemora, "personaje:Julia")
    assert set(d) == {"7", "8", "20"}
    v = valdemora.ver("impacto", "objeto:cuaderno")
    assert v["titulo"] == "Si cambias cuaderno" and v["foco"] == "objeto:cuaderno"
    escenas = [l[0]["ir"] for l in bloque(v, "Relee")["lineas"]]
    assert escenas == ["escena:5", "escena:10", "escena:15", "escena:19"]  # en el orden del libro
    v = valdemora.ver("impacto", "escena:12")
    assert v["escena"] == "12" and bloque(v, "Lo que fija esta escena")["lineas"]
    with pytest.raises(grafo.ErrorGrafo):
        valdemora.ver("impacto", "capitulo:V. La helada")


# --- revisar y la historia de un dato --------------------------------------------------------------------------------

@pytest.fixture
def con_version(tmp_path):
    if versiones.sin_git():
        pytest.skip("sin git")
    for n in ("valdemora.ghost", "valdemora.md"):
        shutil.copy(AQUI / n, tmp_path / n)
    t = interfaz.Taller(tmp_path)
    with pytest.raises(grafo.ErrorGrafo, match="ninguna versión"):
        t.grafo({"archivo": "valdemora.ghost", "vista": "revisar"})
    t.versiones.guardar_version("valdemora.ghost", "Primer borrador")
    return t, tmp_path


def test_revisar_tras_un_cambio(con_version):
    t, carpeta = con_version
    md = (carpeta / "valdemora.md").read_text(encoding="utf-8")
    nuevo = md.replace("[[destruye escape]]", "").replace("[[cuando 2025-12-07 07:00]]", "[[cuando 2025-12-09 07:00]]")
    assert nuevo != md
    (carpeta / "valdemora.md").write_text(nuevo, encoding="utf-8")
    r = t.grafo({"archivo": "valdemora.ghost", "vista": "revisar"})
    assert r["subtitulo"].startswith("Desde «Primer borrador") and r["versiones"][0]["id"] == r["version"]
    cambio = [texto(l) for l in bloque(r, "Cambió")["lineas"]]
    assert any(l.startswith("− escape se destruye") for l in cambio)
    assert any("pasa de domingo 2025-12-07 07:00 a domingo 2025-12-09 07:00" in l for l in cambio)
    assert any("domingo" in texto(l) for l in bloque(r, "Contradicciones nuevas")["lineas"])  # el 9 no es domingo
    releer = [l[0]["ir"] for l in bloque(r, "Relee")["lineas"]]
    assert "escena:14" in releer and "escena:12" not in releer  # la cambiada va aparte
    assert r["cambios"] == len(cambio) and r["releer"] == len(releer) and r["contradicciones"] == 1
    # lo que se quitó no lleva al editor: esa línea ya no existe
    assert not any(isinstance(x, dict) and "editar" in x for l in bloque(r, "Cambió")["lineas"] for x in l)


def test_sin_cambios_y_mover_texto_no_es_cambiar(con_version):
    t, carpeta = con_version
    md = (carpeta / "valdemora.md").read_text(encoding="utf-8")
    (carpeta / "valdemora.md").write_text(md.replace("El domingo amaneció", "Aquel domingo amaneció"), encoding="utf-8")
    r = t.grafo({"archivo": "valdemora.ghost", "vista": "revisar"})
    assert texto(r["bloques"][0]["lineas"][0]) == "Los hechos son los mismos que en esa versión."


def test_historia_de_un_dato(con_version):
    t, carpeta = con_version
    md = (carpeta / "valdemora.md").read_text(encoding="utf-8")
    (carpeta / "valdemora.md").write_text(md.replace("[[destruye escape]]", ""), encoding="utf-8")
    h = t.grafo({"archivo": "valdemora.ghost", "vista": "historial", "args": "objeto:escape"})
    assert h["titulo"] == "Historia de escape" and h["subtitulo"] == "En 1 versión"
    assert h["bloques"][0]["h"].startswith("Ahora")  # lo más nuevo, arriba
    assert [texto(l) for l in h["bloques"][0]["lineas"]] == ["− escape se destruye · escena 12"]
    assert texto(h["bloques"][-1]["lineas"][0]).startswith("Aparece con")


def test_rutas_de_revisar(con_version):
    import http.client
    import json
    import threading
    t, carpeta = con_version
    s = interfaz.servidor(carpeta, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=30)
        c.request("GET", "/api/grafo?archivo=valdemora.ghost&vista=revisar")
        r = c.getresponse()
        d = json.loads(r.read())
        assert r.status == 200 and d["vista"] == "revisar" and d["cambios"] == 0
        c.request("GET", "/api/grafo?archivo=valdemora.ghost&vista=revisar&version=" + "0" * 40)
        r = c.getresponse()
        assert r.status == 400 and "versión" in json.loads(r.read())["error"]
    finally:
        s.shutdown()


# --- fechas aproximadas y abiertas ---------------------------------------------------------------------------------

@pytest.mark.parametrize("palabras,espera", [
    (["1990"], (date(1990, 1, 1), date(1990, 12, 31))),
    (["hacia", "1990"], (date(1988, 1, 1), date(1992, 12, 31))),
    (["hacia", "1990-01"], (date(1989, 12, 1), date(1990, 2, 28))),
    (["hacia", "1990-05-12"], (date(1990, 5, 9), date(1990, 5, 15))),
    (["antes", "de", "1990"], (date.min, date(1989, 12, 31))),
    (["después", "de", "1990-06"], (date(1990, 7, 1), date.max)),
    (["despues", "de", "1990"], (date(1991, 1, 1), date.max)),
    (["entre", "1988", "y", "1990-03"], (date(1988, 1, 1), date(1990, 3, 31))),
])
def test_leer_periodo(palabras, espera):
    assert g.leer_periodo(palabras) == espera


@pytest.mark.parametrize("palabras", [["hacia"], ["entre", "1990", "y", "1988"], ["antes", "de", "0001"],
                                      ["después", "de", "9999"], ["sobre", "1990"], ["entre", "1990", "1991"]])
def test_periodos_que_no_valen(palabras):
    with pytest.raises(g.ErrorGhost):
        g.leer_periodo(palabras)


HISTORIA = '''personaje Ana nace hacia 1950
personaje Beto nace antes de 1960
secreto s "algo"
sabe Ana s desde entre 1970 y 1975
lugar Casa
escena 1 "boda"
  cuando hacia 1980
  en Casa
  presentes Ana, Beto
  dura 3h
escena 2 "baile"
  durante 1
  en Casa
  presentes Ana
  edad Ana 30
escena 3 "luego"
  cuando después de 1985
  cuando_aqui
  en Casa
  presentes Beto
escena 4 "un cumpleaños"
  cuando 05-12
  en Casa
  presentes Beto
'''.replace("  cuando_aqui\n", "")


def test_historia_con_fechas_aproximadas():
    t0 = time.time()
    n = g.Nucleo(g.leer(HISTORIA))
    assert time.time() - t0 < 10  # «antes de» no hace buscar fechas sin año en dos mil años
    assert not n.conflictos
    v1, v2 = n.ventanas["1"], n.ventanas["2"]
    assert v1 == [date(1978, 1, 1).toordinal() * g.DIA, (date(1982, 12, 31).toordinal() + 1) * g.DIA - 1]
    assert v2[0] >= v1[0] and v2[1] <= v1[1] + 3 * 60  # «durante»: empieza mientras dura la 1
    assert n.ventanas["3"][0] == date(1986, 1, 1).toordinal() * g.DIA
    assert max(n.anios) < 2100 and min(n.anios) > 1850


@pytest.mark.parametrize("cambio,motivos", [
    (("  edad Ana 30", "  edad Ana 50"), {"Ana no puede tener 50 años en la escena 2"}),
    (("  durante 1\n  en Casa\n  presentes Ana\n  edad Ana 30", "  durante 3\n  cuando 1979\n  en Casa\n  presentes Ana"),
     {"La escena 2 no puede pasar durante la 3", "La fecha de la escena 2 no encaja con el orden de la historia",
      "La fecha de la escena 3 no encaja con el orden de la historia"}),
])
def test_contradicciones_con_fechas_aproximadas(cambio, motivos):
    texto_ = HISTORIA.replace(*cambio)
    assert texto_ != HISTORIA
    n = g.Nucleo(g.leer(texto_))
    assert {c.regla.motivo for c in n.conflictos} & motivos


def test_durante_y_fechas_en_el_grafo():
    gr = grafo.Grafo(g.Nucleo(g.leer(HISTORIA)))
    assert any(a["tipo"] == "durante" and a["de"] == "escena:2" and a["a"] == "escena:1" for a in gr.aristas)
    assert gr.cuando("1") == "hacia 1980"
    assert gr.cuando("3") == "después de 1985"
    assert cambios.dependientes(gr, "escena:1")["2"] == ["su fecha va respecto a esta escena (durante)"]
    with pytest.raises(g.ErrorGhost, match="sí misma"):
        g.leer(HISTORIA.replace("  durante 1\n", "  durante 2\n"))
    with pytest.raises(g.ErrorGhost):
        g.leer(HISTORIA.replace("  durante 1\n", "  durante 9\n"))

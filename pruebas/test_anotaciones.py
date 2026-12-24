"""Anotaciones dentro del texto y el Editor que las comprueba mientras se escribe."""

from __future__ import annotations

import base64
import io
import zipfile

import pytest

from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.taller.taller import Taller

MD = """# T

## Uno

**1.** Elena llegó al puerto. Tenía treinta años[[edad Elena 30]] y llevaba prisa.
:: en Puerto
:: presentes Elena

**2.** [[presentes Elena]]Elena cenó sola. «Hola», dijo.
"""
GHOST = """personaje Elena nace 1995-01-01
lugar Puerto
manuscrito "h.md"
capitulo "Uno"
escena 1 "a"
  cuando 2025-06-01
escena 2 "b"
"""


def test_leer_situa_cada_anotacion():
    a = anotaciones.leer(MD)
    assert [(e, h, c) for e, h, c, _ in a] == [
        ("1", "edad Elena 30", "Tenía treinta años"),
        ("1", "en Puerto", None),
        ("1", "presentes Elena", None),
        ("2", "presentes Elena", "Elena cenó sola."),
    ]
    linea, desde, hasta = a[0][3]
    assert MD.splitlines()[linea - 1][desde:hasta] == "[[edad Elena 30]]"


def test_limpiar_deja_solo_la_prosa():
    limpio = anotaciones.limpiar(MD)
    assert "[[" not in limpio and "::" not in limpio
    assert "Tenía treinta años y llevaba prisa." in limpio and "\n\n\n" not in limpio


def test_combinar_respeta_las_lineas_del_ghost():
    texto, origen = anotaciones.combinar(GHOST, MD)
    assert texto.splitlines()[: len(GHOST.splitlines())] == GHOST.splitlines()
    h = lectura.leer(texto)
    assert h.escenas["1"].lugar[0] == "Puerto" and h.escenas["2"].presentes == ["Elena"]
    assert {linea for linea in origen} == {
        i + 1 for i, linea in enumerate(texto.splitlines()) if linea.startswith("  ") and i >= 8
    }


def test_sin_escenas_en_el_ghost_las_crea_el_texto():
    h = lectura.leer(anotaciones.combinar("personaje Elena\nlugar Puerto\n", MD)[0])
    assert list(h.escenas) == ["1", "2"] and h.escenas["1"].capitulo == "Uno"


def test_choque_en_el_texto_se_situa_en_el_texto():
    n = Nucleo(lectura.leer(anotaciones.combinar(GHOST, MD.replace("edad Elena 30", "edad Elena 50"))[0]))
    assert [c.regla.tipo for c in n.conflictos] == ["edad"]


@pytest.fixture
def taller(tmp_path):
    (tmp_path / "h.ghost").write_text(GHOST, encoding="utf-8")
    (tmp_path / "h.md").write_text(MD, encoding="utf-8")
    return Taller(tmp_path)


def test_comprobar_sin_guardar(taller):
    ed = taller.editor.abrir("h.ghost")
    assert ed["md"]["texto"] == MD and ed["ghost"]["texto"] == GHOST
    r = taller.editor.comprobar({"archivo": "h.ghost", "ghost": GHOST, "md": MD})
    assert r["diagnosticos"] == [] and [e["id"] for e in r["escenas"]["md"]] == ["1", "2"]
    mal = MD.replace("edad Elena 30", "edad Elena 50")
    r = taller.editor.comprobar({"archivo": "h.ghost", "ghost": GHOST, "md": mal})
    en_md = [d for d in r["diagnosticos"] if d["fichero"] == "md"]
    assert len(en_md) == 1 and en_md[0]["clase"] == "choque"
    assert mal.splitlines()[en_md[0]["linea"] - 1][en_md[0]["desde"] : en_md[0]["hasta"]] == "[[edad Elena 50]]"
    assert any(d["fichero"] == "ghost" for d in en_md[0]["con"])  # la fecha o el nacimiento con que choca
    r = taller.editor.comprobar(
        {"archivo": "h.ghost", "ghost": GHOST, "md": MD.replace("edad Elena 30", "edad Nadie 30")}
    )
    assert r["diagnosticos"][0]["clase"] == "error" and r["diagnosticos"][0]["fichero"] == "md"
    assert "Nadie" in r["diagnosticos"][0]["texto"]
    assert (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8") == MD  # no se ha guardado nada


def test_estado_en_el_cursor(taller):
    r = taller.editor.estado_en({"archivo": "h.ghost", "ghost": GHOST, "md": MD, "escena": "1"})
    assert r["lugar"] == "Puerto" and r["gente"][0]["personaje"] == "Elena" and r["capitulo"] == "Uno"


def test_guardar_y_deshacer(taller):
    nuevo = MD.replace(":: en Puerto", ":: en Puerto\n:: dura 1h")
    taller.editor.guardar(
        {"archivo": "h.ghost", "ghost": GHOST, "ghost_original": GHOST, "md": nuevo, "md_original": MD}
    )
    assert (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8") == nuevo
    h = taller.historias.ver("h.ghost")
    anotado = [f for f in h["hechos"] if f["crudo"] == "dura 1h"]
    assert anotado and anotado[0]["texto"][0] == 7
    assert "[[" not in h["escenas"][0]["prosa"]
    with pytest.raises(ErrorGhost, match="Editor"):  # lo anotado en el texto se cambia en el texto
        taller.cambios.cambiar(
            {
                "archivo": "h.ghost",
                "accion": "rechazar",
                "linea": anotado[0]["linea"],
                "original": anotado[0]["original"],
            }
        )
    with pytest.raises(ErrorGhost, match="ha cambiado"):
        taller.editor.guardar(
            {"archivo": "h.ghost", "ghost": GHOST, "ghost_original": GHOST, "md": MD, "md_original": MD}
        )
    taller.cambios.cambiar({"archivo": "h.ghost", "accion": "deshacer"})
    assert (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8") == MD


def test_word_sin_anotaciones(taller):
    datos = taller.historias.a_word({"archivo": "h.ghost"})
    xml = zipfile.ZipFile(io.BytesIO(datos)).read("word/document.xml").decode("utf-8")
    assert "Tenía treinta años" in xml and "[[" not in xml and "::" not in xml


def test_texto_con_anotaciones_solo_en_el_editor(taller):
    with pytest.raises(ErrorGhost, match="Editor"):
        taller.cambios.cambiar({"archivo": "h.ghost", "accion": "prosa", "escena": "1", "original": "x", "texto": "y"})


def test_propone_presentes_sin_ia(taller):
    sin = MD.replace(":: presentes Elena\n", "")
    r = taller.editor.comprobar({"archivo": "h.ghost", "ghost": GHOST, "md": sin})
    assert r["sugerencias"] == [{"escena": "1", "linea": 6, "texto": ":: presentes Elena"}]
    assert sin.splitlines()[5] == ":: en Puerto"  # se añade tras la última línea de la escena


def test_cambiar_fecha_donde_este(taller):
    md_con = MD.replace(":: en Puerto", ":: en Puerto\n:: cuando 2025-06-02 10:00")
    (taller.carpeta.raiz / "h.md").write_text(md_con, encoding="utf-8")
    ghost = GHOST.replace("  cuando 2025-06-01\n", "")
    (taller.carpeta.raiz / "h.ghost").write_text(ghost, encoding="utf-8")
    taller.cambios.cambiar(
        {"archivo": "h.ghost", "accion": "fecha", "escena": "1", "fecha": "2025-06-05", "hora": "10:00"}
    )
    assert ":: cuando 2025-06-05 10:00" in (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8")
    h = taller.cambios.cambiar({"archivo": "h.ghost", "accion": "fecha", "escena": "2", "fecha": "2025-06-06"})
    assert "  cuando 2025-06-06" in (taller.carpeta.raiz / "h.ghost").read_text(encoding="utf-8")
    m = {e["id"]: e["momento"] for e in h["escenas"]}
    assert m["1"]["precision"] == "exacta" and m["2"]["precision"] == "dia"
    taller.cambios.cambiar({"archivo": "h.ghost", "accion": "fecha", "escena": "2", "fecha": "2025-06-07"})
    assert "  cuando 2025-06-07" in (taller.carpeta.raiz / "h.ghost").read_text(encoding="utf-8")


def test_imagenes_y_comentarios(taller):
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
    )
    r = taller.carpeta.guardar_imagen({"nombre": "mi foto.png", "datos": base64.b64encode(png).decode()})
    assert r == {"ruta": "imagenes/mi-foto.png"}
    assert taller.carpeta.leer_imagen("mi-foto.png")[1] == "image/png"
    assert (
        taller.carpeta.guardar_imagen({"nombre": "mi foto.png", "datos": base64.b64encode(png).decode()})["ruta"]
        == "imagenes/mi-foto.png"
    )
    assert (
        taller.carpeta.guardar_imagen({"nombre": "mi foto.png", "datos": base64.b64encode(png + b"x").decode()})["ruta"]
        == "imagenes/mi-foto-2.png"
    )
    assert taller.carpeta.leer_imagen("../h.ghost") is None
    with pytest.raises(ErrorGhost):
        taller.carpeta.guardar_imagen({"nombre": "x.svg", "datos": ""})
    assert anotaciones.limpiar("Hola <!-- nota\\nmía --> mundo.") == "Hola  mundo."


def test_partir_escena_y_capitulo_en_el_cursor(taller):
    md = (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8")
    trozos = partes.partir(md)
    primera = trozos[0][1]
    corte = md.index(primera) + len(primera) // 2
    corte = md.index(" ", corte) + 1
    h = taller.cambios.cambiar({"archivo": "h.ghost", "accion": "partir", "md": md, "en": corte, "titulo": "Después"})
    assert [e["titulo"] for e in h["escenas"]][:2][1] == "Después"
    assert len(h["escenas"]) == len(trozos) + 1
    md2 = (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8")
    assert partes.partir(md2)[1][1] == md[corte : md.index(primera) + len(primera)].strip()
    taller.cambios.cambiar({"archivo": "h.ghost", "accion": "deshacer"})
    assert (taller.carpeta.raiz / "h.md").read_text(encoding="utf-8") == md
    h = taller.cambios.cambiar(
        {
            "archivo": "h.ghost",
            "accion": "partir",
            "md": md,
            "en": corte,
            "titulo": "Otra",
            "capitulo_nuevo": "II. Nuevo",
        }
    )
    assert h["escenas"][1]["capitulo"] == "II. Nuevo"
    with pytest.raises(ErrorGhost):
        taller.cambios.cambiar({"archivo": "h.ghost", "accion": "partir", "md": md, "en": corte})

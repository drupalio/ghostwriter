from __future__ import annotations

import subprocess
import time

import pytest

from ghostwriter.versiones import nombres, recuperacion, repositorio
from ghostwriter.versiones.almacen import Almacen
from ghostwriter.versiones.repositorio import ErrorVersiones
from ghostwriter.versiones.versiones import CADA, Versiones

GHOST = 'historia "Prueba"\nmanuscrito "h.md"\npersonaje Ana\nescena 1 "Uno"\nescena 2 "Dos"\n'
MD = "# Prueba\n\n**1.** Ana llegó al puerto. Hacía frío.\n\n**2.** Ana volvió a casa. Cerró la puerta.\n"
pytestmark = pytest.mark.skipif(repositorio.sin_git() is not None, reason="hace falta git")


def leer(carpeta, r="h.md"):
    return (carpeta / r).read_text(encoding="utf-8")


def poner(carpeta, texto, r="h.md"):
    (carpeta / r).write_text(texto, encoding="utf-8")


@pytest.fixture
def libro(tmp_path):
    c = tmp_path / "historias"
    c.mkdir()
    poner(c, GHOST, "h.ghost")
    poner(c, MD)
    return c


@pytest.fixture
def reloj():
    desfase = [0]
    f = lambda: time.time() + desfase[0]
    f.avanzar = lambda s: desfase.__setitem__(0, desfase[0] + s)
    return f


def test_guardar_version_y_cambios(libro):
    vs = Versiones(libro)
    assert vs.estado("h.ghost")["cambios"] is True
    vs.guardar_version("h.ghost", "  Primer   borrador ")
    e = vs.estado("h.ghost")
    assert [x["titulo"] for x in e["versiones"]] == ["Primer borrador"]
    assert e["cambios"] is False and e["borrador"] == "principal"
    poner(libro, MD.replace("frío", "calor"))
    assert vs.estado("h.ghost")["cambios"] is True
    assert vs.almacen.archivos("h.ghost") == ["h.ghost", "h.md"]
    with pytest.raises(ErrorVersiones, match="nombre"):
        vs.guardar_version("h.ghost", "  ")


def test_git_nunca_toca_la_carpeta(libro):
    Versiones(libro).guardar_version("h.ghost", "Uno")
    assert sorted(p.name for p in libro.iterdir()) == [".ghostwriter", "h.ghost", "h.md"]
    assert (libro / ".ghostwriter" / "versiones" / "h.git" / "HEAD").is_file()


def test_automatica_como_mucho_cada_media_hora(libro, reloj):
    vs = Versiones(libro, reloj=reloj)
    assert vs.automatica("h.ghost")
    poner(libro, MD + "\nMás.\n")
    assert vs.automatica("h.ghost") is None  # hace menos de media hora
    reloj.avanzar(CADA + 1)
    assert vs.automatica("h.ghost")
    reloj.avanzar(CADA + 1)
    assert vs.automatica("h.ghost") is None  # sin cambios, nada que guardar
    lista = vs.lista("h.ghost")
    assert len(lista) == 2 and all(x["automatica"] for x in lista)


def test_la_automatica_igual_que_la_siguiente_no_sale(libro, reloj):
    vs = Versiones(libro, reloj=reloj)
    vs.automatica("h.ghost")
    vs.guardar_version("h.ghost", "Con nombre")  # mismo contenido: tapa a la automática
    assert [x["titulo"] for x in vs.lista("h.ghost")] == ["Con nombre"]


def test_comparar_por_escena_y_frase(libro):
    vs = Versiones(libro)
    viejo = vs.guardar_version("h.ghost", "Antes")
    poner(
        libro, MD.replace("Cerró la puerta.", "Dejó la puerta abierta.[[muere Ana]]") + "\n**3.** Nadie la vio salir.\n"
    )
    poner(
        libro,
        GHOST.replace('escena 2 "Dos"', 'escena 2 "Dos"\nescena 3 "Tres"').replace(
            "personaje Ana", "personaje Ana\nlugar Puerto"
        ),
        "h.ghost",
    )
    d = vs.comparar("h.ghost", viejo)
    estados = {e["id"]: e["estado"] for e in d["escenas"]}
    assert estados == {"1": "igual", "2": "cambiada", "3": "nueva"}
    dos = next(e for e in d["escenas"] if e["id"] == "2")
    assert ["-", "Cerró la puerta."] in dos["frases"] and ["+", "Dejó la puerta abierta."] in dos["frases"]
    assert dos["anotaciones"] == {"mas": ["muere Ana"], "menos": []}
    assert ["+", "lugar Puerto"] in d["fichas"] and not any("escena" in f for _, f in d["fichas"])
    assert d["resumen"] == "1 cambiada, 1 nueva, cambios en fichas y reglas"


def test_volver_a_una_version(libro):
    vs = Versiones(libro)
    uno = vs.guardar_version("h.ghost", "Uno")
    poner(libro, MD.replace("frío", "calor"))
    vs.guardar_version("h.ghost", "Dos")
    poner(libro, MD.replace("frío", "niebla"))  # sin versión todavía: no se pierde
    assert vs.volver("h.ghost", uno) == ["h.md"]
    assert leer(libro) == MD
    titulos = [x["titulo"] for x in vs.lista("h.ghost")]
    assert titulos == ["Vuelta a «Uno»", "Antes de volver a «Uno»", "Dos", "Uno"]
    antes = vs.lista("h.ghost")[1]["id"]
    assert b"niebla" in vs.contenido("h.ghost", antes)["h.md"]
    with pytest.raises(ErrorVersiones, match="ya es igual"):
        vs.volver("h.ghost", uno)
    with pytest.raises(ErrorVersiones, match="no encuentro"):
        vs.contenido("h.ghost", "../../etc")


def test_borradores(libro):
    vs = Versiones(libro)
    vs.guardar_version("h.ghost", "Base")
    assert vs.crear_borrador("h.ghost", "Final B") == "Final_B"
    e = vs.estado("h.ghost")
    assert e["borrador"] == "Final_B" and e["titulo_borrador"] == "Final B"
    assert [b["titulo"] for b in e["borradores"]] == ["Principal", "Final B"]
    poner(libro, MD.replace("Cerró la puerta.", "Se fue para siempre."))
    vs.guardar_version("h.ghost", "B1")
    vs.cambiar_borrador("h.ghost", "principal")
    assert leer(libro) == MD  # el principal no se tocó
    assert [x["titulo"] for x in vs.lista("h.ghost")] == ["Base"]
    poner(libro, MD.replace("puerto", "muelle"))  # cambio sin guardar en el principal
    vs.cambiar_borrador("h.ghost", "Final_B")
    assert "Se fue para siempre." in leer(libro)
    vs.cambiar_borrador("h.ghost", "principal")
    assert "muelle" in leer(libro)  # se guardó solo al cambiar de borrador
    vs.cambiar_borrador("h.ghost", "Final_B")
    assert vs.quedarse("h.ghost") == "Final_B"
    e = vs.estado("h.ghost")
    assert e["borrador"] == "principal" and [b["id"] for b in e["borradores"]] == ["principal"]
    assert "Se fue para siempre." in leer(libro)
    assert e["versiones"][0]["titulo"] == "Se queda el borrador «Final B»"
    with pytest.raises(ErrorVersiones, match="ya estás en el principal"):
        vs.quedarse("h.ghost")


def test_borrar_borrador(libro):
    vs = Versiones(libro)
    vs.crear_borrador("h.ghost", "Prueba rápida")
    with pytest.raises(ErrorVersiones, match="pasa antes"):
        vs.borrar_borrador("h.ghost", "Prueba_rápida")
    vs.cambiar_borrador("h.ghost", "principal")
    vs.borrar_borrador("h.ghost", "Prueba_rápida")
    assert [b["id"] for b in vs.estado("h.ghost")["borradores"]] == ["principal"]
    with pytest.raises(ErrorVersiones, match="principal no se puede"):
        vs.borrar_borrador("h.ghost", "principal")


@pytest.mark.parametrize("malo", ["", "a/b", "x_y", "..", "-x", "nada.lock", "principal", "HEAD", "a:b", "x" * 61])
def test_nombres_de_borrador_no_validos(malo):
    with pytest.raises(ErrorVersiones):
        nombres.nombre_rama(malo)


def test_historia_en_subcarpeta_con_imagen(tmp_path):
    c = tmp_path / "h"
    (c / "novela").mkdir(parents=True)
    (c / "imagenes").mkdir()
    (c / "imagenes" / "mapa.png").write_bytes(b"\x89PNG uno")
    poner(c, GHOST.replace('"h.md"', '"t.md"'), "novela/t.ghost")
    poner(c, MD + "\n![El mapa](imagenes/mapa.png)\n", "novela/t.md")
    vs = Versiones(c)
    assert vs.almacen.archivos("novela/t.ghost") == ["novela/t.ghost", "novela/t.md", "imagenes/mapa.png"]
    uno = vs.guardar_version("novela/t.ghost", "Uno")
    assert (c / ".ghostwriter" / "versiones" / "novela__t.git").is_dir()
    (c / "imagenes" / "mapa.png").write_bytes(b"\x89PNG otra")  # las imágenes son de todas las historias
    poner(c, MD, "novela/t.md")
    vs.volver("novela/t.ghost", uno)
    assert (c / "imagenes" / "mapa.png").read_bytes() == b"\x89PNG otra"
    (c / "imagenes" / "mapa.png").unlink()
    poner(c, MD, "novela/t.md")
    vs.volver("novela/t.ghost", uno)
    assert (c / "imagenes" / "mapa.png").read_bytes() == b"\x89PNG uno"  # si falta, vuelve


def test_no_escribe_fuera_de_la_carpeta(libro):
    with pytest.raises(ErrorVersiones, match="no es de la carpeta"):
        Almacen(libro).escribir({"../fuera.txt": b"x"})
    with pytest.raises(ErrorVersiones, match="no es de la carpeta"):
        Almacen(libro).escribir({".ghostwriter/copia.json": b"{}"})
    assert not (libro.parent / "fuera.txt").exists()


def test_copia_en_carpeta_y_recuperar_en_otro_equipo(libro, tmp_path, reloj):
    vs = Versiones(libro, reloj=reloj)
    assert vs.copias.aviso("h.ghost")["nivel"] == "sin"
    vs.guardar_version("h.ghost", "Uno")
    vs.crear_borrador("h.ghost", "Otro final")
    poner(libro, MD.replace("frío", "nieve"))
    vs.guardar_version("h.ghost", "Nieve")
    nube = tmp_path / "iCloud"
    nube.mkdir()
    with pytest.raises(ErrorVersiones, match="fuera de la de tus historias"):
        vs.copias.configurar(carpeta=str(libro))
    vs.copias.configurar(carpeta=str(nube))
    vs.copias.copiar("h.ghost")
    assert vs.copias.aviso("h.ghost") is None
    base = nube / "Ghostwriter"
    assert (base / "h.versiones.bundle").is_file() and (base / "LEEME.txt").is_file()
    assert "nieve" in (base / "textos" / "h.md").read_text(encoding="utf-8")
    # otro equipo
    nuevo = tmp_path / "otro"
    nuevo.mkdir()
    otro = Versiones(nuevo)
    assert recuperacion.recuperables(otro.almacen, str(nube)) == [{"historia": "h.ghost", "existe": False}]
    assert sorted(recuperacion.recuperar(otro.almacen, str(nube), "h.ghost")) == ["h.ghost", "h.md"]
    e = otro.estado("h.ghost")
    assert e["borrador"] == "principal" and [b["titulo"] for b in e["borradores"]] == ["Principal", "Otro final"]
    assert "nieve" not in leer(nuevo)  # se abre en el principal
    otro.cambiar_borrador("h.ghost", "Otro_final")
    assert "nieve" in leer(nuevo)
    with pytest.raises(ErrorVersiones, match="ya tienes"):
        recuperacion.recuperar(otro.almacen, str(nube), "h.ghost")


def test_copia_no_puede_caer_dentro_de_las_historias(tmp_path):
    c = tmp_path / "Ghostwriter"  # Documentos/Ghostwriter: elegir Documentos dejaría la copia encima
    c.mkdir()
    poner(c, GHOST, "h.ghost")
    poner(c, MD)
    with pytest.raises(ErrorVersiones, match="fuera de la de tus historias"):
        Versiones(c).copias.configurar(carpeta=str(tmp_path))


def test_aviso_de_copia_vieja_y_de_error(libro, tmp_path, reloj):
    vs = Versiones(libro, reloj=reloj)
    disco = tmp_path / "disco"
    disco.mkdir()
    vs.copias.configurar(carpeta=str(disco))
    assert vs.copias.aviso("h.ghost")["nivel"] == "sin"  # elegida, pero aún sin copia
    vs.copias.copiar("h.ghost")
    reloj.avanzar(4 * 86400)
    assert vs.copias.aviso("h.ghost") is None  # nada nuevo desde la copia
    poner(libro, MD + "\nOtro día.\n")
    vs.guardar_version("h.ghost", "Nueva")
    # la versión la fecha git con la hora real; la copia, con el reloj adelantado: se retrasa la copia
    c = vs.copias.config()
    c["ultima"]["h.ghost"]["ts"] -= 5 * 86400
    vs.copias.guardar_config(c)
    assert vs.copias.aviso("h.ghost")["nivel"] == "vieja"
    disco.rename(tmp_path / "desenchufado")
    with pytest.raises(ErrorVersiones, match="conectado"):
        vs.copias.copiar("h.ghost")
    assert vs.copias.aviso("h.ghost")["nivel"] == "error"


def test_copia_en_repositorio_poda_y_recupera(libro, tmp_path):
    remoto = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remoto)], check=True)
    vs = Versiones(libro)
    vs.guardar_version("h.ghost", "Uno")
    vs.crear_borrador("h.ghost", "Tachado")
    vs.cambiar_borrador("h.ghost", "principal")
    vs.copias.configurar(remoto=str(remoto))
    vs.copias.copiar("h.ghost")
    ramas = subprocess.run(
        ["git", "--git-dir", str(remoto), "for-each-ref", "--format=%(refname:short)"], capture_output=True, text=True
    ).stdout.split()
    assert sorted(ramas) == ["h/Tachado", "h/principal"]
    vs.borrar_borrador("h.ghost", "Tachado")
    vs.copias.copiar("h.ghost")
    ramas = subprocess.run(
        ["git", "--git-dir", str(remoto), "for-each-ref", "--format=%(refname:short)"], capture_output=True, text=True
    ).stdout.split()
    assert ramas == ["h/principal"]
    otro = tmp_path / "otro"
    otro.mkdir()
    assert recuperacion.recuperables(Versiones(otro).almacen, str(remoto)) == [{"historia": "h.ghost", "existe": False}]
    recuperacion.recuperar(Versiones(otro).almacen, str(remoto), "h.ghost")
    assert leer(otro) == MD


def test_repositorio_con_versiones_de_otro_equipo(libro, tmp_path):
    remoto = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remoto)], check=True)
    otro = tmp_path / "otro"
    otro.mkdir()
    poner(otro, GHOST, "h.ghost")
    poner(otro, "# Otra cosa\n")
    vo = Versiones(otro)
    vo.guardar_version("h.ghost", "Del otro")
    vo.copias.configurar(remoto=str(remoto))
    vo.copias.copiar("h.ghost")
    vs = Versiones(libro)
    vs.guardar_version("h.ghost", "Mía")
    vs.copias.configurar(remoto=str(remoto))
    with pytest.raises(ErrorVersiones, match="versiones que no están aquí"):
        vs.copias.copiar("h.ghost")


def test_sin_git(libro, monkeypatch):
    monkeypatch.setenv("GHOSTWRITER_GIT", str(libro / "no-existe"))
    monkeypatch.setattr(repositorio, "GIT", None)
    vs = Versiones(libro)
    assert "hace falta git" in vs.estado("h.ghost")["git"]
    assert vs.automatica("h.ghost") is None and vs.copias.aviso("h.ghost") is None
    with pytest.raises(ErrorVersiones, match="hace falta git"):
        vs.guardar_version("h.ghost", "x")
    monkeypatch.setattr(repositorio, "GIT", None)


@pytest.mark.parametrize("raro", ["", "principal~1", "principal^", "HEAD", "-x", "principal:otro", "a..b"])
def test_no_cambia_ni_borra_borradores_que_no_existen(libro, raro):
    vs = Versiones(libro)
    vs.guardar_version("h.ghost", "Uno")
    poner(libro, MD.replace("frío", "calor"))
    vs.guardar_version("h.ghost", "Dos")
    with pytest.raises(ErrorVersiones):
        vs.cambiar_borrador("h.ghost", raro)
    with pytest.raises(ErrorVersiones):
        vs.borrar_borrador("h.ghost", raro)
    assert leer(libro) == MD.replace("frío", "calor")  # no se escribió una versión vieja
    assert vs.borrador_actual("h.ghost") == "principal"
    assert [x["titulo"] for x in vs.lista("h.ghost")] == ["Dos", "Uno"]

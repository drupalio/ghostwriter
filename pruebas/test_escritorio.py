"""Lo que hace la app instalada al abrirla, y lo que cambia de un sistema a otro."""

from __future__ import annotations

import threading
import types
import webbrowser
from pathlib import Path

import pytest

from ghostwriter import sistema
from ghostwriter.terminal import escritorio
from ghostwriter.versiones import repositorio
from ghostwriter.web.servidor import Servidor


@pytest.fixture
def paginas(monkeypatch, tmp_path):
    """Las páginas que se abren, sin abrir ninguna, y el registro en una carpeta de mentira."""
    abiertas = []
    monkeypatch.setattr(webbrowser, "open", abiertas.append)
    monkeypatch.setattr(escritorio, "_al_registro", lambda: None)
    monkeypatch.setattr(sistema, "avisar", lambda texto: abiertas.append("AVISO " + texto))
    return abiertas


def pide(carpeta, puerto, **mas):
    return types.SimpleNamespace(**{"carpeta": carpeta, "puerto": puerto, "sin_pagina": False, "aqui": True, **mas})


def test_la_primera_vez_crea_la_carpeta_con_el_ejemplo(tmp_path):
    carpeta = tmp_path / "Documentos" / "Ghostwriter"
    escritorio._primera_vez(carpeta)
    assert sorted(f.name for f in carpeta.iterdir()) == ["valdemora.ghost", "valdemora.md"]
    (carpeta / "valdemora.md").unlink()
    escritorio._primera_vez(carpeta)  # si se ha borrado el ejemplo, no vuelve
    assert sorted(f.name for f in carpeta.iterdir()) == ["valdemora.ghost"]


def test_arranca_y_ensena_la_pagina(tmp_path, monkeypatch, paginas):
    monkeypatch.setattr(Servidor, "serve_forever", lambda self: self.server_close())
    assert not escritorio.abrir(pide(str(tmp_path), 0))
    assert len(paginas) == 1 and paginas[0].startswith("http://localhost:")


def test_si_ya_esta_abierto_solo_ensena_la_pagina(tmp_path, paginas):
    """Pulsar el icono dos veces no deja dos Ghostwriter escribiendo en la misma carpeta."""
    otro = Servidor(tmp_path, 0)
    puerto = otro.server_address[1]
    try:
        hilo = threading.Thread(target=escritorio.abrir, args=(pide(str(tmp_path), puerto),), daemon=True)
        hilo.start()
        hilo.join(20)
        assert not hilo.is_alive() and paginas == [f"http://localhost:{puerto}"]
    finally:
        otro.server_close()


def test_si_no_puede_arrancar_lo_dice_en_una_ventana(tmp_path, monkeypatch, paginas):
    monkeypatch.setattr(
        escritorio, "_primera_vez", lambda carpeta: (_ for _ in ()).throw(PermissionError("sin permiso"))
    )
    assert escritorio.abrir(pide(str(tmp_path), 0)) == 1
    assert len(paginas) == 1 and paginas[0].startswith("AVISO") and "sin permiso" in paginas[0]


def test_en_un_mac_la_app_se_aparta(tmp_path, monkeypatch, paginas):
    ordenes = []
    monkeypatch.setattr(sistema, "MAC", True)
    monkeypatch.setattr(escritorio.subprocess, "Popen", lambda orden, **k: ordenes.append(orden))
    escritorio.abrir(pide(str(tmp_path), 8421, aqui=False, sin_pagina=True))
    assert not paginas
    pedido = ["escritorio", "--aqui", "--puerto", "8421", "--carpeta", str(tmp_path.resolve()), "--sin-pagina"]
    assert ordenes[0][-7:] == pedido


def test_documentos_en_linux_se_llama_como_diga_el_escritorio(tmp_path, monkeypatch):
    monkeypatch.setattr(sistema, "MAC", False)
    monkeypatch.setattr(sistema, "WINDOWS", False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert sistema.documentos() == Path.home() / "Documents"
    (tmp_path / "user-dirs.dirs").write_text('# mío\nXDG_DOCUMENTS_DIR="$HOME/Documentos"\n', encoding="utf-8")
    assert sistema.documentos() == Path.home() / "Documentos"


@pytest.mark.skipif(not sistema.WINDOWS, reason="solo en Windows")
def test_documentos_en_windows():
    assert sistema.documentos().is_absolute() and "%" not in str(sistema.documentos())


def test_la_app_de_linux_no_impone_sus_bibliotecas(monkeypatch):
    """Con las del paquete delante, git y el navegador del equipo pueden no arrancar."""
    monkeypatch.setattr(sistema, "INSTALADA", True)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/ghostwriter/_internal")
    sistema.sin_lo_del_paquete()
    assert "LD_LIBRARY_PATH" not in sistema.os.environ
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/ghostwriter/_internal")
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/usr/local/lib")
    sistema.sin_lo_del_paquete()
    assert sistema.os.environ["LD_LIBRARY_PATH"] == "/usr/local/lib"


def test_git_recien_instalado_en_windows(tmp_path, monkeypatch):
    """Un programa abierto no ve los cambios del PATH: se mira también donde lo deja el instalador."""
    monkeypatch.delenv("GHOSTWRITER_GIT", raising=False)
    monkeypatch.setattr(repositorio.shutil, "which", lambda _: None)
    monkeypatch.setattr(sistema, "WINDOWS", True)
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    assert repositorio.git_exe() is None
    git = tmp_path / "Git" / "cmd" / "git.exe"
    git.parent.mkdir(parents=True)
    git.touch()
    assert repositorio.git_exe() == str(git)

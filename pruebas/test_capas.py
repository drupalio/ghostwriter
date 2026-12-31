"""El código va por capas y cada una usa solo las de abajo: así se puede cambiar una sin leerlas todas.

Si esta prueba falla, un módulo ha importado algo de una capa de arriba. Casi siempre se arregla bajando lo que hace falta
a una capa común, o pasándolo como argumento.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from comun import ESTATICO, RAIZ

# De abajo arriba. MANTENER.md explica qué hay en cada una.
CAPAS = (
    "sistema",
    "disco",
    "contratos",
    "almacen",
    "verso",
    "catalogo",
    "lenguaje",
    "manuscrito",
    "nucleo",
    "fuentes",
    "textos",
    "saga",
    "grafo",
    "senales",
    "flujo",
    "markov",
    "formal",
    "ia",
    "revision",
    "evaluador",
    "versiones",
    "taller",
    "arnes",
    "escritor",
    "web",
    "terminal",
)
PAQUETE = RAIZ / "ghostwriter"
# Lo mismo en la página: las carpetas de js/, de abajo arriba.
CARPETAS = (
    "base",
    "dibujo",
    "ia",
    "fuentes",
    "historia",
    "formularios",
    "editor",
    "navegar",
    "saga",
    "escenas",
    "reglas",
    "escritor",
    "evaluar",
    "flujo",
    "mapa",
    "personajes",
    "trama",
    "versiones",
    "principal.js",
)


def importados(ruta):
    """Las capas de Ghostwriter que importa un archivo."""
    for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
        nombres = []
        if isinstance(nodo, ast.Import):
            nombres = [alias.name for alias in nodo.names]
        elif isinstance(nodo, ast.ImportFrom):
            nombres = [f"{nodo.module}.{alias.name}" for alias in nodo.names]
        for nombre in nombres:
            partes = nombre.split(".")
            if partes[0] == "ghostwriter" and partes[1] != "VERSION":
                yield partes[1]


def test_cada_capa_usa_solo_las_de_abajo():
    suben = []
    for ruta in sorted(PAQUETE.rglob("*.py")):
        capa = ruta.relative_to(PAQUETE).parts[0].removesuffix(".py")
        if capa.startswith("__"):  # el arranque y la versión
            continue
        suben += [
            f"{ruta.relative_to(RAIZ)} usa {otra}" for otra in importados(ruta) if CAPAS.index(otra) > CAPAS.index(capa)
        ]
    assert not suben


def test_todas_las_capas_estan_en_la_lista():
    hay = {ruta.name.removesuffix(".py") for ruta in PAQUETE.iterdir() if not ruta.name.startswith(("__", "."))}
    assert hay == set(CAPAS)


def test_los_motores_no_saben_de_clases_de_texto():
    """El evaluador, Lean y Markov van aparte del catálogo: reciben lo que tienen que mirar y nada más."""
    usan = []
    for motor in ("evaluador", "formal", "markov"):
        for ruta in sorted((PAQUETE / motor).rglob("*.py")):
            codigo = ruta.read_text(encoding="utf-8")
            if re.search(r"\bcatalogo\b|\bgeneros\b|\.genero\b", codigo):
                usan.append(ruta.relative_to(PAQUETE).as_posix())
    assert not usan


def test_solo_un_modulo_habla_con_la_red():
    """La novela no sale del equipo: lo único que abre conexiones es la puerta a Ollama, que está en este ordenador."""
    de_red = {"urllib.request", "http.client", "socket", "requests", "httpx", "ftplib", "smtplib"}
    abren = []
    for ruta in sorted(PAQUETE.rglob("*.py")):
        for nodo in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            nombres = (
                [alias.name for alias in nodo.names]
                if isinstance(nodo, ast.Import)
                else [nodo.module or ""]
                if isinstance(nodo, ast.ImportFrom)
                else []
            )
            if de_red & set(nombres):
                abren.append(ruta.relative_to(PAQUETE).as_posix())
    assert sorted(set(abren)) == ["ia/ollama.py"]


def importados_js(ruta):
    """Los módulos de la página que importa otro."""
    for otro in re.findall(r"from '(\.[^']+)'", ruta.read_text(encoding="utf-8")):
        yield (ruta.parent / otro).resolve()


def test_la_pagina_tambien_va_por_capas():
    js = (ESTATICO / "js").resolve()
    assert {ruta.name for ruta in js.iterdir()} == set(CARPETAS)
    suben = []
    for ruta in sorted(js.rglob("*.js")):
        capa = CARPETAS.index(ruta.relative_to(js).parts[0])
        for otra in importados_js(ruta):
            assert otra.is_file(), f"{ruta.name} importa {otra.name}, que no existe"
            if CARPETAS.index(otra.relative_to(js).parts[0]) > capa:
                suben.append(f"{ruta.relative_to(js)} usa {otra.relative_to(js)}")
    assert not suben


def test_los_modulos_de_la_pagina_no_se_importan_en_circulo():
    """Con un círculo, un módulo puede usar algo que todavía no se ha ejecutado."""
    faltan = {ruta.resolve(): set(importados_js(ruta)) for ruta in (ESTATICO / "js").rglob("*.js")}
    while listos := [ruta for ruta, usa in faltan.items() if not usa & faltan.keys()]:
        for ruta in listos:
            del faltan[ruta]
    assert not faltan


def test_la_documentacion_nombra_archivos_que_existen():
    perdidos = []
    for guia in ("README.md", "MANTENER.md", "ARNES.md", "DISENO.md", "GENEROS.md"):
        for enlace in re.findall(r"\]\(([^)#:\s]+)\)", (RAIZ / guia).read_text(encoding="utf-8")):
            if not (RAIZ / Path(enlace)).exists():
                perdidos.append(f"{guia}: {enlace}")
    assert not perdidos

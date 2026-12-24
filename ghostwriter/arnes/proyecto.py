"""Los dos archivos de un proyecto: la teoría (PROYECTO.ghost) y el texto (PROYECTO.md)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import NamedTuple

from ghostwriter.lenguaje.modelo import ErrorGhost

NOMBRE = re.compile(r"[\w-]+")


class Proyecto(NamedTuple):
    nombre: str
    ruta_ghost: Path
    ruta_md: Path
    ghost: str
    md: str
    archivo: str  # el .ghost, tal como lo nombra la app


def rutas(carpeta, nombre):
    if not isinstance(nombre, str) or not NOMBRE.fullmatch(nombre):
        raise ErrorGhost("el proyecto se nombra con letras, números, «-» o «_»")
    return carpeta / f"{nombre}.ghost", carpeta / f"{nombre}.md"


def sitio(carpeta, nombre):
    """Un proyecto en blanco: dónde irían sus archivos."""
    ruta_ghost, ruta_md = rutas(carpeta, nombre)
    return Proyecto(nombre, ruta_ghost, ruta_md, "", "", ruta_ghost.name)


def abrir(carpeta, nombre):
    proyecto = sitio(carpeta, nombre)
    if not proyecto.ruta_ghost.is_file():
        raise ErrorGhost(f"no existe el proyecto {nombre}: créalo con «nuevo»")
    md = proyecto.ruta_md.read_text(encoding="utf-8") if proyecto.ruta_md.is_file() else ""
    return proyecto._replace(ghost=proyecto.ruta_ghost.read_text(encoding="utf-8"), md=md)

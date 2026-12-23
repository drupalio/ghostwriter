"""Leer y escribir archivos sin dejarlos a medias."""

from __future__ import annotations

import json

OMITIR = {".venv", "node_modules", ".git", ".ghostwriter"}


def es_proyecto_ghost(manifiesto):
    """¿Es la carpeta de un proyecto de GHOST Novel Engine? Su manifest.json dice «"format": "GHOST"»."""
    try:
        return json.loads(manifiesto.read_text(encoding="utf-8")).get("format") == "GHOST"
    except (OSError, ValueError, AttributeError):
        return False


def escribir(ruta, texto):
    """De una vez: si algo falla a medias, el archivo anterior sigue entero."""
    provisional = ruta.with_name(f".{ruta.name}.tmp")
    provisional.write_text(texto, encoding="utf-8")
    provisional.replace(ruta)

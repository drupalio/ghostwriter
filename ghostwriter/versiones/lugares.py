"""Sitios de este equipo donde tiene sentido guardar una copia."""

from __future__ import annotations

import os
import sys
from pathlib import Path

NOMBRES = {"GoogleDrive": "Google Drive"}


def lugares():
    """[{nombre, ruta}]: iCloud Drive, Dropbox, Google Drive, OneDrive y discos externos."""
    casa = Path.home()
    sitios = [("iCloud Drive", casa / "Library" / "Mobile Documents" / "com~apple~CloudDocs")]
    for carpeta in _carpetas(casa / "Library" / "CloudStorage"):
        servicio = carpeta.name.split("-")[0]
        sitios.append((NOMBRES.get(servicio, servicio), carpeta))
    if not any(nombre == "Dropbox" for nombre, _ in sitios):
        sitios.append(("Dropbox", casa / "Dropbox"))
    if os.environ.get("OneDrive"):  # Windows dice ahí dónde está
        sitios.append(("OneDrive", Path(os.environ["OneDrive"])))
    if sys.platform == "darwin":
        sitios += [(f"Disco «{disco.name}»", disco) for disco in _carpetas(Path("/Volumes")) if _es_externo(disco)]
    return [{"nombre": nombre, "ruta": str(ruta)} for nombre, ruta in sitios if ruta.is_dir()]


def _carpetas(donde):
    if not donde.is_dir():
        return []
    return [carpeta for carpeta in sorted(donde.iterdir()) if not carpeta.name.startswith(".")]


def _es_externo(disco):
    try:
        return os.path.ismount(disco) and disco.resolve() != Path("/") and os.access(disco, os.W_OK)
    except OSError:
        return False

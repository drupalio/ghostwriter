"""Los nombres de las ramas y de los archivos, en palabras para quien escribe."""

from __future__ import annotations

import re
from datetime import datetime

from ghostwriter.versiones.repositorio import PRINCIPAL, ErrorVersiones


def codificar(nombre):
    """novela/triaca.ghost → novela__triaca: un nombre de archivo y de rama sin barras."""
    return nombre[: -len(".ghost")].replace("/", "__") if nombre.endswith(".ghost") else nombre.replace("/", "__")


def decodificar(codigo):
    return codigo.replace("__", "/") + ".ghost"


def nombre_rama(titulo):
    """El nombre de rama de un borrador: su título con _ en vez de espacios."""
    titulo = " ".join(str(titulo).split())
    if not titulo:
        raise ErrorVersiones("el borrador necesita un nombre")
    if len(titulo) > 60:
        raise ErrorVersiones("el nombre del borrador es demasiado largo (60 letras como mucho)")
    if re.search(r"[/\\~^:?*\[\]@{}]|\.\.|^[.-]|\.$|\.lock$|_", titulo) or any(ord(letra) < 32 for letra in titulo):
        raise ErrorVersiones(
            "el nombre del borrador solo puede llevar letras, números, espacios, puntos, comas y guiones"
        )
    if titulo.replace(" ", "_").lower() in (PRINCIPAL, "head"):
        raise ErrorVersiones("ese nombre lo usa Ghostwriter; elige otro")
    return titulo.replace(" ", "_")


def titulo_rama(rama):
    return "Principal" if rama == PRINCIPAL else rama.replace("_", " ")


def hora(segundos):
    return datetime.fromtimestamp(segundos).isoformat(timespec="minutes")

"""Cada género con su Oficio. Para que la IA escriba uno nuevo, basta con añadirlo aquí."""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.ensayo import ENSAYISTA
from ghostwriter.escritor.novela import NOVELISTA
from ghostwriter.escritor.poema import POETA
from ghostwriter.lenguaje.generos import ENSAYO, NOVELA, POEMA

OFICIOS = {NOVELA.clave: NOVELISTA, ENSAYO.clave: ENSAYISTA, POEMA.clave: POETA}


def de(genero):
    return OFICIOS[genero.clave]


def tiene_plan(historia, ghost):
    """Un poema recién creado tiene título y forma, pero si nadie ha dicho de qué va es una hoja en blanco."""
    if de(historia.genero).pide_encargo:
        return any(encargo.bloque(ghost, escena).get("que_pasa") for escena in historia.escenas)
    return bool(historia.escenas)

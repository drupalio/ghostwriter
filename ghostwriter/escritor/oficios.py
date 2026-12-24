"""Cada género con su Oficio. Para que la IA escriba uno nuevo, basta con añadirlo aquí."""

from __future__ import annotations

from ghostwriter.escritor.ensayo import ENSAYISTA
from ghostwriter.escritor.novela import NOVELISTA
from ghostwriter.lenguaje.generos import ENSAYO, NOVELA

OFICIOS = {NOVELA.clave: NOVELISTA, ENSAYO.clave: ENSAYISTA}


def de(genero):
    return OFICIOS[genero.clave]

"""Cómo planea y escribe la IA la letra de una canción: como un poema, con una estrofa que vuelve."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor.cancion.letrista import Letrista
from ghostwriter.escritor.cancion.textos import PLAN, PLANEA
from ghostwriter.escritor.cancion.traduccion import Traduccion, asentar
from ghostwriter.escritor.poema import POETA

LETRISTA = replace(POETA, esquema=PLAN, planea=PLANEA, asentar=asentar, traducir=Traduccion, autor=Letrista)

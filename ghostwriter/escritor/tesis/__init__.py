"""Cómo planea y escribe la IA una tesis: con las pruebas de un ensayo, y por capítulos."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor.ensayo import ENSAYISTA
from ghostwriter.escritor.tesis.textos import ESCRIBE, PLAN, PLANEA, encargar
from ghostwriter.escritor.tesis.traduccion import Traduccion

INVESTIGADOR = replace(ENSAYISTA, esquema=PLAN, planea=PLANEA, encargar=encargar, traducir=Traduccion, escribe=ESCRIBE)

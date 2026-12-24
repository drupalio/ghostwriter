"""Cómo planea y escribe la IA un poema: el modelo propone versos y el motor cuenta sílabas y rimas."""

from __future__ import annotations

from ghostwriter.escritor.oficio import Oficio
from ghostwriter.escritor.poema.poeta import Poeta
from ghostwriter.escritor.poema.textos import PLAN, PLANEA, encargar
from ghostwriter.escritor.poema.traduccion import Traduccion, asentar

POETA = Oficio(
    esquema=PLAN,
    planea=PLANEA,
    encargar=encargar,
    asentar=asentar,
    traducir=Traduccion,
    autor=Poeta,
    mostrar=lambda historia, parte, anotado: anotado.strip(),  # un verso puede llevar su [[licencia]]
    pide_encargo=True,
)

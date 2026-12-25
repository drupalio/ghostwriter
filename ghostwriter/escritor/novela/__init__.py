"""Cómo planea y escribe la IA una novela o un relato: qué se le pide, y cómo su plan pasa al lenguaje .ghost."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor.novela.pedido import pedido
from ghostwriter.escritor.novela.textos import (
    CONSERVA,
    DE_UN_RELATO,
    ESCRIBE,
    PLAN,
    PLANEA,
    QUIEN,
    encargar,
    encargar_un_relato,
)
from ghostwriter.escritor.novela.traduccion import Traduccion
from ghostwriter.escritor.oficio import Oficio
from ghostwriter.lenguaje.instrucciones import HUECO

NOVELISTA = Oficio(
    esquema=PLAN,
    planea=PLANEA.replace(QUIEN, "un novelista"),
    encargar=encargar,
    traducir=lambda plan, idea, modelo, pedidas: Traduccion(plan, idea.texto, modelo, pedidas),
    escribe=ESCRIBE.replace(QUIEN, "un novelista"),
    conserva=CONSERVA,
    pedido=pedido,
)
CUENTISTA = replace(
    NOVELISTA,
    planea=PLANEA.replace(QUIEN, "un cuentista").replace(HUECO, DE_UN_RELATO + HUECO),
    encargar=encargar_un_relato,
    traducir=lambda plan, idea, modelo, pedidas: Traduccion(plan, idea.texto, modelo, pedidas, es_un_relato=True),
    escribe=ESCRIBE.replace(QUIEN, "un cuentista"),
)

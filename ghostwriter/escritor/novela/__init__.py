"""Cómo planea y escribe la IA una novela: qué se le pide, y cómo su plan pasa al lenguaje .ghost."""

from __future__ import annotations

from ghostwriter.escritor.novela.pedido import pedido
from ghostwriter.escritor.novela.textos import CAMBIA, ESCRIBE, PLAN, PLANEA, PULE, REESCRIBE, encargar
from ghostwriter.escritor.novela.traduccion import Traduccion
from ghostwriter.escritor.oficio import Oficio

NOVELISTA = Oficio(
    esquema=PLAN,
    planea=PLANEA,
    encargar=encargar,
    traducir=lambda plan, idea, modelo, pedidas: Traduccion(plan, idea.texto, modelo, pedidas),
    escribe=ESCRIBE,
    cambia=CAMBIA,
    pule=PULE,
    reescribe=REESCRIBE,
    pedido=pedido,
)

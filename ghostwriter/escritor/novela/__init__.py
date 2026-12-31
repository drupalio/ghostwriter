"""Cómo planea y escribe la IA una novela o un relato: qué se le pide, y cómo su plan pasa al lenguaje .ghost."""

from __future__ import annotations

from dataclasses import replace
from functools import partial

from ghostwriter.escritor.novela import armazon, por_pasos
from ghostwriter.escritor.novela.a_su_tiempo import la_idea
from ghostwriter.escritor.novela.asiento import asentar
from ghostwriter.escritor.novela.bien_escrito import escribir_bien
from ghostwriter.escritor.novela.correccion import corregir
from ghostwriter.escritor.novela.dudas import dudar
from ghostwriter.escritor.novela.pedido import pedido
from ghostwriter.escritor.novela.repaso import repasar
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
from ghostwriter.escritor.oficio import ALoLargo, Oficio
from ghostwriter.lenguaje.instrucciones import HUECO


def a_lo_largo(quien, de_mas="", se_parte=True):
    """`de_mas`: lo que hay que saber además para planear cada escena."""
    return ALoLargo(
        planea=armazon.PLANEA.replace(QUIEN, quien),
        esquema=armazon.esquema,
        desarrollar=partial(por_pasos.desarrollar, quien=quien, de_mas=de_mas, se_parte=se_parte),
    )


NOVELISTA = Oficio(
    esquema=PLAN,
    planea=PLANEA.replace(QUIEN, "un novelista"),
    encargar=encargar,
    traducir=lambda plan, idea, modelo, pedidas: Traduccion(plan, idea.texto, modelo, pedidas),
    a_lo_largo=a_lo_largo("un novelista"),
    escribe=ESCRIBE.replace(QUIEN, "un novelista"),
    conserva=CONSERVA,
    pedido=pedido,
    idea=la_idea,
    escribir_bien=escribir_bien,
    asentar=asentar,
    repasar=repasar,
    corregir=corregir,
    dudar=dudar,
)
CUENTISTA = replace(
    NOVELISTA,
    planea=PLANEA.replace(QUIEN, "un cuentista").replace(HUECO, DE_UN_RELATO + HUECO),
    encargar=encargar_un_relato,
    traducir=lambda plan, idea, modelo, pedidas: Traduccion(plan, idea.texto, modelo, pedidas, es_un_relato=True),
    a_lo_largo=a_lo_largo("un cuentista", se_parte=False),
    escribe=ESCRIBE.replace(QUIEN, "un cuentista"),
)

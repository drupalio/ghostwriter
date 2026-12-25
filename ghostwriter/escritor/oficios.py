"""Cada género con su Oficio. Los subgéneros usan el de su género: solo hace falta uno nuevo si se planea o se escribe de
otra manera."""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.articulo import ARTICULISTA
from ghostwriter.escritor.biografia import BIOGRAFO
from ghostwriter.escritor.cancion import LETRISTA
from ghostwriter.escritor.contrato import REDACTOR_DE_CONTRATOS
from ghostwriter.escritor.ensayo import ENSAYISTA, INFORMADOR
from ghostwriter.escritor.guion import GUIONISTA
from ghostwriter.escritor.novela import CUENTISTA, NOVELISTA
from ghostwriter.escritor.poema import POETA
from ghostwriter.escritor.prosa import REDACTOR
from ghostwriter.escritor.tesis import INVESTIGADOR
from ghostwriter.escritor.video import REDACTOR_DE_VIDEO

OFICIOS = {
    "novela": NOVELISTA,
    "relato": CUENTISTA,
    "guion": GUIONISTA,
    "ensayo": ENSAYISTA,
    "tesis": INVESTIGADOR,
    "informe": INFORMADOR,
    "poema": POETA,
    "cancion": LETRISTA,
    "biografia": BIOGRAFO,
    "contrato": REDACTOR_DE_CONTRATOS,
    "video": REDACTOR_DE_VIDEO,
    **dict.fromkeys(("articulo", "manual"), ARTICULISTA),
    **dict.fromkeys(("carta", "noticia", "discurso", "anuncio"), REDACTOR),
}


def de(genero):
    """El de su clase o, si no tiene uno propio, el de la más cercana por encima."""
    return next(OFICIOS[clave] for clave in genero.linaje if clave in OFICIOS)


def tiene_plan(historia, ghost):
    """Un poema recién creado tiene título y forma, pero si nadie ha dicho de qué va es una hoja en blanco."""
    if de(historia.genero).pide_encargo:
        return any(encargo.bloque(ghost, escena).get("que_pasa") for escena in historia.escenas)
    return bool(historia.escenas)

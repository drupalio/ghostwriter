"""Cómo cuenta una parte del texto las objeciones a las que contesta: con sus palabras, y sin cambiarlas de bando."""

from __future__ import annotations

import re

from ghostwriter.escritor import retoques
from ghostwriter.ia.lectura import citas
from ghostwriter.manuscrito import anotaciones

DE_LOS_TUYOS = 0.015  # más exigente que con la réplica, que se vuelve a pedir: aquí, equivocarse cambia una frase buena
COPIADA = "Copia la objeción tal cual, como si la dijeras tú. Cuéntala con otras palabras, como algo que dicen otros («Se dirá que…»)."
AL_REVES = (
    "Esto no lo diría quien no está de acuerdo contigo: es lo que defiendes tú. Lo que te objetan es: «{objecion}» Cuéntalo con tus "
    "palabras, como algo que dicen otros («Se dirá que…»)."
)
LO_DICEN_OTROS = re.compile(
    r"^(?:Se (?:dirá|objetará|alegará|podría (?:decir|objetar|alegar))|Habrá quien (?:diga|objete)|Quien(?:es)? prefieren? .{3,80}? "
    r"(?:dirán?|podrían? (?:decir|argumentar|alegar)))(?: también)?,? que,? ",
    re.IGNORECASE,
)
NUMERADA = re.compile(r"\s*\[\d+(?:, ?\d+)*\]")


def mal_contadas(historia, escena, prosa, modelo):
    """[(frase, qué le pasa)]"""
    suyas = [
        historia.objeciones[piezas[1]].texto for piezas, _ in historia.escenas[escena].debe if piezas[0] == "contesta"
    ]
    if not suyas:
        return []
    copiadas = [frase for frase, _ in retoques.copiadas(prosa, dict(enumerate(suyas)))]
    defiende = historia.tesis or historia.titulo
    al_reves = [
        frase
        for _, frase in retoques.en_frases(prosa)
        if frase not in copiadas and _se_cambia_de_bando(frase, defiende, modelo)
    ]
    return [(frase, COPIADA) for frase in copiadas] + [
        (frase, AL_REVES.format(objecion=max(suyas, key=lambda una: _en_comun(una, frase)))) for frase in al_reves
    ]


def _se_cambia_de_bando(frase, defiende, modelo):
    dice = LO_DICEN_OTROS.sub("", frase, count=1)
    if dice == frase:
        return False
    razon = NUMERADA.sub("", anotaciones.limpiar(dice))
    return modelo.lleva_la_contraria(razon[:1].upper() + razon[1:], defiende) < DE_LOS_TUYOS


def _en_comun(una, otra):
    return len(citas.palabras(una) & citas.palabras(otra))

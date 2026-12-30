"""Cómo planea y escribe la IA un guion: el plan es el de un relato, con el encabezado de cada escena; lo demás cambia, porque
solo existe lo que se ve y lo que se dice."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor import encargo
from ghostwriter.escritor.guion.pedido import pedido
from ghostwriter.escritor.guion.textos import CONSERVA, DE_CADA_ESCENA, DE_UN_GUION, ESCRIBE, PLAN, encargar
from ghostwriter.escritor.guion.traduccion import Traduccion
from ghostwriter.escritor.novela import NOVELISTA, a_lo_largo, dudas
from ghostwriter.escritor.novela.textos import PLANEA, QUIEN
from ghostwriter.lenguaje.instrucciones import HUECO
from ghostwriter.manuscrito import dialogos
from ghostwriter.textos import guion


def _anotar(historia, _parte, prosa, _anotado="", del_autor=False):
    """Cada réplica, con el nombre de quien habla delante. Lo del autor se queda como lo deja."""
    return prosa if del_autor else dialogos.ordenar(prosa, historia.personajes)


def _dudar(historia, ghost, idea, modelo):
    """Lo mismo que en una novela. Y quien sale en una escena y no está apuntado se queda sin hablar: solo hablan los presentes."""
    salida = dudas.dudar(historia, ghost, idea, modelo)
    for n, (ident, escena) in enumerate(historia.escenas.items(), 1):
        for quien in guion.nombra(encargo.bloque(ghost, ident).get("que_pasa"), historia, escena):
            salida.append(
                f"En la escena {n} se habla de {quien}, que no está entre los presentes: si sale en ella, ponlo; si no, di en "
                "«que_pasa» que no está."
            )
    return salida


GUIONISTA = replace(
    NOVELISTA,
    esquema=PLAN,
    planea=PLANEA.replace(QUIEN, "un guionista").replace(HUECO, DE_UN_GUION + HUECO),
    encargar=encargar,
    traducir=lambda plan, idea, modelo, pedidas: Traduccion(plan, idea, modelo, pedidas),
    a_lo_largo=a_lo_largo("un guionista", DE_CADA_ESCENA, se_parte=False),
    escribe=ESCRIBE,
    pedido=pedido,
    conserva=CONSERVA,
    anotar=_anotar,
    dudar=_dudar,
    vueltas=dialogos.vueltas,
)

"""Cómo planea y escribe la IA lo que no tiene ni personajes ni fuentes: una carta, un manual, un artículo. Solo sabe lo
que le cuenta el autor."""

from __future__ import annotations

from ghostwriter.escritor import retoques
from ghostwriter.escritor.oficio import Oficio
from ghostwriter.escritor.prosa.pedido import pedido
from ghostwriter.escritor.prosa.textos import CONSERVA, ESCRIBE, PLAN, PLANEA, encargar
from ghostwriter.escritor.prosa.traduccion import Traduccion


def _anotar(_historia, parte, prosa, _anotado="", del_autor=False):
    """No lleva anotaciones, pero cada parte empieza a contar sus pasos por el 1. Lo del autor se queda como lo deja."""
    return prosa if del_autor else retoques.numerar(retoques.sin_su_numero(prosa, parte))


REDACTOR = Oficio(
    esquema=PLAN,
    planea=PLANEA,
    encargar=encargar,
    traducir=Traduccion,
    escribe=ESCRIBE,
    conserva=CONSERVA,
    pedido=pedido,
    temperatura=0.6,
    anotar=_anotar,
    pule_con_el_pedido=True,  # para quitar un dato inventado hay que ver los del autor
)

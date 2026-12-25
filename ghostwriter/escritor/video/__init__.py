"""Cómo planea la IA un vídeo o un pódcast: cada cosa se dice en un bloque y no en los demás. Escribirlo es como cualquier otra
prosa.

Con todos los datos delante en cada bloque, los contaba todos cada vez: un vídeo de tres bloques era el mismo tres veces.
"""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor import retoques
from ghostwriter.escritor.prosa import REDACTOR, reparto

DETALLE = """- El primer bloque lleva lo que más le interesa a quien lo ve. Los demás, en el orden en que hay que saberlo o hacerlo.
- «titulo»: de qué va ese bloque, en pocas palabras."""
EJEMPLO = {
    "titulo": "Limpia una cafetera en cinco minutos",
    "partes": [
        {"datos": [4], "titulo": "Por qué sale amargo"},
        {"datos": [2, 3], "titulo": "Cómo se desmonta y se lava"},
    ],
    "fuera": [1],
}


def _anotar(historia, parte, prosa, anotado="", del_autor=False):
    """Una línea sin su punto no se repasa sola: así se colaba «ni precalentar el horno», que no lo había dicho nadie."""
    if del_autor:
        return prosa
    lineas = [linea if linea.rstrip().endswith(":") else retoques.con_punto(linea) for linea in prosa.split("\n")]
    return REDACTOR.anotar(historia, parte, "\n".join(lineas), anotado)


REDACTOR_DE_VIDEO = replace(
    REDACTOR,
    esquema=reparto.esquema(),
    planea=reparto.planea("- «titulo»: el del vídeo.", DETALLE, EJEMPLO),
    encargar=reparto.encargar,
    asentar=reparto.asentar,
    traducir=reparto.Traduccion,
    anotar=_anotar,
)

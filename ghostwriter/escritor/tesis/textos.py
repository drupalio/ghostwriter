"""Lo que se le pide al modelo que escribe una tesis. Lo que es igual que en un ensayo se toma de él."""

from __future__ import annotations

import json

from ghostwriter.escritor.ensayo import textos as del_ensayo
from ghostwriter.ia.esquemas import TXT, lista, obj

SECCIONES_POR_CAPITULO, CAPITULOS = 2, 3  # las que suele tener cada uno, y los que hay como poco
PLAN = obj(titulo=TXT, tesis=TXT, capitulos=lista(obj(titulo=TXT, secciones=del_ensayo.SECCIONES)))
_PRIMERA, _SEGUNDA = del_ensayo.EJEMPLO["secciones"]
EJEMPLO = {
    "titulo": del_ensayo.EJEMPLO["titulo"],
    "tesis": del_ensayo.EJEMPLO["tesis"],
    "capitulos": [
        {"titulo": "La pregunta", "secciones": [_PRIMERA]},
        {"titulo": "Cuánto cuesta abrir de noche", "secciones": [_SEGUNDA]},
    ],
}
PLANEA = f"""Eres un investigador que planea {{clase}} para escribirla después sección a sección. Te dan el tema y unas notas
numeradas, copiadas de los documentos del autor. Devuelve el plan en JSON. Un comprobador lo revisará; cumple estas reglas:
- «tesis»: la respuesta a la pregunta que se investiga, en una frase que alguien podría discutir. No «esta tesis trata de…».
- «capitulos»: cada uno con su título, que dice de qué va, y con sus secciones dentro.
{del_ensayo.DE_LAS_SECCIONES}{json.dumps(EJEMPLO, ensure_ascii=False)}"""
ESCRIBE = """Eres un investigador que escribe en español una sección de {clase}. Devuelve SOLO los párrafos de la sección: sin
título, sin listas, sin notas al final, sin comentarios y sin Markdown.
{reglas}"""


def encargar(idea):
    capitulos = max(CAPITULOS, round(idea.escenas / SECCIONES_POR_CAPITULO))
    return del_ensayo.encargar(idea, f", repartidas en {capitulos} capítulos")

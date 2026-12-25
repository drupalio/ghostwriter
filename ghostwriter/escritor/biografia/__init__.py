"""Cómo planea la IA la vida de alguien: reparte los datos por etapas, en orden. Escribirla es como cualquier otra prosa."""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor.biografia.traduccion import EJEMPLO, Traduccion
from ghostwriter.escritor.prosa import REDACTOR, reparto
from ghostwriter.ia.esquemas import TXT

CABEZA = """- «quien»: de quién es la vida, con el nombre que da el autor. Si la cuenta quien la vivió y no dice su nombre, "".
- «nace» y «muere»: la fecha, si la dice el autor: "1944-04-03", o "1944" si solo se sabe el año. Si no la dice, ""."""
DETALLE = "- «titulo» no es «Infancia» ni «Últimos años», sino lo que pasó: «El taller del portal»."

BIOGRAFO = replace(
    REDACTOR,
    esquema=reparto.esquema(quien=TXT, nace=TXT, muere=TXT),
    planea=reparto.planea(CABEZA, DETALLE, EJEMPLO),
    encargar=reparto.encargar,
    asentar=reparto.asentar,
    traducir=Traduccion,
)

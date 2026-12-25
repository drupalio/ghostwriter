"""Cómo planea y escribe la IA un contrato: quiénes firman, qué han acordado en cada cláusula y qué les queda por decidir.

Ella solo redacta las cláusulas. Quién firma, al principio, y el sitio para las firmas, al final, los pone el programa al
publicar (`textos/firmas.py`): ahí no se puede equivocar.
"""

from __future__ import annotations

from dataclasses import replace

from ghostwriter.escritor.contrato.redactor import Redactor
from ghostwriter.escritor.contrato.traduccion import EJEMPLO, Traduccion, asentar, repasar
from ghostwriter.escritor.prosa import REDACTOR, reparto
from ghostwriter.ia.esquemas import TXT, lista, obj

CABEZA = """- «firmantes»: los que firman, dos o más. «papel» es cómo se les llama en el contrato, en una o dos palabras; «quien», el
nombre y los datos suyos que da el autor. Si no los dice, ""."""
DETALLE = """- «falta»: lo que esa cláusula tendría que decir y nadie ha dicho, en pocas palabras cada cosa, como «qué día se paga».
Casi siempre, ninguna: mira antes si ya lo ha contado. Una cláusula puede no tener datos si dice qué falta."""

REDACTOR_DE_CONTRATOS = replace(
    REDACTOR,
    esquema=reparto.esquema({"falta": lista(TXT, 2)}, firmantes=lista(obj(papel=TXT, quien=TXT), 6)),
    planea=reparto.planea(CABEZA, DETALLE, EJEMPLO),
    encargar=reparto.encargar,
    asentar=asentar,
    repasar=repasar,
    traducir=Traduccion,
    autor=Redactor,
)

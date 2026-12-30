"""Las ideas de un plan que quizá dicen más que sus notas. Lo opina el modelo: es para mirarlo, no un error."""

from __future__ import annotations

from ghostwriter.revision.auditor_de_fuentes import APOYA


def dudar(historia, _ghost, _idea, modelo):
    dudas = []
    for idea in historia.ideas.values():
        notas = [historia.notas[nota].texto for nota in idea.notas]
        if notas and modelo.lo_apoya(idea.texto, notas) < APOYA:
            dudas.append(
                f"La idea «{idea.texto}» dice más que sus notas: dila de forma que sus notas la demuestren, o dale otras"
            )
    return dudas

"""Mide si el modelo distingue lo que necesita una fuente: python -m pruebas.medir_fuentes [modelo]. Necesita
Ollama abierto.

No es una prueba automática: un modelo local no contesta igual en todas partes. Pásalo antes y después de tocar las preguntas
de `revision/segunda_opinion.py`. Las pruebas automáticas simulan sus respuestas: si una pregunta deja de servir, no lo ven.
"""

from __future__ import annotations

import sys

from ghostwriter.ia.ollama import MODELO
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor_de_fuentes import APOYA, PIDE_FUENTE

NOTAS = [
    "Las ciudades que renovaron cada año más del 2 % de su red redujeron las pérdidas del 29 % al 16 % en una década.",
    "La división de la red en sectores con sensores permitió localizar las fugas en menos de una semana.",
    "Renovar un kilómetro de tubería cuesta de media 180.000 euros, incluida la reposición del pavimento.",
    "El trasvase no reduce las pérdidas de la red, porque el agua nueva circularía por las mismas tuberías.",
]
HECHOS = """
Un trasvase cuesta mucho más y tarda más años en construirse.
Los vecinos llevan años protestando por los cortes de agua.
La empresa municipal ya ha rechazado esta propuesta dos veces.
El acuífero de la ciudad está sobreexplotado desde los años noventa.
El Gobierno central pagaría la mayor parte del trasvase.
Muchas ciudades europeas han abandonado los trasvases.
La experiencia de otros países confirma que las obras grandes acaban con retraso.
"""
OPINIONES = """
Conviene empezar por los tramos más viejos.
Cabe pensar que otras ciudades tendrían un resultado parecido.
En lugar de buscar agua nueva, se debe priorizar la reparación de las tuberías.
Antes de pagar una obra nueva, lo sensato es dejar de tirar lo que ya se tiene.
¿De qué sirve traer más agua si se pierde por el camino?
Quizá el trasvase haga falta algún día.
Un ciudadano que paga su recibo merece saber adónde va ese dinero.
"""
DE_LAS_NOTAS = """
Renovar las tuberías reduce las pérdidas de agua.
Dividir la red en sectores ayuda a encontrar antes las fugas.
Si se trae agua nueva, se perderá por las mismas tuberías.
"""


def medir(que, frases, probabilidad, acierta):
    frases = frases.strip().splitlines()
    bien = 0
    for frase in frases:
        cuanto = probabilidad(frase)
        bien += acierta(cuanto)
        print(f"{'  ' if acierta(cuanto) else '✗ '}{cuanto:.2f}  {frase}")
    print(f"→ {que}: {bien} de {len(frases)}\n")


if __name__ == "__main__":
    modelo = sys.argv[1] if len(sys.argv) > 1 else MODELO
    da_un_hecho = lambda frase: segunda_opinion.da_un_hecho(frase, modelo)
    lo_apoya = lambda frase: segunda_opinion.lo_apoya(frase, NOTAS, modelo)
    medir("hechos que lo parecen", HECHOS, da_un_hecho, lambda cuanto: cuanto >= PIDE_FUENTE)
    medir("opiniones que lo parecen", OPINIONES, da_un_hecho, lambda cuanto: cuanto < PIDE_FUENTE)
    medir("hechos que no salen de las notas", HECHOS, lo_apoya, lambda cuanto: cuanto < APOYA)
    medir("frases que sí salen de ellas", DE_LAS_NOTAS, lo_apoya, lambda cuanto: cuanto >= APOYA)

"""¿Acaba el texto defendiendo lo mismo que al empezar? Después de contestar objeciones, a la IA se le escapan en la conclusión
frases que le dan la razón a la otra parte. Es una opinión del modelo, y puede equivocarse."""

from __future__ import annotations

from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO
from ghostwriter.manuscrito import anotaciones, prosa
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor_de_fuentes import CORTA

DEL_MISMO_LADO = 0.4  # por debajo, el modelo cree que la frase defiende lo contrario
CAMBIA_DE_LADO = "cambia de lado"
SE_PASA = "El texto defiende «{tesis}», y esta frase le da la razón a la otra parte: di hasta dónde la tiene y vuelve a lo tuyo, o quítala"


def auditar(texto, tesis, modelo=MODELO):
    """Hallazgos de la última parte de un texto que defiende algo."""
    juez = ollama.el_que_sabe() or modelo
    for parrafo in anotaciones.limpiar(texto).split("\n"):
        for frase in prosa.frases(parrafo):
            if len(frase.split()) < CORTA:
                continue
            if segunda_opinion.del_mismo_lado(frase, tesis, juez) < DEL_MISMO_LADO:
                yield {"tipo": CAMBIA_DE_LADO, "motivo": SE_PASA.format(tesis=tesis), "cita": frase}

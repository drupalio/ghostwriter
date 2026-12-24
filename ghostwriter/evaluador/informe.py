"""Etapa 8. La evaluación entera, como mensaje con contrato y como texto para leer."""

from __future__ import annotations

from ghostwriter.contratos import contratos
from ghostwriter.evaluador.caso import BLOQUEA, DEMOSTRABLE, EDITORIAL, GRAVE, LEVE, NOTA, RIESGO
from ghostwriter.lenguaje.modelo import CONFIRMADO, INFERIDO

ORDEN = (BLOQUEA, GRAVE, LEVE, NOTA)
DICE = {
    "ACCEPTED": "Adelante",
    "ACCEPTED_WITH_WARNINGS": "Adelante, con avisos",
    "REQUIRES_REVISION": "Hay que revisarla",
    "REJECTED": "No cabe en la historia",
    "INSUFFICIENT_DATA": "Faltan datos",
}
SECCIONES = {DEMOSTRABLE: "Lo que se puede comprobar", EDITORIAL: "Criterio de editor", RIESGO: "Riesgos y costumbres"}


def informar(caso, antes):
    leido, juicio = antes["decomposition"], antes["judgment"]
    hallazgos = sorted(antes["predictive"]["all"], key=lambda uno: ORDEN.index(uno["severity"]))
    menciones = antes["intake"]["mentions"]
    return contratos.sellar(
        "evaluacion",
        {
            "engine": "evaluator",
            "session": antes["session"],
            "story": caso.archivo,
            "proposal": {
                **{campo: caso.propuesta[campo] for campo in ("text", "scene", "kind", "purpose")},
                "certainty": CONFIRMADO if leido["reader"] in ("author", "none") else INFERIDO,
                "facts": leido["lines"],
                "mentions": [nombre for varios in menciones.values() for nombre in varios],
                "understood": antes["intake"]["understood"],
                "earlier": antes["intake"]["earlier"],
            },
            "status": juicio["status"],
            "verdict": juicio["verdict"],
            "reasons": juicio["reasons"],
            "findings": hallazgos,
            "alternatives": juicio["alternatives"] + antes["predictive"]["alternatives"],
            "disagreements": [
                uno for etapa in ("cross_check", "formal", "predictive") for uno in antes[etapa]["disagreements"]
            ],
            "stages": antes["stages"],
            "decision": None,
        },
    )


def como_texto(evaluacion):
    """Para la terminal: el resultado, por qué, y los hallazgos separados por naturaleza."""
    lineas = [f"{DICE[evaluacion['status']]}. {evaluacion['reasons'][0]}.", *evaluacion["reasons"][1:]]
    propuesta = evaluacion["proposal"]
    if propuesta["understood"]:
        lineas += ["", f"Entiendo que {'; '.join(propuesta['understood'])}."]
    if propuesta["facts"]:
        lineas += ["", "Hechos que he leído en ella:", *(f"  {hecho}" for hecho in propuesta["facts"])]
    if propuesta["earlier"]:
        lineas += ["", "Lo que ya constaba:", *(f"  {_con_sitio(uno)}" for uno in propuesta["earlier"])]
    for naturaleza, titulo in SECCIONES.items():
        suyos = [uno for uno in evaluacion["findings"] if uno["nature"] == naturaleza]
        lineas += ["", titulo + ":"] if suyos else []
        for uno in suyos:
            lineas.append(f"  - {uno['description']}" + _entre_parentesis(uno))
            lineas += [f"      {_con_sitio(prueba)}" for prueba in uno["evidence"]]
            lineas += [f"      → {uno['recommendation']}"] if uno["recommendation"] else []
    if evaluacion["disagreements"]:
        lineas += ["", "Donde no están de acuerdo:"]
        lineas += [f"  - {uno['description']}. {uno['resolution']}" for uno in evaluacion["disagreements"]]
    if evaluacion["alternatives"]:
        lineas += ["", "Otras posibilidades:"]
        for uno in evaluacion["alternatives"]:
            peso = f" ({uno['probability']:.0%} según Markov)" if uno.get("probability") else ""
            lineas.append(f"  - {uno['text']}{peso}. {'. '.join(uno.get('notes') or [])}")
    sin_mirar = [etapa["note"] for etapa in evaluacion["stages"] if etapa.get("note")]
    lineas += ["", "Lo que no se ha podido mirar:", *(f"  - {nota}" for nota in sin_mirar)] if sin_mirar else []
    return "\n".join(lineas)


def _con_sitio(uno):
    donde = f"escena {uno['scene']}" if uno["scene"] else uno["line"] and f"línea {uno['line']}"
    return f"{donde}: {uno['text']}" if donde else uno["text"]


def _entre_parentesis(uno):
    dudas = {"INFERRED": "si lo he leído bien", "UNCERTAIN": "no es seguro", "UNRESOLVED": "falta saberlo"}
    return f" ({dudas[uno['certainty']]})" if uno["certainty"] in dudas and uno["nature"] == DEMOSTRABLE else ""


def comparar(una, otra):
    """Qué ha cambiado de una versión de la idea a otra: lo resuelto, lo nuevo y lo que sigue. Las notas no cuentan."""
    antes, ahora = (
        {uno["id"]: uno["description"] for uno in cual["findings"] if uno["severity"] != NOTA} for cual in (una, otra)
    )
    return {
        "from": una["status"],
        "to": otra["status"],
        "solved": [dice for ident, dice in antes.items() if ident not in ahora],
        "new": [dice for ident, dice in ahora.items() if ident not in antes],
        "same": [dice for ident, dice in ahora.items() if ident in antes],
    }

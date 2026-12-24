"""Etapa 4. Cruza lo que dicen los analizadores: junta lo repetido y pone a prueba lo que solo dice la IA."""

from __future__ import annotations

from ghostwriter.evaluador import analista
from ghostwriter.evaluador.caso import NOTA, RIESGO
from ghostwriter.revision import segunda_opinion

SEGURA, NEGADA = 0.6, 0.35  # la segunda opinión: por encima lo confirma; por debajo lo desmiente


def contrastar(caso, antes):
    encontrados = antes["analysis"]["findings"]
    firmes = [uno for uno in encontrados if uno["source"] != "analyst" or uno["verified"] is not None]
    salen, discrepan = _sin_repetir(firmes), []
    for uno in encontrados:
        if uno in firmes:
            continue
        if not uno["evidence"]:  # una pregunta de la IA: no acusa de nada
            salen.append(uno)
            continue
        if apoyo := _lo_mismo(uno, firmes):
            apoyo["evidence"] += [prueba for prueba in uno["evidence"] if prueba not in apoyo["evidence"]]
            continue
        seguro = _segunda_opinion(caso, uno)
        if seguro < NEGADA:
            discrepan.append(_desacuerdo(uno, "Al mirarlo otra vez no se sostiene: se descarta."))
        elif uno["category"] == "contradiction":
            # la IA dice que no encaja y nada de lo que se puede comprobar lo confirma
            discrepan.append(_desacuerdo(uno, "Las comprobaciones no lo ven: queda como un riesgo, no como un fallo."))
            salen.append({**uno, "category": "risk", "nature": RIESGO, "certainty": "UNCERTAIN", "verified": False})
        elif seguro < SEGURA:
            salen.append({**uno, "severity": NOTA, "certainty": "UNCERTAIN", "verified": False})
        else:
            salen.append({**uno, "verified": True})
    return {"findings": salen, "disagreements": discrepan}


def _sin_repetir(hallazgos):
    return list({uno["id"]: {**uno, "evidence": list(uno["evidence"])} for uno in hallazgos}.values())


def _lo_mismo(uno, firmes):
    """El hallazgo comprobado que dice lo mismo: la misma clase de problema en las mismas escenas."""
    return next(
        (
            otro
            for otro in firmes
            if otro["category"] == uno["category"] and set(otro["scenes"]) & set(uno["scenes"]) and otro["verified"]
        ),
        None,
    )


def _segunda_opinion(caso, uno):
    """Se pregunta de otra manera y con las opciones rotadas: un modelo pequeño acusa de más."""
    propuesta = caso.propuesta["text"] or caso.prosas.get(caso.escena, "")
    texto = f"{analista.historia_hasta(caso)}\n\nPROPUESTA: {propuesta}"
    return segunda_opinion.es_un_problema(texto, uno["evidence"][0]["text"], uno["description"], caso.motores.modelo)


def _desacuerdo(uno, resolucion):
    return {
        "between": ["analyst", "critic" if "descarta" in resolucion else "nucleus"],
        "description": f"La IA dice: {uno['description']}",
        "resolution": resolucion,
    }

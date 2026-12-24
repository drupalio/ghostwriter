"""Etapa 7. De los hallazgos al resultado, con una tabla: la primera fila que se cumple decide.

- Una contradicción pesa siempre, diga lo que diga la predicción.
- Lo editorial y lo arriesgado se cuenta, pero nunca suspende: raro no es malo, y la última palabra es de quien escribe.
- Para rechazar hace falta todo a la vez: que esté comprobado, que los hechos estén confirmados y que la propuesta no
  quepa en ningún otro sitio de la novela.
"""

from __future__ import annotations

from ghostwriter.evaluador.caso import BLOQUEA, DEMOSTRABLE, GRAVE, IDEA, LEVE, TEXTO, sin_marca
from ghostwriter.lenguaje.modelo import CONFIRMADO

VIVA = {
    "ACCEPTED": "ALIVE",
    "ACCEPTED_WITH_WARNINGS": "ALIVE",
    "REQUIRES_REVISION": "ALIVE",
    "REJECTED": "DEAD",
    "INSUFFICIENT_DATA": "INSUFFICIENT_DATA",
}
SITIOS = 2  # otros sitios que se proponen


def juzgar(caso, antes):
    hallazgos = antes["predictive"]["all"]
    choques = [uno for uno in hallazgos if uno["severity"] == BLOQUEA and uno["nature"] == DEMOSTRABLE]
    otros_sitios = _donde_cabria(caso, antes) if choques and caso.clase in (IDEA, TEXTO) else []
    hechos = {
        "choca": choques,
        "sin_remedio": bool(choques)
        and caso.clase in (IDEA, TEXTO)
        and not otros_sitios
        and all(uno["certainty"] == CONFIRMADO for uno in choques),
        "falta": [uno for uno in hallazgos if uno["category"] == "information" and uno["severity"] == GRAVE],
        "grave": [uno for uno in hallazgos if uno["severity"] == GRAVE and uno["nature"] == DEMOSTRABLE],
        "leve": [uno for uno in hallazgos if uno["severity"] in (GRAVE, LEVE)],
    }
    estado, por_que = next((estado, razon(hechos)) for estado, se_cumple, razon in TABLA if se_cumple(hechos))
    return {
        "status": estado,
        "verdict": VIVA[estado],
        "reasons": [por_que, *_a_favor(antes)],
        "alternatives": otros_sitios,
    }


def _cuantas(varios, una, muchas):
    return una if len(varios) == 1 else f"{len(varios)} {muchas}"


TABLA = (
    (
        "REJECTED",
        lambda h: h["sin_remedio"],
        lambda h: "Contradice hechos que has confirmado, y no cabe en ningún otro punto de la novela",
    ),
    (
        "REQUIRES_REVISION",
        lambda h: h["choca"],
        lambda h: (
            f"Hay {_cuantas(h['choca'], 'una contradicción', 'contradicciones')} que resolver"
            + ("" if _seguro(h["choca"]) else ", si la he leído bien: confirma los hechos")
        ),
    ),
    (
        "INSUFFICIENT_DATA",
        lambda h: h["falta"],
        lambda h: (
            f"Falta {_cuantas(h['falta'], 'un dato', 'datos')} para poder evaluarla: {h['falta'][0]['description']}"
        ),
    ),
    (
        "REQUIRES_REVISION",
        lambda h: h["grave"],
        lambda h: f"Falta {_cuantas(h['grave'], 'una cosa', 'cosas')} que la escena tenía que cumplir",
    ),
    (
        "ACCEPTED_WITH_WARNINGS",
        lambda h: h["leve"],
        lambda h: f"No contradice nada; hay {_cuantas(h['leve'], 'un aviso', 'avisos')} que mirar",
    ),
    ("ACCEPTED", lambda h: True, lambda h: "No contradice nada de lo escrito"),
)


def _seguro(choques):
    return all(uno["certainty"] == CONFIRMADO for uno in choques)


def _a_favor(antes):
    return [f"Resuelve algo que estaba pendiente: {motivo}" for motivo in antes["analysis"]["resolves"][:3]]


def _donde_cabria(caso, antes):
    """Los sitios más cercanos en los que la misma propuesta no choca con nada."""
    lineas, orden = antes["decomposition"]["lines"], list(caso.historia.escenas)
    aqui, ya = orden.index(caso.escena), len(caso.nucleo.conflictos)
    salen = []
    for ident in sorted(orden, key=lambda ident: abs(orden.index(ident) - aqui)):
        if ident == caso.escena:
            continue
        if len(caso.con(lineas, ident)[0].conflictos) <= ya:
            titulo = caso.historia.escenas[ident].titulo
            salen.append(
                {
                    "text": f"La misma idea, detrás de la escena {ident} («{titulo}»)",
                    "origin": "nucleus",
                    "notation": "\n".join(sin_marca(linea) for linea in lineas),
                    "probability": None,
                    "notes": ["Comprobado: ahí no contradice nada"],
                }
            )
            if len(salen) == SITIOS:
                break
    return salen

"""Los contratos entre el evaluador, el validador formal (Lean) y el motor predictivo (Markov).

Cada motor recibe y devuelve JSON. La forma de cada mensaje está en `esquemas/NOMBRE.vN.json` (JSON Schema) y todos
llevan `contract` y `version`. Un campo nuevo que se puede ignorar sube el segundo número; un cambio que rompe a quien
lee el mensaje es otra versión mayor: otro archivo, y el viejo se queda mientras alguien lo use.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from ghostwriter.contratos.esquema import errores

ESQUEMAS = Path(__file__).parent / "esquemas"
VERSION = {
    "modelo-narrativo": "1.0",  # el grafo compartido
    "estado-formal": "1.0",  # lo que se le pide a Lean
    "dictamen-formal": "1.0",  # lo que contesta Lean
    "peticion-prediccion": "1.0",  # lo que se le pide a Markov
    "prediccion": "1.0",  # lo que contesta Markov
    "evaluacion": "1.0",  # el informe del evaluador
}


class ContratoRoto(ValueError):
    """Un motor ha mandado algo que no cumple lo acordado: es un fallo del programa, no de quien escribe."""


@cache
def esquema(contrato, mayor="1"):
    ruta = ESQUEMAS / f"{contrato}.v{mayor}.json"
    if not ruta.is_file():
        raise ContratoRoto(f"no hay contrato «{contrato}» en su versión {mayor}")
    return json.loads(ruta.read_text(encoding="utf-8"))


def sellar(contrato, mensaje):
    """El mensaje con su contrato y su versión, ya comprobado."""
    return comprobar(contrato, {"contract": contrato, "version": VERSION[contrato], **mensaje})


def comprobar(contrato, mensaje):
    """Devuelve el mensaje si cumple el contrato que dice llevar."""
    if not isinstance(mensaje, dict) or mensaje.get("contract") != contrato:
        raise ContratoRoto(f"se esperaba un mensaje «{contrato}»")
    mayor = str(mensaje.get("version", "")).partition(".")[0]
    fallos = errores(mensaje, esquema(contrato, mayor))
    if fallos:
        raise ContratoRoto(f"«{contrato}» {mensaje['version']}: " + "; ".join(fallos[:3]))
    return mensaje

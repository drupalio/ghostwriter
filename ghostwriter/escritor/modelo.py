"""El modelo local como escritor."""

from __future__ import annotations

import json

from ghostwriter.escritor import retoques
from ghostwriter.escritor.textos import FRASES, PLAN
from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO, Cortada


class Modelo:
    """Cada método pide una cosa y devuelve lo que sirve de la respuesta."""

    def __init__(self, nombre=MODELO):
        self.nombre = nombre

    def plan(self, mensajes, semilla=1):
        for intento in range(2):
            respuesta = ollama.charlar(
                mensajes, self.nombre, 6000, temperatura=0.6, formato=PLAN, semilla=semilla + intento
            )
            if respuesta.get("done_reason", "stop") == "stop":
                try:
                    return json.loads(respuesta["message"]["content"])
                except (ValueError, KeyError, TypeError):
                    pass
        raise Cortada("el modelo no devolvió un plan completo")

    def frases(self, mensajes, semilla=1):
        respuesta = ollama.charlar(mensajes, self.nombre, 2500, temperatura=0.5, formato=FRASES, semilla=semilla)
        try:
            return json.loads(respuesta["message"]["content"]).get("frases") or []
        except (ValueError, KeyError, TypeError, AttributeError):
            return []

    def prosa(self, mensajes, palabras, semilla=1):
        tope = max(1200, int(palabras * 3))
        respuesta = ollama.charlar(mensajes, self.nombre, tope, temperatura=0.8, semilla=semilla)
        return retoques.limpiar_prosa((respuesta.get("message") or {}).get("content") or "")

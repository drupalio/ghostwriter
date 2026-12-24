"""El modelo local como escritor."""

from __future__ import annotations

import json

from ghostwriter.escritor import retoques
from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.ia.ollama import MODELO, Cortada
from ghostwriter.revision import segunda_opinion

FRASES = obj(frases=lista(obj(n={"type": "integer"}, nueva=TXT)))  # las que se reescriben, con su número


class Modelo:
    """Cada método pide una cosa y devuelve lo que sirve de la respuesta."""

    def __init__(self, nombre=MODELO, antes=lambda: None):
        """`antes`: se llama antes de cada petición. Para parar, que falle."""
        self.nombre, self.antes = nombre, antes
        self.temperatura = 0.8  # la de la prosa; la cambia cada oficio

    def _charlar(self, mensajes, tope, **mas):
        self.antes()
        return ollama.charlar(mensajes, self.nombre, tope, **mas)

    def plan(self, mensajes, esquema, semilla=1):
        for intento in range(2):
            respuesta = self._charlar(mensajes, 6000, temperatura=0.6, formato=esquema, semilla=semilla + intento)
            if respuesta.get("done_reason", "stop") == "stop":
                try:
                    return json.loads(respuesta["message"]["content"])
                except (ValueError, KeyError, TypeError):
                    pass
        raise Cortada("el modelo no devolvió un plan completo")

    def datos(self, mensajes, esquema, tope=600, temperatura=0.0, semilla=1):
        """Un objeto con esa forma; vacío si el modelo no lo termina."""
        respuesta = self._charlar(mensajes, tope, temperatura=temperatura, formato=esquema, semilla=semilla)
        try:
            datos = json.loads(respuesta["message"]["content"])
        except (ValueError, KeyError, TypeError):
            return {}
        return datos if isinstance(datos, dict) else {}

    def texto(self, mensajes, tope, temperatura=0.9, semilla=1):
        """Lo que contesta, tal cual."""
        respuesta = self._charlar(mensajes, tope, temperatura=temperatura, semilla=semilla)
        return (respuesta.get("message") or {}).get("content") or ""

    def cual(self, pregunta, contexto, opciones, instrucciones):
        """Cuál de las opciones prefiere: su puesto en la lista."""
        self.antes()
        pesos = ollama.pesar(ollama.sondear(pregunta, contexto, opciones, self.nombre, instrucciones), 1)
        return pesos.index(max(pesos))

    def bien_dicho(self, verso):
        self.antes()
        return segunda_opinion.esta_bien_dicho(verso, self.nombre)

    def lo_apoya(self, frase, pruebas):
        """Probabilidad de que unas citas demuestren lo que se dice con ellas."""
        self.antes()
        return segunda_opinion.lo_apoya(frase, pruebas, self.nombre)

    def frases(self, mensajes, semilla=1):
        return self.datos(mensajes, FRASES, 2500, 0.5, semilla).get("frases") or []

    def prosa(self, mensajes, palabras, semilla=1):
        tope = max(1200, int(palabras * 3))
        respuesta = self._charlar(mensajes, tope, temperatura=self.temperatura, semilla=semilla)
        return retoques.sin_ecos(retoques.limpiar_prosa((respuesta.get("message") or {}).get("content") or ""))

"""Lo que se le pide al modelo que escribe con los datos del autor: una carta, una noticia, un anuncio…"""

from __future__ import annotations

import json

from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje import lectura

PLAN = obj(titulo=TXT, partes=lista(obj(titulo=TXT, que_cuenta=TXT)))
EJEMPLO = {
    "titulo": "Cómo cambiar la rueda de una bicicleta",
    "partes": [
        {
            "titulo": "Lo que necesitas",
            "que_cuenta": "Dos desmontables, una cámara de la misma medida y una bomba. Dónde se lee la medida: en el lateral "
            "de la cubierta.",
        },
        {
            "titulo": "Sacar la rueda",
            "que_cuenta": "Se pone el piñón pequeño, se suelta el freno y se afloja el cierre. La cadena se aparta con la mano.",
        },
    ],
}
PLANEA = f"""Eres un redactor que planea {{clase}} antes de escribir. Te dan lo que quiere el autor. Devuelve el plan en JSON:
- «partes»: en el orden en que se leen. Cada una trata de una sola cosa y su «titulo» dice cuál.
- «que_cuenta»: dos o tres frases con lo que dirá esa parte, en concreto. No «se explica el problema», sino qué problema es.
- Los datos (nombres, fechas, cantidades) son los que da el autor, tal cual. Los que falten, no los pongas.
{{reglas}}

Ejemplo de la forma, de otro texto:
{json.dumps(EJEMPLO, ensure_ascii=False)}"""
ESCRIBE = """Eres un redactor. Escribes {clase}, en español. Devuelve SOLO el texto que se te pide: sin título, sin
comentarios y sin Markdown.
{reglas}"""
CONSERVA = "lo que dice, los datos del autor y los huecos entre corchetes"


def encargar(idea):
    """Lo que quiere el autor, contado al que planea."""
    historia = lectura.leer(idea.ghost)
    una, varias = historia.genero.parte
    lineas = [f"El título: «{idea.titulo}»."] if idea.titulo else []
    lineas += [f"Lo que quiere el autor: {idea.texto}"]
    if historia.tesis:
        lineas.append(f"Lo que defiende: {historia.tesis}")
    if historia.aportado:
        lineas += ["Sus datos:", *(f"- {dato}" for dato, _ in historia.aportado)]
    if idea.peticiones:
        lineas += ["El autor pide, además:", *(f"- {peticion}" for peticion in idea.peticiones)]
    cuantas = f"una sola parte: {una}" if idea.escenas == 1 else f"{idea.escenas} partes: sus {varias}"
    return "\n".join([*lineas, "", f"Tendrá {cuantas}. Escribe el plan."])

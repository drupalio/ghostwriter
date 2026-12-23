"""Antes de señalar algo se le pregunta otra vez al modelo, de otra manera: un modelo pequeño acusa de más."""

from __future__ import annotations

from ghostwriter.ia import ollama

LEE = """Lees una escena de una novela y contestas a una pregunta sobre lo que cuenta, solo con el texto de la
escena. Responde solo con la letra."""
JUZGA = """Eres un editor literario con criterio y respeto por el estilo del autor. Te dan una escena y un fragmento
que alguien ha marcado como problema. Dices si de verdad es un problema que pedirías corregir, o si el fragmento
funciona bien así. Responde solo con la letra."""


def lo_cuenta(texto, afirmacion, modelo):
    """Probabilidad, según el modelo, de que la escena cuente la afirmación."""
    pregunta = f"¿La escena cuenta o deja claro esto?: {afirmacion}"
    return _probabilidad(pregunta, texto, "sí, lo cuenta o lo deja claro", "no, la escena no lo cuenta", modelo, LEE)


def es_un_problema(texto, cita, problema, modelo):
    """Probabilidad de que lo que ha marcado el crítico sea un problema de verdad."""
    pregunta = (
        f"Fragmento marcado: «{cita}»\nProblema señalado: {problema}\n¿Es un problema real que pedirías corregir?"
    )
    return _probabilidad(
        pregunta, texto, "sí, es un problema real", "no, el fragmento funciona bien así", modelo, JUZGA
    )


def _probabilidad(pregunta, texto, si, no, modelo, instrucciones):
    """La del sí. Se mide rotando las opciones, y no con la primera respuesta: así un modelo pequeño se equivoca
    bastante menos."""
    vueltas = ollama.sondear(pregunta, f"ESCENA:\n{texto}", [si, no], modelo, instrucciones)
    return ollama.pesar(vueltas, 1)[0]

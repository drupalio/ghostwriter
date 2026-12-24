"""El modelo local relee las frases de Markov. Una cadena sabe qué palabra suele venir, no si lo que sale puede pasar:
«Clara se cortó la maquinaria» está bien construida. Aquí no se escribe ni se arregla nada, solo se descarta."""

from __future__ import annotations

from ghostwriter.ia.ollama import SinIA
from ghostwriter.manuscrito.prosa import frases
from ghostwriter.revision import segunda_opinion

DE_MAS = 3  # las que se piden por cada una que hace falta: muchas se caen
CIERRAN = tuple(".?!…»")


def releer(dicho, texto, cuantas, modelo):
    """La «prediccion» solo con las que se entienden, `cuantas` como mucho, y con lo que se ha descartado. Las palabras
    sueltas pasan como están."""
    sueltas = [uno for uno in dicho["candidates"] if _es_una_palabra(uno)][:cuantas]
    buenas, leidas = [], 0
    empieza = _a_medias(texto) if dicho["operation"] == "predict_continuation" else ""
    for uno in dicho["candidates"]:
        if _es_una_palabra(uno):
            continue
        if len(buenas) == cuantas:
            break
        try:
            bien = segunda_opinion.tiene_sentido(_junta(empieza, uno["text"]), modelo)
        except SinIA:  # se ha cerrado a medias: vale lo que dijo Markov
            return {
                **dicho,
                "candidates": sueltas + [u for u in dicho["candidates"] if not _es_una_palabra(u)][:cuantas],
            }
        leidas += 1
        if bien:
            buenas.append(uno)
    repaso = {"model": modelo, "read": leidas, "discarded": leidas - len(buenas)}
    return {**dicho, "candidates": sueltas + buenas, "review": repaso}


def _es_una_palabra(candidato):
    return candidato["form"] == "word" and not candidato.get("replaces")


def _a_medias(texto):
    """La frase sin acabar con la que termina el texto, que es la que siguen las propuestas."""
    ultima = (frases(texto.strip().rpartition("\n")[2]) or [""])[-1].strip()
    return "" if ultima.endswith(CIERRAN) else ultima


def _junta(empieza, sigue):
    return sigue if not empieza else empieza + ("" if sigue[0] in ",.;:?!…»" else " ") + sigue

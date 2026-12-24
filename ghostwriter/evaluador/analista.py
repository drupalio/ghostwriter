"""La lectura crítica de la IA local. Todo lo que señala lleva una cita, y la cita se comprueba."""

from __future__ import annotations

from ghostwriter.evaluador.caso import EDITORIAL, IDEA, LEVE, OBRA, RIESGO, hallazgo, prueba
from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.ia.lectura.contexto import contexto_hasta
from ghostwriter.lenguaje import sintaxis

TOPE = 4  # problemas
CONTEXTO = 6000  # letras de la novela que lee
ANALISTA = """Eres el editor de una novela. Te dan CÓMO VA LA HISTORIA y una PROPUESTA del autor. Buscas lo que puede
fallar en la propuesta, y nada más: ni la escribes tú ni la alabas. Tipos:
- "no aporta": no se ve para qué sirve en esta historia.
- "se repite": la historia ya ha contado eso.
- "falta el porqué": alguien hace algo sin un motivo que se conozca.
- "se queda corta": plantea algo importante y no lo desarrolla.
- "no encaja": choca con algo que cuenta la historia.
- "arriesgada": puede funcionar, pero puede costarle al lector. Que sea rara o poco habitual no es un defecto.
Cada problema lleva «cita»: unas palabras copiadas LETRA POR LETRA de la propuesta o de la historia, las que lo prueban;
«por_que», en una frase concreta sobre esta novela; y «arreglo», una pregunta o una salida para el autor, sin escribir
la escena. Pocos y seguros: si no ves ninguno, la lista vacía. Responde en español."""
TIPOS = {
    "no aporta": ("purpose", EDITORIAL),
    "se repite": ("redundancy", EDITORIAL),
    "falta el porqué": ("gap", EDITORIAL),
    "se queda corta": ("underdeveloped", EDITORIAL),
    "no encaja": ("contradiction", EDITORIAL),
    "arriesgada": ("risk", RIESGO),
}


def leer(caso, _antes):
    """(hallazgos sin contrastar, un aviso si no ha podido leer)"""
    if caso.clase == OBRA:
        return [], "La IA no lee la obra entera de una vez: evalúa las escenas una a una."
    problema = esquemas.obj(tipo=esquemas.uno_de(TIPOS), cita=TXT, por_que=TXT, arreglo=TXT)
    try:
        dicho = ollama.pedir(
            ANALISTA, _lo_que_lee(caso), esquemas.obj(problemas=esquemas.lista(problema, TOPE)), caso.motores.modelo
        )
    except ollama.Cortada:
        return [], "La IA no terminó de leer la propuesta: faltan sus observaciones."
    return [hallado for problema in dicho["problemas"] if (hallado := _hallazgo(caso, problema))], None


def _lo_que_lee(caso):
    historia, prosa = historia_hasta(caso), caso.propuesta["text"] or caso.prosas.get(caso.escena, "")
    quiere = f"\nLo que busca el autor: {caso.propuesta['purpose']}" if caso.propuesta["purpose"] else ""
    return f"CÓMO VA LA HISTORIA\n{historia}\n\nPROPUESTA\n{prosa}{quiere}"


def historia_hasta(caso):
    """Lo leído hasta la propuesta. Una escena ya escrita no se cuenta a sí misma."""
    ids = list(caso.historia.escenas)
    hasta = ids.index(caso.escena) + (caso.clase != "scene")
    escenas = [(ident, caso.prosas[ident]) for ident in ids[:hasta] if caso.prosas.get(ident)]
    return contexto_hasta(caso.historia, escenas, tope=CONTEXTO)[0]


def _hallazgo(caso, problema):
    """El problema, con el sitio de donde sale su cita; None si se la ha inventado."""
    propuesta = " ".join((caso.propuesta["text"] or caso.prosas.get(caso.escena, "")).split())
    cita, escena = citas.citada(problema["cita"], propuesta), None if caso.clase == IDEA else caso.escena
    if not cita:
        for ident, prosa in caso.prosas.items():
            if cita := citas.citada(problema["cita"], " ".join(prosa.split())):
                escena = ident
                break
    if not cita:
        return None
    categoria, naturaleza = TIPOS[problema["tipo"]]
    return hallazgo(
        categoria,
        naturaleza,
        LEVE,
        "analyst",
        sintaxis.limpio(problema["por_que"]).rstrip("."),
        certainty="INFERRED",
        recommendation=sintaxis.limpio(problema["arreglo"]) or None,
        evidence=[prueba("quote", cita, escena)],
        verified=None,  # lo dirá el contraste
        scenes=[escena] if escena else [],
    )

"""Qué siente cada uno en cada escena."""

from __future__ import annotations

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import sintaxis

# Solo emociones: al pedirle también miedos, heridas o creencias, el modelo local
# rellenaba todas las casillas con generalidades. La psique la decide el autor.
EMOCIONES = """Lees UNA escena de una novela y anotas la emoción principal de cada personaje.
Solo si el texto la muestra con un gesto, una reacción, unas palabras o porque la nombra. Si un
personaje no muestra ninguna, no lo incluyas. Es normal que la lista quede vacía.
Fíjate bien en QUIÉN hace o dice cada cosa: el gesto de uno no es la emoción del otro.
- «cita»: unas pocas palabras seguidas copiadas LETRA POR LETRA donde se nota.
- «personaje»: quien la siente.
- «emocion»: una palabra, un sustantivo («miedo», «alivio», «rabia»).
- «intensidad»: 1 apenas se nota, 3 clara, 5 lo desborda.

Personajes presentes: """


def buscar_emociones(texto, presentes, modelo):
    """(líneas .ghost, lo descartado): como mucho, una emoción de cada uno."""
    emocion = esquemas.obj(
        cita=TXT,
        personaje=esquemas.uno_de(presentes),
        emocion=TXT,
        intensidad={"type": "integer", "enum": [1, 2, 3, 4, 5]},
    )
    lineas, descartes, vistos, plano = [], [], set(), " ".join(texto.split())
    respuesta = ollama.pedir_o(
        {"emociones": []},
        EMOCIONES + ", ".join(presentes),
        texto,
        esquemas.obj(emociones=esquemas.lista(emocion, len(presentes))),
        modelo,
        descartes,
        "emociones",
    )
    for hallada in respuesta["emociones"]:
        personaje, siente = hallada["personaje"], sintaxis.limpio(hallada["emocion"]).lower()
        linea = f'emocion {sintaxis.entrecomillar(personaje)} "{siente}" {hallada["intensidad"]}'
        cita = citas.hallada(hallada["cita"], plano)
        if cita and siente and personaje not in vistos:
            vistos.add(personaje)
            lineas.append(f'{linea} | "{cita}"')
        else:
            descartes.append(linea)
    return lineas, descartes

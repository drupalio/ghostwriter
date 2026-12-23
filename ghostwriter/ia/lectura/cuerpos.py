"""Muertes y heridas de una escena.

El modelo local acierta al entender, pero falla al ser exhaustivo o prudente: dejado a su aire llama herida a «llegó al
café». Por eso el código busca en qué escenas mirar y comprueba cada palabra, y la IA solo decide lo que exige
comprender. Los rasgos, los objetos y los hilos se buscan igual."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import sintaxis

MUERTE = r"\b(mur[iíe]|muer[eta]|falle[cz]|mat[óao]|ahog|ejecut|asesin|expir|sin vida|cad[áa]ver)"
PARTE = (
    r"(muñeca|brazo|pierna|mano|dedo|tobillo|rodilla|cabeza|frente|ceja|costilla|hombro|espalda|pecho|nariz|"
    r"ojo|cara|labio|pie|cuello|clavícula|cadera)(e?s)?\b"
)
# «rompió el arco contra la rodilla» no es una herida; «se rompió la rodilla», sí.
HERIDA = (
    rf"\b(se|le|me) (\w+ )?(romp|parti|fractur|abri|cort|quem|torci|dislo|clav)\w* (\w+ )?(el|la|los|las|un|una|dos) {PARTE}|"
    rf"\b{PARTE} (rot|herid|vendad|quebrad|fracturad)|\b(her[ií]d|hiri|hirió|sangra|sangró|desangr|fiebre|enferm|desmay|"
    r"coje|cojo|(tos|escup|vomit)\w* sangre|dispar\w* (a|contra) )"
)
CUERPOS = """Lees UNA escena de una novela y anotas lo que le pasa al cuerpo de los personajes EN ESTA escena.
- muertes: solo si el personaje muere de verdad en esta escena o se dice que acaba de morir. No cuentan las
  frases hechas («se moría de risa», «está muerto para mí»), los miedos, los recuerdos ni los entierros.
- heridas: solo si se hiere, se rompe algo o enferma. «que» son dos o tres palabras: «muñeca rota». No cuentan
  las emociones, el cansancio ni los objetos rotos.
Es normal que no haya nada: entonces, listas vacías.
«cita»: unas pocas palabras seguidas copiadas LETRA POR LETRA que lo demuestran.

Personajes: """


def buscar_cuerpos(texto, personajes, modelo):
    """(líneas .ghost, lo descartado)."""
    if not re.search(f"{MUERTE}|{HERIDA}", texto, re.IGNORECASE):
        return [], []
    descartes, plano = [], " ".join(texto.split())
    quien = esquemas.uno_de(personajes)
    respuesta = ollama.pedir_o(
        {"muertes": [], "heridas": []},
        CUERPOS + ", ".join(personajes),
        texto,
        esquemas.obj(
            muertes=esquemas.lista(esquemas.obj(cita=TXT, personaje=quien), 4),
            heridas=esquemas.lista(esquemas.obj(cita=TXT, personaje=quien, que=TXT), 4),
        ),
        modelo,
        descartes,
        "muertes y heridas",
    )
    lineas, muertos, heridos = [], set(), set()
    for muerte in respuesta["muertes"]:
        linea, cita = f"muere {sintaxis.entrecomillar(muerte['personaje'])}", citas.citada(muerte["cita"], plano)
        if not cita or not re.search(MUERTE, cita, re.IGNORECASE):
            descartes.append(linea)
        elif muerte["personaje"] not in muertos:
            muertos.add(muerte["personaje"])
            lineas.append(f'{linea} | "{cita}"')
    for herida in respuesta["heridas"]:
        personaje, que = herida["personaje"], sintaxis.limpio(herida["que"]).lower()
        linea, cita = f'sufre {sintaxis.entrecomillar(personaje)} "{que}"', citas.citada(herida["cita"], plano)
        la_cuenta = cita and que and re.search(HERIDA, cita, re.IGNORECASE)
        if la_cuenta and personaje not in muertos | heridos:
            heridos.add(personaje)
            lineas.append(f'{linea} | "{cita}"')
        else:
            descartes.append(linea)
    return lineas, descartes

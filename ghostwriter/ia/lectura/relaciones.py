"""Relaciones entre personajes."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import sintaxis
from ghostwriter.manuscrito import partes

RELACIONES = """Lees fragmentos de una novela y anotas las relaciones entre sus personajes.
Solo las que el texto afirma: parentesco, pareja, amistad, enemistad, trabajo. Coincidir en una
escena o hablar no es una relación. Si no hay ninguna, lista vacía.
- «cita»: unas pocas palabras seguidas, copiadas LETRA POR LETRA, que demuestran la relación.
- «tipo»: cómo se lee entre los dos nombres, en minúscula: «madre de», «hermano de», «jefa de»,
  «enemigo de». Ejemplo: personaje Ana, tipo «madre de», con Luis significa que Ana es la madre.

Personajes: """
LARGO_DE_PARTE = 8000  # letras que la IA lee de una vez


def buscar_relaciones(texto, personajes, modelo, avance=None):
    """(líneas .ghost, lo descartado)."""
    quien = esquemas.uno_de(personajes)
    relacion = esquemas.obj(cita=TXT, personaje=quien, tipo=TXT, con=quien)
    lineas, descartes, trozos = [], [], _en_partes(texto)
    for n, trozo in enumerate(trozos, 1):
        if avance:
            avance(n, len(trozos))
        respuesta = ollama.pedir_o(
            {"relaciones": []},
            RELACIONES + ", ".join(personajes),
            trozo,
            esquemas.obj(relaciones=esquemas.lista(relacion, 12)),
            modelo,
            descartes,
            f"parte {n} de {len(trozos)}",
        )
        for hallada in respuesta["relaciones"]:
            personaje, con = sintaxis.entrecomillar(hallada["personaje"]), sintaxis.entrecomillar(hallada["con"])
            tipo = sintaxis.limpio(hallada["tipo"])
            cita = _respaldo(hallada, tipo, trozo)
            linea = f'relacion {personaje} "{tipo}" {con}'
            if cita:
                lineas.append(f'{linea} | "{cita}"')
            else:
                descartes.append(linea)
    return lineas, descartes


def _en_partes(texto):
    trozos = [""]
    for _, prosa in partes.partir(texto):
        if trozos[-1] and len(trozos[-1]) + len(prosa) > LARGO_DE_PARTE:
            trozos.append("")
        trozos[-1] += prosa + "\n\n"
    return trozos


def _respaldo(relacion, tipo, trozo):
    """La cita, si nombra la relación y su párrafo nombra a los dos. Mejor pocas que falsas."""
    los_dos = relacion["personaje"], relacion["con"]
    if not re.search(r"\s(de|del|con|a)$", tipo) or los_dos[0] == los_dos[1]:
        return None
    for parrafo in re.split(r"\n\s*\n", trozo):
        plano = " ".join(parrafo.split())
        cita = citas.hallada(relacion["cita"], plano)
        if (
            cita
            and citas.raiz(tipo) in cita.lower()
            and all(re.search(rf"\b{re.escape(personaje)}\b", plano) for personaje in los_dos)
        ):
            return cita
    return None

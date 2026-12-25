"""Un aviso sobre lo que dice el texto. Los de la historia (edades, lugares, secretos) los da el núcleo."""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.manuscrito import prosa


class Aviso(NamedTuple):
    clase: str  # cada comprobación tiene las suyas: fuentes/respaldo.py, poemas/metrica.py
    motivo: str
    hechos: list = []
    parte: str | None = None
    frase: str = ""  # la del texto, si el aviso es del texto
    sitio: tuple | None = None  # (línea, desde, hasta) en el texto, como los de las anotaciones
    cosas: tuple = ()  # lo que el autor puede dar por bueno o rellenar, si es de eso


def sitio(md, desde, hasta):
    """El de un trozo del texto: (línea, desde, hasta)."""
    principio = md.rfind("\n", 0, desde) + 1
    return md.count("\n", 0, desde) + 1, desde - principio, hasta - principio


def del_texto(clase, motivo, parte, md, leido, desde, hasta, cosas=()):
    """El Aviso de algo que dice el texto entre esas dos posiciones. `leido`: el texto con las anotaciones en blanco."""
    return Aviso(clase, motivo, [], parte, frase_en(leido, desde), sitio(md, desde, hasta), tuple(cosas))


def frase_en(leido, posicion):
    """La de su renglón: en una carta o en una lista, un renglón no sigue en el de abajo."""
    inicio, fin = leido.rfind("\n", 0, posicion) + 1, leido.find("\n", posicion)
    return en_que_frase(leido[inicio : None if fin < 0 else fin], posicion - inicio)


def en_que_frase(parrafo, posicion):
    """La frase de un párrafo en la que está algo, tal como se lee."""
    limpio, antes = " ".join(parrafo.split()), len(" ".join(parrafo[:posicion].split()))
    pasado = 0
    for frase in prosa.frases(limpio):
        pasado = limpio.find(frase, pasado) + len(frase)
        if antes < pasado:
            return re.sub(r"\s+([.,;:])", r"\1", frase)
    return limpio

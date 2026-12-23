"""Qué escena nueva viene de qué escena vieja cuando el texto cambia por fuera."""

from __future__ import annotations

import re

PARECIDAS = 0.3  # parte de los trozos que comparten dos versiones de la misma escena
MISMO_TITULO = 0.05  # con el mismo título basta con mucho menos


def emparejar(viejas, nuevas):
    """Para cada escena nueva, el índice de la vieja de la que viene, o None si es nueva.
    Escenas: [(título, texto)]. Se empareja por el texto, así que mover o insertar capítulos no descoloca nada."""
    viene_de, libres = [None] * len(nuevas), list(range(len(viejas)))
    for nueva, (_, texto) in enumerate(nuevas):  # primero, las que no han cambiado
        igual = next((vieja for vieja in libres if viejas[vieja][1] == texto), None)
        if igual is not None:
            viene_de[nueva] = igual
            libres.remove(igual)
    trozos_viejos = {vieja: _trozos(viejas[vieja][1]) for vieja in libres}
    candidatas = []
    for nueva, (titulo, texto) in enumerate(nuevas):
        if viene_de[nueva] is not None:
            continue
        trozos = _trozos(texto)
        for vieja in libres:
            parecido = len(trozos & trozos_viejos[vieja]) / (len(trozos | trozos_viejos[vieja]) or 1)
            mismo_titulo = titulo and titulo == viejas[vieja][0]
            if parecido >= (MISMO_TITULO if mismo_titulo else PARECIDAS):
                lejos = abs(vieja - nueva) / len(nuevas)  # a igual parecido, la que está más cerca de su sitio
                candidatas.append((parecido + (0.3 if mismo_titulo else 0) - 0.01 * lejos, vieja, nueva))
    for _, vieja, nueva in sorted(candidatas, reverse=True):
        if vieja in libres and viene_de[nueva] is None:
            viene_de[nueva] = vieja
            libres.remove(vieja)
    return viene_de


def _trozos(texto):
    """Cada tres palabras seguidas del texto."""
    palabras = re.findall(r"\w+", texto.lower())
    return {tuple(palabras[i : i + 3]) for i in range(max(1, len(palabras) - 2))}

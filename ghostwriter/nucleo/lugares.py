"""Dónde está cada uno y cuánto se tarda en llegar."""

from __future__ import annotations

import z3

from ghostwriter.lenguaje import fechas
from ghostwriter.nucleo.modelo import Regla


def distancias(nucleo):
    """{(lugar, lugar): minutos del viaje más corto, o None si no se sabe}. Un sitio dentro de otro está a 0."""
    lugares = nucleo.historia.lugares
    dentro_de = [(lugar, fuera, 0) for lugar, fuera in lugares.items() if fuera]
    minutos = {(a, b): 0 if a == b else None for a in lugares for b in lugares}
    for a, b, tramo in [*nucleo.historia.viajes, *dentro_de]:
        minutos[a, b] = _menor(minutos[a, b], tramo)
        minutos[b, a] = _menor(minutos[b, a], tramo)
    for medio in lugares:  # Floyd-Warshall: ¿se llega antes pasando por aquí?
        for a in lugares:
            for b in lugares:
                ida, vuelta = minutos[a, medio], minutos[medio, b]
                if ida is not None and vuelta is not None:
                    minutos[a, b] = _menor(minutos[a, b], ida + vuelta)
    return minutos


def _menor(uno, otro):
    return otro if uno is None else min(uno, otro)


def dentro(nucleo, lugar, otro):
    """¿Está un lugar en otro, o es el mismo?"""
    while lugar:
        if lugar == otro:
            return True
        lugar = nucleo.historia.lugares[lugar]
    return False


def reglas(nucleo, a, b):
    """Nadie está en dos sitios a la vez, ni llega antes de lo que dura el viaje. `a` y `b`: dos escenas."""
    comunes = [personaje for personaje in dict.fromkeys(a.presentes) if personaje in b.presentes]
    dobles = [] if comunes else _los_que_son_el_mismo(nucleo, a, b)
    if not (comunes or dobles) or not a.lugar or not b.lugar:
        return
    (en_a, dice_a), (en_b, dice_b) = a.lugar, b.lugar
    if dentro(nucleo, en_a, en_b) or dentro(nucleo, en_b, en_a):
        return
    viaje = nucleo.distancia[en_a, en_b] or 0  # viaje no declarado: solo exige no solaparse
    if _ya_separadas(nucleo, a, b, viaje):
        return
    detalle = f"; el viaje dura al menos {fechas.formato_duracion(viaje)}" if viaje else ""
    pruebas = [dice_a, dice_b]
    if comunes:
        motivo = (
            f"{' y '.join(comunes)} {'no puede' if len(comunes) == 1 else 'no pueden'} estar en {en_a} (escena {a.id}) "
            f"y en {en_b} (escena {b.id}){detalle}"
        )
    else:
        uno, otro = dobles[0]
        pruebas = [*nucleo.prueba(uno, otro), *pruebas]
        motivo = (
            f"{uno} está en {en_a} (escena {a.id}) y {otro} en {en_b} (escena {b.id}), y son la misma persona{detalle}"
        )
    en_orden = nucleo.inicio[b.id] >= nucleo.inicio[a.id] + a.dura + viaje
    al_reves = nucleo.inicio[a.id] >= nucleo.inicio[b.id] + b.dura + viaje
    pista = "cambia la hora · cambia quién está presente · intencional lugar"
    yield Regla("lugar", z3.Or(en_orden, al_reves), pruebas, motivo, (b.id, a.id), pista)


def _los_que_son_el_mismo(nucleo, a, b):
    """Uno de cada escena, con distinto nombre, que son la misma persona."""
    if not nucleo.pruebas:
        return []
    return [
        (uno, otro)
        for uno in dict.fromkeys(a.presentes)
        for otro in dict.fromkeys(b.presentes)
        if uno != otro and nucleo.es(uno, otro)
    ]


def _ya_separadas(nucleo, a, b, viaje):
    """¿Bastan las fechas para que dé tiempo? Entonces no hace falta una regla."""
    (antes_a, tarde_a), (antes_b, tarde_b) = nucleo.ventanas[a.id], nucleo.ventanas[b.id]
    return antes_b >= tarde_a + a.dura + viaje or antes_a >= tarde_b + b.dura + viaje

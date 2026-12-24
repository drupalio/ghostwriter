"""La edad de cada personaje en cada escena."""

from __future__ import annotations

from datetime import date

import z3

from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.nucleo.modelo import Regla


def nacimientos(nucleo):
    for personaje, nacio in nucleo.historia.personajes.items():
        if nacio:
            primero, ultimo, hecho = nacio
            dia = nucleo.nace[personaje]
            yield Regla(
                "edad",
                z3.And(dia >= primero.toordinal(), dia <= ultimo.toordinal()),
                [hecho],
                f"Fecha de nacimiento de {personaje}",
            )


def padres_e_hijos(nucleo):
    """(el mayor, el menor, cómo está escrito, hecho)"""
    for a, tipo, b, hecho in nucleo.historia.relaciones:
        if a not in nucleo.nace or b not in nucleo.nace:  # una institución
            continue
        relacion = " ".join(tipo.lower().split())
        if relacion not in ("madre de", "padre de", "hijo de", "hija de"):
            continue
        yield (*((a, b) if relacion in ("madre de", "padre de") else (b, a)), f"{a} no puede ser {relacion} {b}", hecho)


def parentescos(nucleo):
    """Entre padres e hijos hay al menos diez años."""
    for mayor, menor, no_puede, hecho in padres_e_hijos(nucleo):
        yield Regla(
            "edad",
            nucleo.nace[menor] - nucleo.nace[mayor] >= 10 * 365,
            [hecho],
            f"Por sus edades, {no_puede}",
            (hecho.escena,) if hecho.escena else (),
            "corrige las edades o la relación",
        )


def nacio_entre(escena, anios):
    """(después de qué día, hasta qué día) nació quien tiene esos años en una escena con fecha."""
    primero, ultimo = (date.fromordinal(minuto // DIA) for minuto in escena.cuando[:2])
    return fechas.hace_anios(primero, anios + 1).toordinal(), fechas.hace_anios(ultimo, anios).toordinal()


def reglas(nucleo, escena):
    t = nucleo.inicio[escena.id]
    for personaje, anios, hecho in escena.edades:
        b = nucleo.nace[personaje]
        # Sin fecha fija: cota holgada, para no acusar por un año bisiesto.
        partes = [
            t + DIA > (b + 365 * anios + anios // 4 - 2) * DIA,
            t < (b + 365 * (anios + 1) + (anios + 1) // 4 + 2) * DIA,
        ]
        if escena.cuando:
            despues_de, hasta = nacio_entre(escena, anios)
            en_fecha = z3.And(t >= escena.cuando[0], t <= escena.cuando[1])
            partes.append(z3.Implies(en_fecha, z3.And(b <= hasta, b > despues_de)))
        yield Regla(
            "edad",
            z3.And(partes),
            [hecho],
            f"{personaje} no puede tener {anios} años en la escena {escena.id}",
            (escena.id,),
            "corrige la edad · mueve la escena · intencional edad",
        )


def decir_edad(nucleo, p, dias):
    nac = nucleo.extremos(nucleo.nace[p])
    if not nac or not dias or nac[1] - nac[0] > 366 * 5 or nac[0] < 1:
        return "edad desconocida"

    def edad(nacido, dia):
        b, d = date.fromordinal(nacido), date.fromordinal(dia // DIA)
        return d.year - b.year - ((d.month, d.day) < (b.month, b.day))

    lo, hi = edad(nac[1], dias[0]), edad(nac[0], dias[1])
    if hi - lo > 5:
        return "edad desconocida"
    if hi < 0:
        return "aún no ha nacido"
    return f"{lo} años" if lo == hi else f"entre {max(lo, 0)} y {hi} años"

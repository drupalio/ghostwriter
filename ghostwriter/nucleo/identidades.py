"""Personajes con varios nombres que resultan ser la misma persona."""

from __future__ import annotations

import z3

from ghostwriter.lenguaje import sintaxis
from ghostwriter.nucleo import saber
from ghostwriter.nucleo.modelo import Regla

PISTA = "quita una de las dos · corrige quién es quién · intencional identidad"


def unir(nucleo):
    """Dos nombres que al final son la misma persona. Todo lo que hace una lo ha hecho la otra desde el principio,
    aunque el lector no lo sepa hasta la escena que lo cuenta. Devuelve (nombre -> el primero declarado de los
    suyos, ese primero -> los hechos que lo dicen)."""
    personajes, identidades = nucleo.historia.personajes, nucleo.historia.identidades
    uno = {personaje: personaje for personaje in personajes}
    for nombre, otro, _ in identidades:
        grupos = (uno[nombre], uno[otro])
        primero = next(personaje for personaje in personajes if personaje in grupos)
        uno = {personaje: primero if grupo in grupos else grupo for personaje, grupo in uno.items()}
    pruebas = {}
    for nombre, _, hecho in identidades:
        pruebas.setdefault(uno[nombre], []).append(hecho)
    return uno, pruebas


def reglas(nucleo):
    for nombre, otro, hecho in nucleo.historia.identidades:
        no_pueden = f"{sintaxis.con_y([nombre, otro])} no pueden ser la misma persona"
        yield Regla(
            "identidad",
            nucleo.nace[nombre] == nucleo.nace[otro],
            [hecho],
            f"{no_pueden}: no nacieron a la vez",
            (hecho.escena,),
            "corrige las fechas de nacimiento o quién es quién · intencional identidad",
        )
        saben_lo_mismo = [
            saber.sabe_desde(nucleo, nombre, secreto) == saber.sabe_desde(nucleo, otro, secreto)
            for secreto in nucleo.historia.secretos
        ]
        yield Regla(
            "identidad",
            z3.And(saben_lo_mismo or [z3.BoolVal(True)]),
            [hecho],
            f"{no_pueden}: no saben lo mismo",
            (hecho.escena,),
            PISTA,
        )
    for escena in nucleo.historia.escenas.values():
        yield from _juntos(nucleo, escena)


def _juntos(nucleo, escena):
    """La misma persona no puede estar dos veces en una escena. En la que lo descubre se admiten los dos nombres:
    entra uno y sale el otro."""
    presentes = list(dict.fromkeys(escena.presentes))
    for i, nombre in enumerate(presentes):
        for previo in presentes[:i]:
            if not nucleo.es(nombre, previo):
                continue
            pruebas = nucleo.prueba(nombre, previo)
            if escena.id in {hecho.escena for hecho in pruebas}:
                continue
            yield Regla(
                "identidad",
                z3.BoolVal(False),
                [*pruebas, escena.quienes[previo], escena.quienes[nombre]],
                f"{sintaxis.con_y([previo, nombre])} están a la vez en la escena {escena.id}, y son la misma persona",
                (escena.id,),
                PISTA,
            )

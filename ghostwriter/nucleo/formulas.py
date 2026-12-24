"""Unir condiciones que a veces ya se saben (True o False) y a veces dependen de Z3."""

from __future__ import annotations

import z3


def y(*partes):
    if any(parte is False for parte in partes):
        return False
    quedan = [parte for parte in partes if parte is not True]
    return z3.And(quedan) if len(quedan) > 1 else quedan[0] if quedan else True


def o(*partes):
    if any(parte is True for parte in partes):
        return True
    quedan = [parte for parte in partes if parte is not False]
    return z3.Or(quedan) if len(quedan) > 1 else quedan[0] if quedan else False


def no(parte):
    return not parte if isinstance(parte, bool) else z3.Not(parte)

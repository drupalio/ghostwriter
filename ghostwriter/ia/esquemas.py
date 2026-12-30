"""La forma que tiene que tener la respuesta del modelo."""

from __future__ import annotations

TXT = {"type": "string"}


def obj(**campos):
    return {"type": "object", "properties": campos, "required": list(campos)}


def lista(de, tope=None):
    """`tope`: cuántas cosas como mucho. Sin él, a veces el modelo no acaba nunca."""
    return {"type": "array", "items": de, **({} if tope is None else {"maxItems": tope})}


def justas(de, cuantas):
    """Ni una más ni una menos. Un modelo local no sabe contar: pídele veinte, y te da catorce."""
    return {**lista(de, cuantas), "minItems": cuantas}


def o_nada(de):
    return {"anyOf": [de, {"type": "null"}]}


def uno_de(valores):
    return {"type": "string", "enum": list(valores)}

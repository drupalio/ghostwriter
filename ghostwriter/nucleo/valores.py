"""Los datos que no pueden cambiar sin que se cuente."""

from __future__ import annotations

import z3

from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.nucleo.modelo import Regla


def reglas(nucleo):
    """Dos valores distintos de lo mismo piden un cambio contado entre medias."""
    dichos_de = {}  # (de quién o de qué, cuál) -> todo lo que se ha dicho, en el orden en que se escribió
    for dato in nucleo.historia.datos:
        _, quien, cual, _, _ = dato
        dichos_de.setdefault((nucleo.uno.get(quien, quien), llano(cual)), []).append(dato)
    for dichos in dichos_de.values():
        cambios = [dato for dato in dichos if dato[0] == "cambia"]
        for i, nuevo in enumerate(dichos):
            for previo in dichos[:i]:
                if llano(previo[3]) == llano(nuevo[3]) or previo[0] == nuevo[0] == "cambia":
                    continue
                if cambios or previo is dichos[0]:  # sin cambios, basta con chocar con lo primero que se dijo
                    yield _regla(nucleo, previo, nuevo, cambios)


def _regla(nucleo, previo, nuevo, cambios):
    _, antes, _, valor_previo, hecho_previo = previo
    _, quien, cual, valor_nuevo, hecho_nuevo = nuevo
    como = "" if quien == antes else f" como {quien}, y son la misma persona"
    return Regla(
        "dato",
        # No se sabe cuál de los dos va antes en la historia: el último necesita un cambio que lleve hasta él.
        z3.Or([_va_despues(nucleo, previo, nuevo, cambios), _va_despues(nucleo, nuevo, previo, cambios)]),
        [*nucleo.prueba(quien, antes), hecho_previo, hecho_nuevo],
        f"{cual[:1].upper() + cual[1:]} de {antes}: «{valor_previo}» {_sitio(hecho_previo)}, "
        f"pero «{valor_nuevo}» {_sitio(hecho_nuevo)}{como}",
        tuple(hecho.escena for hecho in (hecho_nuevo, hecho_previo) if hecho.escena),
        "corrige uno de los dos · cuenta el cambio · intencional dato",
    )


def _va_despues(nucleo, primero, ultimo, cambios):
    """El último pasa después del primero y, si es un dato, algún cambio entre los dos lo explica."""
    desde, hasta = _cuando(nucleo, primero), _cuando(nucleo, ultimo)
    if ultimo[0] == "cambia":
        return desde <= hasta
    explican = [_cuando(nucleo, cambio) for cambio in cambios if llano(cambio[3]) == llano(ultimo[3])]
    return z3.And(desde <= hasta, z3.Or([z3.And(desde <= momento, momento <= hasta) for momento in explican]))


def _cuando(nucleo, dato):
    """El inicio de su escena; dentro de una escena da igual el orden: un cambio explica lo de antes y lo de después."""
    escena = dato[-1].escena
    return nucleo.inicio[escena] if escena else z3.IntVal(0)


def _sitio(hecho):
    return f"en la escena {hecho.escena}" if hecho.escena else "en su ficha"

"""Quién sabe qué y desde cuándo."""

from __future__ import annotations

import z3

from ghostwriter.nucleo.formulas import y
from ghostwriter.nucleo.modelo import ORDEN, Regla

HABLA = {"soliloquio": "habla para sí de", "aparte": "dice en un aparte"}  # los demás verbos: «habla de»


def sabe_desde(nucleo, personaje, secreto):
    return z3.Int(f"sabe|{personaje}|{secreto}")


def desde_siempre(nucleo):
    for personaje, secreto, hecho in nucleo.historia.sabidos:
        yield Regla(
            "conocimiento",
            sabe_desde(nucleo, personaje, secreto) == 0,
            [hecho],
            f"{personaje} sabe «{nucleo.historia.secretos[secreto]}» desde el principio",
        )


def momento(nucleo, escena, i):
    return nucleo.inicio[escena.id] * ORDEN + i


def reglas(nucleo, escena):
    for i, (verbo, personaje, secreto, oyentes, hecho) in enumerate(escena.saberes, 1):
        sabe, ahora = sabe_desde(nucleo, personaje, secreto), momento(nucleo, escena, i)
        dicho = f"«{nucleo.historia.secretos[secreto]}» en la escena {escena.id}"
        if verbo == "descubre":  # descubrir = enterarse por primera vez
            desde = momento(nucleo, escena, se_lo_cuentan(escena, i, personaje, secreto))
            condicion, motivo = z3.And(sabe >= desde, sabe <= ahora), f"descubre {dicho}, pero ya lo sabía"
        else:
            condicion, motivo = sabe < ahora, f"{HABLA.get(verbo, 'habla de')} {dicho} sin saberlo aún"
        yield _regla(escena, condicion, hecho, f"{personaje} {motivo}")
        for oyente in oyentes:
            a_tiempo = sabe_desde(nucleo, oyente, secreto) <= ahora
            yield _regla(escena, a_tiempo, hecho, f"{oyente} oye {dicho}, pero lo descubre después")


def _regla(escena, condicion, hecho, motivo):
    pista = "mueve la revelación · añade una pista previa · intencional conocimiento"
    return Regla("conocimiento", condicion, [hecho], motivo, (escena.id,), pista)


def se_lo_cuentan(escena, i, personaje, secreto):
    """En qué puesto de la escena se lo cuentan, si es antes del `i`: que se lo cuenten también es descubrirlo."""
    oido = [
        puesto
        for puesto, (_, _, contado, oyentes, _) in enumerate(escena.saberes[:i], 1)
        if contado == secreto and personaje in oyentes
    ]
    return min(oido, default=i)


def fuentes(nucleo):
    """Por cada (persona, secreto), los (momento, hecho) en que alguien se lo cuenta o lo descubre; None si lo sabe
    desde siempre. Lo que no está aquí, no consta que lo sepa."""
    fuentes = {(nucleo.uno[personaje], secreto): None for personaje, secreto, _ in nucleo.historia.sabidos}
    for escena in nucleo.historia.escenas.values():
        for i, (verbo, personaje, secreto, oyentes, hecho) in enumerate(escena.saberes, 1):
            for quien in oyentes + ([personaje] if verbo == "descubre" else []):
                momentos = fuentes.setdefault((nucleo.uno[quien], secreto), [])
                if momentos is not None:
                    momentos.append((momento(nucleo, escena, i), hecho))
    return fuentes


def lo_sabia(nucleo, ident, personaje, secreto, pasa):
    """Las formas en que podía saberlo al acabar la escena; basta con una. `pasa(hecho)`: si se cuenta con esa línea."""
    persona = nucleo.uno[personaje]
    origen = nucleo.fuentes.get((persona, secreto), [])
    if origen is None:
        return [pasa(hecho) for p, s, hecho in nucleo.historia.sabidos if nucleo.uno[p] == persona and s == secreto]
    fin = (nucleo.inicio[ident] + 1) * ORDEN
    return [y(pasa(hecho), cuando < fin) for cuando, hecho in origen]

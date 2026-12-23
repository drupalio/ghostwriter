"""Nadie está en una escena después de morir."""

from __future__ import annotations

import z3

from ghostwriter.nucleo.modelo import Regla


def reglas(nucleo):
    """Nadie está en una escena posterior a su muerte. Los saltos atrás no molestan."""
    muertes = {}
    for verbo, args, _, hecho in nucleo.historia.sucesos:
        if verbo == "muere":
            muertes.setdefault(nucleo.uno[args[0]], []).append((args[0], hecho))
    for persona, hechos in muertes.items():
        m, (p, primero) = z3.Int(f"muere|{persona}"), hechos[0]
        primera = primero.escena
        for q, f in hechos:
            t = nucleo.inicio[f.escena]
            otra = f.escena != primera
            yield Regla(
                "vida",
                z3.And(m == t, t != nucleo.inicio[primera]) if otra else m == t,
                [*nucleo.prueba(p, q), f],
                f"{q} muere en la escena {f.escena}, pero ya muere en la {primera}" + ("" if p == q else f" como {p}"),
                (f.escena,),
                "quita una de las dos muertes · intencional vida",
            )
        donde = {f.escena for _, f in hechos}
        for escena in nucleo.historia.escenas.values():
            q = next((personaje for personaje in escena.presentes if nucleo.es(p, personaje)), None)
            if q and escena.id not in donde:
                yield Regla(
                    "vida",
                    nucleo.inicio[escena.id] <= m,
                    [*nucleo.prueba(p, q), escena.quienes[q]],
                    f"{q} está en la escena {escena.id}, pero "
                    + (f"ya ha muerto en la {primera}" if p == q else f"es {p}, y ya ha muerto en la {primera}"),
                    (escena.id,),
                    "mueve la escena · quita al personaje · intencional vida"
                    if p == q
                    else "si fingió su muerte, quita «muere» y cuéntala con «version» · intencional vida",
                )

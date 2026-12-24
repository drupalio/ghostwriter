"""El grafo narrativo guardado, y qué ha cambiado en cada elemento desde que existe."""

from __future__ import annotations

import json
from datetime import datetime

# Mover una escena de sitio no cambia lo que se sabe de nadie: la posición y la línea no cuentan como cambio.
DE_PASO = ("position", "sources", "history")


def recordar(almacen, historia, modelo, cuando=None):
    """Guarda el grafo de una historia y apunta lo que ha cambiado. Devuelve cuántos elementos."""
    cuando = cuando or datetime.now().isoformat(" ", "seconds")
    ahora = {
        uno["id"]: (clase, _texto({campo: valor for campo, valor in uno.items() if campo not in DE_PASO}))
        for clase, varios in (("node", modelo["nodes"]), ("relation", modelo["relations"]))
        for uno in varios
    }
    with almacen.abrir() as con:
        filas = con.execute("SELECT id, datos FROM elementos WHERE historia = ?", (historia,))
        antes = {fila["id"]: fila["datos"] for fila in filas}
        cambios = [
            (historia, ident, cuando, "changed" if ident in antes else "added", antes.get(ident), datos)
            for ident, (_, datos) in ahora.items()
            if antes.get(ident) != datos
        ]
        cambios += [
            (historia, ident, cuando, "removed", datos, None) for ident, datos in antes.items() if ident not in ahora
        ]
        con.executemany(
            "INSERT INTO cambios (historia, id, cuando, que, antes, despues) VALUES (?, ?, ?, ?, ?, ?)", cambios
        )
        con.executemany(
            "DELETE FROM elementos WHERE historia = ? AND id = ?",
            [(historia, ident) for ident in antes if ident not in ahora],
        )
        con.executemany(
            "INSERT OR REPLACE INTO elementos VALUES (?, ?, ?, ?)",
            [(historia, ident, clase, datos) for ident, (clase, datos) in ahora.items() if antes.get(ident) != datos],
        )
    return len(cambios)


def historial(almacen, historia, ident=None):
    """{elemento: [{when, what, before, after}]}, del cambio más viejo al más nuevo."""
    donde, valores = ("AND id = ?", (historia, ident)) if ident else ("", (historia,))
    salida = {}
    with almacen.abrir() as con:
        for fila in con.execute(f"SELECT * FROM cambios WHERE historia = ? {donde} ORDER BY n", valores):
            salida.setdefault(fila["id"], []).append(
                {
                    "when": fila["cuando"],
                    "what": fila["que"],
                    "before": json.loads(fila["antes"]) if fila["antes"] else None,
                    "after": json.loads(fila["despues"]) if fila["despues"] else None,
                }
            )
    return salida


def _texto(datos):
    return json.dumps(datos, ensure_ascii=False, sort_keys=True)

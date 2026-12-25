"""Lo que el modelo necesita para escribir una parte: qué quiere el autor, sus datos y qué dice esa parte."""

from __future__ import annotations

from ghostwriter.escritor import encargo


def pedido(historia, ghost, escena, estado, palabras):
    datos, orden = historia.escenas[escena], list(historia.escenas)
    decir, clase = historia.genero.decir, historia.genero.configuracion().es
    lineas = [f"{clase[0].upper()}{clase[1:]}: «{historia.titulo}»."]
    if quiere := encargo.comentarios(ghost).get("idea"):
        lineas.append(f"Lo que quiere el autor: {quiere}")
    if historia.tesis:
        lineas.append(f"Lo que defiende: {historia.tesis}")
    if historia.aportado:
        lineas += [
            "",
            "SUS DATOS (lo único que puedes dar por cierto):",
            *(f"- {dato}" for dato, _ in historia.aportado),
        ]
    if len(orden) > 1:
        lineas += ["", decir("Sus escenas:")]
        for n, otra in enumerate(historia.escenas.values(), 1):
            lineas.append(
                f"{n}. {otra.titulo}" + ("   ← " + decir("la escena que escribes ahora") if otra is datos else "")
            )
        lineas += ["", decir(f"La escena {orden.index(escena) + 1}: «{datos.titulo}».")]
    if que_pasa := encargo.bloque(ghost, escena).get("que_pasa"):
        lineas.append(f"Lo que dice: {que_pasa}")
    if estado.get("anterior"):
        anterior = estado["anterior"]
        lineas += ["", decir(f"Así acaba la escena anterior («{anterior['titulo']}»):"), anterior["final"]]
    lineas += ["", decir(f"Escribe la escena entera, de unas {palabras} palabras. Cuando esté dicho todo, para.")]
    return "\n".join(lineas)

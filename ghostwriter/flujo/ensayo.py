"""Qué diría el núcleo si la historia fuera por otro lado."""

from __future__ import annotations

import re

from ghostwriter.flujo import redaccion
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.nucleo.nucleo import Nucleo


class Ensayo:
    """La historia tal como está, para probar cambios sobre ella sin tocarla."""

    def __init__(self, nucleo, texto):
        self.nucleo, self.texto = nucleo, texto
        self.antes = avisos(nucleo)

    def probar(self, camino, quita=(), pone=()):
        """El camino con lo que diría el núcleo: qué escenas habría que cambiar, qué arregla y qué deja abierto.
        `quita`: números de línea. `pone`: [hecho], en la escena del camino. None si lo contrario no se puede ni
        escribir: entonces no es un camino."""
        try:
            ahora = avisos(self._con(camino["escena"], quita, pone))
        except ErrorGhost:
            return None
        camino = {
            **camino,
            "toca": [],
            "aqui": [],
            "arregla": [motivo for motivo in self.antes if motivo not in ahora],
            "lineas": list(quita),
            "pone": list(pone),
        }
        for motivo, escenas in ahora.items():
            if motivo not in self.antes:
                otra = next((ident for ident in escenas if ident != camino["escena"]), None)
                if otra is None:
                    camino["aqui"].append(motivo)
                else:
                    toca(camino, otra, motivo)
        camino["peso"] = 2 * len(camino["toca"]) + len(camino["arregla"])
        return camino

    def _con(self, escena, quita, pone):
        """El núcleo de la historia sin esas líneas y con esos hechos. Las demás líneas no se mueven."""
        lineas = self.texto.rstrip("\n").split("\n")
        for numero in quita:
            lineas[numero - 1] = ""
        for hecho in pone:
            lineas += [f"sigue {redaccion.nombre(escena)}", "  " + hecho]
        return Nucleo(lectura.leer("\n".join(lineas) + "\n"))


def toca(camino, escena, motivo):
    """Apunta que ese camino obliga a cambiar otra escena, y por qué."""
    ya = next((t for t in camino["toca"] if t["escena"] == escena), None)
    if ya is None:
        camino["toca"].append({"escena": escena, "motivos": [motivo]})
    elif motivo not in ya["motivos"]:
        ya["motivos"].append(motivo)


def avisos(nucleo):
    """{motivo: [escenas]} con todo lo que el núcleo encuentra mal o sin explicar; delante, las que nombra el motivo."""
    escenas = nucleo.libro.escenas

    def las_de(motivo, otras):
        nombradas = re.findall(r"\bescena (\w+)", re.sub("«[^»]*»", "", motivo))
        return [ident for ident in dict.fromkeys([*nombradas, *otras]) if ident in escenas]

    salida = {c.regla.motivo: las_de(c.regla.motivo, c.regla.escenas) for c in nucleo.conflictos}
    for motivo, hecho in [*nucleo.sin_explicar, *nucleo.abiertos]:
        salida[motivo] = las_de(motivo, [hecho.escena])
    return salida

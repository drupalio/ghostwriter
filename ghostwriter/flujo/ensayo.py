"""Qué diría el núcleo si la historia fuera por otro lado."""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.flujo import redaccion
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.vocabulario import MARCA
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


class Insertada(NamedTuple):
    """Una historia con una escena más."""

    texto: str
    escena: str  # el id de la nueva
    desde: int  # la primera línea de lo añadido
    cuantas: int
    antes: int  # líneas que tenía la historia

    def original(self, linea):
        """Qué línea era en la historia sin la escena nueva; None si es de lo añadido."""
        if linea is None or linea < self.desde:
            return linea
        era = linea - self.cuantas
        return era if self.desde <= era <= self.antes else None


def con_escena(nucleo, texto, detras, lineas, ident="nueva", titulo="Escena nueva"):
    """El .ghost con una escena más, justo detrás de otra (o al final), en el libro y en el tiempo. Que la siguiente
    pase después es una suposición (podría ser un recuerdo), y así queda marcado."""
    while ident in nucleo.historia.escenas:
        ident += "_"
    renglones, orden = texto.rstrip("\n").split("\n"), list(nucleo.libro.escenas.values())
    lineas = [f"escena {redaccion.nombre(ident)} {redaccion.nombre(titulo)}", *(f"  {una}" for una in lineas)]
    puesto = next((i for i, escena in enumerate(orden) if escena.id == detras), len(orden) - 1)
    if puesto + 1 < len(orden):
        capitulos = [hecho.linea for _, hecho in nucleo.libro.capitulos if hecho]
        corte = orden[puesto + 1].hecho.linea
        while corte - 1 in capitulos or not renglones[corte - 2].strip():
            corte -= 1
    else:
        corte = len(renglones) + 1
    if puesto >= 0 and not any(linea.split()[:1] in (["tras"], ["cuando"]) for linea in lineas):
        lineas.append(f"  tras {redaccion.nombre(orden[puesto].id)}")
        if antes := _la_que_fecha(nucleo, orden, puesto):
            lineas.append(f"  tras {redaccion.nombre(antes)} {MARCA}")
    despues = []
    for sigue in _las_que_siguen(nucleo, orden, puesto):
        despues += [f"sigue {redaccion.nombre(sigue)}", f"  tras {redaccion.nombre(ident)} {MARCA}"]
    todo = [*renglones[: corte - 1], *lineas, "", *renglones[corte - 1 :], *despues]
    return Insertada("\n".join(todo) + "\n", ident, corte, len(lineas) + 1, len(renglones))


def _la_que_fecha(nucleo, orden, puesto):
    """Si la de delante no dice el año, la última con fecha completa que va antes en el libro y en el tiempo: sin ella,
    la escena nueva podría caer en cualquier siglo."""
    if orden[puesto].cuando:
        return None
    ya = nucleo.cronologia[: nucleo.cronologia.index(orden[puesto].id)]
    return next((escena.id for escena in reversed(orden[:puesto]) if escena.cuando and escena.id in ya), None)


def _las_que_siguen(nucleo, orden, puesto):
    """La primera escena, de las que van detrás en el libro, que también pasa después; y la primera con fecha."""
    if puesto < 0:
        return []
    cuando = nucleo.cronologia.index(orden[puesto].id)
    luego = [escena for escena in orden[puesto + 1 :] if nucleo.cronologia.index(escena.id) > cuando]
    con_fecha = [escena for escena in luego if escena.cuando]
    return list(dict.fromkeys(escena.id for escena in [*luego[:1], *con_fecha[:1]]))

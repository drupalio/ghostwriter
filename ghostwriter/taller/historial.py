"""Guarda un cambio de varios archivos a la vez, y lo deshace."""

from __future__ import annotations

import json

from ghostwriter import disco
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga.formato import EXTENSION

MAXIMO = 200  # cambios que se pueden deshacer por historia


class Historial:
    """Guarda un cambio de varios archivos a la vez, y lo deshace."""

    def __init__(self, carpeta):
        self.carpeta = carpeta
        self.antes_de_guardar = []  # funciones que reciben el nombre de la historia
        self.despues_de_guardar = []

    def previos(self, nombre):
        return sorted(self.carpeta.datos_de(nombre).glob("*.json"))

    def guardar(self, nombre, cambios):
        """`cambios`: [(ruta, texto de antes, texto de después)]."""
        cambios = [
            (ruta.relative_to(self.carpeta.raiz).as_posix(), antes, despues)
            for ruta, antes, despues in cambios
            if ruta and antes != despues
        ]
        if not cambios:
            return
        previos = self.previos(nombre)
        for avisar in self.antes_de_guardar:
            avisar(nombre)
        destino = self.carpeta.datos_de(nombre)
        destino.mkdir(parents=True, exist_ok=True)
        n = int(previos[-1].stem) + 1 if previos else 1
        disco.escribir(destino / f"{n:08}.json", json.dumps(cambios, ensure_ascii=False))
        for ruta, _, despues in cambios:
            disco.escribir(self.carpeta.raiz / ruta, despues)
        for viejo in previos[: -MAXIMO + 1]:
            viejo.unlink()
        self.ha_cambiado(nombre)

    def ha_cambiado(self, nombre):
        """Avisa a quien quiera saber que una historia ha cambiado en el disco."""
        for avisar in self.despues_de_guardar:
            avisar(nombre)

    def deshacer(self, nombre):
        previos = self.previos(nombre)
        if not previos:
            return
        cambios = json.loads(previos[-1].read_text(encoding="utf-8"))
        validas = set(self.carpeta.listar(".ghost") + self.carpeta.listar(".md") + self.carpeta.listar(EXTENSION))
        for ruta, _, despues in cambios:
            if ruta not in validas or (self.carpeta.raiz / ruta).read_text(encoding="utf-8") != despues:
                raise ErrorGhost("el archivo se ha cambiado fuera de Ghostwriter; no puedo deshacer")
        for ruta, antes, _ in cambios:
            disco.escribir(self.carpeta.raiz / ruta, antes)
        previos[-1].unlink()

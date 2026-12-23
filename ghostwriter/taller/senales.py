"""Las señales de la saga: apunta qué libro ha cambiado y a cuáles les afecta, hasta que el escritor lo mira."""

from __future__ import annotations

import json
from datetime import datetime

from ghostwriter import disco
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.senales import senales
from ghostwriter.taller import buzon
from ghostwriter.taller.buzon import Buzon


class Senales:
    """El estado de las señales de cada saga vive en un archivo aparte, su cajón."""

    def __init__(self, carpeta, sagas):
        self.carpeta, self.sagas = carpeta, sagas
        self.emitidas = {}  # libro -> señales que han provocado sus cambios y aún no se le han contado al escritor

    def cajon(self, saga):
        datos = self.carpeta.datos_de(saga)
        return datos.with_name(datos.name + ".senales.json")

    def leer(self, saga):
        """{mundo: estado}"""
        try:
            todo = json.loads(self.cajon(saga).read_text(encoding="utf-8"))
            return todo if isinstance(todo, dict) else {}
        except (OSError, ValueError):
            return {}

    def escribir(self, saga, todo):
        cajon = self.cajon(saga)
        cajon.parent.mkdir(parents=True, exist_ok=True)
        disco.escribir(cajon, json.dumps(todo, ensure_ascii=False))

    def pulso(self, saga, mundo):
        """(la SagaUnida, el estado de sus señales) con lo de ahora: compara con la última vez y apunta qué libros han
        cambiado y a cuáles les afecta. Vale para cualquier cambio: el editor, Word, deshacer o un archivo tocado fuera."""
        x, todo = self.sagas.unida(saga, mundo), self.leer(saga)
        antes, hora = todo.get(mundo), datetime.now().isoformat(timespec="minutes")
        try:
            ahora, nuevas = senales.pulso(antes, x.huellas, x.choques, x.leen, hora)
        except (KeyError, TypeError, AttributeError):  # un estado de otra versión o estropeado: se empieza de cero
            ahora, nuevas = senales.pulso(None, x.huellas, x.choques, x.leen, None)
        if ahora != antes:
            self.escribir(saga, {**todo, mundo: ahora})
        for senal in nuevas:
            clave = senal["clave"] if senal["tipo"] == "choque" else senal["para"]
            for libro in senal["por"]:
                self.emitidas.setdefault(libro, []).append(buzon.id_senal(saga, mundo, senal["tipo"], clave))
        return x, ahora

    def avisar_a_los_demas(self, nombre):
        """Después (y antes, para tener con qué comparar) de cambiar un libro. Nunca impide guardar."""
        if nombre.endswith(EXTENSION):
            return
        for saga, _, mundo, _ in self.sagas.de_libro(nombre):
            try:
                self.pulso(saga, mundo)
            except (ErrorGhost, OSError):  # la saga no se puede leer ahora; se comparará cuando se pueda
                pass

    def de_libro(self, nombre, contar=True):
        """Las señales de un libro: `recibidas` (otro libro ha cambiado algo que este usa, o choca con él), `provocadas`
        (lo que ha cambiado este y afecta a otros) y `nuevas`: las provocadas que aún no se le han contado al escritor
        (con `contar`, dejan de ser nuevas)."""
        recibidas, provocadas = [], []
        for saga, numero, mundo, titulo in self.sagas.de_libro(nombre):
            try:
                x, estado = self.pulso(saga, mundo)
            except (ErrorGhost, OSError):
                continue
            suyo = Buzon(saga, titulo, x, estado, numero)
            recibidas += suyo.recibidas()
            provocadas += suyo.provocadas()
        activas = {senal["id"] for senal in provocadas}
        nuevas = [ident for ident in dict.fromkeys(self.emitidas.get(nombre, [])) if ident in activas]
        if contar:
            self.emitidas.pop(nombre, None)
        return {"recibidas": recibidas, "provocadas": provocadas, "nuevas": nuevas}

    def dar_por_visto(self, d):
        """El escritor ya ha mirado lo que cambió en otro libro (o en todos, sin «id»)."""
        nombre = d["archivo"]
        self.carpeta.ruta(nombre)
        for senal in self.de_libro(nombre, False)["recibidas"]:
            if senal["tipo"] == "cambio" and d.get("id") in (None, senal["id"]):
                todo = self.leer(senal["saga"])
                for libro in senal["por"]:
                    senales.dar_por_visto(todo[senal["mundo"]], nombre, libro)
                self.escribir(senal["saga"], todo)
        return self.de_libro(nombre)

"""Lo que hace la IA mientras se sigue escribiendo: una tarea cada vez, en su propio hilo.

La app pregunta cómo va mirando el diccionario `actual`: estado («leyendo», «listo» o «error»), hecho y total."""

from __future__ import annotations

import threading

from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje.modelo import ErrorGhost


class Tareas:
    def __init__(self):
        self.actual = None  # la tarea en marcha, o la última

    @property
    def leyendo(self):
        return bool(self.actual and self.actual["estado"] == "leyendo")

    def exigir_libre(self, con_ia=True):
        """Falla si ya hay una tarea o, con `con_ia`, si no está la IA local."""
        if self.leyendo:
            raise ErrorGhost("ya hay una lectura en marcha")
        if con_ia:
            ollama.comprobar_ia(MODELO)

    def empezar(self, trabajo, total=0, **datos):
        """Hace `trabajo(avance)` por su cuenta y apunta en la tarea lo que devuelva. `avance(i, total)`: va por la
        parte i, contando desde 1. `datos`: lo que la app necesita para decir de qué tarea se trata."""
        tarea = self.actual = {"estado": "leyendo", "hecho": 0, "total": total, **datos}

        def hacer():
            try:
                resultado = trabajo(lambda i, total: tarea.update(hecho=i - 1, total=total))
                tarea.update(**resultado, estado="listo")
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                tarea.update(estado="error", error=str(e))

        threading.Thread(target=hacer, daemon=True).start()
        return tarea

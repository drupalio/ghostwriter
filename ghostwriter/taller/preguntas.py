"""Las preguntas al asistente."""

from __future__ import annotations

import threading

from ghostwriter.ia.asistente import menciones
from ghostwriter.ia.asistente.asistente import Asistente, Parada
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga.formato import EXTENSION


class Preguntas:
    """Las preguntas al asistente."""

    def __init__(self, taller):
        self.taller = taller
        self.actual = None  # la última pregunta y cómo va

    @property
    def pensando(self):
        return bool(self.actual and self.actual["estado"] == "pensando")

    def preguntar(self, d):
        """Empieza a contestar una pregunta sobre una historia o una saga. Va por su cuenta: mientras, se sigue
        escribiendo. La respuesta se recoge en /api/respuesta."""
        if self.pensando:
            raise ErrorGhost("ya hay una pregunta en marcha")
        archivo = d["archivo"]
        self.taller.carpeta.ruta(archivo, EXTENSION if str(archivo).endswith(EXTENSION) else ".ghost")
        texto = str(d.get("pregunta") or "").strip()
        if not texto:
            raise ErrorGhost("escribe una pregunta")
        self.taller.tareas.exigir_libre()
        p = self.actual = {
            "id": (self.actual or {}).get("id", 0) + 1,
            "estado": "pensando",
            "archivo": archivo,
            "pasos": [],
        }

        def contestar():
            try:
                a = Asistente(
                    self.taller,
                    archivo,
                    mundo=d.get("mundo") or None,
                    avisa=p["pasos"].append,
                    sigue=lambda: p["estado"] == "pensando",
                    pensar=bool(d.get("pensar")),
                )
                r = a.preguntar(texto, d.get("antes") or [])
                p.update(
                    respuesta=r["texto"],
                    trozos=menciones.trozos(a.novela, r["texto"]),
                    dudas=r["dudas"],
                    estado="listo",
                )
            except Parada:
                pass
            except Exception as e:  # el hilo no tiene a nadie más a quien avisar
                p.update(error=str(e), estado="error")

        threading.Thread(target=contestar, daemon=True).start()
        return p

    def parar(self, d):
        if self.pensando and self.actual["id"] == d.get("id"):
            self.actual["estado"] = "parada"
        return self.actual or {}

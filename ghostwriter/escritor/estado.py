"""Por dónde va la escritura de una historia. Vive en el disco: se puede cerrar la app y seguir otro día."""

from __future__ import annotations

import json
import threading
from contextlib import contextmanager

from ghostwriter import disco

# Cuándo se para la IA a que el autor lea.
PARADAS = ("parte", "capitulo", "duda")
PENSANDO, ESPERA, PARADA, ERROR = "pensando", "espera", "parada", "error"
ULTIMOS = 60  # apuntes del diario que se guardan

NUEVO = {
    "como": None,  # PENSANDO, ESPERA (a que el autor decida), PARADA (por el autor), ERROR o None: nada empezado
    "error": None,
    "ahora": None,  # la escena que se está escribiendo
    "ajustes": {"parar": "parte"},  # y las palabras o versos de cada parte, si el autor los ha elegido
    "idea": None,  # {"texto", "escenas", "peticiones"}
    "material": None,  # lo que se ha leído para planear: las frases de los documentos de un ensayo
    "plan": None,  # {"plan", "problemas"}: el que espera la aprobación
    "por_aprobar": {},  # escena -> {"titulo", "texto", "anterior", "sobre"}, con sus anotaciones; `sobre`: el que cambia
    "discusion": None,  # lo que se le puede responder al texto: {"huella", "objeciones", "tesis"}
    "no_hace_falta": [],  # las objeciones a las que el autor no quiere contestar
    "diario": [],  # lo que va haciendo la IA
    "veces": 0,  # cuántas veces se ha pedido otra versión de algo: cada una sale distinta
}


class Estado:
    def __init__(self, carpeta):
        self.ruta = carpeta / "estado.json"
        self._cerrojo = threading.RLock()  # lo cambian la IA, en su hilo, y lo que pide la app

    def leer(self):
        with self._cerrojo:
            try:
                return {**NUEVO, **json.loads(self.ruta.read_text(encoding="utf-8"))}
            except (OSError, ValueError):
                return json.loads(json.dumps(NUEVO))

    @contextmanager
    def cambiar(self):
        """with estado.cambiar() as e: e["como"] = … Si falla a medias, no se guarda."""
        with self._cerrojo:
            datos = self.leer()
            yield datos
            datos["diario"] = datos["diario"][-ULTIMOS:]
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            disco.escribir(self.ruta, json.dumps(datos, ensure_ascii=False, indent=1))

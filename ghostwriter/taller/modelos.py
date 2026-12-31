"""La IA de este equipo: si está Ollama, qué modelos hay y descargar los que faltan, sin pasar por la Terminal."""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
from pathlib import Path
from typing import NamedTuple

from ghostwriter import sistema
from ghostwriter.ia import ollama
from ghostwriter.lenguaje.modelo import ErrorGhost

GB = 10**9
SITIO_DE_SOBRA = 2  # GB que tienen que quedar libres después de bajarlo


class Modelo(NamedTuple):
    nombre: str
    para: str
    ocupa: float  # GB
    memoria: int  # GB que pide, para no ir a tirones


# Los que usa Ghostwriter. No se descarga ningún otro.
MODELOS = {
    ollama.MODELO: Modelo("Qwen 3", "Hace falta siempre: lee tu texto, lo revisa y te propone cosas.", 5.2, 8),
    "gemma4:12b-it-qat": Modelo("Gemma 4", "Escribe bastante mejor, y comprueba lo que marca el otro.", 7.2, 16),
}


class Modelos:
    def __init__(self):
        self.descarga = None  # la que está en marcha: {modelo, bajado, total} y, si acaba mal, error

    @property
    def bajando(self):
        return self.descarga is not None and "error" not in self.descarga

    def ver(self):
        """{ollama: «listo», «cerrado» o «falta», memoria, modelos: [{modelo, nombre, para, ocupa, esta, cabe}], descarga}"""
        try:
            hay, estado = ollama.instalados(), "listo"
        except ollama.FaltaIA:
            hay, estado = set(), "cerrado" if donde_esta_ollama() else "falta"
        memoria = sistema.memoria()
        return {
            "ollama": estado,
            "memoria": round(memoria) if memoria else None,
            "modelos": [
                {
                    "modelo": modelo,
                    "nombre": es.nombre,
                    "para": es.para,
                    "ocupa": es.ocupa,
                    "esta": modelo in hay,
                    "cabe": not memoria or round(memoria) >= es.memoria,
                    "pide": es.memoria,
                }
                for modelo, es in MODELOS.items()
            ],
            "descarga": self.descarga,
        }

    def descargar(self, pide):
        modelo = pide["modelo"]
        if modelo not in MODELOS:
            raise ErrorGhost(f"Ghostwriter no usa el modelo {modelo}")
        if self.bajando:
            raise ErrorGhost("ya se está descargando un modelo")
        ollama.instalados()  # que se sepa ya si Ollama está cerrado
        es, libre = MODELOS[modelo], shutil.disk_usage(Path.home()).free / GB
        if libre < es.ocupa + SITIO_DE_SOBRA:
            raise ErrorGhost(f"{es.nombre} ocupa {es.ocupa:.0f} GB y en el disco quedan {libre:.0f}: haz sitio antes")
        self.descarga = {"modelo": modelo, "bajado": 0, "total": round(es.ocupa * GB)}
        threading.Thread(target=self._bajar, args=(modelo, self.descarga), daemon=True).start()
        return self.ver()

    def _bajar(self, modelo, descarga):
        # Ollama va diciendo los trozos según llega a ellos: hasta entonces, el total es lo que se sabe que ocupa
        avance = lambda bajado, total: descarga.update(bajado=bajado, total=max(total, descarga["total"]))
        try:
            if ollama.descargar(modelo, avance, lambda: self.descarga is descarga):
                self.descarga = None
        except ErrorGhost as fallo:
            descarga["error"] = str(fallo)

    def parar(self, _pide=None):
        """Lo bajado se queda: al volver a pulsar, sigue por donde iba."""
        self.descarga = None
        return self.ver()

    @staticmethod
    def abrir_ollama(_pide=None):
        programa = donde_esta_ollama()
        if not programa:
            raise ErrorGhost("Ollama no está instalado: se descarga de ollama.com")
        if sistema.MAC or sistema.WINDOWS:
            sistema.abrir(programa)
        else:
            subprocess.Popen([programa, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True}


def donde_esta_ollama():
    """La app de Ollama en un Mac o en Windows, y el programa en Linux. None si no está donde la deja su instalador."""
    if sistema.MAC:
        sitios = [Path("/Applications/Ollama.app"), Path.home() / "Applications" / "Ollama.app"]
    elif sistema.WINDOWS:
        sitios = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama app.exe"]
    else:
        return shutil.which("ollama")
    return next((str(sitio) for sitio in sitios if sitio.exists()), None)

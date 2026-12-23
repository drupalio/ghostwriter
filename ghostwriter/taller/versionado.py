"""Las versiones, los borradores y la copia, desde la app."""

from __future__ import annotations

import subprocess
import sys

from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.versiones import nombres, recuperacion, repositorio
from ghostwriter.versiones.lugares import lugares
from ghostwriter.versiones.repositorio import PRINCIPAL, ErrorVersiones


class Versionado:
    """Las versiones, los borradores y la copia, desde la app."""

    def __init__(self, carpeta, historial, biblioteca, word, versiones):
        self.carpeta, self.historial, self.biblioteca = carpeta, historial, biblioteca
        self.word, self.versiones = word, versiones

    def tras_guardar(self, nombre):
        """Tras cada cambio, una versión automática si toca, y su copia en segundo plano. Nunca impide guardar."""
        if nombre.endswith(EXTENSION):  # las versiones van por libro
            return
        try:
            if self.versiones.automatica(nombre):
                self.versiones.copias.copiar_luego(nombre)
        except (ErrorVersiones, OSError):
            pass

    def _tras_cambiar_archivos(self, nombre):
        """Versiones o borradores han reescrito los archivos: Deshacer empieza de cero (lo de antes quedó guardado
        como versión) y se olvida lo leído."""
        for previo in self.historial.previos(nombre):
            previo.unlink()
        self.biblioteca.memoria = (None, None)
        self.word.leidos = {}

    def resumen(self, nombre):
        try:
            rama = self.versiones.borrador_actual(nombre)
            return {
                "borrador": None if rama == PRINCIPAL else nombres.titulo_rama(rama),
                "aviso": self.versiones.copias.aviso(nombre),
            }
        except (ErrorVersiones, OSError, ValueError):
            return {"borrador": None, "aviso": None}

    def lista(self, nombre):
        self.carpeta.ruta(nombre)
        return {**self.versiones.estado(nombre), "copia": self.versiones.copias.estado(nombre)}

    def comparar(self, nombre, viejo, nuevo="ahora"):
        self.carpeta.ruta(nombre)
        return self.versiones.comparar(nombre, viejo, nuevo or "ahora")

    def guardar(self, pide):
        self.carpeta.ruta(pide["archivo"])
        self.versiones.guardar_version(pide["archivo"], pide.get("titulo"))
        self.versiones.copias.copiar_luego(pide["archivo"])
        return self.lista(pide["archivo"])

    def volver(self, pide):
        self.carpeta.ruta(pide["archivo"])
        self.versiones.volver(pide["archivo"], pide["version"])
        self._tras_cambiar_archivos(pide["archivo"])
        self.versiones.copias.copiar_luego(pide["archivo"])
        return self.lista(pide["archivo"])

    def borrador(self, pide):
        nombre, accion = pide["archivo"], pide["accion"]
        self.carpeta.ruta(nombre)
        if accion == "crear":
            self.versiones.crear_borrador(nombre, pide.get("titulo"))
        elif accion == "cambiar":
            self.versiones.cambiar_borrador(nombre, pide["id"])
            self._tras_cambiar_archivos(nombre)
        elif accion == "quedarse":
            self.versiones.quedarse(nombre)
        elif accion == "borrar":
            self.versiones.borrar_borrador(nombre, pide["id"])
        else:
            raise ErrorGhost("acción desconocida")
        self.versiones.copias.copiar_luego(nombre)
        return self.lista(nombre)

    def elegir_copia(self, pide):
        """Elige dónde copiar y copia ya, en segundo plano (subir a internet puede tardar)."""
        self.carpeta.ruta(pide["archivo"])
        self.versiones.copias.configurar(carpeta=pide.get("carpeta"), remoto=pide.get("remoto"))
        self.versiones.copias.copiar_luego(pide["archivo"])
        return self.lista(pide["archivo"])

    def copiar(self, pide):
        self.carpeta.ruta(pide["archivo"])
        if (
            not self.versiones.copias.copiar_luego(pide["archivo"])
            and pide["archivo"] not in self.versiones.copias.copiando
        ):
            raise ErrorGhost("aún no has elegido dónde copiar")
        return self.lista(pide["archivo"])

    def recuperables(self, pide):
        """Las historias de una copia; sin origen, solo los sitios probables (para un equipo nuevo, sin historias)."""
        if not str(pide.get("origen") or "").strip():
            return {"historias": None, "lugares": lugares()}
        return {
            "historias": recuperacion.recuperables(self.versiones.almacen, pide.get("origen")),
            "lugares": lugares(),
        }

    def recuperar(self, pide):
        nombre = pide["historia"]
        recuperacion.recuperar(self.versiones.almacen, pide.get("origen"), nombre)
        return nombre

    @staticmethod
    def instalar_git(_d=None):
        """Abre el instalador de Apple de las herramientas de desarrollo, que traen git."""
        if sys.platform != "darwin":
            raise ErrorGhost("instala git con el gestor de paquetes de tu sistema y vuelve a abrir Ghostwriter")
        subprocess.Popen(["xcode-select", "--install"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        repositorio.olvidar_git()  # que se vuelva a mirar cuando acabe la instalación
        return {"ok": True}

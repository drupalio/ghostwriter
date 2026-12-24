"""Dónde está cada historia y dónde se guardan sus versiones."""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path

from ghostwriter.versiones import nombres, repositorio
from ghostwriter.versiones.repositorio import ErrorVersiones, Git

PRIVADA = ".ghostwriter/"  # lo que Ghostwriter guarda para sí
IMAGENES = "imagenes/"
AUTOMATICA = "Ghostwriter: automatica"  # la marca, en el mensaje, de las versiones que nadie pidió


class Almacen:
    """Los archivos de las historias de una carpeta y el repositorio de git de cada una."""

    def __init__(self, carpeta, reloj=time.time):
        self.carpeta, self.reloj = Path(carpeta).resolve(), reloj
        self.cerrojo = threading.RLock()  # una cosa cada vez: la copia trabaja en segundo plano
        self._repositorios = {}

    # repositorios

    def carpeta_git(self, nombre):
        return self.carpeta / PRIVADA / "versiones" / (nombres.codificar(nombre) + ".git")

    def git(self, nombre):
        """El repositorio de la historia; si no lo tiene, lo crea."""
        git = self.git_si_hay(nombre)
        if git is None:
            git = self._repositorios[nombre] = Git(self.carpeta_git(nombre))
            git.crear()
        return git

    def git_si_hay(self, nombre):
        if repositorio.sin_git():
            raise ErrorVersiones(repositorio.sin_git())
        git = self._repositorios.setdefault(nombre, Git(self.carpeta_git(nombre)))
        return git if git.existe() else None

    def guardar_ahora(self, git, nombre, mensaje, automatica=False, aunque_no_cambie=False):
        """Una versión con los archivos como están. None si no hay cambios."""
        if automatica:
            mensaje += f"\n\n{AUTOMATICA}"
        return git.guardar(self.foto(nombre), mensaje, aunque_no_cambie=aunque_no_cambie)

    def hay_cambios(self, git, nombre):
        """Si lo que hay ahora no es lo que guarda la última versión."""
        ultima = git.ultima()
        return not ultima or not git.guarda_esto(ultima, self.foto(nombre))

    # archivos

    def dentro(self, ruta):
        """La ruta relativa (con /) si `ruta` está dentro de la carpeta; si no, None."""
        try:
            return Path(ruta).resolve().relative_to(self.carpeta).as_posix()
        except ValueError:
            return None

    def es_de_la_carpeta(self, ruta):
        """Que una versión de fuera no pueda escribir donde no debe."""
        return self.dentro(self.carpeta / ruta) == ruta and not ruta.startswith(PRIVADA)

    def archivos(self, nombre):
        """Lo que forma la historia: el .ghost, su texto, el Word del que sale, las imágenes que usa y las fuentes que
        cita."""
        ruta = self.carpeta / nombre
        if not ruta.is_file():
            raise ErrorVersiones(f"no encuentro {nombre}")
        suyos, ghost = [nombre], ruta.read_text(encoding="utf-8")
        m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"(?:\s+desde\s+"([^"]+)")?', ghost)
        for enlace in filter(None, m.groups() if m else ()):
            suyos.append(self.dentro(ruta.parent / enlace))
        suyos = self._los_que_hay(suyos)
        if len(suyos) > 1 and suyos[1].endswith(".md"):
            texto = (self.carpeta / suyos[1]).read_text(encoding="utf-8")
            imagenes = re.findall(r"!\[[^\]]*\]\(\s*<?(imagenes/[^)\s>]+)", texto)
            suyos = self._los_que_hay([*suyos, *(IMAGENES + Path(imagen).name for imagen in imagenes)])
        fuentes = re.findall(r'(?m)^\s*fuente\s+\S+\s+"([^"]+)"', ghost) if "genero " in ghost[:200] else []
        return self._los_que_hay([*suyos, *(self.dentro(ruta.parent / fuente) for fuente in fuentes)])

    def _los_que_hay(self, rutas):
        return [ruta for ruta in dict.fromkeys(filter(None, rutas)) if (self.carpeta / ruta).is_file()]

    def foto(self, nombre):
        """{ruta: bytes} de la historia, ahora mismo."""
        return {ruta: (self.carpeta / ruta).read_bytes() for ruta in self.archivos(nombre)}

    def escribir(self, contenido):
        """Pone en la carpeta los archivos de una versión y dice cuáles ha tocado. Las imágenes son de todas las
        historias: solo se escriben si faltan."""
        escritos = []
        for ruta, datos in contenido.items():
            if not self.es_de_la_carpeta(ruta):
                raise ErrorVersiones(f"la versión trae una ruta que no es de la carpeta: {ruta}")
            destino = (self.carpeta / ruta).resolve()
            if ruta.startswith(IMAGENES) and destino.exists():
                continue
            if destino.is_file() and destino.read_bytes() == datos:
                continue
            poner(destino, datos)
            escritos.append(ruta)
        return escritos


def poner(destino, datos):
    """Escribe el archivo de una vez: si algo falla a medias, queda el que había."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    provisional = destino.with_name(f".{destino.name}.tmp")
    provisional.write_bytes(datos)
    provisional.replace(destino)

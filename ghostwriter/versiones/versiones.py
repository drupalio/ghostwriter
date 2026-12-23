"""Versiones y borradores de cada historia."""

from __future__ import annotations

import re
import time

from ghostwriter.versiones import comparacion, nombres, repositorio
from ghostwriter.versiones.almacen import AUTOMATICA, Almacen
from ghostwriter.versiones.copias import Copias
from ghostwriter.versiones.repositorio import PRINCIPAL, RAMAS, ErrorVersiones

CADA = 30 * 60  # una versión automática, como mucho, cada media hora de trabajo
AHORA = "ahora"  # lo que hay en la carpeta, aún sin guardar como versión


class Versiones:
    """Versiones y borradores de las historias de una carpeta. Cada historia tiene su propio repositorio de git: una
    versión es un commit y un borrador, una rama."""

    def __init__(self, carpeta, reloj=time.time):
        self.almacen = Almacen(carpeta, reloj)
        self.copias = Copias(self.almacen)
        self._cerrojo = self.almacen.cerrojo

    # mirar

    def lista(self, nombre, rama=None):
        """Las versiones del borrador, de la más nueva a la más vieja; las automáticas que repiten lo mismo que
        la siguiente no salen."""
        git = self.almacen.git_si_hay(nombre)
        if not git or not git.ultima(rama):
            return []
        registros = git(
            "log", "--first-parent", "-z", "--format=%H%x1f%ct%x1f%T%x1f%B", RAMAS + (rama or git.rama())
        ).decode("utf-8")
        versiones = [_version(registro) for registro in registros.split("\0") if registro.strip()]
        siguientes = [None, *versiones]
        return [
            version
            for version, siguiente in zip(versiones, siguientes)
            if not (version["automatica"] and siguiente and siguiente["arbol"] == version["arbol"])
        ]

    def estado(self, nombre):
        motivo = repositorio.sin_git()
        if motivo:
            return {"git": motivo, "versiones": [], "borradores": [], "borrador": PRINCIPAL, "cambios": False}
        with self._cerrojo:
            git = self.almacen.git_si_hay(nombre)
            rama = git.rama() if git else PRINCIPAL
            otras = sorted(set(git.ramas() if git else []) | {rama})
            otras.sort(key=lambda otra: otra != PRINCIPAL)  # el principal, delante
            return {
                "git": None,
                "versiones": self.lista(nombre),
                "borradores": [{"id": otra, "titulo": nombres.titulo_rama(otra)} for otra in otras],
                "borrador": rama,
                "titulo_borrador": nombres.titulo_rama(rama),
                "cambios": not git or self.almacen.hay_cambios(git, nombre),
            }

    def borrador_actual(self, nombre):
        """El borrador en el que estás, leído sin llamar a git (va en cada respuesta de la app)."""
        apunta = f"ref: {RAMAS}"
        try:
            cabeza = (self.almacen.carpeta_git(nombre) / "HEAD").read_text(encoding="utf-8").strip()
        except OSError:
            return PRINCIPAL
        return cabeza[len(apunta) :] if cabeza.startswith(apunta) else PRINCIPAL

    def contenido(self, nombre, version):
        """{ruta: bytes} de una versión, o de lo que hay ahora («ahora»)."""
        if version == AHORA:
            return self.almacen.foto(nombre)
        with self._cerrojo:
            git = self.almacen.git_si_hay(nombre)
            if not git or not re.fullmatch(r"[0-9a-f]{40,64}", version or ""):
                raise ErrorVersiones("no encuentro esa versión")
            return git.contenido(version)

    def comparar(self, nombre, vieja, nueva=AHORA):
        return comparacion.comparar_contenidos(self.contenido(nombre, vieja), self.contenido(nombre, nueva), nombre)

    # guardar y volver

    def guardar_version(self, nombre, titulo):
        titulo = " ".join(str(titulo or "").split())
        if not titulo:
            raise ErrorVersiones("la versión necesita un nombre")
        if len(titulo) > 80:
            raise ErrorVersiones("el nombre de la versión es demasiado largo (80 letras como mucho)")
        with self._cerrojo:
            return self.almacen.guardar_ahora(self.almacen.git(nombre), nombre, titulo, aunque_no_cambie=True)

    def automatica(self, nombre):
        """Tras guardar: una versión automática si la última tiene más de media hora. Devuelve cuál, o None."""
        if repositorio.sin_git():
            return None
        with self._cerrojo:
            git = self.almacen.git(nombre)
            ultima = git.ultima()
            if ultima and self.almacen.reloj() - git.momento(ultima) < CADA:
                return None
            return self.almacen.guardar_ahora(git, nombre, "Automática", automatica=True)

    def volver(self, nombre, version):
        """Pone los archivos como estaban en esa versión. Antes guarda lo de ahora como versión."""
        with self._cerrojo:
            git, vieja = self.almacen.git(nombre), self.contenido(nombre, version)
            titulo, ahora = git.titulo(version), self.almacen.foto(nombre)
            if all(ahora.get(ruta) == datos for ruta, datos in vieja.items()):
                raise ErrorVersiones("lo que tienes ahora ya es igual que esa versión")
            self.almacen.guardar_ahora(git, nombre, f"Antes de volver a «{titulo}»", automatica=True)
            escritos = self.almacen.escribir(vieja)
            self.almacen.guardar_ahora(git, nombre, f"Vuelta a «{titulo}»", aunque_no_cambie=True)
            return escritos

    # borradores

    def crear_borrador(self, nombre, titulo):
        rama = nombres.nombre_rama(titulo)
        titulo = nombres.titulo_rama(rama)
        with self._cerrojo:
            git = self.almacen.git(nombre)
            if git.ultima(rama):
                raise ErrorVersiones(f"ya hay un borrador «{titulo}»")
            self.almacen.guardar_ahora(git, nombre, f"Antes de abrir el borrador «{titulo}»", automatica=True)
            git.abrir_rama(rama, git.ultima())
            git.pasar_a(rama)
            return rama

    def cambiar_borrador(self, nombre, rama):
        with self._cerrojo:
            git = self.almacen.git(nombre)
            if rama == git.rama():
                return []
            ultima = _ultima(git, rama)
            self.almacen.guardar_ahora(git, nombre, f"Antes de pasar a «{nombres.titulo_rama(rama)}»", automatica=True)
            escritos = self.almacen.escribir(git.contenido(ultima))
            git.pasar_a(rama)
            return escritos

    def quedarse(self, nombre):
        """El borrador en el que estás pasa a ser el principal; el principal de antes queda en su historia."""
        with self._cerrojo:
            git = self.almacen.git(nombre)
            rama = git.rama()
            if rama == PRINCIPAL:
                raise ErrorVersiones("ya estás en el principal")
            self.almacen.guardar_ahora(git, nombre, "Antes de quedarse con este borrador", automatica=True)
            ultima, mensaje = git.ultima(rama), f"Se queda el borrador «{nombres.titulo_rama(rama)}»"
            git.guardar(git.contenido(ultima), mensaje, PRINCIPAL, aunque_no_cambie=True, viene_de=[ultima])
            git.pasar_a(PRINCIPAL)
            git.borrar_rama(rama, ultima)
            return rama

    def borrar_borrador(self, nombre, rama):
        with self._cerrojo:
            git = self.almacen.git(nombre)
            if rama == PRINCIPAL:
                raise ErrorVersiones("el principal no se puede borrar")
            if rama == git.rama():
                raise ErrorVersiones("estás en ese borrador: pasa antes a otro")
            git.borrar_rama(rama, _ultima(git, rama))


def _ultima(git, rama):
    ultima = git.ultima(rama)
    if not ultima:
        raise ErrorVersiones("no encuentro ese borrador")
    return ultima


def _version(registro):
    """Una línea del registro de git, como la enseña la app."""
    ident, segundos, arbol, mensaje = registro.split("\x1f", 3)
    titulo = mensaje.replace(AUTOMATICA, "").strip().splitlines()[0] if mensaje.strip() else ""
    return {
        "id": ident,
        "titulo": titulo or "Versión",
        "cuando": nombres.hora(int(segundos)),
        "ts": int(segundos),
        "automatica": AUTOMATICA in mensaje,
        "arbol": arbol,
    }

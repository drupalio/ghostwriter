"""Git por debajo: solo este módulo lo llama."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from functools import cached_property
from pathlib import Path

from ghostwriter import sistema

CERO = "0" * 40  # lo que git entiende por «esta rama aún no existe»
RAMAS = "refs/heads/"
PRINCIPAL = "principal"


class ErrorVersiones(ValueError):
    """Un error que se puede contar a quien escribe."""


GIT = None


def git_exe():
    """La ruta de git, o None. GHOSTWRITER_GIT la cambia (para las pruebas)."""
    return os.environ.get("GHOSTWRITER_GIT") or shutil.which("git") or _git_de_windows()


def _git_de_windows():
    """Donde lo deja su instalador: un programa que ya estaba abierto no se entera de que se acaba de instalar."""
    git = Path(os.environ.get("ProgramFiles", "")) / "Git" / "cmd" / "git.exe"
    return str(git) if sistema.WINDOWS and git.is_file() else None


def olvidar_git():
    """Que se vuelva a mirar si hay git (por si se acaba de instalar)."""
    global GIT
    GIT = None


def sin_git():
    """None si git funciona; si no, por qué no (en palabras para quien escribe)."""
    global GIT
    if GIT is not None and GIT[0] == git_exe():
        return GIT[1]
    exe, motivo = git_exe(), None
    if not exe:
        motivo = "Para guardar versiones hace falta git, y no está en este equipo."
    elif sys.platform == "darwin" and exe == "/usr/bin/git":
        # /usr/bin/git es un atajo de macOS: sin las herramientas de desarrollo abre un instalador en vez de funcionar
        r = subprocess.run(["xcode-select", "-p"], capture_output=True, text=True)
        if r.returncode != 0 or not Path(r.stdout.strip()).is_dir():
            motivo = "Para guardar versiones hace falta git, que viene con las herramientas de desarrollo de Apple."
    if motivo is None:
        try:
            subprocess.run([exe, "--version"], capture_output=True, timeout=20, check=True, **sistema.SIN_VENTANA)
        except (OSError, subprocess.SubprocessError):
            motivo = "Para guardar versiones hace falta git, y el de este equipo no responde."
    GIT = (exe, motivo)
    return motivo


class Git:
    """El repositorio de una historia: desnudo, sin hooks, firmas, paginador ni preguntas por la terminal.
    `git("orden", ...)` llama a git; el resto de métodos dicen en palabras lo que hace falta aquí."""

    def __init__(self, carpeta):
        self.carpeta = Path(carpeta)

    def __call__(self, *args, entrada=None, indice=None, red=False, tiempo=60):
        entorno = {nombre: valor for nombre, valor in os.environ.items() if not nombre.startswith("GIT_")}
        entorno.update(
            GIT_DIR=str(self.carpeta),
            GIT_TERMINAL_PROMPT="0",
            LC_ALL="C",
            GIT_AUTHOR_NAME="Ghostwriter",
            GIT_AUTHOR_EMAIL="ghostwriter@localhost",
            GIT_COMMITTER_NAME="Ghostwriter",
            GIT_COMMITTER_EMAIL="ghostwriter@localhost",
        )
        if indice:
            entorno["GIT_INDEX_FILE"] = str(indice)
        if red:  # que falle enseguida en vez de quedarse esperando una contraseña
            entorno["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes -o ConnectTimeout=20"
        ajustes = ["core.hooksPath=/dev/null", "commit.gpgsign=false", "core.quotePath=false", "gc.auto=0"]
        orden = [git_exe(), *(parte for ajuste in ajustes for parte in ("-c", ajuste)), *args]
        try:
            hecho = subprocess.run(
                orden, input=entrada, capture_output=True, env=entorno, timeout=tiempo, **sistema.SIN_VENTANA
            )
        except subprocess.TimeoutExpired:
            raise ErrorVersiones("git tarda demasiado en responder") from None
        if hecho.returncode != 0:
            motivo = (hecho.stderr or hecho.stdout).decode("utf-8", "replace").strip()
            raise ErrorVersiones(motivo or f"git {args[0]} falló")
        return hecho.stdout

    def texto(self, *args, **opciones):
        return self(*args, **opciones).decode("utf-8").strip()

    # crear y ramas

    def existe(self):
        return (self.carpeta / "HEAD").is_file()

    def crear(self):
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self("init", "--bare", "-q")
        self.pasar_a(PRINCIPAL)

    def rama(self):
        """En cuál estás."""
        return self.texto("symbolic-ref", "--short", "HEAD")

    def ramas(self):
        return self.texto("for-each-ref", "--format=%(refname:short)", RAMAS).splitlines()

    def pasar_a(self, rama):
        self("symbolic-ref", "HEAD", RAMAS + rama)

    def abrir_rama(self, rama, version):
        self("update-ref", RAMAS + rama, version, CERO)

    def borrar_rama(self, rama, version):
        """Solo si sigue en esa versión."""
        self("update-ref", "-d", RAMAS + rama, version)

    # leer

    def ultima(self, rama=None):
        """La última versión de la rama (la actual si no se dice). None si está vacía o no es un nombre de rama."""
        rama = self.rama() if rama is None else str(rama)
        if not rama or rama.startswith("-"):
            return None
        try:
            self("check-ref-format", RAMAS + rama)  # nada de «principal~1» ni «HEAD^»: solo nombres de borrador
            return self.texto("rev-parse", "--verify", "-q", f"{RAMAS}{rama}^{{commit}}")
        except ErrorVersiones:
            return None

    def titulo(self, version):
        return self.texto("log", "-1", "--format=%s", version)

    def momento(self, version):
        """Cuándo se guardó, en segundos."""
        return int(self.texto("log", "-1", "--format=%ct", version))

    def arbol(self, version):
        """{ruta: huella} de una versión."""
        huellas = {}
        for linea in self("ls-tree", "-r", "-z", version).split(b"\0"):
            if linea:
                info, ruta = linea.split(b"\t", 1)
                huellas[ruta.decode("utf-8")] = info.split()[2].decode()
        return huellas

    def contenido(self, version):
        """{ruta: bytes} de una versión."""
        return {ruta: self("cat-file", "blob", huella) for ruta, huella in self.arbol(version).items()}

    def guarda_esto(self, version, foto):
        """¿La versión tiene justo esos archivos, tal como están?"""
        arbol = self.arbol(version)
        return set(foto) == set(arbol) and all(self._huella(datos) == arbol[ruta] for ruta, datos in foto.items())

    def _huella(self, datos):
        """La que git daría a esos datos, sin llamarlo."""
        return hashlib.new(self._algoritmo, b"blob %d\0" % len(datos) + datos).hexdigest()

    @cached_property
    def _algoritmo(self):
        try:
            return self.texto("rev-parse", "--show-object-format")
        except ErrorVersiones:  # un git anterior a 2.29 solo conoce sha1
            return "sha1"

    # escribir

    def guardar(self, foto, mensaje, rama=None, aunque_no_cambie=False, viene_de=()):
        """Una versión nueva en la rama (la actual si no se dice) con los archivos de `foto`: {ruta: bytes}. Devuelve
        cuál, o None si no hay cambios."""
        rama = rama or self.rama()
        anterior = self.ultima(rama)
        arbol = self._escribir_arbol(foto)
        if anterior and not aunque_no_cambie and self.texto("rev-parse", f"{anterior}^{{tree}}") == arbol:
            return None
        padres = [parte for padre in [anterior, *viene_de] if padre for parte in ("-p", padre)]
        nueva = self.texto("commit-tree", arbol, "-F", "-", *padres, entrada=mensaje.encode("utf-8"))
        self("update-ref", RAMAS + rama, nueva, anterior or CERO)
        return nueva

    def _escribir_arbol(self, foto):
        indice = self.carpeta / "ghostwriter-indice"
        indice.unlink(missing_ok=True)
        try:
            lineas = ""
            for ruta, datos in sorted(foto.items()):
                lineas += f"100644 {self.texto('hash-object', '-w', '--stdin', entrada=datos)}\t{ruta}\n"
            self("update-index", "--index-info", entrada=(lineas or "\n").encode("utf-8"), indice=indice)
            return self.texto("write-tree", indice=indice)
        finally:
            indice.unlink(missing_ok=True)

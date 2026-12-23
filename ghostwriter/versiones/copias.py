"""La copia de las versiones fuera del equipo."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from ghostwriter.versiones import almacen as almacenes
from ghostwriter.versiones import nombres, repositorio
from ghostwriter.versiones.lugares import lugares
from ghostwriter.versiones.repositorio import ErrorVersiones

AVISO_DIAS = 3  # sin copia desde hace más días, la app avisa
CARPETA_COPIA = "Ghostwriter"  # dentro de la carpeta de copia elegida
BUNDLE = ".versiones.bundle"
# Lo que dice git cuando no puede subir la copia -> cómo contarlo.
FALLOS = [
    (
        ("rejected", "non-fast-forward", "fetch first"),
        "el repositorio tiene versiones que no están aquí (¿de otro equipo?)",
    ),
    (
        ("could not read username", "authentication", "permission denied", "403"),
        "el repositorio no me deja entrar: comprueba que tienes acceso desde este equipo",
    ),
    (("not found", "does not appear to be a git repository"), "no encuentro ese repositorio"),
    (("could not resolve host", "timed out", "unable to access"), "no hay conexión con el repositorio"),
]
LEEME = """Copia de seguridad de Ghostwriter
=================================

- textos/: la última versión de cada historia (.ghost y su texto .md). Se abren con cualquier editor de texto.
- *.versiones.bundle: todas las versiones y borradores de cada historia.

Para recuperar una historia en otro equipo: en Ghostwriter, Archivo → Recuperar una copia, y elige esta carpeta.

Sin Ghostwriter, con git:  git clone <historia>.versiones.bundle <carpeta>
"""


class Copias:
    """Copia las versiones de cada historia a una carpeta, a un repositorio o a los dos."""

    def __init__(self, almacen):
        self.almacen = almacen
        self.copiando = set()

    # dónde se copia

    @property
    def _ruta_config(self):
        return self.almacen.carpeta / almacenes.PRIVADA / "copia.json"

    def config(self):
        """{carpeta, remoto, ultima: {historia: {cuando, ts, error}}}."""
        try:
            config = json.loads(self._ruta_config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            config = {}
        return {
            "carpeta": config.get("carpeta"),
            "remoto": config.get("remoto"),
            "ultima": config.get("ultima") or {},
        }

    def guardar_config(self, config):
        almacenes.poner(self._ruta_config, json.dumps(config, ensure_ascii=False, indent=1).encode("utf-8"))

    def configurar(self, carpeta=None, remoto=None):
        """Elige dónde se copian las versiones: una carpeta (fuera de la de las historias) y/o un repositorio. Vacío
        lo quita; None lo deja como está."""
        with self.almacen.cerrojo:
            config = self.config()
            if carpeta is not None:
                config["carpeta"] = self._carpeta_valida(str(carpeta).strip())
            if remoto is not None:
                config["remoto"] = _remoto_valido(str(remoto).strip())
            self.guardar_config(config)
            return config

    def _carpeta_valida(self, carpeta):
        if not carpeta:
            return None
        ruta, historias = Path(os.path.expanduser(carpeta)).resolve(), self.almacen.carpeta
        if not ruta.is_dir():
            raise ErrorVersiones(f"no encuentro la carpeta {carpeta}")
        if any(historias in (sitio, *sitio.parents) for sitio in (ruta, (ruta / CARPETA_COPIA).resolve())):
            raise ErrorVersiones("elige una carpeta fuera de la de tus historias")
        if not os.access(ruta, os.W_OK):
            raise ErrorVersiones(f"no puedo escribir en {carpeta}")
        return str(ruta)

    # copiar

    def copiar(self, nombre):
        """Copia todas las versiones y borradores de la historia a los destinos elegidos. La copia en sí va sin el
        cerrojo: git admite leer mientras se guarda otra versión, y así subir a internet no hace esperar al guardar."""
        with self.almacen.cerrojo:
            config = self.config()
            if not config["carpeta"] and not config["remoto"]:
                raise ErrorVersiones("aún no has elegido dónde copiar")
            git = self.almacen.git(nombre)
            if self.almacen.hay_cambios(git, nombre):
                self.almacen.guardar_ahora(git, nombre, "Automática", automatica=True)
        errores = []
        if config["carpeta"]:
            try:
                _a_carpeta(git, nombre, Path(config["carpeta"]))
            except (OSError, ErrorVersiones) as e:
                errores.append(f"en la carpeta: {e}")
        if config["remoto"]:
            try:
                ramas = f"{repositorio.RAMAS}*:{repositorio.RAMAS}{nombres.codificar(nombre)}/*"
                git("push", "--prune", "-q", config["remoto"], ramas, red=True, tiempo=120)
            except ErrorVersiones as e:
                errores.append(f"en el repositorio: {_explicar(str(e))}")
        hecha = self._apuntar(nombre, "; ".join(errores))
        if errores:
            raise ErrorVersiones("No se pudo copiar " + "; ".join(errores))
        return hecha

    def _apuntar(self, nombre, error):
        """Cuándo se hizo la última copia. Si ha fallado, se queda la fecha de la anterior."""
        with self.almacen.cerrojo:
            config, ahora = self.config(), self.almacen.reloj()
            cuando = config["ultima"].get(nombre, {}) if error else {"cuando": nombres.hora(ahora), "ts": int(ahora)}
            config["ultima"][nombre] = {
                "cuando": cuando.get("cuando"),
                "ts": cuando.get("ts"),
                "error": error or None,
            }
            self.guardar_config(config)
            return config["ultima"][nombre]

    def copiar_luego(self, nombre):
        """Copia en segundo plano, si hay dónde; nunca hace esperar a quien escribe."""
        config = self.config()
        sin_destino = not config["carpeta"] and not config["remoto"]
        if sin_destino or nombre in self.copiando or repositorio.sin_git():
            return False
        self.copiando.add(nombre)

        def trabajar():
            try:
                self.copiar(nombre)
            except (OSError, ErrorVersiones):
                pass  # queda anotado en copia.json y la app lo avisa
            finally:
                self.copiando.discard(nombre)

        threading.Thread(target=trabajar, daemon=True).start()
        return True

    # cómo va

    def aviso(self, nombre):
        """None si la copia va bien; si no, {"nivel", "texto"} para la cabecera de la app."""
        if repositorio.sin_git():
            return None
        config = self.config()
        ultima = config["ultima"].get(nombre) or {}
        if not config["carpeta"] and not config["remoto"]:
            return {"nivel": "sin", "texto": "Sin copia: tus versiones solo están en este equipo"}
        if ultima.get("error"):
            return {"nivel": "error", "texto": f"La última copia falló: {ultima['error']}"}
        if not ultima.get("ts"):
            return {"nivel": "sin", "texto": "Aún no se ha hecho ninguna copia de esta historia"}
        dias = (self.almacen.reloj() - ultima["ts"]) / 86400
        if dias > AVISO_DIAS and self._hay_algo_nuevo(nombre, ultima["ts"]):
            return {"nivel": "vieja", "texto": f"La última copia es de hace {int(dias)} días"}
        return None

    def _hay_algo_nuevo(self, nombre, desde):
        git = self.almacen.git_si_hay(nombre)
        ultima = git.ultima() if git else None
        return bool(ultima) and git.momento(ultima) > desde

    def estado(self, nombre):
        config = self.config()
        ultima = config["ultima"].get(nombre) or {}
        return {
            "carpeta": config["carpeta"],
            "remoto": config["remoto"],
            "cuando": ultima.get("cuando"),
            "error": ultima.get("error"),
            "copiando": nombre in self.copiando,
            "aviso": self.aviso(nombre),
            "lugares": lugares(),
        }


def _a_carpeta(git, nombre, destino):
    if not destino.is_dir():
        raise ErrorVersiones(f"no encuentro {destino} (¿está conectado el disco?)")
    base, codigo = destino / CARPETA_COPIA, nombres.codificar(nombre)
    base.mkdir(exist_ok=True)
    provisional = base / f".{codigo}.bundle.tmp"
    provisional.unlink(missing_ok=True)
    git("bundle", "create", "-q", str(provisional), "--branches", tiempo=300)
    provisional.replace(base / (codigo + BUNDLE))
    for ruta, datos in git.contenido(git.ultima()).items():
        almacenes.poner(base / "textos" / ruta, datos)
    (base / "LEEME.txt").write_text(LEEME, encoding="utf-8")


def _remoto_valido(remoto):
    if remoto.startswith("-") or any(letra.isspace() for letra in remoto):
        raise ErrorVersiones("esa dirección de repositorio no es válida")
    return remoto or None


def _explicar(error):
    for pistas, motivo in FALLOS:
        if any(pista in error.lower() for pista in pistas):
            return motivo
    return error.splitlines()[-1] if error else "error desconocido"

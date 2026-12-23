"""Traer historias de una copia: una carpeta con sus .versiones.bundle o un repositorio."""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from ghostwriter.versiones import nombres, repositorio
from ghostwriter.versiones.almacen import IMAGENES
from ghostwriter.versiones.copias import BUNDLE, CARPETA_COPIA
from ghostwriter.versiones.repositorio import PRINCIPAL, RAMAS, ErrorVersiones, Git


def recuperables(almacen, origen):
    """[{historia, existe}]: las historias que hay en una copia, y si ya las tienes."""
    origen = str(origen or "").strip()
    if not origen:
        raise ErrorVersiones("di de dónde recuperar")
    if repositorio.sin_git():
        raise ErrorVersiones(repositorio.sin_git())
    carpeta = Path(os.path.expanduser(origen))
    if not carpeta.is_dir() and (origen.startswith(("/", "~", ".")) or ":" not in origen):
        raise ErrorVersiones(f"no encuentro la carpeta {origen} (¿está conectado el disco?)")
    codigos = _de_carpeta(carpeta) if _es_carpeta_de_copia(carpeta) else _de_repositorio(origen)
    historias = map(nombres.decodificar, sorted(codigos))
    return [{"historia": historia, "existe": (almacen.carpeta / historia).exists()} for historia in historias]


def recuperar(almacen, origen, nombre):
    """Trae una historia de una copia, con todas sus versiones y borradores. No pisa nada que ya exista."""
    origen = str(origen or "").strip()
    if (almacen.carpeta / nombre).exists():
        raise ErrorVersiones(f"ya tienes {nombre}: cámbiale el nombre o muévela antes de recuperar la copia")
    if almacen.dentro(almacen.carpeta / nombre) != nombre or not nombre.endswith(".ghost"):
        raise ErrorVersiones("ese nombre de historia no es válido")
    with almacen.cerrojo:
        if almacen.git_si_hay(nombre):
            raise ErrorVersiones(f"ya hay versiones de {nombre} en este equipo")
        git = almacen.git(nombre)
        try:
            _traer(git, origen, nombres.codificar(nombre))
            contenido = git.contenido(git.ultima())
            _exigir_que_quepa(almacen, contenido, nombre)
            return almacen.escribir(contenido)
        except Exception:
            shutil.rmtree(git.carpeta, ignore_errors=True)
            raise


def _es_carpeta_de_copia(carpeta):
    """Una carpeta normal, y no un repositorio de git (desnudo o no)."""
    desnudo = (carpeta / "HEAD").is_file() and (carpeta / "objects").is_dir()
    return carpeta.is_dir() and not desnudo and not (carpeta / ".git").exists()


def _sitios(carpeta):
    """Vale elegir la carpeta de la copia o la que la contiene."""
    return [carpeta / CARPETA_COPIA, carpeta]


def _de_carpeta(carpeta):
    return {bundle.name[: -len(BUNDLE)] for sitio in _sitios(carpeta) for bundle in sitio.glob("*" + BUNDLE)}


def _de_repositorio(origen):
    if origen.startswith("-") or any(letra.isspace() for letra in origen):
        raise ErrorVersiones("esa dirección no es válida")
    with tempfile.TemporaryDirectory() as provisional:
        git = Git(provisional)
        git("init", "--bare", "-q")
        ramas = git.texto("ls-remote", "--heads", origen, red=True, tiempo=60).splitlines()
    completas = [rama.split("\t")[1][len(RAMAS) :] for rama in ramas]  # historia/borrador
    return {rama.split("/")[0] for rama in completas if "/" in rama}


def _traer(git, origen, codigo):
    """Todas las ramas de la historia, y te deja en la principal."""
    carpeta = Path(os.path.expanduser(origen))
    bundles = [sitio / (codigo + BUNDLE) for sitio in _sitios(carpeta)] if _es_carpeta_de_copia(carpeta) else []
    bundle = next(filter(Path.is_file, bundles), None)
    if bundle:
        git("fetch", "-q", str(bundle), f"{RAMAS}*:{RAMAS}*", tiempo=300)
    else:
        git("fetch", "-q", origen, f"{RAMAS}{codigo}/*:{RAMAS}*", red=True, tiempo=300)
    if not git.ultima(PRINCIPAL):
        ramas = git.ramas()
        if not ramas:
            raise ErrorVersiones("la copia no tiene versiones de esa historia")
        git.pasar_a(ramas[0])


def _exigir_que_quepa(almacen, contenido, nombre):
    for ruta in contenido:
        if not almacen.es_de_la_carpeta(ruta):
            raise ErrorVersiones(f"la copia trae una ruta que no es de la carpeta: {ruta}")
        if (almacen.carpeta / ruta).exists() and not ruta.startswith(IMAGENES):
            raise ErrorVersiones(f"ya tienes {ruta}: cámbiale el nombre o muévelo antes de recuperar la copia")
    if nombre not in contenido:
        raise ErrorVersiones("la copia no tiene el .ghost de esa historia")

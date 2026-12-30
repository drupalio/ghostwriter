"""La carpeta de las historias: qué archivos hay y cuáles se pueden tocar."""

from __future__ import annotations

import base64
import os
import re
from pathlib import Path

from ghostwriter import disco
from ghostwriter.disco import OMITIR
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga.formato import EXTENSION

IMAGENES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


class Carpeta:
    """La carpeta de las historias: qué archivos hay y cuáles se pueden tocar."""

    def __init__(self, raiz):
        self.raiz = Path(raiz).resolve()

    def listar(self, final):
        """Los archivos con ese final, recorriendo la carpeta una sola vez. Se salta lo que no es de Ghostwriter:
        OMITIR, los proyectos de GHOST Novel Engine (sus escenas y documentos .md no son manuscritos) y sus
        paquetes .ghost, que son ZIP."""
        out = []
        for raiz, carpetas, nombres in os.walk(self.raiz):
            raiz = Path(raiz)
            if raiz != self.raiz and "manifest.json" in nombres and disco.es_proyecto_ghost(raiz / "manifest.json"):
                carpetas[:] = []
                continue
            carpetas[:] = [c for c in carpetas if c not in OMITIR]
            for n in nombres:
                if n.endswith(final) and not (final == ".ghost" and lectura.es_paquete_ghost(raiz / n)):
                    out.append((raiz / n).relative_to(self.raiz).as_posix())  # con «/» también en Windows
        return sorted(out)

    def ruta(self, nombre, final=".ghost"):
        if final == ".ghost" and str(nombre).endswith(EXTENSION):
            raise ErrorGhost(f"{nombre} es una saga: eso se hace en cada uno de sus libros")
        if nombre not in self.listar(final):  # solo lo que hay en la carpeta
            candidato = (self.raiz / nombre).resolve()
            if (
                final == ".ghost"
                and self.raiz.resolve() in candidato.parents
                and candidato.is_file()
                and lectura.es_paquete_ghost(candidato)
            ):
                raise ErrorGhost(
                    f"{nombre} es un paquete de GHOST Novel Engine (un archivo ZIP), no una historia de Ghostwriter"
                )
            raise ErrorGhost(f"no encuentro {nombre}")
        return self.raiz / nombre

    def manuscrito_de(self, ruta, ghost):
        """El manuscrito (con anotaciones) que nombra este .ghost, o None."""
        m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"', ghost)
        if not m:
            return None
        md = (ruta.parent / m[1]).resolve()
        if not md.is_relative_to(self.raiz) or not md.is_file():
            return None
        return md

    def datos_de(self, nombre):
        return self.raiz / ".ghostwriter" / nombre.replace("/", "__")

    def guardar_imagen(self, d):
        """Guarda una imagen en la carpeta «imagenes» de las historias y devuelve su ruta para el Markdown."""
        nombre = Path(d.get("nombre") or "imagen.png").name
        base, ext = Path(nombre).stem, Path(nombre).suffix.lower()
        if ext not in IMAGENES:
            raise ErrorGhost("solo imágenes PNG, JPG, GIF o WebP")
        datos = base64.b64decode(d["datos"])
        if len(datos) > 15_000_000:
            raise ErrorGhost("la imagen pesa más de 15 MB")
        base = re.sub(r"[^\w-]+", "-", base, flags=re.UNICODE).strip("-")[:60] or "imagen"
        carpeta = self.raiz / "imagenes"
        carpeta.mkdir(exist_ok=True)
        destino, n = carpeta / f"{base}{ext}", 1
        while destino.exists() and destino.read_bytes() != datos:
            n += 1
            destino = carpeta / f"{base}-{n}{ext}"
        destino.write_bytes(datos)
        return {"ruta": f"imagenes/{destino.name}"}

    def leer_imagen(self, nombre):
        ruta = self.raiz / "imagenes" / Path(nombre).name
        if ruta.suffix.lower() not in IMAGENES or not ruta.is_file():
            return None
        return ruta.read_bytes(), IMAGENES[ruta.suffix.lower()]

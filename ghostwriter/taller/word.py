"""Las historias que se escriben en Word: su manuscrito sigue al documento."""

from __future__ import annotations

import subprocess

from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import importar, partes
from ghostwriter.taller import organizador


class Word:
    """Las historias que se escriben en Word: su manuscrito sigue al documento."""

    def __init__(self, carpeta, historial, turno):
        self.carpeta, self.historial, self.turno = carpeta, historial, turno
        self.leidos = {}  # ruta del .docx -> (firma, manuscrito que sale de él)

    # Cada cambio se guarda en .ghostwriter/ para poder deshacerlo otro día.
    def _desde_word(self, docx):
        """El manuscrito que sale del Word, leído de nuevo solo si el archivo ha cambiado."""
        firma = (docx.stat().st_mtime_ns, docx.stat().st_size)
        if self.leidos.get(docx, (None,))[0] != firma:
            titulo, capitulos = importar.desde_word(docx)
            if not capitulos:
                raise ValueError(f"{docx.name} no tiene texto")
            self.leidos[docx] = (firma, partes.a_manuscrito(titulo, capitulos))
        return self.leidos[docx][1]

    def seguir(self, nombre):
        """Si el Word ha cambiado, actualiza el manuscrito y lleva cada escena del .ghost con su texto."""
        ruta = self.carpeta.ruta(nombre)
        texto = ruta.read_text(encoding="utf-8")
        try:
            historia = lectura.leer(texto)
        except ErrorGhost:
            return None
        if not historia.origen:
            return None
        docx = (ruta.parent / historia.origen).resolve()
        md = (ruta.parent / historia.manuscrito[0]).resolve()
        if not docx.is_relative_to(self.carpeta.raiz) or not docx.is_file():
            return f"No encuentro {historia.origen}. Lo que ves es la última versión que leí."
        if not md.is_relative_to(self.carpeta.raiz) or md.suffix != ".md":
            return "El manuscrito de esta historia tiene que ser un .md dentro de la carpeta."
        try:
            nueva = self._desde_word(docx)
        except ValueError as e:
            return f"{e}. Lo que ves es la última versión que leí."
        with self.turno:
            prosa = md.read_text(encoding="utf-8") if md.is_file() else ""
            texto = ruta.read_text(encoding="utf-8")
            if prosa == nueva:
                return None
            lineas, cambios = organizador.rehacer(texto.splitlines(), prosa, nueva)
            nuevo = "\n".join(lineas) + "\n"
            lectura.leer(nuevo)
            self.historial.guardar(nombre, [(ruta, texto, nuevo), (md, prosa, nueva)])
        partes = [f"{t} {', '.join(v)}" for t, v in cambios.items() if v and t != "hechos"]
        if not partes:
            return None
        quitados = (
            f" Con las escenas quitadas se fueron {cambios['hechos']} hechos (Deshacer no los recupera: vuelve a escribirlas en Word)."
            if cambios["hechos"]
            else ""
        )
        return (
            f"Actualizado desde {historia.origen}: "
            + "; ".join(partes)
            + "."
            + quitados
            + " Si una cita ya no está, sale en Avisos. Las escenas cambiadas se pueden releer con IA."
        )

    def abrir(self, d):
        """Abre el Word de la historia con la aplicación del equipo."""
        ruta = self.carpeta.ruta(d["archivo"])
        historia = lectura.leer(ruta.read_text(encoding="utf-8"))
        docx = (ruta.parent / (historia.origen or "")).resolve()
        if not historia.origen or not docx.is_relative_to(self.carpeta.raiz) or not docx.is_file():
            raise ErrorGhost("esta historia no sale de un Word")
        subprocess.run(["open", str(docx)], check=False)
        return {}

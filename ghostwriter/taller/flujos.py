"""El diagrama de las escenas y los caminos posibles."""

from __future__ import annotations

import re
import textwrap

from ghostwriter.flujo import caminos, diagrama, enlaces
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.taller import edicion


class Flujos:
    """El diagrama de las escenas y los caminos posibles."""

    def __init__(self, carpeta, historial, biblioteca, sagas, grafos, versiones, ideas, historias):
        self.carpeta, self.historial, self.biblioteca, self.sagas = carpeta, historial, biblioteca, sagas
        self.grafos, self.versiones, self.ideas, self.historias = grafos, versiones, ideas, historias
        self.memoria = (None, {})  # (historia y texto, {escena: caminos posibles})

    def ver(self, nombre):
        """Las escenas y lo que las une, con las ideas que ya haya dado la IA. Los caminos se piden escena a escena."""
        texto, _, md = self.biblioteca.todo(self.carpeta.ruta(nombre))
        nucleo = self.biblioteca.nucleo(texto)
        prosa = dict(partes.partir(anotaciones.limpiar(md))) if md and nucleo.libro.manuscrito else {}
        ids = enlaces.lectura(nucleo)
        return {
            **diagrama.flujo(nucleo, self.sagas.resueltos(nombre, texto, nucleo)),
            "orden": ids,
            "ia": caminos.de_ia(self.ideas.de_historia(nombre, nucleo.cronologia, prosa), ids),
        }

    def caminos(self, nombre, escena):
        texto = self.biblioteca.todo(self.carpeta.ruta(nombre))[0]
        if self.memoria[0] != (nombre, texto):
            self.memoria = ((nombre, texto), {})
        hechos = self.memoria[1]
        if escena not in hechos:
            nucleo = self.biblioteca.nucleo(texto)
            sintaxis.conocido(escena, nucleo.libro.escenas, "escena")
            hechos[escena] = caminos.caminos(nucleo, texto, escena, self.grafos.de_historia(nombre))
        return hechos[escena]

    def seguir(self, d):
        """Sigue un camino: «probar» lo escribe en un borrador aparte; «apuntar» lo deja como pendiente en su escena."""
        nombre, escena = d["archivo"], d["escena"]
        ruta = self.carpeta.ruta(nombre)
        c = next((c for c in self.caminos(nombre, escena) if c["id"] == d["id"]), None)
        if c is None:
            raise ErrorGhost("la historia ha cambiado y ese camino ya no está; vuelve a mirarlo")
        if d["accion"] == "apuntar":
            quita, pone = [], ["pendiente " + sintaxis.entrecomillar(c["texto"].replace('"', "'"))]
        elif d["accion"] == "probar":
            quita, pone = c["lineas"], c["pone"]
        else:
            raise ErrorGhost("acción desconocida")
        ghost = ruta.read_text(encoding="utf-8")
        camino_md = self.carpeta.manuscrito_de(ruta, ghost)
        md = camino_md.read_text(encoding="utf-8") if camino_md else None
        nuevo, nuevo_md = edicion.con_hechos(ghost, md, escena, quita, pone)
        lectura.leer(
            anotaciones.combinar(nuevo, nuevo_md or "")[0]
        )  # si no se puede leer, no se guarda ni se abre el borrador
        titulo = None
        if d["accion"] == "probar":
            base = re.sub(r"[^\w ,.-]|_", "", c["texto"])
            base = textwrap.shorten(base, 56, placeholder="").strip(" .,-")
            hay = {b["titulo"] for b in self.versiones.estado(nombre)["borradores"]}
            titulo = next(t for t in [base, *(f"{base} {k}" for k in range(2, 999))] if t not in hay)
            self.versiones.crear_borrador(nombre, titulo)
        self.historial.guardar(nombre, [(ruta, ghost, nuevo), (camino_md, md, nuevo_md)])
        return {"historia": self.historias.ver(nombre), "borrador": titulo}

"""Las lecturas con IA: leen el texto y dejan en la historia, por aprobar, lo que encuentran.

Todas siguen los mismos pasos: comprobar que hay qué leer, leer (tarda, y mientras se puede seguir escribiendo) y
apuntar lo hallado sobre la historia tal como esté en ese momento."""

from __future__ import annotations

from ghostwriter.ia.lectura import emociones, leer_escenas, propuesta, relaciones, trama
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.taller import sumar


class Lecturas:
    def __init__(self, carpeta, historial, biblioteca, tareas, turno):
        self.carpeta, self.historial, self.biblioteca = carpeta, historial, biblioteca
        self.tareas, self.turno = tareas, turno

    def _abrir(self, nombre):
        """(la historia tal como está escrita en el .ghost, su texto sin anotaciones)"""
        self.tareas.exigir_libre()
        ruta = self.carpeta.ruta(nombre)
        historia = lectura.leer(ruta.read_text(encoding="utf-8"))
        return historia, anotaciones.limpiar(self.biblioteca.manuscrito(ruta, historia)[1] or "")

    def _apuntar(self, nombre, sumar_a):
        """Guarda lo hallado: `sumar_a(texto del .ghost)` devuelve (el texto nuevo, cuántos hechos añade)."""
        ruta = self.carpeta.ruta(nombre)
        with self.turno:
            texto = ruta.read_text(encoding="utf-8")
            nuevo, cuantos = sumar_a(texto)
            lectura.leer(nuevo)  # si no se puede leer, no se guarda
            self.historial.guardar(nombre, [(ruta, texto, nuevo)] if cuantos else [])
        return cuantos

    def releer(self, pide):
        """Relee una sola escena y añade lo que no estuviera anotado."""
        nombre, ident = pide["archivo"], pide["escena"]
        historia, texto = self._abrir(nombre)
        if not historia.personajes:
            raise ErrorGhost("añade antes los personajes en Fichas")
        escena = dict(partes.partir(texto)).get(ident)
        if not escena:
            raise ErrorGhost("esta escena no tiene texto")

        def trabajo(_avance):
            _, hallado, fuera = leer_escenas.leer_escena(ident, escena, historia, MODELO, False)
            return {"descartes": fuera, "nuevos": self._apuntar(nombre, lambda t: sumar.escena(t, ident, hallado))}

        return self.tareas.empezar(trabajo, archivo=nombre, manuscrito=f"la escena {ident}", escena=ident)

    def relacionar(self, pide):
        """Busca en todo el texto relaciones entre personajes."""
        nombre = pide["archivo"]
        historia, texto = self._abrir(nombre)
        if len(historia.personajes) < 2 or not partes.partir(texto):
            raise ErrorGhost("hacen falta al menos dos personajes y algo de texto")

        def trabajo(_avance):
            hallado, fuera = relaciones.buscar_relaciones(texto, list(historia.personajes), MODELO)
            return {"descartes": fuera, "nuevos": self._apuntar(nombre, lambda t: sumar.relaciones(t, hallado))}

        return self.tareas.empezar(trabajo, archivo=nombre, manuscrito="las relaciones", relaciones=True)

    def emociones(self, pide):
        """Propone la emoción de cada personaje donde el autor aún no ha anotado ninguna."""
        nombre = pide["archivo"]
        historia, texto = self._abrir(nombre)
        textos = dict(partes.partir(texto))
        escenas = [e for e in historia.escenas.values() if e.id in textos and sumar.sin_emocion(historia, e)]
        if not escenas:
            raise ErrorGhost("no hay escenas con texto y personajes presentes sin emoción anotada")

        def trabajo(avance):
            hallado, fuera = {}, []
            for i, escena in enumerate(escenas, 1):
                avance(i, len(escenas))
                presentes = list(dict.fromkeys(escena.presentes))
                hallado[escena.id], dudoso = emociones.buscar_emociones(textos[escena.id], presentes, MODELO)
                fuera += dudoso
            return {"descartes": fuera, "nuevos": self._apuntar(nombre, lambda t: sumar.emociones(t, hallado))}

        return self.tareas.empezar(trabajo, len(escenas), archivo=nombre, manuscrito="las emociones", emociones=True)

    def trama(self, pide):
        """Propone hilos, objetos, heridas y muertes que el autor no haya anotado."""
        nombre = pide["archivo"]
        historia, texto = self._abrir(nombre)
        escenas = [(ident, t) for ident, t in partes.partir(texto) if ident in historia.escenas]
        if not escenas or not historia.personajes:
            raise ErrorGhost("hacen falta personajes en Fichas y escenas con texto")

        def trabajo(avance):
            personajes, lugares = list(historia.personajes), list(historia.lugares)
            fichas, hechos, fuera = trama.buscar_trama(escenas, personajes, lugares, MODELO, avance)
            return {"descartes": fuera, "nuevos": self._apuntar(nombre, lambda t: sumar.trama(t, fichas, hechos))}

        return self.tareas.empezar(trabajo, 3 * len(escenas) + 1, archivo=nombre, manuscrito="la trama", trama=True)

    def proponer(self, pide):
        """Lee un manuscrito entero y escribe una propuesta de .ghost, en un archivo aparte."""
        self.tareas.exigir_libre()
        ruta = self.carpeta.ruta(pide["manuscrito"], ".md")
        base = self.carpeta.ruta(pide["base"]) if pide.get("base") else None
        destino = ruta.with_suffix(".propuesta.ghost")
        if destino.exists():
            raise ErrorGhost(f"{destino.name} ya existe; ábrelo o renómbralo antes de repetir")

        def trabajo(avance):
            texto, fuera = propuesta.proponer(ruta, base, MODELO, False, avance)
            with destino.open("x", encoding="utf-8") as archivo:
                archivo.write(texto)
            return {"descartes": fuera, "archivo": destino.relative_to(self.carpeta.raiz).as_posix()}

        return self.tareas.empezar(trabajo, manuscrito=pide["manuscrito"])

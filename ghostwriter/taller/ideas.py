"""Las ideas de la IA sobre qué podría pasar. No son hechos: se guardan aparte y no tocan la historia."""

from __future__ import annotations

import hashlib
import json

from ghostwriter import disco
from ghostwriter.ia.lectura import futuros
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import frases, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes


class Ideas:
    """Se guardan por escena: {escena: {"plazos": {plazo: [idea]}, "huella": del texto que leyó la IA}}."""

    def __init__(self, carpeta, biblioteca, tareas, turno):
        self.carpeta, self.biblioteca, self.tareas, self.turno = carpeta, biblioteca, tareas, turno

    def cajon(self, nombre):
        datos = self.carpeta.datos_de(nombre)
        return datos.with_name(datos.name + ".futuros.json")

    def _leer(self, nombre):
        try:
            return json.loads(self.cajon(nombre).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _guardar(self, nombre, todo):
        self.cajon(nombre).parent.mkdir(parents=True, exist_ok=True)
        disco.escribir(self.cajon(nombre), json.dumps(todo, ensure_ascii=False))

    def de_historia(self, nombre, orden, prosa):
        """{escena: {plazos, vieja}}: lo sugerido tras cada escena, y si el texto ha cambiado desde entonces."""
        return {
            ident: {
                "plazos": {plazo: list(map(_para_leer, ideas)) for plazo, ideas in guardado["plazos"].items()},
                "vieja": guardado["huella"] != _huella(orden, prosa, ident),
            }
            for ident, guardado in self._leer(nombre).items()
            if ident in orden
        }

    def buscar(self, d):
        """Sugiere qué podría pasar después de una escena, a corto, medio y largo plazo."""
        self.tareas.exigir_libre()
        nombre, escena = d["archivo"], d["escena"]
        ruta = self.carpeta.ruta(nombre)
        nucleo = self.biblioteca.nucleo(self.biblioteca.todo(ruta)[0])
        historia, orden = nucleo.historia, nucleo.cronologia
        sintaxis.conocido(escena, historia.escenas, "escena")
        prosa = dict(partes.partir(anotaciones.limpiar(self.biblioteca.manuscrito(ruta, historia)[1] or "")))
        leidas = [(ident, prosa[ident]) for ident in orden[: orden.index(escena) + 1] if prosa.get(ident)]
        if not leidas or not historia.personajes:
            raise ErrorGhost("hacen falta personajes en Fichas y texto hasta esa escena")
        mundo, huella = _mundo(nucleo, escena), _huella(orden, prosa, escena)

        def trabajo(avance):
            plazos, fuera = futuros.buscar_futuros(historia, leidas, MODELO, mundo, avance)
            with self.turno:
                self._guardar(nombre, {**self._leer(nombre), escena: {"plazos": plazos, "huella": huella}})
            return {"descartes": fuera, "nuevos": sum(map(len, plazos.values()))}

        return self.tareas.empezar(trabajo, 4, archivo=nombre, manuscrito="la historia", futuros=escena)

    def descartar(self, d):
        """Quita una sugerencia y reparte su peso entre las demás de su plazo."""
        nombre = d["archivo"]
        self.carpeta.ruta(nombre)
        todo = self._leer(nombre)
        plazos = todo.get(d["escena"], {}).get("plazos", {})
        quedan = [idea for idea in plazos.get(d["plazo"], []) if idea["que"] != d["que"]]
        suma = sum(idea["peso"] for idea in quedan) or 1
        plazos[d["plazo"]] = [{**idea, "peso": idea["peso"] / suma} for idea in quedan]
        self._guardar(nombre, todo)


def _para_leer(idea):
    """Sus hechos, también en español."""
    hechos = [
        {"texto": linea, "frase": frases.frase([pieza for pieza, _ in sintaxis.trocear(linea)])}
        for linea in idea.get("hechos", [])
    ]
    return {**idea, "hechos": hechos}


def _huella(orden, prosa, escena):
    """Cambia si cambia el texto de alguna escena hasta esta."""
    leido = [prosa.get(ident) for ident in orden[: orden.index(escena) + 1]]
    return hashlib.sha256(json.dumps(leido).encode()).hexdigest()


def _mundo(nucleo, escena):
    """Lo que las reglas de la historia dicen del futuro, para que la IA lo respete."""
    historia, momento = nucleo.historia, nucleo.momentos[nucleo.cronologia.index(escena) + 1]
    sucesos = historia.posibles
    reglas = "; ".join(
        f"si {' y '.join(sucesos[c] for c in causas)}, {frases.DICE_EFECTO[efecto]}: {sucesos[suceso]}"
        for causas, efecto, suceso, _, _ in historia.reglas
    )
    seguros = "; ".join(sucesos[p["suceso"]] for p in momento["predicciones"] if p["seguro"])
    return (f"REGLAS DE ESTE MUNDO: {reglas}" if reglas else "") + (
        f"\nSEGÚN LAS REGLAS, DEBE PASAR: {seguros}" if seguros else ""
    )

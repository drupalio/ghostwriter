"""El plan del libro: el modelo lo propone y el núcleo se lo devuelve, con lo que ve mal, hasta que cuadra."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from ghostwriter.arnes import plan as plan_del_arnes
from ghostwriter.arnes import texto
from ghostwriter.arnes.libro import NoSeLee
from ghostwriter.catalogo.piezas import PLANEAR
from ghostwriter.escritor import encargo
from ghostwriter.lenguaje import instrucciones, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost

CON_DUDAS = 1  # veces que se le pide otro plan solo porque algo no convence
PROBLEMAS_DE_UNA_VEZ = 15  # más, y el modelo pierde el hilo


@dataclass
class Idea:
    """De lo que va el libro, contado por el autor."""

    texto: str
    escenas: int = 6
    titulo: str | None = None  # si ya lo tiene
    peticiones: tuple = ()  # lo que ha pedido al ver los planes anteriores
    ghost: str = ""  # lo que ya tiene declarado: las fuentes de un ensayo
    carpeta: Path | None = None  # donde están sus documentos
    material: dict | None = None  # lo que se ha leído en ellos (lo da el «reunir» de su oficio)


@dataclass
class Propuesta:
    """Un plan del modelo y lo que el núcleo ve mal en él. Sin problemas, ya está declarado."""

    plan: dict
    problemas: list
    dudas: list = field(default_factory=list)  # lo que no convence: que lo decida el autor


class Planificador:
    def __init__(self, arnes, proyecto, modelo, decir, oficio, genero):
        self.arnes, self.proyecto, self.modelo, self.decir = arnes, proyecto, modelo, decir
        self.oficio, self.genero = oficio, genero

    def reunir(self, idea):
        """La idea, con lo que haya que leer antes de planear. Si ya estaba leído, la misma."""
        if self.oficio.reunir is None:
            return idea
        return replace(idea, material=self.oficio.reunir(idea, self.modelo, self.decir))

    def planear(self, idea, intentos=5, desde=None, semilla=0):
        """Busca un plan que cuadre y lo declara. Si no lo consigue, la Propuesta es la que menos problemas tenía.
        `desde`: el plan que se cambia con la última petición del autor. Con otra `semilla` sale otro plan."""
        encargo_inicial = [
            {"role": "system", "content": instrucciones.con_reglas(self.oficio.planea, self.genero, PLANEAR)},
            {"role": "user", "content": self.oficio.encargar(idea)},
        ]
        mensajes, mejor = [*encargo_inicial, *(self._cambio(desde, idea) if desde else [])], None
        con_dudas = 0
        pedidas = None if desde else idea.escenas  # al cambiarlo, el autor puede querer más o menos
        for intento in range(1, intentos + 1):
            self.decir(f"Plan, versión {intento}: el modelo lo está pensando…")
            plan = self.modelo.plan(mensajes, self.oficio.esquema, semilla=semilla + intento)
            plan = self.oficio.repasar(self.oficio.asentar(plan, idea, desde), self.modelo)
            propuesta = self.probar(plan, idea, pedidas)
            if not propuesta.problemas:
                propuesta.dudas += self.oficio.dudar(self._historia(), self._ghost(), self.modelo)
                con_dudas += 1
            if mejor is None or _cuanto_falla(propuesta) < _cuanto_falla(mejor):
                mejor = propuesta
            if not mejor.problemas and (not mejor.dudas or con_dudas > CON_DUDAS):
                break
            problemas = propuesta.problemas or propuesta.dudas
            resumen = "; ".join(problemas[:3]) + (" …" if len(problemas) > 3 else "")
            quien = "El núcleo no lo acepta" if propuesta.problemas else "Hay ideas que no convencen"
            self.decir(f"  {quien} ({len(problemas)}): {resumen}")
            mensajes = [*encargo_inicial, *self._correccion(propuesta.plan, problemas)]
        if mejor.problemas:
            self.decir(f"No he conseguido un plan que cuadre en {intentos} versiones.")
            return mejor
        if mejor is not propuesta:
            self.probar(mejor.plan, idea, pedidas)  # se queda declarado el mejor, no el último
        cuantas = len(self._historia().escenas)
        self.decir(f"Plan aceptado: «{mejor.plan.get('titulo')}», {cuantas} escena{'s' if cuantas != 1 else ''}.")
        return mejor

    def _historia(self):
        return lectura.leer(self._ghost())

    def _ghost(self):
        return self.arnes.abrir(self.proyecto).ghost

    def probar(self, plan, idea, pedidas=None, aunque_choque=False):
        """La Propuesta de un plan: lo traduce, lo comprueba y, si cuadra, lo declara. `aunque_choque`: el autor lo quiere
        así; basta con que se pueda leer."""
        if idea.titulo and isinstance(plan, dict):
            plan = {**plan, "titulo": idea.titulo}
        traduccion = self.oficio.traducir(plan, idea, self.modelo.nombre, pedidas)
        ghost = plan_del_arnes.con_lo_del_autor(traduccion.ghost, idea.ghost)
        problemas = [] if aunque_choque else traduccion.errores or self.comprobar(ghost)
        problemas = problemas or self._declarar(plan, ghost)
        return Propuesta(plan, problemas, list(getattr(traduccion, "dudas", ())))

    @staticmethod
    def _cambio(plan, idea):
        return [
            {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)},
            {
                "role": "user",
                "content": f"El autor ha leído el plan y pide esto: {idea.peticiones[-1]}\n"
                "Devuelve el plan entero con ese cambio, con el mismo esquema. Lo demás, como estaba.",
            },
        ]

    @staticmethod
    def _correccion(plan, problemas):
        lista = "\n".join(f"- {problema}" for problema in problemas[:PROBLEMAS_DE_UNA_VEZ])
        return [
            {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)},
            {
                "role": "user",
                "content": f"El comprobador ha encontrado esto en tu plan:\n{lista}\n"
                "Devuelve el plan entero corregido, con el mismo esquema. Cambia solo lo necesario.",
            },
        ]

    def _declarar(self, plan, ghost):
        if not self.arnes.existe(self.proyecto):
            self.arnes.nuevo(self.proyecto, plan.get("titulo") or self.proyecto)
        respuesta = self.arnes.declarar(self.proyecto, ghost)
        if respuesta.get("aceptada"):
            return []
        return [respuesta.get("error") or json.dumps(respuesta, ensure_ascii=False)[:300]]

    def comprobar(self, ghost):
        """Lo que el núcleo ve mal en el plan, como si cada escena ya contara lo que su plan pide."""
        with self.arnes.turno:
            try:
                historia = lectura.leer(ghost)
                libro = self.arnes.libro(self._como_escrito(historia, ghost))
            except NoSeLee as e:
                return [e.donde["error"] + _en_escena(e.donde.get("escena"))]
            except ErrorGhost as e:
                return [_con_su_linea(str(e), ghost)]
            return [historia.genero.decir(problema) for problema in self._problemas(historia, libro)]

    @staticmethod
    def _problemas(historia, libro):
        problemas = []
        for aviso in libro.avisos:
            escenas = sorted({hecho["escena"] for hecho in aviso["hechos"] if hecho.get("escena")}, key=str)
            problemas.append(encargo.aclarar(historia, aviso["motivo"]) + _en_escena(", ".join(escenas)))
        for falta in libro.pendiente:
            if falta["clase"] == "suelto":
                continue  # una fuente sin usar no es culpa del plan
            if falta["clase"] == "plan":
                problemas.append(f"La escena {falta['escena']} no puede cumplir «{falta['falta']}».")
            else:
                problemas.append(falta["motivo"] + _en_escena(falta.get("escena")))
        return problemas

    def _como_escrito(self, historia, ghost):
        prosas = {
            escena: "<!-- por escribir -->\n" + "\n".join(encargo.como_escrita(historia, ghost, escena))
            for escena in historia.escenas
        }
        return self.arnes.supuesto(self.proyecto, ghost, texto.montar(historia, prosas))


def _cuanto_falla(propuesta):
    return len(propuesta.problemas), len(propuesta.dudas)


def _en_escena(escena):
    return f" (escena {escena})" if escena else ""


def _con_su_linea(error, ghost):
    """El modelo no ve los números de línea del .ghost: en su lugar, la línea."""
    m = re.match(r"línea (\d+): (.*)", error, re.S)
    if not m:
        return error
    lineas, numero = ghost.split("\n"), int(m[1])
    linea = lineas[numero - 1].strip() if 0 < numero <= len(lineas) else "?"
    return f"{m[2]} (en «{linea}»)"

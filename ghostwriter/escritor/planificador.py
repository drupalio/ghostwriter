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
from ghostwriter.ia.ollama import Cortada
from ghostwriter.lenguaje import instrucciones, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.textos.hace_anos import con_su_ano

CON_DUDAS = 1  # veces que se le pide otro plan solo porque algo no convence
LARGO = 8  # partes: con más, otro plan son varios minutos, y las dudas se le dejan al autor
ARREGLOS = 3  # veces que se corrige lo suelto antes de pedir otro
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

    @property
    def entera(self):
        """Lo que ha contado, con lo que ha pedido después. «Hace veinte años» lleva su año."""
        return con_su_ano(" ".join([self.texto, *(f"Y pide, además: {peticion}" for peticion in self.peticiones)]))


@dataclass
class Propuesta:
    """Un plan del modelo y lo que el núcleo ve mal en él. Sin problemas, ya está declarado."""

    plan: dict
    problemas: list
    dudas: list = field(default_factory=list)  # lo que no convence: que lo decida el autor
    material: dict | None = None  # el de la idea, si al discutir el plan se ha leído algo más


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
        largo = self.oficio.a_lo_largo if idea.escenas > LARGO and not desde else None
        encargo_inicial = [
            {
                "role": "system",
                "content": instrucciones.con_reglas((largo or self.oficio).planea, self.genero, PLANEAR),
            },
            {"role": "user", "content": self.oficio.encargar(idea)},
        ]
        mensajes, mejor = [*encargo_inicial, *(self._cambio(desde, idea) if desde else [])], None
        con_dudas = 0
        # Al cambiarlo, el autor puede querer más partes, o menos
        pedidas = None if desde else idea.escenas
        esquema = largo.esquema(self.oficio.esquema, idea) if largo else self.oficio.esquema
        for intento in range(1, intentos + 1):
            self.decir(f"Plan, versión {intento}: el modelo lo está pensando…")
            plan = self.modelo.plan(mensajes, esquema, semilla + intento, 0 if largo else idea.escenas)
            if largo:
                suyo = (self.oficio.esquema, idea, self.genero, self.modelo, self.decir, semilla + intento)
                plan = largo.desarrollar(plan, *suyo)
            elif not desde:  # si es un cambio, los nombres los puede haber puesto el autor
                plan = self.oficio.escribir_bien(plan, idea, self.modelo)
            plan = self.oficio.repasar(self.oficio.asentar(plan, idea, desde), idea, self.modelo)
            propuesta = self._corregida(self.probar(plan, idea, pedidas), idea, pedidas)
            if not propuesta.problemas:
                propuesta.dudas += self.oficio.dudar(self._historia(), self._ghost(), idea, self.modelo)
                con_dudas += 1
            if mejor is None or _cuanto_falla(propuesta) < _cuanto_falla(mejor):
                mejor = propuesta
            if not mejor.problemas and (not mejor.dudas or con_dudas > CON_DUDAS or idea.escenas > LARGO):
                break
            problemas = propuesta.problemas or propuesta.dudas
            quien = "El núcleo no lo acepta" if propuesta.problemas else "Hay ideas que no convencen"
            self.decir(f"  {quien} ({len(problemas)}): {_resumen(problemas)}")
            # uno largo ya ha intentado corregirse por partes: se empieza otro
            mensajes = encargo_inicial if largo else [*encargo_inicial, *self._correccion(propuesta.plan, problemas)]
        if mejor.problemas:
            self.decir(f"No he conseguido un plan que cuadre en {intentos} versiones.")
            return mejor
        if mejor is not propuesta:
            self.probar(mejor.plan, idea, pedidas)  # se queda declarado el mejor, no el último
        cuantas = len(self._historia().escenas)
        self.decir(f"Plan aceptado: «{mejor.plan.get('titulo')}», {cuantas} escena{'s' if cuantas != 1 else ''}.")
        return mejor

    def _corregida(self, propuesta, idea, pedidas):
        """La misma, con lo que falla cambiado. Solo en un plan largo: el corto se pide otra vez, y sale mejor."""
        for _ in range(ARREGLOS if idea.escenas > LARGO else 0):
            if not propuesta.problemas:
                break
            self.decir(f"  Corrijo lo que no cuadra ({len(propuesta.problemas)}): {_resumen(propuesta.problemas)}")
            plan = self.oficio.corregir(propuesta.plan, propuesta.problemas, self.modelo)
            otra = plan and self.probar(self.oficio.asentar(plan, idea, plan), idea, pedidas)
            if not otra or len(otra.problemas) > len(propuesta.problemas):
                break
            propuesta = otra
        return propuesta

    def discutir(self, propuesta, idea):
        """La propuesta, con lo que le pueden objetar. No bloquea nada: si no se puede, se sigue sin ello."""
        if propuesta.problemas or not self.oficio.discutir:
            return propuesta
        try:
            objeciones, material = self.oficio.discutir(self._historia(), idea, self.modelo, self.decir)
        except (Cortada, ErrorGhost) as e:
            self.decir(f"No he podido buscarle objeciones ({e}). Sigo sin ellas.")
            return propuesta
        con_ellas = self.probar({**propuesta.plan, "objeciones": objeciones}, replace(idea, material=material))
        if con_ellas.problemas:
            self.probar(propuesta.plan, idea)  # se queda declarado el que cuadraba
            return propuesta
        return replace(con_ellas, dudas=propuesta.dudas, material=material)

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
        sin_discutir = {clave: valor for clave, valor in plan.items() if clave != "objeciones"}
        return [
            {"role": "assistant", "content": json.dumps(sin_discutir, ensure_ascii=False)},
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


def _resumen(problemas):
    return "; ".join(problemas[:3]) + (" …" if len(problemas) > 3 else "")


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

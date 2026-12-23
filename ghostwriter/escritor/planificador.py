"""El plan del libro: el modelo lo propone y el núcleo se lo devuelve, con lo que ve mal, hasta que cuadra."""

from __future__ import annotations

import json
import re

from ghostwriter.arnes import texto
from ghostwriter.arnes.libro import NoSeLee
from ghostwriter.arnes.proyecto import Proyecto
from ghostwriter.escritor import encargo
from ghostwriter.escritor.textos import PLANEA
from ghostwriter.escritor.traduccion import Traduccion
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost

ESCENAS_POR_CAPITULO = 3
PROBLEMAS_DE_UNA_VEZ = 15  # más, y el modelo pierde el hilo


class Planificador:
    def __init__(self, arnes, proyecto, modelo, decir):
        self.arnes, self.proyecto, self.modelo, self.decir = arnes, proyecto, modelo, decir

    def planear(self, idea, escenas=6, intentos=5):
        """Declara un plan que cuadre y dice si lo ha conseguido."""
        encargo_inicial = [
            {"role": "system", "content": PLANEA},
            {"role": "user", "content": self._pedido(idea, escenas)},
        ]
        mensajes = encargo_inicial
        for intento in range(1, intentos + 1):
            self.decir(f"Plan, versión {intento}: el modelo lo está pensando…")
            plan = self.modelo.plan(mensajes, semilla=intento)
            traduccion = Traduccion(plan, idea, self.modelo.nombre, escenas)
            problemas = traduccion.errores or self.comprobar(traduccion.ghost) or self._declarar(plan, traduccion.ghost)
            if not problemas:
                cuantas = len(lectura.leer(traduccion.ghost).escenas)
                self.decir(f"Plan aceptado: «{plan.get('titulo')}», {cuantas} escenas.")
                return True
            resumen = "; ".join(problemas[:3]) + (" …" if len(problemas) > 3 else "")
            self.decir(f"  El núcleo no lo acepta ({len(problemas)}): {resumen}")
            mensajes = [*encargo_inicial, *self._correccion(plan, problemas)]
        self.decir(f"No he conseguido un plan que cuadre en {intentos} versiones.")
        return False

    @staticmethod
    def _pedido(idea, escenas):
        capitulos = max(1, round(escenas / ESCENAS_POR_CAPITULO))
        return (
            f"La idea del libro: {idea}\n\nEl libro tendrá {escenas} escenas en {capitulos} "
            f"capítulo{'s' if capitulos > 1 else ''}. Escribe el plan."
        )

    @staticmethod
    def _correccion(plan, problemas):
        lista = "\n".join(f"- {problema}" for problema in problemas[:PROBLEMAS_DE_UNA_VEZ])
        return [
            {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)},
            {
                "role": "user",
                "content": f"El comprobador de continuidad ha encontrado esto en tu plan:\n{lista}\n"
                "Devuelve el plan entero corregido, con el mismo esquema. Cambia solo lo necesario.",
            },
        ]

    def _declarar(self, plan, ghost):
        if not (self.arnes.carpeta / f"{self.proyecto}.ghost").exists():
            self.arnes.nuevo(self.proyecto, plan.get("titulo") or self.proyecto)
        respuesta = self.arnes.declarar(self.proyecto, ghost)
        if respuesta.get("aceptada"):
            return []
        return [respuesta.get("error") or json.dumps(respuesta, ensure_ascii=False)[:300]]

    def comprobar(self, ghost):
        """Lo que el núcleo ve mal en el plan, como si cada escena ya contara lo que su plan pide."""
        try:
            historia = lectura.leer(ghost)
            libro = self.arnes.libro(self._como_escrito(historia, ghost))
        except NoSeLee as e:
            return [e.donde["error"] + _en_escena(e.donde.get("escena"))]
        except ErrorGhost as e:
            return [_con_su_linea(str(e), ghost)]
        problemas = []
        for aviso in libro.avisos:
            escenas = sorted({hecho["escena"] for hecho in aviso["hechos"] if hecho.get("escena")}, key=str)
            problemas.append(encargo.aclarar(historia, aviso["motivo"]) + _en_escena(", ".join(escenas)))
        for falta in libro.pendiente:
            if falta["clase"] == "plan":
                problemas.append(f"La escena {falta['escena']} no puede cumplir «{falta['falta']}».")
            else:
                problemas.append(falta["motivo"] + _en_escena(falta.get("escena")))
        return problemas

    def _como_escrito(self, historia, ghost):
        prosas = {
            escena: "(por escribir)\n" + "\n".join(encargo.anotar(historia, ghost, escena))
            for escena in historia.escenas
        }
        carpeta, nombre = self.arnes.carpeta, self.proyecto
        md = texto.montar(historia, prosas)
        return Proyecto(nombre, carpeta / f"{nombre}.ghost", carpeta / f"{nombre}.md", ghost, md)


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

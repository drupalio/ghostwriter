"""Lo que hay que saber para escribir un género con la IA. El resto del escritor es igual para todos."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ghostwriter.manuscrito import anotaciones


@dataclass(frozen=True)
class Oficio:
    # El plan
    esquema: dict  # la forma del JSON que devuelve el modelo
    planea: str  # lo que se le explica antes de pedírselo
    encargar: Callable  # (Idea) -> cómo se le cuenta el encargo
    traducir: Callable  # (plan, Idea, modelo, pedidas) -> algo con .ghost y .errores
    # Cada parte
    escribe: str
    pedido: Callable  # (historia, ghost, parte, estado, palabras) -> lo que se le pide
    cambia: str  # cómo se le pasa un cambio que pide el autor: lleva {peticion}
    pule: str  # arreglar unas frases: lleva {prosa} y {frases}
    reescribe: str  # arreglar la parte entera: lleva {problemas}
    temperatura: float = 0.8
    # Lo que cambia si la prosa lleva algo dentro (las citas de un ensayo)
    pule_con_el_pedido: bool = False  # si para arreglar una frase hay que volver a ver qué se puede citar
    reunir: Callable | None = None  # (Idea, modelo, decir) -> lo que hay que leer antes de planear
    dudar: Callable = lambda historia, modelo: []  # lo que no convence de un plan que ya cuadra
    anotar: Callable = lambda historia, parte, prosa, anotado="", del_autor=False: prosa  # de lo escrito al manuscrito
    mostrar: Callable = lambda historia, parte, anotado: anotaciones.limpiar(anotado).strip()  # y al revés
    pruebas: Callable = lambda historia, parte, anotado, carpeta: []  # lo que se puede citar en ella, para el autor
    avisar: Callable = lambda historia, parte, motivo, anotado="": motivo  # un aviso, para quien escribe

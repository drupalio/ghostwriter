"""Lo que hay que saber para escribir un género con la IA. El resto del escritor es igual para todos.

En `planea` y en `escribe`, {reglas} es el hueco de las reglas de su clase: están en el catálogo, no aquí.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ghostwriter.lenguaje.modelo import Historia
from ghostwriter.manuscrito import anotaciones


@dataclass(frozen=True)
class Parte:
    """La que hay que escribir, para un oficio que tiene su `autor`."""

    historia: Historia
    ghost: str
    escena: str
    versos: int  # cuántos, más o menos, si no lo dice su forma


@dataclass(frozen=True)
class Oficio:
    # El plan
    esquema: dict  # la forma del JSON que devuelve el modelo
    planea: str  # lo que se le explica antes de pedírselo
    encargar: Callable  # (Idea) -> cómo se le cuenta el encargo
    traducir: Callable  # (plan, Idea, modelo, pedidas) -> algo con .ghost, .errores y, si las hay, .dudas
    # Cada parte, si se escribe de un tirón y se corrige después: la prosa
    escribe: str = ""
    pedido: Callable | None = None  # (historia, ghost, parte, estado, palabras) -> lo que se le pide
    conserva: str = ""  # lo que no se toca al cambiar algo: «lo que pasa y quién está»
    temperatura: float = 0.8
    # Cada parte, si tiene su propia manera de escribirse: un poema va verso a verso
    autor: Callable | None = None  # (modelo, Parte, decir, semilla) -> algo con escribir() y cambiar(texto, peticion)
    vueltas: Callable = lambda prosa: 0  # cuánto se repite lo recién escrito: si no es 0, se prueba otra vez
    pide_encargo: bool = False  # si una parte sin «# qué pasa» es una hoja en blanco y no un plan
    asentar: Callable = lambda plan, idea, desde: plan  # el del modelo, con lo que ya había decidido el autor
    repasar: Callable = lambda plan, modelo: plan  # sin lo que sobra, si hace falta preguntar para saberlo
    # Lo que cambia si la prosa lleva algo dentro (las citas de un ensayo)
    pule_con_el_pedido: bool = False  # si para arreglar una frase hay que volver a ver qué se puede citar
    reunir: Callable | None = None  # (Idea, modelo, decir) -> lo que hay que leer antes de planear
    dudar: Callable = lambda historia, ghost, modelo: []  # lo que no convence de un plan que ya cuadra
    anotar: Callable = lambda historia, parte, prosa, anotado="", del_autor=False: prosa  # de lo escrito al manuscrito
    mostrar: Callable = lambda historia, parte, anotado: anotaciones.limpiar(anotado).strip()  # y al revés
    pruebas: Callable = lambda historia, parte, anotado, carpeta: []  # lo que se puede citar en ella, para el autor
    avisar: Callable = lambda historia, parte, motivo, anotado="": motivo  # un aviso, para quien escribe

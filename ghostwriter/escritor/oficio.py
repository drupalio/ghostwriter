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
class ALoLargo:
    """Un plan de muchas partes se pide por pasos, de lo general a cada una. De una vez, se parecen todas."""

    planea: str
    esquema: Callable  # (el del oficio, Idea) -> el del armazón
    # (armazón, el esquema del oficio, Idea, genero, modelo, decir, semilla) -> el plan entero
    desarrollar: Callable


@dataclass(frozen=True)
class Oficio:
    # El plan
    esquema: dict  # la forma del JSON que devuelve el modelo
    planea: str  # lo que se le explica antes de pedírselo
    encargar: Callable  # (Idea) -> cómo se le cuenta el encargo
    traducir: Callable  # (plan, Idea, modelo, pedidas) -> algo con .ghost, .errores y, si las hay, .dudas
    a_lo_largo: ALoLargo | None = None  # si las partes son muchas, por pasos
    # Cada parte, si se escribe de un tirón y se corrige después: la prosa
    escribe: str = ""
    pedido: Callable | None = None  # (historia, ghost, parte, estado, palabras) -> lo que se le pide
    # (historia, ghost, parte, modelo) -> la idea del autor, sin lo que en esa parte todavía no se sabe
    idea: Callable | None = None
    conserva: str = ""  # lo que no se toca al cambiar algo: «lo que pasa y quién está»
    temperatura: float = 0.8
    # Cada parte, si tiene su propia manera de escribirse: un poema va verso a verso
    autor: Callable | None = None  # (modelo, Parte, decir, semilla) -> algo con escribir() y cambiar(texto, peticion)
    vueltas: Callable = lambda prosa: 0  # cuánto se repite lo recién escrito: si no es 0, se prueba otra vez
    pide_encargo: bool = False  # si una parte sin «# qué pasa» es una hoja en blanco y no un plan
    escribir_bien: Callable = lambda plan, idea, modelo: plan  # sin palabras que no existen, antes de seguir con él
    asentar: Callable = lambda plan, idea, desde: plan  # el del modelo, con lo que ya había decidido el autor
    repasar: Callable = lambda plan, idea, modelo: plan  # sin lo que está mal, si hace falta preguntar para saberlo
    # (plan, problemas, modelo) -> el plan con lo que falla cambiado, sin pedir otro; None si no se puede
    corregir: Callable = lambda plan, problemas, modelo: None
    # Lo que cambia si la prosa lleva algo dentro (las citas de un ensayo)
    pule_con_el_pedido: bool = False  # si para arreglar una frase hay que volver a ver qué se puede citar
    reunir: Callable | None = None  # (Idea, modelo, decir) -> lo que hay que leer antes de planear
    discutir: Callable | None = (
        None  # (historia, Idea, modelo, decir) -> (las objeciones a un plan que cuadra, su material)
    )
    dudar: Callable = lambda historia, ghost, idea, modelo: []  # lo que no convence de un plan que ya cuadra
    anotar: Callable = lambda historia, parte, prosa, anotado="", del_autor=False: prosa  # de lo escrito al manuscrito
    mostrar: Callable = lambda historia, parte, anotado: anotaciones.limpiar(anotado).strip()  # y al revés
    pruebas: Callable = lambda historia, parte, anotado, carpeta: []  # lo que se puede citar en ella, para el autor
    # (historia, parte, prosa, detrás de qué, las notas, anotado) -> la prosa, con esa cita cambiada
    con_otras_pruebas: Callable = lambda historia, parte, prosa, *_: prosa
    avisar: Callable = lambda historia, parte, motivo, anotado="": motivo  # un aviso, para quien escribe

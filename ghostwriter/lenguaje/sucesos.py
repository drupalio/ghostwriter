"""Lo que pasa en una escena con los hilos, el lector, los objetos y los cuerpos (la tabla SUCESOS)."""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import TABLAS
from ghostwriter.lenguaje.vocabulario import SUCESOS

CON_PORQUE = ("coge", "usa", "da", "deja", "muestra", "ocurre", "evita")


def leer(historia, escena, verbo, args, hecho):
    sintaxis.exigir(escena, f"«{verbo}» dentro de una escena")
    args, porque = sintaxis.separar_porque(args)
    if porque is not None:
        sintaxis.exigir(verbo in CON_PORQUE, f"{verbo} sin «porque»")
    casillas = _casillas(SUCESOS[verbo], len(args))
    sintaxis.exigir(len(args) == len(casillas), SUCESOS[verbo])
    for valor, casilla in zip(args, casillas):
        clase = casilla.lower()
        if clase in TABLAS and casilla.isupper():
            sintaxis.conocido(valor, historia.nombres_de(clase), clase)
        elif casilla != "TEXTO":
            sintaxis.exigir(valor in casilla.split("|"), SUCESOS[verbo])
    historia.sucesos.append((verbo, args, porque, hecho))


def _casillas(forma, cuantas):
    """'deja PERSONAJE OBJETO [en LUGAR]' -> ['PERSONAJE', 'OBJETO'] o, si hay más palabras, también 'en' y 'LUGAR'."""
    obligatoria = forma.split("[")[0]
    if cuantas == len(obligatoria.split()) - 1:
        forma = obligatoria
    return forma.replace("[", "").replace("]", "").replace('"brazo roto"', "TEXTO").split()[1:]

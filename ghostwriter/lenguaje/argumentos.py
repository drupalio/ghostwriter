"""Lo que lleva un texto que argumenta: fuentes, notas copiadas de ellas e ideas que se apoyan en las notas.

Como en las fichas de lectura de siempre: de cada documento se copian frases, y cada cosa que se afirma dice en cuáles se
apoya. Que la frase esté de verdad en el documento lo comprueba `fuentes/respaldo.py`.
"""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost, Fuente, Idea, Nota


def leer(historia, escena, verbo, args, hecho):
    if verbo in EN_PARTE:
        sintaxis.negar(escena is not None, f"«{verbo}» va dentro de una escena")
        EN_PARTE[verbo](historia, args)
    else:
        sintaxis.negar(escena is None, f"«{verbo}» va delante de las escenas")
        FICHAS[verbo](historia, args, hecho)


# Lo que se declara


def _fuente(historia, args, hecho):
    sintaxis.exigir(len(args) in (2, 3), 'fuente NOMBRE "documento" ["cómo se cita"]')
    nombre, archivo, referencia = (*args, "")[:3]
    sintaxis.nuevo(nombre, historia.fuentes, "fuente")
    historia.fuentes[nombre] = Fuente(archivo, referencia, hecho)


def _nota(historia, args, hecho):
    sintaxis.exigir(len(args) == 4 and args[1] == "de", 'nota NOMBRE de FUENTE "frase copiada del documento"')
    nombre, _, fuente, texto = args
    sintaxis.nuevo(nombre, historia.notas, "nota")
    historia.notas[nombre] = Nota(sintaxis.conocido(fuente, historia.fuentes, "fuente"), texto, hecho)


def _idea(historia, args, hecho):
    propia = args[2:] == ["propia"]
    sintaxis.exigir(
        len(args) == 2 or propia or len(args) > 3 and args[2] == "con", 'idea NOMBRE "afirmación" [con NOTA… | propia]'
    )
    nombre, texto, *resto = args
    sintaxis.nuevo(nombre, historia.ideas, "idea")
    historia.ideas[nombre] = Idea(texto, [] if propia else resto[1:], propia, hecho)


def _tesis(historia, args, _hecho):
    sintaxis.exigir(len(args) == 1, 'tesis "lo que el texto defiende"')
    if historia.tesis:
        raise ErrorGhost("la tesis va una vez")
    historia.tesis = args[0]


# Lo que se dice en cada parte


def _cita(historia, args):
    sintaxis.exigir(args, "cita NOTA [NOTA…]")
    for nota in args:
        sintaxis.conocido(nota, historia.notas, "nota")


def _sostiene(historia, args):
    sintaxis.exigir(len(args) == 1, "sostiene IDEA")
    sintaxis.conocido(args[0], historia.ideas, "idea")


def _propio(_historia, args):
    """Lo dice el autor por su cuenta (un cálculo suyo, algo que todos saben): no necesita fuente."""
    sintaxis.exigir(len(args) <= 1, 'propio ["por qué no lleva fuente"]')


def comprobar_notas(historia):
    """Una idea puede nombrar una nota que se copia más adelante."""
    for idea in historia.ideas.values():
        for nota in idea.notas:
            try:
                sintaxis.conocido(nota, historia.notas, "nota")
            except ErrorGhost as e:
                raise ErrorGhost(f"línea {idea.hecho.linea}: {e}") from None


FICHAS = {"fuente": _fuente, "nota": _nota, "idea": _idea, "tesis": _tesis}
EN_PARTE = {"cita": _cita, "sostiene": _sostiene, "propio": _propio}

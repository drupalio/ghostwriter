"""Lo que lleva un texto que argumenta: fuentes, notas copiadas de ellas, ideas que se apoyan en las notas y lo que le
pueden objetar.

Como en las fichas de lectura de siempre: de cada documento se copian frases, y cada cosa que se afirma dice en cuáles se
apoya. Que la frase esté de verdad en el documento lo comprueba `fuentes/respaldo.py`.
"""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost, Fuente, Idea, Nota, Objecion

TESIS = "tesis"  # contra lo que puede ir una objeción, además de las ideas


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
    sintaxis.exigir(
        len(args) in (4, 6) and args[1] == "de" and args[4:5] in ([], ["segun"]),
        'nota NOMBRE de FUENTE "frase copiada del documento" [segun "quién lo dice"]',
    )
    nombre, _, fuente, texto, *quien = args
    sintaxis.nuevo(nombre, historia.notas, "nota")
    historia.notas[nombre] = Nota(sintaxis.conocido(fuente, historia.fuentes, "fuente"), texto, hecho, *quien[1:])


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


def _objecion(historia, args, hecho):
    sintaxis.exigir(
        len(args) == 4 and args[1] == "a" or len(args) > 5 and args[1] == "a" and args[4] == "con",
        'objecion NOMBRE a tesis|IDEA "lo que te pueden responder" [con NOTA…]',
    )
    nombre, _, contra, texto, *resto = args
    sintaxis.nuevo(nombre, historia.objeciones, "objecion")
    historia.objeciones[nombre] = Objecion(contra, texto, resto[1:], hecho)


# Lo que se dice en cada parte


def _cita(historia, args):
    sintaxis.exigir(args, "cita NOTA [NOTA…]")
    for nota in args:
        sintaxis.conocido(nota, historia.notas, "nota")


def _sostiene(historia, args):
    sintaxis.exigir(len(args) == 1, "sostiene IDEA")
    sintaxis.conocido(args[0], historia.ideas, "idea")


def _contesta(historia, args):
    sintaxis.exigir(len(args) == 1, "contesta OBJECION")
    sintaxis.conocido(args[0], historia.objeciones, "objecion")


def _propio(_historia, args):
    """Lo dice el autor por su cuenta (un cálculo suyo, algo que todos saben): no necesita fuente."""
    sintaxis.exigir(len(args) <= 1, 'propio ["por qué no lleva fuente"]')


def comprobar_nombres(historia):
    """Una idea puede nombrar una nota que se copia más adelante, y una objeción, una idea."""
    for ficha in (*historia.ideas.values(), *historia.objeciones.values()):
        try:
            for nota in ficha.notas:
                sintaxis.conocido(nota, historia.notas, "nota")
            if isinstance(ficha, Objecion) and ficha.contra != TESIS:
                sintaxis.conocido(ficha.contra, historia.ideas, "idea")
        except ErrorGhost as e:
            raise ErrorGhost(f"línea {ficha.hecho.linea}: {e}") from None


FICHAS = {"fuente": _fuente, "nota": _nota, "idea": _idea, "tesis": _tesis, "objecion": _objecion}
EN_PARTE = {"cita": _cita, "sostiene": _sostiene, "propio": _propio, "contesta": _contesta}

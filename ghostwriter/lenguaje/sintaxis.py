"""Las piezas con las que se lee y se escribe una línea de .ghost."""

from __future__ import annotations

import difflib
import re
import unicodedata

from ghostwriter.lenguaje.modelo import CONFIRMADO, DUDOSO, INFERIDO, ErrorGhost
from ghostwriter.lenguaje.vocabulario import MARCA, MARCA_DUDA


def trocear(linea):
    """Separa palabras y "textos"; descarta comentarios y comas."""
    piezas, pos = [], 0
    while pos < len(linea):
        m = re.compile(r'\s+|,|#.*|"([^"]*)"|[^\s,"#]+').match(linea, pos)
        if not m:
            raise ErrorGhost("comillas sin cerrar")
        if m[1] is not None:
            piezas.append((m[1], True))
        elif not m[0].isspace() and m[0] != "," and m[0][0] != "#":
            piezas.append((m[0], False))
        pos = m.end()
    return piezas


def separar_porque(args):
    """[…, "porque", "motivo"] -> ([…], "motivo"); sin porqué, (args, None)."""
    if len(args) > 2 and args[-2] == "porque":
        return args[:-2], args[-1]
    return args, None


def con_y(xs):
    """«Clara, Tomás e Inés»: con «e» delante de i- o hi- (pero «y hielo»)."""
    xs = list(xs)
    if len(xs) < 2:
        return "".join(xs)
    return f"{', '.join(xs[:-1])} {'e' if re.match(r'h?i(?!e)', llano(xs[-1])) else 'y'} {xs[-1]}"


def conocido(nombre, tabla, clase):
    if nombre not in tabla:
        parecido = difflib.get_close_matches(nombre, tabla, 1)
        ayuda = f"; ¿querías decir {parecido[0]}?" if parecido else ""
        raise ErrorGhost(f"{clase} sin declarar: {nombre}{ayuda}")
    return nombre


def exigir(condicion, forma):
    if not condicion:
        raise ErrorGhost(f"se esperaba: {forma}")


def negar(condicion, motivo):
    """Como exigir, pero el motivo ya es una frase entera."""
    if not condicion:
        raise ErrorGhost(motivo)


def nuevo(nombre, tabla, clase):
    if nombre in tabla:
        raise ErrorGhost(f"{clase} repetido: {nombre}")


def llano(texto):
    """Para comparar: sin mayúsculas, tildes ni espacios de más."""
    t = unicodedata.normalize("NFD", " ".join(texto.lower().split()))
    return "".join(c for c in t if not unicodedata.combining(c))


def limpio(s):
    return " ".join(s.replace('"', "'").split())


def entrecomillar(s):
    return s if re.fullmatch(r"[\w-]+", s) else f'"{s}"'


def sin_marca(linea):
    return linea.rstrip()[: -len(MARCA)].rstrip() if linea.rstrip().endswith(MARCA) else linea


def certeza(linea):
    """Lo que dice de la línea la marca con la que acaba."""
    final = linea.rstrip()
    return DUDOSO if final.endswith(MARCA_DUDA) else INFERIDO if final.endswith(MARCA) else CONFIRMADO


def una_linea(s):
    return " ".join(str(s).split())

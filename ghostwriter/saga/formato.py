"""El archivo .saga: qué libros junta y quién es quién en cada uno."""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost

EXTENSION = ".saga"
# Lo que abre la parte de las escenas de un libro: lo de antes es su teoría.
HISTORIA = {"escena", "capitulo", "trasfondo", "sigue"}
# Órdenes que nombran una escena en su primer argumento.
NOMBRAN_ESCENA = {"escena", "sigue", "trasfondo", "tras", "durante"}
# Lo que se declara con nombre: si dos libros lo declaran, cuenta una vez.
CON_NOMBRE = {
    "personaje",
    "lugar",
    "secreto",
    "objeto",
    "hilo",
    "suceso",
    "tipo",
    "propiedad",
    "estado",
    "institucion",
    "tema",
}
PRINCIPAL = "principal"
TOKEN = re.compile(r'(\s+|,|#.*|"[^"]*"|[^\s,"#]+)')
SIN_NOMBRES = {"historia", "capitulo", "escena", "trasfondo"}  # lo suyo entre comillas es un título
TRATOS = {"el", "la", "los", "las", "de", "del", "don", "dona", "senor", "senora", "senorita"}  # no distinguen a nadie
DEL_LIBRO = re.compile(r"·L(\d+)\b")  # «Clara·L3»: la Clara del libro 3, que es otra
ESCENA_SAGA = re.compile(r"\bL(\d+)-([^\s,.;:)»\"]+)")


@dataclass
class Libro:
    numero: int
    ruta: str
    mundo: str = PRINCIPAL


@dataclass
class Saga:
    titulo: str
    libros: list = field(default_factory=list)
    distintos: dict = field(default_factory=dict)  # número de libro -> {nombre}
    mismos: dict = field(default_factory=dict)  # otro nombre -> nombre
    seguros: dict = field(default_factory=dict)  # número de libro -> {nombre}: el escritor dice que es el de siempre

    def mundos(self):
        vistos = []
        for libro in self.libros:
            if libro.mundo not in vistos:
                vistos.append(libro.mundo)
        return vistos

    def nombre(self, n):
        """El nombre que vale en la saga: si Odette es Clara y Clara es Ana, Odette es Ana."""
        while n in self.mismos:
            n = self.mismos[n]
        return n

    def en_libro(self, n, numero):
        """Cómo se llama en la saga lo que el libro `numero` llama `n`."""
        return f"{n}·L{numero}" if n in self.distintos.get(numero, ()) else self.nombre(n)


def leer(texto):
    """Lee un archivo .saga."""
    saga, nombrados = None, []  # nombrados: (número de libro, línea que lo nombra)
    for n, linea in enumerate(texto.splitlines(), 1):
        try:
            piezas = sintaxis.trocear(linea)
            if not piezas:
                continue
            verbo, args = piezas[0][0], [pieza[0] for pieza in piezas[1:]]
            if verbo == "saga":
                sintaxis.exigir(len(args) == 1 and saga is None, 'saga "título", una vez y al principio')
                saga = Saga(args[0])
                continue
            sintaxis.exigir(saga is not None, 'la saga empieza por: saga "título"')
            if verbo not in LINEAS:
                raise ErrorGhost(f"no entiendo «{verbo}»: una saga tiene saga, libro, distinto y mismo")
            numero = LINEAS[verbo](saga, args, piezas)
            if numero is not None:
                nombrados.append((numero, n))
        except ErrorGhost as e:
            raise ErrorGhost(f"línea {n}: {e}") from None
    if saga is None:
        raise ErrorGhost('una saga empieza por: saga "título"')
    if not saga.libros:
        raise ErrorGhost('la saga no tiene libros: añade libro "archivo.ghost"')
    for numero, n in sorted(nombrados):
        if not 1 <= numero <= len(saga.libros):
            raise ErrorGhost(f"línea {n}: no hay libro {numero}")
    return saga


# Una función por cada clase de línea. Si nombra un libro por su número, lo devuelve.


def _leer_libro(saga, args, piezas):
    sintaxis.exigir(
        len(args) in (1, 3) and piezas[1][1] and (len(args) == 1 or args[1] == "mundo"),
        'libro "archivo.ghost" [mundo NOMBRE]',
    )
    ruta, mundo = args[0], args[2] if len(args) == 3 else PRINCIPAL
    sintaxis.exigir(ruta.endswith(".ghost"), "un libro es una historia .ghost")
    sintaxis.exigir(ruta not in [libro.ruta for libro in saga.libros], f"«{ruta}» ya es un libro de la saga")
    saga.libros.append(Libro(len(saga.libros) + 1, ruta, mundo))


def _leer_distinto(saga, args, _piezas):
    return _apuntar(saga.distintos, args, "distinto")


def _leer_mismo(saga, args, _piezas):
    if len(args) == 3:
        return _apuntar(saga.seguros, args, "mismo")
    sintaxis.exigir(len(args) == 2 and args[0] != args[1], "mismo NOMBRE OTRO_NOMBRE")
    nombre, otro = args
    sintaxis.exigir(otro not in saga.mismos, f"{otro} ya es otro nombre de {saga.mismos.get(otro)}")
    sintaxis.exigir(saga.nombre(nombre) != otro, f"{nombre} ya es otro nombre de {otro}")
    saga.mismos[otro] = nombre
    return None


def _apuntar(donde, args, verbo):
    sintaxis.exigir(len(args) == 3 and args[1] == "en" and args[2].isdecimal(), f"{verbo} NOMBRE en NÚMERO_DE_LIBRO")
    numero = int(args[2])
    donde.setdefault(numero, set()).add(args[0])
    return numero


LINEAS = {"libro": _leer_libro, "distinto": _leer_distinto, "mismo": _leer_mismo}


def escribir(titulo, libros):
    """El texto de una saga nueva."""
    titulo = " ".join(str(titulo or "").split()).replace('"', "'")
    if not titulo:
        raise ErrorGhost("la saga necesita un título")
    if len(libros) < 2:
        raise ErrorGhost("una saga junta al menos dos historias")
    if len(set(libros)) != len(libros):
        raise ErrorGhost("cada historia va una vez")
    return f'saga "{titulo}"\n' + "".join(f'libro "{b}"\n' for b in libros)


def ruta_libro(archivo, ruta):
    """La ruta de un libro en la carpeta de historias: en el .saga se escribe desde donde está la saga."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(archivo), ruta))


def entre_comillas(nombre):
    return f'"{nombre}"' if re.search(r'[\s,#"]', nombre) else nombre

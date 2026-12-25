"""Los libros de un mundo, unidos en una sola historia."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ghostwriter.lenguaje import lectura, peticiones, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga import referencias
from ghostwriter.saga.formato import CON_NOMBRE, HISTORIA, NOMBRAN_ESCENA, Saga


@dataclass
class Unida:
    """Los libros de un mundo unidos en un solo texto de Ghostwriter."""

    saga: Saga
    mundo: str
    texto: str
    mapa: dict  # línea del texto unido -> (número de libro, línea en ese libro)
    libros: list
    titulos: dict  # número de libro -> título
    distintos: list  # [(motivo, [(libro, línea)])]: lo que dos libros declaran distinto
    esperados: list  # [(libro, línea, verbo, args)]: lo que un libro da por hecho al empezar
    nombrados: dict  # nombre en la saga -> {cómo lo llama un libro: [números de libro]}

    def libro_de(self, escena):
        en_libro = referencias.de_escena(escena)
        return en_libro[0] if en_libro else None


def unir(saga, textos, mundo=None):
    """Une los libros de un mundo. `textos`: {ruta del libro: su texto de Ghostwriter, con las anotaciones}."""
    mundo = mundo or saga.mundos()[0]
    if mundo not in saga.mundos():
        raise ErrorGhost(f"la saga no tiene el mundo «{mundo}»")
    libros = [libro for libro in saga.libros if libro.mundo == mundo]
    union = _Union(saga)
    for libro in libros:
        union.anadir(libro, textos[libro.ruta])
    lineas = union.teoria + union.historia  # primero la teoría de todos; después, las escenas en orden
    return Unida(
        saga,
        mundo,
        "\n".join([f'historia "{saga.titulo}"', *(linea for linea, _ in lineas)]) + "\n",
        {numero: sitio for numero, (_, sitio) in enumerate(lineas, 2)},
        libros,
        union.titulos,
        union.distintos,
        union.esperados,
        union.nombrados,
    )


def leer_unida(unida):
    """La historia unida, con los errores dichos en el libro y la línea donde están."""
    try:
        return lectura.leer(unida.texto)
    except ErrorGhost as e:
        m = re.match(r"línea (\d+): (.*)", str(e), re.S)
        if m and int(m[1]) in unida.mapa:
            libro, linea = unida.mapa[int(m[1])]
            ruta = next(b.ruta for b in unida.libros if b.numero == libro)
            motivo = referencias.legible(m[2], unida.titulos, libro)
            raise ErrorGhost(f"al unir la saga, en {ruta} (libro {libro}), línea {linea}: {motivo}") from None
        raise ErrorGhost(f"al unir la saga: {e}") from None


def _clave(verbo, args):
    """Qué declara una línea de la teoría. Si dos libros declaran lo mismo, cuenta una vez."""
    if verbo in CON_NOMBRE and args:
        return verbo, args[0]
    if verbo == "sabe" and len(args) > 2 or verbo in ("vinculo", "dato") and len(args) > 1:
        return verbo, args[0], args[1]
    return None


class _Union:
    """Va añadiendo libros, en orden. Cada línea se guarda con su sitio: (número de libro, línea en ese libro)."""

    def __init__(self, saga):
        self.saga = saga
        self.teoria, self.historia = [], []  # [(línea, sitio)]
        self.titulos, self.nombrados = {}, {}
        self.distintos, self.esperados = [], []
        self.declarado = {}  # clave -> (piezas, puesto en la teoría, sitio)
        self.vistas = set()  # las piezas de cada línea de la teoría, para no repetirla
        self.sale_en = {}  # clave -> primer libro que lo declara o, si es un vínculo o un dato, que lo cambia
        self.narrador = None  # quién cuenta el libro que se está añadiendo: (línea, sitio)
        self.narradas = {}  # escena -> puesto en la historia de ese «narra», por si la escena dice otra cosa
        self.elenco = []  # de cada libro, (sus personajes, sus secretos)

    def anadir(self, libro, texto):
        numero = libro.numero
        nombres = {nombre: self.saga.nombre(nombre) for nombre in self.saga.mismos}
        nombres.update({nombre: f"{nombre}·L{numero}" for nombre in self.saga.distintos.get(numero, ())})
        self.titulos[numero] = Path(libro.ruta).stem
        self.elenco.append((set(), set()))
        en_escenas, self.narrador = False, None
        for i, linea in enumerate(texto.splitlines(), 1):
            try:
                piezas = [texto for texto, _ in sintaxis.trocear(linea)]
            except ErrorGhost as e:
                raise ErrorGhost(f"{libro.ruta}, línea {i}: {e}") from None
            if not piezas:
                continue
            verbo, args = piezas[0], piezas[1:]
            if verbo == "historia" and args:
                self.titulos[numero] = args[0]
            if verbo in ("historia", "manuscrito") or verbo == "genero" and len(args) == 1:
                continue
            if peticiones.es_una(verbo, args):
                continue  # cómo se escribe cada libro no es cosa de la saga
            if verbo in ("personaje", "lugar", "objeto") and args:
                self._apuntar_nombre(args[0], numero)
            linea = referencias.renombrar(linea, nombres)
            args = [texto for texto, _ in sintaxis.trocear(linea)][1:]
            if verbo == "mismo" and len(args) == 2 and args[0] == args[1]:
                continue  # la saga ya los tiene por uno
            en_escenas = en_escenas or verbo in HISTORIA
            if en_escenas:
                self._en_escena(verbo, args, linea, (numero, i))
            elif verbo == "narra":  # vale para las escenas de este libro, no para las de los demás
                self.narrador = (linea, (numero, i))
            elif self._dice_como_estan(verbo, args, numero):
                self.esperados.append((numero, i, verbo, args))
            else:
                self._declarar(verbo, args, linea, (numero, i))

    def _apuntar_nombre(self, nombre, numero):
        libros = self.nombrados.setdefault(self.saga.en_libro(nombre, numero), {}).setdefault(nombre, [])
        if numero not in libros:
            libros.append(numero)

    def _en_escena(self, verbo, args, linea, sitio):
        """Las escenas se llaman L2-3 (la 3 del libro 2) y los capítulos, «L2 · título»."""
        numero = sitio[0]
        if verbo in ("escena", "sigue") and args:
            self.escena = (numero, args[0])
        elif verbo == "narra" and self.escena in self.narradas:
            self.historia[self.narradas.pop(self.escena)] = ("", sitio)
        if verbo in NOMBRAN_ESCENA and args:
            linea = re.sub(
                rf'^(\s*{verbo}\s+)("?){re.escape(args[0])}\2(?=[\s,#]|$)',
                lambda m: m[1] + m[2] + referencias.id_escena(numero, args[0]) + m[2],
                linea,
                count=1,
            )
        elif verbo == "capitulo" and args:
            linea = linea.replace(f'"{args[0]}"', f'"L{numero} · {args[0]}"', 1)
        elif verbo in ("vinculo", "dato", "cambia") and len(args) > 1:
            self.sale_en.setdefault(("vinculo" if verbo == "vinculo" else "dato", args[0], args[1]), numero)
        self.historia.append((linea, sitio))
        if verbo == "escena" and self.narrador:
            self.narradas[self.escena] = len(self.historia)
            self.historia.append(self.narrador)

    def _dice_como_estan(self, verbo, args, numero):
        """¿Esta línea de la teoría de un libro posterior dice cómo están las cosas al empezar ese libro? Lo es si
        habla de algo que ya salió en un libro anterior; si es nuevo (un secreto que solo existe en este libro, o
        alguien que no estaba en los libros donde existía), es teoría."""
        salio = lambda *clave: self.sale_en.get(clave, numero) < numero
        if verbo == "sabe" and len(args) == 2:
            return any(args[0] in personas and args[1] in secretos for personas, secretos in self.elenco[:-1])
        if verbo == "objeto" and len(args) == 3:
            return salio("objeto", args[0])
        if verbo == "vinculo" and len(args) > 1 or verbo == "dato" and len(args) == 3:
            return salio(verbo, args[0], args[1])
        return False

    def _declarar(self, verbo, args, linea, sitio):
        personas, secretos = self.elenco[-1]
        if verbo in ("personaje", "secreto") and args:
            (personas if verbo == "personaje" else secretos).add(args[0])
        clave, piezas = _clave(verbo, args), tuple(sintaxis.trocear(linea))
        if clave in self.declarado:
            self._declarar_otra_vez(clave, piezas, linea, sitio)
        elif piezas not in self.vistas:
            self.vistas.add(piezas)
            if clave:
                self.declarado[clave] = (piezas, len(self.teoria), sitio)
                self.sale_en.setdefault(clave, sitio[0])
            self.teoria.append((linea, sitio))

    def _declarar_otra_vez(self, clave, piezas, linea, sitio):
        """Otro libro ya lo declaró. Si solo dice menos, nada; si dice más, vale lo de este; si no, no concuerdan."""
        antes, puesto, sitio_de_antes = self.declarado[clave]
        verbo = clave[0]
        # si solo cambia el «abierto», decide el último libro que lo nombra: es a quien le toca cerrarlo
        cambia_abierto = verbo in ("hilo", "secreto") and piezas != antes and piezas[:3] == antes[:3]
        dice_mas = verbo in CON_NOMBRE and len(piezas) > len(antes) and piezas[: len(antes)] == antes
        if cambia_abierto or dice_mas:
            self.teoria[puesto] = (linea, sitio)
            self.declarado[clave] = (piezas, puesto, sitio)
        elif piezas != antes[: len(piezas)]:
            que, uno, otro = " ".join(clave), sitio_de_antes[0], sitio[0]
            motivo = f"«{que}»: el libro {uno} y el {otro} lo declaran distinto; vale lo del libro {uno}"
            self.distintos.append((motivo, [sitio_de_antes, sitio]))

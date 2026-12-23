"""Añade a la historia lo que propone la IA, sin repetir lo que ya está anotado.

Todo entra por aprobar, con la MARCA. Las funciones que reciben el texto del .ghost devuelven (el texto nuevo, cuántos
hechos se añaden)."""

from __future__ import annotations

import re

from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.vocabulario import DE_HILO, DE_OBJETO, MARCA
from ghostwriter.manuscrito import anotaciones
from ghostwriter.taller import edicion


def _piezas(linea):
    return [pieza for pieza, _ in sintaxis.trocear(linea)]


def _por_aprobar(linea):
    return f"{linea}  {MARCA}"


def _texto(lineas):
    return "\n".join(lineas) + "\n"


def _al_final(lineas, escena, hechos):
    """Pone los hechos, por aprobar, al final de una escena (o de las fichas, si es None)."""
    _, fin = edicion.tramo(lineas, escena)
    sangria = "  " if escena else ""
    lineas[fin:fin] = [sangria + _por_aprobar(hecho) for hecho in hechos]


# Lo leído en una escena


def escena(texto, ident, hallado):
    lineas = texto.splitlines()
    desde, hasta = edicion.tramo(lineas, ident)
    nuevas = no_anotadas(hallado, lineas[desde + 1 : hasta], lectura.leer(texto).escenas.get(ident))
    _al_final(lineas, ident, nuevas)
    return _texto(lineas), len(nuevas)


def no_anotadas(lineas, actuales, escena):
    """De las líneas halladas, las que la escena no tiene ya."""
    ya, salida = {_hecho(linea) for linea in actuales}, []
    for linea in lineas:
        verbo = linea.split()[0]
        if verbo == "presentes":
            faltan = [p for p in _piezas(linea)[1:] if p not in escena.presentes]
            if faltan:
                salida.append("presentes " + ", ".join(map(sintaxis.entrecomillar, faltan)))
        elif _hecho(linea) not in ya and not _ya_dicho(verbo, escena):
            salida.append(linea)
    return salida


def _hecho(linea):
    """Lo que dice la línea, sin su cita ni su marca."""
    return " ".join(_piezas(linea.split(" | ")[0])).removesuffix(MARCA).strip()


def _ya_dicho(verbo, escena):
    """La escena ya dice dónde o cuándo pasa: lo del autor manda."""
    return verbo == "en" and escena.lugar or verbo == "cuando" and (escena.cuando or escena.sin_anio)


# Las relaciones


def relaciones(texto, halladas):
    ya = {_clave(a, tipo, b) for a, tipo, b, _ in lectura.leer(texto).relaciones}
    nuevas = []
    for linea in halladas:
        clave = _clave(*_piezas(linea)[1:4])
        if clave not in ya:
            ya.add(clave)
            nuevas.append(linea)
    lineas = texto.splitlines()
    _al_final(lineas, None, nuevas)
    return _texto(lineas), len(nuevas)


def _clave(a, tipo, b):
    """A con B es lo mismo que B con A."""
    return citas.raiz(tipo), *sorted((a, b))


# Las emociones


def sin_emocion(historia, escena):
    """Los presentes en una escena que aún no tienen emoción anotada en ella."""
    hechas = {personaje for personaje, _, _, hecho in historia.emociones if hecho.escena == escena.id}
    return [personaje for personaje in dict.fromkeys(escena.presentes) if personaje not in hechas]


def emociones(texto, halladas):
    """`halladas`: {escena: [líneas]}"""
    historia, lineas, cuantas = lectura.leer(texto), texto.splitlines(), 0
    for ident, de_escena in halladas.items():
        if ident in historia.escenas:
            faltan = sin_emocion(historia, historia.escenas[ident])
            nuevas = [linea for linea in de_escena if _piezas(linea)[1] in faltan]
            _al_final(lineas, ident, nuevas)
            cuantas += len(nuevas)
    return _texto(lineas), cuantas


# La trama: hilos, objetos, heridas, muertes y datos

DE_PERSONAS = ("muere", "sufre")


def trama(texto, fichas, hechos):
    """`fichas`: los hilos y objetos hallados. `hechos`: {escena: [líneas]}. Usa los nombres que ya usa el autor."""
    return _Trama(texto).sumar(fichas, hechos)


class _Trama:
    def __init__(self, texto):
        self.historia, self.lineas = lectura.leer(texto), texto.splitlines()
        self.nombres = {}  # (clase, nombre propuesto) -> el del autor, o None si no hay que tocarlo
        self.muertos = {args[0] for verbo, args, _, _ in self.historia.sucesos if verbo == "muere"}
        self.dichos = {_dato(personaje, que, valor) for _, personaje, que, valor, _ in self.historia.datos}

    def sumar(self, fichas, hechos):
        nuevas = [ficha for linea in fichas if (ficha := self._ficha(linea))]
        cuantos = len(nuevas)
        for ident, halladas in hechos.items():
            if ident in self.historia.escenas:
                buenas = [hecho for linea in halladas if (hecho := self._hecho(linea, ident))]
                _al_final(self.lineas, ident, buenas)
                cuantos += len(buenas)
        _al_final(self.lineas, None, nuevas)
        return _texto(self.lineas), cuantos

    def _ficha(self, linea):
        """La ficha de un hilo o un objeto, o None si el autor ya lo tiene."""
        clase, nombre, *resto = _piezas(linea)
        ya = self._hilo_igual(resto[0]) if clase == "hilo" else self._objeto_igual(nombre)
        if ya:
            self.nombres[clase, nombre] = ya if clase == "objeto" else None  # un hilo del autor no se toca
            return None
        libre, n = nombre, 2
        while libre in (self.historia.hilos if clase == "hilo" else self.historia.objetos):
            libre, n = f"{nombre}{n}", n + 1
        self.nombres[clase, nombre] = libre
        return f"{clase} {sintaxis.entrecomillar(libre)}" + (f' "{resto[0]}"' if resto else "")

    def _hilo_igual(self, pregunta):
        return next((hilo for hilo, suya in self.historia.hilos.items() if citas.parecidas(suya, pregunta)), None)

    def _objeto_igual(self, nombre):
        sin = citas.sin_articulos
        return next((objeto for objeto in self.historia.objetos if sin(objeto) == sin(nombre)), None)

    def _hecho(self, linea, ident):
        """El hecho con los nombres del autor, o None si ya está dicho."""
        dicho, _, cita = linea.partition(" | ")
        dicho, _, razon = dicho.partition(" porque ")
        verbo, *args = _piezas(dicho)
        if verbo == "dato":  # con decirlo una vez basta; si otra escena dice otra cosa, interesa verlo
            clave = _dato(*args[:3])
            nuevo = clave not in self.dichos
            self.dichos.add(clave)
            return linea if nuevo else None
        if verbo not in DE_PERSONAS:
            clase, puesto = ("hilo", DE_HILO[verbo]) if verbo in DE_HILO else ("objeto", DE_OBJETO[verbo])
            args[puesto] = self.nombres.get((clase, args[puesto]), args[puesto])
            if args[puesto] is None:
                return None
        if self._sobra(verbo, args, ident):
            return None
        return f"{verbo} {_escribir(verbo, args)}{f' porque {razon}' if razon else ''} | {cita}"

    def _sobra(self, verbo, args, ident):
        aqui = [(v, a) for v, a, _, hecho in self.historia.sucesos if hecho.escena == ident]
        if verbo == "muere" and args[0] in self.muertos or (verbo, args) in aqui:
            return True
        if verbo == "sufre":
            return any(v == "sufre" and a[0] == args[0] for v, a in aqui)
        return verbo == "muestra" and any(args[0] in a for _, a in aqui)


def _dato(personaje, que, valor):
    return personaje, sintaxis.llano(que), sintaxis.llano(valor)


def _escribir(verbo, args):
    if verbo == "sufre":
        return f'{sintaxis.entrecomillar(args[0])} "{args[1]}"'
    if verbo == "da":  # da QUIÉN QUÉ a QUIÉN
        quien, que, _, a_quien = map(sintaxis.entrecomillar, args)
        return f"{quien} {que} a {a_quien}"
    return " ".join(map(sintaxis.entrecomillar, args))


# Sin IA


def sugerir_presentes(historia, md, tramos):
    """En una escena sin «presentes», propone a los personajes declarados cuyo nombre sale en su texto. Solo es una
    propuesta: nombrar a alguien no siempre es que esté."""
    salida = []
    for ident, desde, hasta in tramos:
        escena = historia.escenas.get(ident)
        if not escena or escena.presentes:
            continue
        limpio = anotaciones.limpiar(md[desde:hasta])
        nombrados = [
            nombre for nombre in historia.personajes if re.search(rf"(?<!\w){re.escape(nombre)}(?!\w)", limpio)
        ]
        if nombrados:
            fin = desde + len(md[desde:hasta].rstrip())
            salida.append(
                {
                    "escena": ident,
                    "linea": md.count("\n", 0, fin) + 1,  # se añade tras esta línea
                    "texto": ":: presentes " + ", ".join(nombrados),
                }
            )
    return salida

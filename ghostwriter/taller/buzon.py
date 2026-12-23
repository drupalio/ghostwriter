"""Las señales de una saga, contadas a uno de sus libros."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from ghostwriter.lenguaje import frases
from ghostwriter.saga import referencias
from ghostwriter.saga.comprobacion import Aviso
from ghostwriter.saga.formato import ESCENA_SAGA
from ghostwriter.senales import decir_senales

FICHAS = ("nace", "secreto", "pregunta")  # lo que dos libros pueden declarar distinto


def id_senal(saga, mundo, tipo, clave):
    """Un nombre corto y estable para una señal: la página lo usa para saber si sigue en pie."""
    return f"{tipo}-{hashlib.sha256(json.dumps([saga, mundo, tipo, clave]).encode()).hexdigest()[:12]}"


def escena_de(aviso, numero):
    """La escena de un libro que nombra un aviso, si nombra alguna."""
    escenas = (m[2] for m in ESCENA_SAGA.finditer(f"{aviso.motivo} {aviso.escena or ''}") if int(m[1]) == numero)
    return next(escenas, None)


@dataclass
class _Choque:
    """Algo que no encaja entre libros, y qué libros cambiaron cuando empezó."""

    clave: str
    aviso: Aviso
    por: list  # archivos
    desde: str | None
    libros: set  # los números de los libros de los que habla

    def habla_de(self, clave):
        """¿Nombra lo mismo que un cambio?"""
        return re.search(rf"(?<!\w){re.escape(clave.split('|')[1])}(?!\w)", self.aviso.motivo)


@dataclass
class _Cambio:
    """Algo que usa un libro y ha cambiado otro."""

    clave: str
    texto: str
    por: list  # archivos
    desde: str | None
    escenas: list  # dónde lo usa


class Buzon:
    def __init__(self, saga, titulo, x, estado, numero):
        """`x`: la SagaUnida. `estado`: el de sus señales. `numero`: el del libro que mira."""
        self.saga, self.titulo, self.x, self.estado, self.numero = saga, titulo, x, estado, numero
        self.numeros = {x.rutas[libro.numero]: libro.numero for libro in x.unida.libros}
        self.archivo = x.rutas[numero]
        self.choques = [
            _Choque(clave, aviso, [libro for libro in o["por"] if libro in self.numeros], o["desde"], aviso.libros())
            for clave, o in estado["choques"].items()
            for aviso in x.choques.get(clave, [])
        ]

    # Lo que le llega

    def recibidas(self):
        """Lo que otro libro ha cambiado y este usa, o choca con él."""
        senales, de_fichas = [], []  # [(choque, señal)]: dos fichas que no coinciden
        for choque in self.choques:
            if choque.por and self.archivo not in choque.por and self.numero in choque.libros:
                senal = self._choque_recibido(choque)
                senales.append(senal)
                if choque.aviso.clase == "distinto":
                    de_fichas.append((choque, senal))
        grupos = {}  # lo que cambiaron los mismos libros va junto
        for cambio in self._cambios(self.archivo):
            if not self._ya_choca(cambio, self.numero):
                senal = grupos.setdefault(tuple(cambio.por), self._cambio_recibido(cambio.por))
                senal["desde"] = max(senal["desde"], cambio.desde or "")
                senal["cosas"].append({"texto": cambio.texto, "escenas": cambio.escenas})
            for choque, senal in de_fichas:  # la señal del choque dice también qué cambió
                if cambio.clave.split("|")[0] in FICHAS and choque.habla_de(cambio.clave):
                    senal["cosas"].append({"texto": cambio.texto, "escenas": []})
        return senales + list(grupos.values())

    def _choque_recibido(self, choque):
        aviso = choque.aviso
        aqui = ((linea, escena) for libro, linea, escena in aviso.sitios if libro == self.numero)
        linea, escena = next(aqui, (None, None))
        escena = escena or escena_de(aviso, self.numero)
        cosa = {
            "texto": self.x.decir(aviso.motivo, self.numero),
            "escenas": [escena] if escena else [],
            "linea": linea,
        }
        de = [self._ficha(self.numeros[archivo]) for archivo in choque.por]
        return {**self._senal("choque", choque.clave), "desde": choque.desde, "de": de, "cosas": [cosa]}

    def _cambio_recibido(self, por):
        return {
            **self._senal("cambio", "+".join(por)),
            "mundo": self.x.mundo,
            "por": por,
            "desde": "",
            "de": [self._ficha(self.numeros[archivo]) for archivo in por],
            "cosas": [],
        }

    # Lo que provoca

    def provocadas(self):
        """Lo que ha cambiado este libro y afecta a otros."""
        choques = [
            self._choque_provocado(choque)
            for choque in self.choques
            if self.archivo in choque.por and choque.libros - {self.numero}
        ]
        cambios = [self._cambio_provocado(archivo) for archivo in self.numeros if archivo != self.archivo]
        return choques + [senal for senal in cambios if senal]

    def _choque_provocado(self, choque):
        aviso, otros = choque.aviso, sorted(choque.libros - {self.numero})
        sitios = (sitio for sitio in aviso.sitios if sitio[0] != self.numero)
        libro, linea, escena = next(sitios, (otros[0], None, None))
        return {
            **self._senal("choque", choque.clave),
            "desde": choque.desde,
            "para": [self._ficha(numero) for numero in otros],
            "va": {**self._ficha(libro), "escena": escena or escena_de(aviso, libro), "linea": linea},
            "texto": self.x.decir(aviso.motivo, self.numero),
        }

    def _cambio_provocado(self, archivo):
        numero = self.numeros[archivo]
        cambios = [
            cambio
            for cambio in self._cambios(archivo)
            if self.archivo in cambio.por and not self._ya_choca(cambio, numero)
        ]
        if not cambios:
            return None
        escena = next((cambio.escenas[0] for cambio in cambios if cambio.escenas), None)
        return {
            **self._senal("cambio", archivo),
            "desde": max(cambio.desde or "" for cambio in cambios),
            "para": [self._ficha(numero)],
            "texto": "; ".join(cambio.texto for cambio in cambios),
            "va": {**self._ficha(numero), "escena": escena, "linea": None},
        }

    # Para los dos

    def _senal(self, tipo, clave):
        return {
            "saga": self.saga,
            "saga_titulo": self.titulo,
            "id": id_senal(self.saga, self.x.mundo, tipo, clave),
            "tipo": tipo,
        }

    def _ficha(self, numero):
        return {"numero": numero, "titulo": self.x.unida.titulos[numero], "archivo": self.x.rutas[numero]}

    def _cambios(self, archivo):
        """Lo que otros han cambiado de lo que usa un libro, y su escritor aún no ha mirado."""
        visto, ahora = self.estado["visto"].get(archivo, {}), self.x.leen.get(archivo, {})
        titulos, historia = self.x.unida.titulos, self.x.nucleo.historia
        cambios = []
        for clave, o in self.estado["origen"].get(archivo, {}).items():
            texto = decir_senales.decir(clave, visto.get(clave), ahora.get(clave), historia, _vinculo)
            cambios.append(
                _Cambio(
                    clave,
                    referencias.legible(texto, titulos, self.numeros[archivo]),
                    [libro for libro in o["por"] if libro in self.numeros],
                    o["desde"],
                    self.x.donde.get(archivo, {}).get(clave, []),
                )
            )
        return cambios

    def _ya_choca(self, cambio, numero):
        """El mismo cambio ha provocado un choque que lo dice: no se repite."""
        return any(
            numero in choque.libros and set(cambio.por) & set(choque.por) and choque.habla_de(cambio.clave)
            for choque in self.choques
        )


def _vinculo(de, hacia, valores):
    return frases.vinculo([de, hacia, *(str(x) for par in valores.items() for x in par)])

"""Los libros de cada saga, unidos y comprobados."""

from __future__ import annotations

import hashlib
from functools import cached_property

from ghostwriter.grafo.grafo import Grafo
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.saga import comprobacion, formato, quien, referencias, union
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.senales import senales, uso

MAXIMO = 8  # sagas unidas que se recuerdan


class SagaUnida:
    """Los libros de un mundo de la saga, unidos en una historia, con su núcleo, sus avisos y su grafo."""

    def __init__(self, nombre, saga, mundo, rutas, textos, prosas):
        """`rutas`: {número de libro: su archivo}, de todos los mundos. `textos` ({ruta en la saga: texto}) y `prosas`
        ({número de libro: manuscrito}), solo de los libros de este."""
        self.saga, self.mundo, self.rutas, self.textos = saga, mundo, rutas, textos
        self.unida = union.unir(saga, textos, mundo)
        self.nucleo = Nucleo(union.leer_unida(self.unida))
        historias = {libro.numero: lectura.leer(textos[libro.ruta]) for libro in self.unida.libros}
        solos = {numero: Nucleo(historia) for numero, historia in historias.items()}
        ven = {numero: comprobacion.lo_que_ve(solo) for numero, solo in solos.items()}
        limpias = {numero: anotaciones.limpiar(md) for numero, md in prosas.items() if md}
        prosa = {
            referencias.id_escena(numero, escena): texto
            for numero, md in limpias.items()
            for escena, texto in partes.partir(md)
        }
        self.avisos = comprobacion.comprobar(self.unida, self.nucleo, ven)
        self.dudas = quien.tocayos(self.unida, self.nucleo, historias, limpias)
        self.grafo = Grafo(self.nucleo, prosa, nombre, self.unida, rutas)
        # las contradicciones de cada libro por su cuenta
        self.propias = {
            numero: [referencias.con_trasfondos(c.regla.motivo, _titulos(solo)) for c in solo.conflictos]
            for numero, solo in solos.items()
        }

    def decir(self, motivo, libro=None):
        """Un motivo con las escenas y los trasfondos dichos como los lee el escritor, desde un libro o desde fuera."""
        return referencias.legible(motivo, self.unida.titulos, libro, self.nucleo.historia.trasfondos)

    def con_libro(self, ruta, texto):
        """(la saga unida, su núcleo) con otro texto para uno de sus libros."""
        if self.textos[ruta] == texto:
            return self.unida, self.nucleo
        unida = union.unir(self.saga, {**self.textos, ruta: texto}, self.mundo)
        return unida, Nucleo(union.leer_unida(unida))

    # Para las señales

    @cached_property
    def _uso(self):
        leen, donde = uso.lecturas(self.unida, self.nucleo, self.grafo)
        por_archivo = lambda x: {self.rutas[numero]: valor for numero, valor in x.items()}
        return por_archivo(leen), por_archivo(donde)

    @property
    def leen(self):
        """{archivo: {clave: valor}}: lo que cada libro usa de los demás."""
        return self._uso[0]

    @property
    def donde(self):
        """{archivo: {clave: [escenas]}}: dónde lo usa."""
        return self._uso[1]

    def clave(self, aviso):
        return senales.clave_choque(aviso, self.rutas, self.unida.titulos)

    @cached_property
    def choques(self):
        """{clave: [avisos]}"""
        choques = {}
        for aviso in self.avisos:
            choques.setdefault(self.clave(aviso), []).append(aviso)
        return choques

    @cached_property
    def huellas(self):
        """{archivo: huella de sus hechos}"""
        return {
            self.rutas[libro.numero]: hashlib.sha256(self.textos[libro.ruta].encode()).hexdigest()[:16]
            for libro in self.unida.libros
        }


def _titulos(nucleo):
    return {ident: f"«{escena.titulo}»" for ident, escena in nucleo.historia.trasfondos.items()}


class Sagas:
    """Las sagas de la carpeta. Cada una se une de nuevo solo si ha cambiado alguno de sus libros."""

    def __init__(self, carpeta, biblioteca):
        self.carpeta, self.biblioteca = carpeta, biblioteca
        self.memoria = {}  # (saga, mundo) -> (lo leído, SagaUnida)

    def unida(self, nombre, mundo=None):
        """La SagaUnida de un mundo (el primero, si no se dice)."""
        crudo = self.carpeta.ruta(nombre, EXTENSION).read_text(encoding="utf-8")
        saga = formato.leer(crudo)
        mundo = mundo or saga.mundos()[0]
        if mundo not in saga.mundos():
            raise ErrorGhost(f"la saga no tiene el mundo «{mundo}»")
        rutas = {libro.numero: formato.ruta_libro(nombre, libro.ruta) for libro in saga.libros}
        textos, prosas = {}, {}
        hay = self.carpeta.listar(".ghost")
        for libro in saga.libros:
            if rutas[libro.numero] not in hay:
                raise ErrorGhost(f"la saga nombra el libro {libro.ruta}, y no está en la carpeta")
            if libro.mundo == mundo:
                texto, _, md = self.biblioteca.todo(self.carpeta.raiz / rutas[libro.numero])
                textos[libro.ruta], prosas[libro.numero] = texto, md
        leido = (crudo, tuple(sorted(textos.items())))
        antes, unida = self.memoria.get((nombre, mundo), (None, None))
        if antes != leido:
            unida = SagaUnida(nombre, saga, mundo, rutas, textos, prosas)
            if len(self.memoria) > MAXIMO:
                self.memoria.clear()
            self.memoria[(nombre, mundo)] = (leido, unida)
        return unida

    def de_libro(self, nombre):
        """Las sagas de la carpeta que tienen este libro: [(saga, número de libro, mundo, título de la saga)]."""
        salida = []
        for archivo in self.carpeta.listar(EXTENSION):
            try:
                saga = formato.leer((self.carpeta.raiz / archivo).read_text(encoding="utf-8"))
            except (ErrorGhost, OSError, UnicodeDecodeError):
                continue
            for libro in saga.libros:
                if formato.ruta_libro(archivo, libro.ruta) == nombre:
                    salida.append((archivo, libro.numero, libro.mundo, saga.titulo))
        return salida

    def companeros(self, nombre):
        """(la primera saga que tiene este libro, los demás libros de su mundo), o (None, []) si va por libre."""
        for archivo, _, mundo, _ in self.de_libro(nombre):
            saga = formato.leer((self.carpeta.raiz / archivo).read_text(encoding="utf-8"))
            rutas = [formato.ruta_libro(archivo, libro.ruta) for libro in saga.libros if libro.mundo == mundo]
            return archivo, [ruta for ruta in rutas if ruta != nombre]
        return None, []

    def resueltos(self, nombre, texto, nucleo):
        """Lo que este libro deja sin explicar a solas y explican los demás libros de sus sagas: {motivo: saga}. El
        texto puede ser el del editor, sin guardar todavía."""
        salida = {}
        if not (nucleo.sin_explicar or nucleo.abiertos):
            return salida
        for archivo, numero, mundo, titulo in self.de_libro(nombre):
            try:
                x = self.unida(archivo, mundo)
                ruta = next(libro.ruta for libro in x.unida.libros if libro.numero == numero)
                unida, junto = x.con_libro(ruta, texto)
            except (ErrorGhost, OSError):
                continue  # si la saga no se puede leer, el libro avisa de todo lo suyo
            for motivo in comprobacion.resueltos(unida, junto, numero, nucleo):
                salida.setdefault(motivo, titulo)
        return salida

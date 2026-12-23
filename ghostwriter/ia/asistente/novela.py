"""Lo que el asistente sabe de la novela: una foto de su grafo. Solo se lee."""

from __future__ import annotations

import re

from ghostwriter.grafo import para_ia, tiempo
from ghostwriter.ia.asistente import textos
from ghostwriter.ia.asistente.textos import ORDEN, TOPE_CATALOGO
from ghostwriter.lenguaje import sintaxis
from ghostwriter.saga import referencias
from ghostwriter.saga.formato import EXTENSION


class Novela:
    def __init__(self, taller, archivo, mundo=None):
        self.taller, self.archivo, self.mundo = taller, archivo, mundo
        self.es_saga = archivo.endswith(EXTENSION)
        with taller.turno:  # Z3, de uno en uno; entre consulta y consulta, la app sigue atendiendo
            grafo = taller.grafos.de_historia(archivo, mundo)
        self.nodos, self.aristas = dict(grafo.nodos), list(grafo.aristas)
        self.lectura, self.cronologia = list(grafo.lectura), list(grafo.cronologia)
        self.prosa = grafo.prosa
        self.libros = {nodo["numero"]: nodo for nodo in self.nodos.values() if nodo["tipo"] == "libro"}
        self.escenas = {nodo["clave"] for nodo in self.nodos.values() if nodo["tipo"] == "escena"}
        self.nombrados, self.epocas, self.dudosos = {}, {}, {}
        if grafo.saga:
            self.nombrados = grafo.saga.nombrados  # {personaje: {nombre: libros que lo llaman así}}
            epocas = {libro.numero: tiempo.epoca(grafo, libro.numero) for libro in grafo.saga.libros}
            self.epocas = {numero: epoca for numero, epoca in epocas.items() if epoca}
        if self.es_saga:
            dudas = taller.sagas.unida(archivo, mundo).dudas
            self.dudosos = {nombre: motivo for nombre, _, motivo, _ in dudas}  # ¿uno o dos con el mismo nombre?

    def de_tipo(self, *tipos):
        return [ident for ident, nodo in self.nodos.items() if nodo["tipo"] in tipos]

    def nombre(self, ident):
        nodo = self.nodos[ident]
        if not self.es_saga:
            return nodo["nombre"]
        codigo = r"^L\d+-" if nodo["tipo"] == "escena" else r"^L\d+ · "
        return referencias.legible(re.sub(codigo, "", nodo["nombre"]), {})

    def nombres(self, ident):
        """Todos los que tiene: «Emilio» en un libro y «el Narrador» en otro."""
        return [self.nodos[ident]["clave"], *self.nodos[ident].get("tambien", ())]

    def titulo(self, ident):
        """El nombre de una escena sin su número."""
        return re.sub(r"^\S+\. ", "", self.nombre(ident))

    def puesto(self, escena):
        """El sitio de una escena en el libro; un trasfondo va justo después de la última escena que le precede."""
        if escena in self.lectura:
            return self.lectura.index(escena), 0
        antes = [otra for otra in self.cronologia[: self.cronologia.index(escena)] if otra in self.lectura]
        return (self.lectura.index(antes[-1]) if antes else -1), 1

    def libros_por_epoca(self):
        """Los números de los libros, del que pasa antes al que pasa después."""
        return sorted(self.epocas, key=self.epocas.get)

    def catalogo(self):
        """Cada cosa con su identificador, para que el modelo no tenga que adivinarlo. Las escenas, al final: si no
        caben todas, ya las encontrará con «buscar»."""
        lineas = [f"La novela es «{self.nodos['historia']['nombre']}». Identificadores:"]
        if len(self.epocas) > 1:
            orden = ", ".join(map(str, self.libros_por_epoca()))
            lineas.append(f"Los libros se leen por su número; por cuándo pasan, van así: {orden}.")
        lineas += [self._entrada(ident) for tipo in ORDEN for ident in self.de_tipo(tipo)]
        return textos.recortar("\n".join(lineas), TOPE_CATALOGO)

    def _entrada(self, ident):
        nodo = self.nodos[ident]
        nombre = self.titulo(ident) if nodo["tipo"] == "escena" else self.nombre(ident)  # el número ya está en el id
        entrada = f"[{ident}]" + ("" if nombre == nodo["clave"] else f" {nombre}")
        if nodo.get("tambien"):
            entrada += f" (también se llama {sintaxis.con_y(nodo['tambien'])})"
        if nodo["tipo"] == "libro" and nodo["numero"] in self.epocas:
            entrada += f" ({para_ia.decir_epoca(self.epocas[nodo['numero']]).lower()})"
        return entrada

"""Un proyecto comprobado por el núcleo: de aquí salen las respuestas del arnés."""

from __future__ import annotations

import json
from collections import Counter
from functools import cached_property

from ghostwriter.arnes import respuestas, texto
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones
from ghostwriter.nucleo import cumplimiento
from ghostwriter.revision import imagenes
from ghostwriter.revision.cuaderno import Cuaderno
from ghostwriter.textos import avisos as avisos_del_texto
from ghostwriter.textos.lo_pedido import LE_FALTA, NO_LLEVA
from ghostwriter.textos.los_datos import POR_COMPROBAR, POR_RELLENAR, SIN_USAR

# los avisos con los que el libro no compila
BLOQUEAN = ("contradiccion", "sin_explicar", "sin_resolver", "cita", *avisos_del_texto.BLOQUEAN)


class NoSeLee(ErrorGhost):
    """La teoría o una anotación del texto están mal escritas. `donde` dice el error y su sitio."""

    def __init__(self, donde):
        super().__init__(json.dumps(donde, ensure_ascii=False))
        self.donde = donde


class Libro:
    def __init__(self, taller, proyecto):
        self.taller, self.proyecto = taller, proyecto
        self.prosas = texto.partir(proyecto.md)
        self.junto, self.origen = anotaciones.combinar(proyecto.ghost, proyecto.md)
        try:
            self.nucleo = taller.biblioteca.nucleo(self.junto)
        except ErrorGhost as e:
            raise NoSeLee(respuestas.donde(str(e), proyecto.ghost, proyecto.md, self.origen)) from None
        self.historia = self.nucleo.historia
        self.escenas = self.nucleo.libro.escenas

    @cached_property
    def resueltos(self):
        """Si el libro es de una saga, lo que a solas no se explica y los demás libros sí."""
        return self.taller.sagas.resueltos(self.proyecto.archivo, self.junto, self.nucleo)

    @property
    def carpeta(self):
        """La de la historia, también si esto es su borrador: ahí están sus documentos."""
        return (self.taller.carpeta.raiz / self.proyecto.archivo).parent

    @cached_property
    def del_texto(self):
        """Lo que no cuadra según su género: datos sin fuente, versos que no miden."""
        return avisos_del_texto.comprobar(self.historia, self.proyecto.md, self.carpeta)

    @cached_property
    def avisos(self):
        return respuestas.avisos(
            self.proyecto.ruta_ghost.parent, self.nucleo, self.origen, self.resueltos, self.del_texto
        )

    def avisos_de(self, escena):
        return [aviso for aviso in self.avisos if any(hecho["escena"] == escena for hecho in aviso["hechos"])]

    @cached_property
    def pendiente(self):
        return respuestas.pendiente(self.nucleo, self.resueltos, self.del_texto)

    @property
    def compila(self):
        return not any(aviso["clase"] in BLOQUEAN for aviso in self.avisos)

    @property
    def cuaderno(self):
        suyo = self.proyecto
        return Cuaderno(suyo.ruta_ghost.parent, suyo.nombre, self.historia, self.prosas, suyo.ghost)

    def hallazgos(self, escena=None):
        """(lo que queda por pulir, las escenas sin revisar con IA)."""
        return self.cuaderno.abiertos(escena)

    def le_falta(self, escena):
        """Lo que su clase lleva siempre al final y esa escena no tiene: la moraleja de una fábula."""
        return self._de_clase((LE_FALTA,), escena)

    def no_lleva(self, escena):
        """Lo que tendría que estar dentro y no está: el saludo de una carta, un dato del autor."""
        return self._de_clase((NO_LLEVA, SIN_USAR), escena)

    def del_autor(self, escena):
        """Lo que solo sabe el autor: un hueco por rellenar, unas medidas por comprobar."""
        return self._de_clase((POR_RELLENAR, POR_COMPROBAR), escena)

    def _de_clase(self, clases, escena):
        decir = self.historia.genero.decir
        return [decir(uno.motivo) for uno in self.del_texto if uno.clase in clases and uno.parte == escena]

    def plan(self, escena):
        """Lo que la escena tiene que contar, y si ya lo cuenta."""
        datos = self.historia.escenas[escena]
        return [
            {"hecho": " ".join(piezas), "cumplido": cumplimiento.cumplido(piezas, datos.lineas, self.historia.ideas)}
            for piezas, _ in datos.debe
        ]

    def ya_se_sabe(self, escena):
        """Los secretos que el lector conoce al empezar una escena, y los que le cuentan en ella."""
        dichas = {pieza for _, _, hecho in self.historia.escenas[escena].lineas for pieza in hecho.texto.split()}
        return dichas & set(self.historia.secretos) | set(self.nucleo.lector[escena]["sabe"])

    def gastadas(self, escena):
        """Las imágenes que ya han salido en muchas de las demás escenas, también de las que van detrás: al escribir otra vez la
        primera, el resto del libro ya está."""
        return imagenes.gastadas(self._las_demas(escena), self.historia)

    def de_siempre(self, escena):
        """Las palabras que salen en casi todas las escenas de al lado."""
        return imagenes.de_siempre(self._las_demas(escena), self.historia)

    def _las_demas(self, escena):
        """{escena: texto}, de la más lejana a la de al lado."""
        orden = list(self.historia.escenas)
        lejos = {otra: abs(orden.index(otra) - orden.index(escena)) for otra in orden if otra in self.prosas}
        return {otra: self.prosas[otra] for otra in sorted(lejos, key=lejos.get, reverse=True) if otra != escena}

    def otros_libros(self):
        """Las señales entre los libros de sus sagas: a qué libros afecta lo que cambia este, y qué le afecta de
        ellos."""
        salida = respuestas.senales(self.taller.senales.de_libro(self.proyecto.archivo))
        return {"otros_libros": salida} if salida else {}

    def tras_escribir(self, escena, prosa):
        """Lo que se le contesta a quien acaba de escribir una escena."""
        aqui = self.avisos_de(escena)
        return {
            "escena": escena,
            "palabras": len(anotaciones.limpiar(prosa).split()),
            "compila": self.compila,
            "en_esta_escena": aqui,
            "en_otras_escenas": len(self.avisos) - len(aqui),
            "le_falta": self.le_falta(escena),
            "no_lleva": self.no_lleva(escena),
            "plan": self.plan(escena),
            "pistas": respuestas.pistas(self.nucleo, escena, prosa, self.origen) if prosa else [],
            "estilo": self.hallazgos(escena)[0] if prosa else [],
            "revisar": "Cuando la escena esté terminada, pásale «revisar»: el auditor y el crítico." if prosa else None,
            "siguiente": next((ident for ident in self.escenas if ident not in self.prosas), None),
            **self.otros_libros(),
        }

    def informe(self):
        """El estado del libro entero."""
        escenas = [self._escena(escena) for escena in self.escenas.values()]
        abiertos, sin_revisar = self.hallazgos()
        completa = self.compila and not self.pendiente
        pulida = not abiertos and not sin_revisar
        return {
            "titulo": self.historia.titulo,
            "compila": self.compila,
            "completa": completa,
            "terminado": completa and pulida and all(escena["escrita"] for escena in escenas),
            "revision": {
                "abiertos": len(abiertos),
                "por_tipo": dict(Counter(hallazgo["tipo"] for hallazgo in abiertos)),
                "sin_revisar": sin_revisar,
                "ecos": [hallazgo for hallazgo in abiertos if hallazgo["escena"] is None],
            },
            "palabras": sum(escena["palabras"] for escena in escenas),
            "escritas": sum(escena["escrita"] for escena in escenas),
            "escenas_en_plan": len(escenas),
            "avisos": self.avisos,
            "pendiente": self.pendiente,
            "intencionales": [
                f"{choque.regla.motivo}. Motivo (escena {escena}): {motivo}"
                for choque, escena, motivo in self.nucleo.intencionales
            ],
            "escenas": escenas,
            **self.otros_libros(),
        }

    def _escena(self, escena):
        return {
            "escena": escena.id,
            "titulo": escena.titulo,
            "capitulo": escena.capitulo,
            "escrita": escena.id in self.prosas,
            "palabras": len(anotaciones.limpiar(self.prosas.get(escena.id, "")).split()),
            "falta": [falta for ident, falta, _ in self.nucleo.por_escribir if ident == escena.id],
        }

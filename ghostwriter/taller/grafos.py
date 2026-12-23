"""Las vistas del grafo de una historia o de una saga."""

from __future__ import annotations

from ghostwriter.grafo import formatos, frases, palabras
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.grafo.filtro import Filtro
from ghostwriter.grafo.formatos import EXPORTADORES
from ghostwriter.grafo.grafo import Grafo
from ghostwriter.grafo.vistas import historial, revisar
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.saga.formato import DEL_LIBRO, EXTENSION
from ghostwriter.versiones import repositorio

ENTRE_VERSIONES = ("revisar", "historial")  # las vistas que comparan con versiones guardadas
VERSIONES = 30  # cuántas se miran
MAXIMO = 40  # grafos de versiones que se recuerdan
SIN_VERSIONES = (
    "Aún no hay ninguna versión guardada con la que comparar. Guarda una en "
    "Archivo → Versiones y, cuando cambies algo, mira aquí qué hay que releer."
)


def _es_saga(nombre):
    return str(nombre).endswith(EXTENSION)


class Grafos:
    """Las vistas del grafo de una historia o de una saga."""

    def __init__(self, carpeta, biblioteca, sagas, versiones):
        self.carpeta, self.biblioteca, self.sagas, self.versiones = carpeta, biblioteca, sagas, versiones
        self.memoria = (None, None)  # ((historia, texto), su grafo)
        self.por_version = {}  # (historia, versión) -> grafo: una versión guardada no cambia

    # Los grafos

    def de_historia(self, nombre, mundo=None):
        if _es_saga(nombre):
            return self.sagas.unida(nombre, mundo).grafo
        texto, _, md = self.biblioteca.todo(self.carpeta.ruta(nombre))
        if self.memoria[0] != (nombre, texto):
            self.memoria = ((nombre, texto), _grafo(self.biblioteca.nucleo(texto), md, nombre))
        return self.memoria[1]

    def de_version(self, nombre, version):
        """El grafo de una versión guardada, leído de lo que guardó (el .ghost y su texto)."""
        clave = (nombre, version)
        if clave not in self.por_version:
            archivos = self.versiones.contenido(nombre, version)
            if nombre not in archivos:
                raise ErrorGrafo("esa versión no tiene esta historia")
            md = next((datos for archivo, datos in archivos.items() if archivo.endswith(".md")), b"").decode("utf-8")
            texto, _, md = self.biblioteca.todo(self.carpeta.ruta(nombre), archivos[nombre].decode("utf-8"), md)
            try:
                nucleo = Nucleo(lectura.leer(texto))
            except ErrorGhost as e:
                raise ErrorGrafo(f"esa versión no se puede leer: {e}") from None
            if len(self.por_version) >= MAXIMO:
                self.por_version.clear()
            self.por_version[clave] = _grafo(nucleo, md, nombre)
        return self.por_version[clave]

    # Lo que pide la app

    def ver(self, pide):
        """Una vista. `q`: archivo, vista, args, desde, hasta, ocultar, profundidad y, si hace falta, mundo o versión."""
        filtro = Filtro(pide.get("desde"), pide.get("hasta"), pide.get("ocultar", ""), pide.get("profundidad", 1))
        nombre, vista, args = pide["archivo"], pide.get("vista") or "historia", pide.get("args") or None
        if _es_saga(nombre):
            return self._ver_saga(nombre, vista, args, filtro, pide.get("mundo"))
        if vista in ENTRE_VERSIONES:
            return self._ver_entre_versiones(nombre, vista, args, filtro, pide.get("version"))
        return self.de_historia(nombre).ver(vista, args, filtro)

    def buscar(self, pide):
        hallado = self.de_historia(pide["archivo"], pide.get("mundo")).buscar(pide.get("q", ""))
        return [{**nodo, "nombre": DEL_LIBRO.sub(r" (del libro \1)", nodo["nombre"])} for nodo in hallado]

    def exportar(self, pide):
        if pide.get("formato") not in EXPORTADORES:
            raise ErrorGrafo(f"no sé exportar a «{pide.get('formato')}»")
        return formatos.exportar(self.ver(pide), pide["formato"]).encode()

    # Entre versiones

    def _ver_entre_versiones(self, nombre, vista, args, filtro, version):
        self.carpeta.ruta(nombre)
        guardadas = [] if repositorio.sin_git() else self.versiones.lista(nombre)
        ahora = self.de_historia(nombre)
        if vista == "historial":
            viejas = [
                (v["titulo"], v["cuando"], self.de_version(nombre, v["id"])) for v in reversed(guardadas[:VERSIONES])
            ]
            return ahora.terminar(historial.historial(args, viejas, ahora, filtro), vista, args, filtro)
        if not version and not guardadas:
            raise ErrorGrafo(SIN_VERSIONES)
        base = next((v for v in guardadas if version in (None, "", v["id"])), None)
        if base is None:
            raise ErrorGrafo("no encuentro esa versión")
        desde = f"{base['titulo']}, {base['cuando']}"
        datos = revisar.revisar(self.de_version(nombre, base["id"]), ahora, desde, filtro)
        datos["version"] = base["id"]
        datos["versiones"] = [{k: v[k] for k in ("id", "titulo", "cuando")} for v in guardadas[:VERSIONES]]
        return ahora.terminar(datos, vista, args, filtro)

    # De una saga

    def _ver_saga(self, nombre, vista, args, filtro, mundo):
        if vista in ENTRE_VERSIONES:
            raise ErrorGrafo("Las versiones se guardan por libro: abre uno de sus libros para ver qué cambió.")
        x = self.sagas.unida(nombre, mundo)
        datos = {**x.grafo.ver(vista, args, filtro), "mundo": x.mundo}
        if vista == "historia":
            mundos = [_bloque_mundos(x)] if len(x.saga.mundos()) > 1 else []
            datos["bloques"] = [_bloque_entre_libros(x), *mundos, *datos["bloques"]]
        return datos


def _grafo(nucleo, md, nombre):
    prosa = dict(partes.partir(anotaciones.limpiar(md))) if md and nucleo.libro.manuscrito else {}
    return Grafo(nucleo, prosa, nombre)


def _bloque_mundos(leida):
    lineas = []
    for mundo in leida.saga.mundos():
        libros = sum(libro.mundo == mundo for libro in leida.saga.libros)
        enlace = {"t": mundo, "mundo": mundo} if mundo != leida.mundo else f"{mundo} (el que ves)"
        lineas.append([enlace, f" · {palabras.cuantos(libros, 'libro')}"])
    return {"h": "Mundos", "lineas": lineas}


def _bloque_entre_libros(leida):
    """Lo que no encaja entre los libros, con enlaces para ir a arreglarlo."""
    lineas = [_linea_aviso(leida, aviso) for aviso in leida.avisos]
    return {
        "h": f"Entre libros · {palabras.cuantos(len(lineas), 'aviso')}",
        "lineas": lineas or [["Los libros encajan entre sí."]],
        "aviso": bool(lineas),
    }


def _linea_aviso(leida, aviso):
    linea = [leida.decir(aviso.motivo)]
    if aviso.escena and leida.grafo.id_escena(aviso.escena) in leida.grafo.nodos:
        texto = leida.decir(f"ir a la escena {aviso.escena}")
        linea += [" · ", frases.ir(leida.grafo, leida.grafo.id_escena(aviso.escena), texto)]
    sitios = {}  # (libro, escena) -> la primera línea que interviene
    for libro, numero, escena in aviso.sitios:
        sitios.setdefault((libro, escena), numero)
    for (libro, escena), numero in sitios.items():
        donde = f"libro {libro}, " + (f"escena {escena}" if escena else "fichas")
        linea.append({"t": donde, "editar": [escena, numero, leida.rutas[libro]]})
    return linea

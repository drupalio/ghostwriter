"""La pantalla de una saga: sus libros, quién es quién y lo que no encaja."""

from __future__ import annotations

import posixpath
import re
from pathlib import Path

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.saga import comprobacion, edicion, formato, quien, referencias
from ghostwriter.saga.comprobacion import SEPARALOS
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.taller import buzon

CLASES = ("choque", "hueco", "abierto")  # las que la app enseña aparte; lo demás es un choque
TIPOS = {"estado": "estado al empezar", "distinto": "declaración"}
DATOS = ("titulo", "orden", "numero", "mundo", "nombre", "otro")  # lo que lleva la petición de un cambio


class PantallaSaga:
    """Una saga se abre para ordenar sus libros y mirarla (en el grafo); escribir se hace en cada libro."""

    def __init__(self, carpeta, historial, biblioteca, sagas, senales):
        self.carpeta, self.historial, self.biblioteca = carpeta, historial, biblioteca
        self.sagas, self.senales = sagas, senales

    def ver(self, nombre):
        """Si no se puede comprobar (falta un libro, o uno tiene un error), se abre igual y lo dice: desde ahí se
        arregla."""
        saga = formato.leer(self.carpeta.ruta(nombre, EXTENSION).read_text(encoding="utf-8"))
        rutas = {libro.numero: formato.ruta_libro(nombre, libro.ruta) for libro in saga.libros}
        historias, fallos = self._leer_libros(rutas)
        try:
            pulsos = [self.senales.pulso(nombre, mundo) for mundo in saga.mundos()]  # cada mundo, por su lado
            error = None
        except ErrorGhost as e:
            pulsos, error = [], str(e)
        nucleo = pulsos[0][0].nucleo if pulsos else None
        return {
            "archivo": nombre,
            "titulo": saga.titulo,
            "deshacer": bool(self.historial.previos(nombre)),
            "hechos": [],
            "avisos": [_aviso(x, estado, aviso) for x, estado in pulsos for aviso in x.avisos],
            "versiones": {"borrador": None, "aviso": None},
            "escenas": [{"id": e.id, "titulo": e.titulo} for e in nucleo.libro.escenas.values()] if nucleo else [],
            "origen": None,
            "word": None,
            "personajes": list(nucleo.historia.personajes) if nucleo else [],
            "saga": {
                "mundo": saga.mundos()[0],
                "mundos": saga.mundos(),
                "error": error,
                "dudas": [_duda(x, *duda) for x, _ in pulsos for duda in x.dudas],
                "quien": {mundo: quien.quien_es_quien(saga, historias, mundo) for mundo in saga.mundos()},
                "libros": [
                    self._libro(nombre, libro, rutas[libro.numero], historias, fallos, pulsos) for libro in saga.libros
                ],
            },
        }

    def _leer_libros(self, rutas):
        """({número: su historia}, {número: por qué no se puede leer})"""
        historias, fallos = {}, {}
        hay = self.carpeta.listar(".ghost")
        for numero, ruta in rutas.items():
            if ruta not in hay:
                fallos[numero] = "No está en la carpeta"
                continue
            try:
                historias[numero] = lectura.leer(self.biblioteca.todo(self.carpeta.raiz / ruta)[0])
            except ErrorGhost as e:
                fallos[numero] = f"Tiene un error: {e}"
        return historias, fallos

    def _libro(self, saga, libro, ruta, historias, fallos, pulsos):
        numero, historia = libro.numero, historias.get(libro.numero)
        falta = historia is None and ruta not in self.carpeta.listar(".ghost")
        con_titulo = historia and historia.titulo != "Sin título"
        propias = [motivo for x, _ in pulsos for motivo in x.propias.get(numero, [])]
        recibidas = self.senales.de_libro(ruta, False)["recibidas"] if pulsos and not falta else []
        return {
            "numero": numero,
            "archivo": ruta,
            "mundo": libro.mundo,
            "titulo": historia.titulo if con_titulo else Path(ruta).stem,
            "falta": falta,
            "fallo": fallos.get(numero),
            "contradicciones": propias,
            "senales": sum(senal["saga"] == saga for senal in recibidas),
            "escenas": len(historia.escenas) if historia else 0,
        }

    def cambiar(self, d):
        """Un cambio de la pantalla de la saga. No se guarda si con él los libros dejan de poder leerse juntos."""
        nombre, accion = d["archivo"], d["accion"]
        ruta = self.carpeta.ruta(nombre, EXTENSION)
        if accion == "deshacer":
            self.historial.deshacer(nombre)
            return self.ver(nombre)
        datos = {clave: d[clave] for clave in DATOS if clave in d}
        if accion == "anadir":
            self.carpeta.ruta(d["libro"])
            datos["ruta"] = posixpath.relpath(d["libro"], posixpath.dirname(nombre) or ".")
        antes = ruta.read_text(encoding="utf-8")
        nuevo = edicion.cambiar(antes, accion, **datos)
        iba_bien = self.ver(nombre)["saga"]["error"] is None
        self.historial.guardar(nombre, [(ruta, antes, nuevo)])
        saga = self.ver(nombre)
        error = saga["saga"]["error"]
        if iba_bien and error:
            self.historial.deshacer(nombre)
            raise ErrorGhost(f"No lo he cambiado, porque así no se pueden leer los libros juntos: {error}")
        return saga

    def crear(self, d):
        titulo = sintaxis.limpio(d.get("titulo") or "")
        libros = [str(libro) for libro in d.get("libros") or []]
        for libro in libros:
            self.carpeta.ruta(libro)
        texto = formato.escribir(titulo, libros)
        nombre = re.sub(r"[^\w-]+", "-", titulo.lower()).strip("-") + EXTENSION
        destino = self.carpeta.raiz / nombre
        if destino.exists():
            raise ErrorGhost(f"ya existe una saga llamada {nombre}")
        formato.leer(texto)
        destino.write_text(texto, encoding="utf-8")
        return self.ver(nombre)

    def avisos_en(self, nombre, frases_de):
        """Lo que no encaja con los otros libros de sus sagas, dicho desde este libro. `frases_de`: {línea: su hecho,
        en español}."""
        avisos = []
        for saga, numero, mundo, titulo in self.sagas.de_libro(nombre):
            try:
                x, estado = self.senales.pulso(saga, mundo)
            except (ErrorGhost, OSError) as e:
                avisos.append(_en_un_libro("saga", f"No se puede comprobar la saga {saga}: {e}"))
                continue
            comun = {"saga": saga, "saga_titulo": titulo, "libro": numero}
            for aviso in x.avisos:
                aqui = [(linea, escena) for libro, linea, escena in aviso.sitios if libro == numero]
                if aqui:
                    avisos.append({**_visto_aqui(x, aviso, numero, aqui, frases_de), **comun})
                elif nombre in estado["choques"].get(x.clave(aviso), {}).get("por", ()):
                    avisos.append({**_provocado_aqui(x, aviso, numero), **comun})
        return avisos


# Los avisos, vistos desde la saga y desde un libro


def _aviso(leida, estado, aviso):
    por = estado["choques"].get(leida.clave(aviso), {}).get("por", ())
    return {
        "clase": aviso.clase if aviso.clase in CLASES else "choque",
        "tipo": TIPOS.get(aviso.clase, aviso.tipo),
        "motivo": leida.decir(aviso.motivo),
        "escena": aviso.escena,
        "pista": SEPARALOS if comprobacion.quiza_tocayos(aviso) else "",
        "por": [numero for numero, ruta in leida.rutas.items() if ruta in por],
        "hechos": [
            {
                "linea": linea,
                "escena": escena,
                "cita": None,
                "libro": libro,
                "archivo": leida.rutas[libro],
                "frase": f"libro {libro}",
            }
            for libro, linea, escena in aviso.sitios
        ],
    }


def _duda(leida, nombre, numero, motivo, escena):
    return {
        "nombre": nombre,
        "numero": numero,
        "motivo": referencias.legible(motivo, leida.unida.titulos),
        "escena": escena and referencias.de_escena(escena)[1],
        "archivo": leida.rutas[numero],
    }


def _en_un_libro(tipo, motivo, hechos=(), escena=None):
    return {"clase": "saga", "tipo": tipo, "motivo": motivo, "hechos": list(hechos), "pista": "", "escena": escena}


def _visto_aqui(leida, aviso, numero, aqui, frases_de):
    solo_este = not aviso.libros() - {numero} and aviso.clase != "estado"
    motivo = leida.decir(aviso.motivo, numero) + (" (solo se ve con los demás libros)" if solo_este else "")
    hechos = [
        {"linea": linea, "escena": escena, "cita": None, "frase": frases_de.get(linea, f"línea {linea}")}
        for linea, escena in aqui
    ]
    return _en_un_libro(aviso.clase, motivo, hechos, next((escena for _, escena in aqui if escena), None))


def _provocado_aqui(leida, aviso, numero):
    """El choque está en otros libros, pero empezó con un cambio en este."""
    libro, linea, escena = aviso.sitios[0]
    motivo = f"{leida.decir(aviso.motivo, numero)}. Empezó con un cambio en este libro"
    va = {
        "numero": libro,
        "titulo": leida.unida.titulos[libro],
        "archivo": leida.rutas[libro],
        "escena": escena or buzon.escena_de(aviso, libro),
        "linea": linea,
    }
    return {**_en_un_libro(aviso.clase, motivo), "va": va}

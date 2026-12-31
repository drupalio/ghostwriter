"""El servidor de la app: recibe las peticiones del navegador y las reparte. Solo escucha en este equipo."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from ghostwriter import sistema
from ghostwriter.escritor.por_pasos import PorPasos
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.ia.ollama import FaltaIA
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller.taller import Taller
from ghostwriter.versiones.repositorio import ErrorVersiones
from ghostwriter.web import rutas
from ghostwriter.web.rutas import Descarga

ESTATICO = Path(__file__).resolve().parent / "estatico"
TIPOS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
SEGURIDAD = "default-src 'self'; style-src 'self' 'unsafe-inline'"
SIN_IA = "Para eso hace falta la IA de este equipo. Se prepara en «Más», «La IA de este equipo»."
# Lo que se cuenta a quien escribe en vez de cortar la conexión.
ERRORES = (ErrorGhost, ErrorGrafo, ErrorVersiones, OSError, KeyError, TypeError, ValueError)


def archivos_estaticos():
    """{dirección: archivo} de la página. Solo se sirve lo que está en esta lista."""
    lista = {"/" + f.relative_to(ESTATICO).as_posix(): f for f in ESTATICO.rglob("*") if f.suffix in TIPOS}
    lista["/"] = lista.pop("/index.html")
    return lista


class Servidor(ThreadingHTTPServer):
    """La app de una carpeta de historias."""

    # En Windows, con esto dos Ghostwriter se quedarían a la vez con el mismo puerto; en los demás, solo ahorra una espera
    allow_reuse_address = not sistema.WINDOWS

    def __init__(self, carpeta, puerto):
        self.taller = Taller(carpeta)
        self.visto = time.monotonic()  # última vez que la página dio señales
        self.estaticos = archivos_estaticos()
        por_pasos = PorPasos(self.taller)
        self.consultas = rutas.consultas(self.taller, por_pasos)
        self.acciones = rutas.acciones(self.taller, por_pasos)
        super().__init__(("127.0.0.1", puerto), Peticion)


class Peticion(BaseHTTPRequestHandler):
    """Una petición del navegador."""

    def do_GET(self):
        self.server.visto = time.monotonic()
        direccion = urlparse(self.path)
        parametros = {k: v[0] for k, v in parse_qs(direccion.query).items()}
        if direccion.path in self.server.consultas:
            return self.atender(self.server.consultas[direccion.path], parametros)
        if self.es_propia() and direccion.path in self.server.estaticos:
            archivo = self.server.estaticos[direccion.path]
            return self.responder(200, archivo.read_bytes(), TIPOS[archivo.suffix])
        if self.es_propia() and direccion.path.startswith("/imagenes/"):
            imagen = self.server.taller.carpeta.leer_imagen(unquote(direccion.path[len("/imagenes/") :]))
            if imagen:
                return self.responder(200, *imagen)
        return self.no_existe()

    def do_POST(self):
        if self.path not in self.server.acciones or self.headers.get("Content-Type") != "application/json":
            return self.no_existe()
        cuerpo = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            pide = json.loads(cuerpo)
        except ValueError as e:
            return self.responder(400, {"error": str(e)})
        return self.atender(self.server.acciones[self.path], pide)

    def es_propia(self):
        """Si la petición viene de esta app. Rechaza las que otra página web intente colar."""
        puerto = self.server.server_address[1]
        sitios = {f"127.0.0.1:{puerto}", f"localhost:{puerto}"}
        origen = self.headers.get("Origin")
        return self.headers.get("Host") in sitios and (origen is None or origen.removeprefix("http://") in sitios)

    def atender(self, hacer, pide):
        """Hace algo en el taller, de uno en uno, y contesta con lo que devuelva o con el error."""
        if not self.es_propia():
            return self.responder(403, {"error": "petición no permitida"})
        try:
            with self.server.taller.turno:
                resultado = hacer(pide)
        except FaltaIA:  # la página abre «La IA de este equipo», que dice qué falta
            return self.responder(400, {"error": SIN_IA, "falta": "ia"})
        except ERRORES as e:
            return self.responder(400, {"error": self.con_sus_palabras(str(e), pide)})
        if isinstance(resultado, Descarga):
            return self.descargar(resultado)
        return self.responder(200, resultado)

    def con_sus_palabras(self, error, pide):
        """En un ensayo, las partes son secciones y no escenas."""
        archivo = pide.get("archivo") if isinstance(pide, dict) else None
        return self.server.taller.historias.genero(archivo).decir(error)

    def no_existe(self):
        return self.responder(404, {"error": "no existe"})

    def descargar(self, d):
        nombre = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(d.nombre)}"}
        self.enviar(200, d.datos if isinstance(d.datos, bytes) else d.datos.encode(), d.tipo, {**nombre, **d.cabeceras})

    def responder(self, codigo, cuerpo, tipo="application/json"):
        datos = cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo, ensure_ascii=False).encode()
        self.enviar(codigo, datos, tipo if tipo.startswith("image/") else tipo + "; charset=utf-8")

    def enviar(self, codigo, datos, tipo, cabeceras=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        for nombre, valor in (cabeceras or {}).items():
            self.send_header(nombre, valor)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", SEGURIDAD)
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *_):
        """Nada: el registro es para los errores, no para cada petición."""


def cerrar_sin_pagina(servidor, espera=300, paso=15):
    """Se cierra si nadie tiene la página abierta durante `espera` segundos y la IA no está trabajando."""

    def vigilar():
        while True:
            time.sleep(paso)
            if time.monotonic() - servidor.visto > espera and not servidor.taller.ocupado():
                return servidor.shutdown()

    threading.Thread(target=vigilar, daemon=True).start()

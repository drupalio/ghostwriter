"""La novela no sale del equipo: Ghostwriter solo habla con el Ollama de este equipo, sin proxies, y su app solo
escucha en este equipo. Nada de servicios de IA en la nube.
"""

from __future__ import annotations

import json
import os
import re
import socket
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock
from urllib.parse import urlsplit

from comun import CODIGO, ESTATICO

from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO, URL
from ghostwriter.web.servidor import Servidor


def _puerto_cerrado():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    puerto = s.getsockname()[1]
    s.close()
    return puerto


class OllamaFalso:
    def __enter__(self):
        class Manejador(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                cuerpo = json.dumps({"models": [{"name": MODELO}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.servidor.server_address[1]}/api/chat"
        return self

    def __exit__(self, *a):
        self.servidor.shutdown()
        self.servidor.server_close()


class Privacidad(unittest.TestCase):
    @staticmethod
    def pagina():
        return sorted(f for f in ESTATICO.rglob("*") if f.suffix in (".html", ".css", ".js"))

    def test_ollama_es_de_este_equipo(self):
        self.assertIn(urlsplit(URL).hostname, ("localhost", "127.0.0.1", "::1"))

    def test_no_pasa_por_los_proxies_del_sistema(self):
        proxy = f"http://127.0.0.1:{_puerto_cerrado()}"
        entorno = {
            "http_proxy": proxy,
            "HTTP_PROXY": proxy,
            "all_proxy": proxy,
            "ALL_PROXY": proxy,
            "no_proxy": "",
            "NO_PROXY": "",
        }
        with OllamaFalso() as falso, mock.patch.dict(os.environ, entorno), mock.patch.object(ollama, "URL", falso.url):
            ollama.comprobar_ia(MODELO)  # por el proxy (un puerto cerrado) fallaría

    def test_solo_ollama_toca_la_red_y_sin_nube(self):
        red = re.compile(
            r"urlopen\(|^\s*(import|from)\s+(socket|http\.client|requests|httpx|aiohttp)\b|"
            r"urllib\.request",
            re.M,
        )
        nube = re.compile(r"openai|anthropic|api\.claude|generativelanguage|googleapis|api\.cohere|api\.mistral", re.I)
        for f in sorted(CODIGO.rglob("*.py")):
            texto = f.read_text(encoding="utf-8")
            self.assertIsNone(nube.search(texto), f"{f.name} nombra un servicio de IA en la nube")
            if f.name == "ollama.py":
                self.assertNotIn("urlopen(", texto)
                self.assertIn("ProxyHandler({})", texto)
            else:
                self.assertIsNone(red.search(texto), f"{f.name} no debería tocar la red")
        for f in self.pagina():
            self.assertIsNone(nube.search(f.read_text(encoding="utf-8")), f.name)

    def test_la_app_solo_escucha_en_este_equipo(self):
        with tempfile.TemporaryDirectory() as carpeta:
            servidor = Servidor(carpeta, 0)
            self.addCleanup(servidor.server_close)
            self.assertEqual(servidor.server_address[0], "127.0.0.1")

    def test_la_pagina_no_carga_nada_de_fuera(self):
        html = "\n".join(f.read_text(encoding="utf-8") for f in self.pagina())
        fuera = re.findall(r"(?:src|href)=\"(https?://[^\"]+)\"|url\((https?://[^)]+)\)|@import\s+url\(", html)
        self.assertEqual(fuera, [])

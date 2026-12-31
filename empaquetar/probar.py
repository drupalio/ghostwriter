"""Comprueba que la app construida funciona sola, con una carpeta de textos de mentira:

    python empaquetar/probar.py [programa]

Sin programa, prueba el que ha dejado construir.sh. «Las horas de Valdemora» lleva una contradicción a propósito (Clara
está en dos sitios a la vez): si la app la encuentra, Z3 va dentro; si `validar` la demuestra, también Lean. Y si lee un PDF,
también lo que lo lee.
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parent / "salida" / "app"
CONSTRUIDO = {
    "darwin": APP / "Ghostwriter.app" / "Contents" / "MacOS" / "Ghostwriter",
    "win32": APP / "Ghostwriter" / "Ghostwriter.exe",
}
ENSAYO = 'genero ensayo\nhistoria "El agua"\nfuente Informe "informe.pdf"\n'
PDF = b"""%PDF-1.4
1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj
2 0 obj << /Type /Pages /Count 1 /Kids [4 0 R] >> endobj
3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj
4 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 400 400] /Resources << /Font << /F1 3 0 R >> >> /Contents 5 0 R >> endobj
5 0 obj << /Length 50 >> stream
BT /F1 12 Tf 50 300 Td (Se pierde un tercio) Tj ET
endstream endobj
trailer << /Size 6 /Root 1 0 R >>
startxref
0
%%EOF
"""
BUENA = 'personaje Ana\nlugar Puerto\nescena 1 "uno"\n  en Puerto\n  presentes Ana\n'


def main():
    programa = sys.argv[1] if len(sys.argv) > 1 else CONSTRUIDO.get(sys.platform, APP / "Ghostwriter" / "ghostwriter")
    # Ni el Python ni los programas de esta máquina: lo que haga falta tiene que ir dentro.
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "GHOSTWRITER", "VIRTUAL_ENV"))}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as raiz:
        textos, puerto = Path(raiz) / "Textos", libre()
        orden = [
            str(programa),
            "escritorio",
            "--aqui",
            "--sin-pagina",
            "--carpeta",
            str(textos),
            "--puerto",
            str(puerto),
        ]
        app = subprocess.Popen(orden, env=entorno, cwd=raiz)
        try:
            mirar_la_pagina(app, puerto, textos)
            segunda = subprocess.run(orden, env=entorno, cwd=raiz, timeout=60)
            comprobar(segunda.returncode == 0 and app.poll() is None, "abrirla dos veces no arranca dos")
        finally:
            app.kill()
            app.wait()
        (textos / "buena.ghost").write_text(BUENA, encoding="utf-8")
        for historia, esperado, que in (
            ("valdemora", 1, "Lean demuestra la contradicción"),
            ("buena", 0, "Lean da por buena una historia que lo es"),
        ):
            hecho = subprocess.run(
                [str(programa), "validar", str(textos / f"{historia}.ghost")], env=entorno, timeout=120
            )
            comprobar(hecho.returncode == esperado, f"{que} (sale con {hecho.returncode})")
    print("Todo bien.")


def mirar_la_pagina(app, puerto, textos):
    pide = lambda sitio: urllib.request.urlopen(f"http://127.0.0.1:{puerto}{sitio}", timeout=60).read()
    for _ in range(120):
        try:
            pide("/api/archivos")
            break
        except (urllib.error.URLError, ConnectionError):
            comprobar(app.poll() is None, "el programa sigue en marcha", callado=True)
            time.sleep(0.5)
    comprobar(b"Ghostwriter" in pide("/"), "enseña la página")
    comprobar(len(pide("/js/principal.js")) > 100, "lleva el código de la página")
    comprobar("valdemora.ghost" in json.loads(pide("/api/archivos"))["historias"], "la primera vez deja el ejemplo")
    avisos = json.dumps(json.loads(pide("/api/historia?archivo=valdemora.ghost"))["avisos"], ensure_ascii=False)
    comprobar("no puede estar en Estación" in avisos, "Z3 encuentra la contradicción del ejemplo")
    (textos / "informe.pdf").write_bytes(PDF)
    (textos / "ensayo.ghost").write_text(ENSAYO, encoding="utf-8")
    comprobar("Se pierde un tercio" in pide("/api/fuente?archivo=ensayo.ghost&fuente=Informe").decode(), "lee un PDF")


def libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def comprobar(bien, que, callado=False):
    if not bien:
        raise SystemExit(f"MAL: {que}")
    if not callado:
        print(f"bien: {que}", flush=True)


if __name__ == "__main__":
    main()

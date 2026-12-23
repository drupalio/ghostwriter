"""app: abre Ghostwriter en el navegador."""

from __future__ import annotations

from ghostwriter.web.servidor import Servidor, cerrar_sin_pagina


def anadir(ordenes):
    p = ordenes.add_parser("app", help="abre la app en el navegador")
    p.add_argument("carpeta", nargs="?", default=".", help="la carpeta de las historias")
    p.add_argument("--puerto", type=int, default=8420)
    p.add_argument("--cerrar-solo", action="store_true", help="cerrarse cuando nadie tenga la página abierta")
    p.set_defaults(hacer=abrir)


def abrir(a):
    servidor = Servidor(a.carpeta, a.puerto)
    if a.cerrar_solo:
        cerrar_sin_pagina(servidor)
    print(f"Ghostwriter en http://localhost:{a.puerto}  (Ctrl+C para cerrar)", flush=True)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass

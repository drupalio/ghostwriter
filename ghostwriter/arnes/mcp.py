"""El arnés como servidor MCP, por la entrada y la salida estándar."""

from __future__ import annotations

import json
import sys

from ghostwriter import VERSION
from ghostwriter.arnes.herramientas import HERRAMIENTAS
from ghostwriter.lenguaje.modelo import ErrorGhost

INSTRUCCIONES = (
    "Ghostwriter comprueba la continuidad de una novela como Lean comprueba una demostración. Empieza por "
    "«guia». Declara el mundo y el plan con «declarar»; para cada escena, «estado», luego «escribir», y "
    "corrige hasta que compile; después «revisar» la escena y arregla o descarta lo que diga. El libro "
    "está terminado cuando «comprobar» dice «terminado»."
)


def llamar(arnes, nombre, args):
    args = dict(args or {})
    if nombre not in {h[0] for h in HERRAMIENTAS}:
        raise ErrorGhost(f"no existe la herramienta {nombre}")
    if nombre == "saga":
        args["nombre"] = args.pop("saga", None)
    return getattr(arnes, nombre)(**args)


def servidor_mcp(arnes, entrada=sys.stdin, salida=sys.stdout):
    """MCP por la entrada y salida estándar: un mensaje JSON-RPC por línea."""

    def enviar(m):
        salida.write(json.dumps(m, ensure_ascii=False) + "\n")
        salida.flush()

    for linea in entrada:
        if not linea.strip():
            continue
        try:
            m = json.loads(linea)
        except ValueError:
            enviar({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON ilegible"}})
            continue
        if "id" not in m:
            continue  # una notificación: no se contesta
        metodo, p, ident = m.get("method"), m.get("params") or {}, m["id"]
        if metodo == "initialize":
            res = {
                "protocolVersion": p.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ghostwriter", "version": VERSION},
                "instructions": INSTRUCCIONES,
            }
        elif metodo == "ping":
            res = {}
        elif metodo == "tools/list":
            res = {
                "tools": [
                    {
                        "name": n,
                        "description": d,
                        "inputSchema": {"type": "object", "properties": props, "required": req},
                    }
                    for n, d, props, req in HERRAMIENTAS
                ]
            }
        elif metodo == "tools/call":
            try:
                r = llamar(arnes, p.get("name"), p.get("arguments"))
                res = {
                    "content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False, indent=1)}],
                    "isError": False,
                }
            except (ErrorGhost, TypeError, OSError) as e:
                res = {"content": [{"type": "text", "text": str(e)}], "isError": True}
        else:
            enviar(
                {"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"método desconocido: {metodo}"}}
            )
            continue
        enviar({"jsonrpc": "2.0", "id": ident, "result": res})

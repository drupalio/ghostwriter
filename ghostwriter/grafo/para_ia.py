"""Las vistas del grafo como texto para un modelo de lenguaje."""

from __future__ import annotations

import re

from ghostwriter.grafo.elementos import ErrorGrafo


def decir_epoca(anios):
    return f"En {anios[0]}" if anios[0] == anios[1] else f"Entre {anios[0]} y {anios[1]}"


def destino(ident):
    """Qué vista abre un identificador del grafo: «historia», «revisar», «capa:tiempo», «escena:8», «impacto:escena:8»,
    «historial:personaje:Clara», «personaje:Clara»…"""
    ident = str(ident or "historia").strip()
    if ident in ("historia", "revisar"):
        return ident, None
    tipo, _, clave = ident.partition(":")
    if not clave:
        raise ErrorGrafo(f"«{ident}» no es un identificador del grafo: se escriben tipo:nombre, como escena:8")
    if tipo in ("impacto", "historial", "capa", "capitulo", "relacion"):
        return tipo, clave
    if tipo in ("escena", "trasfondo"):
        return "escena", clave
    return "ficha", ident


def a_ia(vista):
    """La vista en texto para un modelo: como la lee el escritor y, detrás de cada enlace, a dónde lleva entre
    corchetes, para que pueda seguir consultando. Un secreto, un hilo o un suceso se escribe entero solo la primera
    vez; después, por su nombre corto."""
    dichos = {vista.get("foco")}

    def plano(trozos):
        salida = []
        for t in trozos:
            if isinstance(t, str):
                salida.append(t)
            elif t.get("ir"):
                texto = t["t"]
                if t["ir"].startswith(("secreto:", "hilo:", "suceso:", "tema:")):
                    texto = t["ir"].partition(":")[2] if t["ir"] in dichos else texto
                    dichos.add(t["ir"])
                elif t["ir"].startswith("escena:") and re.fullmatch(r"\d+\w*", texto):
                    texto = f"escena {texto}"
                salida.append(f"{texto} [{t['ir']}]")
            elif t.get("editar") is None:
                salida.append(t.get("t", ""))
        return "".join(salida).rstrip(" ·")

    lineas = [vista["titulo"], vista.get("subtitulo") or ""]
    for b in vista.get("bloques", []):
        lineas += ["", b["h"]] + ["  " + plano(linea) for linea in b["lineas"]]
    if vista.get("enlaces"):
        lineas += ["", "Ir a: " + ", ".join(f"{e['t']} [{e['ir']}]" for e in vista["enlaces"])]
    return "\n".join(lineas).strip() + "\n"


def saga_local(eid):
    """La escena L2-3 dicha en su libro: «3»."""
    m = re.fullmatch(r"L\d+-(.+)", str(eid))
    return m[1] if m else str(eid)

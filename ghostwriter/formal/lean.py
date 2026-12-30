"""La puerta al validador: un programa hecho con Lean que lee JSON y contesta JSON, sin tocar ni la red ni el disco."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
from pathlib import Path

from ghostwriter import sistema
from ghostwriter.contratos import contratos
from ghostwriter.formal import estado
from ghostwriter.lenguaje import fechas
from ghostwriter.nucleo import leyes_propias

RAIZ = Path(__file__).resolve().parents[2]
NOMBRE = "ghostwriter-lean" + (".exe" if os.name == "nt" else "")
ESPERA = 60  # segundos
SIN_LEAN = "no hay validador de Lean para este equipo: lo comprueba solo el núcleo (Z3)"
ANTIGUO = "el validador de Lean es de una versión anterior: vuelve a compilarlo con lean/empaquetar.sh"


def programa():
    """Dónde está el validador: el que se indique, el que viene con Ghostwriter o el que se compile. None si no está."""
    sistema = f"{platform.system()}-{platform.machine()}".lower()
    sitios = [
        os.environ.get("GHOSTWRITER_LEAN"),
        RAIZ / "lean" / "bin" / sistema / NOMBRE,
        RAIZ / "lean" / ".lake" / "build" / "bin" / NOMBRE,
    ]
    return next((Path(sitio) for sitio in sitios if sitio and os.access(sitio, os.X_OK)), None)


def validar(nucleo, contexto=None, antes=None):
    """El dictamen de Lean sobre una historia. Con `antes` (el núcleo de como estaba), también qué se rompe y qué se
    pierde al reescribirla."""
    peticion = estado.de_nucleo(nucleo, contexto, antes)
    dictamen = pedir(peticion)
    escrito = {**(estado.lineas(antes) if antes else {}), **estado.lineas(nucleo)}
    for falta in dictamen["violations"]:
        falta["sources"] = _con_su_texto(falta["sources"], escrito)
        falta["description"] = _en_palabras(falta["description"], nucleo.historia)
    dictamen["not_checked"] = _sin_mirar(nucleo)
    return contratos.comprobar("dictamen-formal", dictamen)


def pedir(peticion):
    """Lo que contesta Lean a un «estado-formal». Si no puede contestar, un dictamen «unchecked» que dice por qué: que
    falte Lean no puede parecer un aprobado."""
    ejecutable = programa()
    if not ejecutable:
        return _sin_comprobar(peticion, SIN_LEAN)
    try:
        hecho = subprocess.run(
            [str(ejecutable)],
            input=json.dumps(peticion, ensure_ascii=False).encode(),
            capture_output=True,
            timeout=ESPERA,
            **sistema.SIN_VENTANA,
        )
    except (OSError, subprocess.TimeoutExpired) as fallo:
        return _sin_comprobar(peticion, f"el validador de Lean no ha contestado: {type(fallo).__name__}")
    if hecho.returncode:
        motivo = hecho.stderr.decode(errors="replace").strip()[:200]
        return _sin_comprobar(peticion, f"el validador de Lean ha fallado: {motivo}")
    dictamen = contratos.comprobar("dictamen-formal", json.loads(hecho.stdout))
    if dictamen["version"] != contratos.VERSION["dictamen-formal"]:
        return _sin_comprobar(peticion, ANTIGUO)
    return dictamen


def _sin_comprobar(peticion, motivo):
    return contratos.sellar(
        "dictamen-formal",
        {
            "engine": "lean",
            "operation": peticion["operation"],
            "context_id": peticion.get("context_id"),
            "status": "unchecked",
            "reason": motivo,
            "checked": [],
            "violations": [],
        },
    )


def _con_su_texto(fuentes, escrito):
    """Cada línea una vez, con su escena y lo que dice."""
    por_linea = {}
    for fuente in fuentes:
        hecho = escrito.get(fuente["id"])
        if hecho:
            por_linea[hecho.linea] = {"line": hecho.linea, "scene": hecho.escena, "text": hecho.texto.strip()}
    return [por_linea[linea] for linea in sorted(por_linea)]


def _en_palabras(texto, historia):
    """Lean habla con los nombres del .ghost y en minutos; quien lee, con lo que significan."""
    significa = {**historia.secretos, **historia.posibles}
    texto = re.sub(r"«([^»]+)»", lambda m: f"«{significa.get(m[1], m[1])}»", texto)
    return re.sub(r"(\d+) minutos", lambda m: fechas.formato_duracion(int(m[1])), texto)


def _sin_mirar(nucleo):
    """Lo que este validador no comprueba, para que nadie crea que sí."""
    leyes = [
        {"what": f"la ley «{ley.nombre}»", "why": "hay demasiadas formas de rellenarla"}
        for ley in nucleo.historia.leyes
        if leyes_propias.son_demasiadas(nucleo, ley)
    ]
    adrede = [
        {"what": f"{tipo}, en la escena {escena.id}", "why": f"es adrede: {motivo}" if motivo else "es adrede"}
        for escena in nucleo.historia.escenas.values()
        for tipo, motivo in escena.intencional.items()
    ]
    return leyes + adrede

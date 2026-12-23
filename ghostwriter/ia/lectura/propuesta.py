"""La primera lectura de un manuscrito: una propuesta de .ghost para aprobar."""

from __future__ import annotations

import re
import sys

from ghostwriter.ia.lectura import fichas, leer_escenas
from ghostwriter.ia.ollama import SinIA
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost, Historia
from ghostwriter.lenguaje.sintaxis import entrecomillar
from ghostwriter.lenguaje.vocabulario import MARCA
from ghostwriter.manuscrito import partes

PREGUNTA = "\n[{}/{}] {}\n{}\n  (s)í, (n)o, (e)ditar, (q) guardar y salir: "


def proponer(ruta, base, modelo, pensar, avance=lambda paso, total: None):
    """(el .ghost propuesto, lo descartado). Las fichas de `base` se respetan; si no tiene personajes, los deduce la
    IA."""
    texto = ruta.read_text(encoding="utf-8")
    contenido = base.read_text(encoding="utf-8") if base else ""
    historia = lectura.leer(contenido) if contenido else Historia()
    escenas = partes.partir(texto)
    previo = 0 if historia.personajes else len(fichas.lotes(texto))
    total = previo + len(escenas)
    salida = [*_fichas_del_autor(contenido), f'manuscrito "{ruta.name}"']
    if not contenido:
        salida.append("")
    if previo:
        nuevas = _nuevas(fichas.deducir_fichas(texto, modelo, lambda n: avance(n, total)), historia)
        salida += _propuestas(nuevas)
        historia.personajes.update(nuevas.personajes)
        historia.lugares.update(nuevas.lugares)
        historia.secretos.update(nuevas.secretos)
    if not historia.personajes:
        raise ErrorGhost("no he encontrado ningún personaje")
    salida.append("")
    descartes = []
    for n, (ident, prosa) in enumerate(escenas, previo + 1):
        avance(n, total)
        titulo, lineas, fuera = _leer_escena(ident, prosa, historia, modelo, pensar)
        salida += [f'escena {ident} "{titulo}"', *(f"  {linea}  {MARCA}" for linea in lineas), ""]
        descartes += [f"escena {ident}: {descarte}" for descarte in fuera]
        print(f"escena {ident}: {len(lineas)} hechos", file=sys.stderr, flush=True)
    final = "\n".join(salida)
    lectura.leer(final)  # nunca se entrega una propuesta que no se pueda leer
    return final, descartes


def _fichas_del_autor(contenido):
    """Tal cual, ya aprobadas: todo lo que hay antes de la primera escena, menos a qué manuscrito apunta."""
    antes = re.split(r"(?m)^\s*escena\b", contenido)[0]
    return [linea for linea in antes.splitlines() if not linea.strip().startswith("manuscrito")]


def _nuevas(deducidas, historia):
    """Lo deducido que el autor no tenía ya."""
    nuevas = Historia()
    nuevas.personajes = deducidas.personajes
    nuevas.lugares = {lugar: padre for lugar, padre in deducidas.lugares.items() if lugar not in historia.lugares}
    nuevas.secretos = {nombre: que for nombre, que in deducidas.secretos.items() if nombre not in historia.secretos}
    return nuevas


def _propuestas(historia):
    lineas = [f"personaje {entrecomillar(personaje)}" for personaje in historia.personajes]
    for lugar, padre in historia.lugares.items():
        lineas.append(f"lugar {entrecomillar(lugar)}" + (f" en {entrecomillar(padre)}" if padre else ""))
    lineas += [f'secreto {entrecomillar(nombre)} "{que}"' for nombre, que in historia.secretos.items()]
    return [f"{linea}  {MARCA}" for linea in lineas]


def _leer_escena(ident, prosa, historia, modelo, pensar):
    try:
        return leer_escenas.leer_escena(ident, prosa, historia, modelo, pensar)
    except SinIA:
        raise
    except ErrorGhost as e:  # una escena que falla no tira lo ya leído
        return f"Escena {ident}", [], [f"no la pude leer ({e}); prueba «Buscar hechos con IA» en ella"]


def aprobar(ruta, preguntar=input):
    """Pregunta una a una por las líneas propuestas. Devuelve cuántas quedan sin contestar."""
    lineas, salida = ruta.read_text(encoding="utf-8").splitlines(), []
    total, vistas, escena, sigue = _pendientes(lineas), 0, "", True
    for linea in lineas:
        if linea.startswith("escena "):
            escena = linea
        if not sigue or not _es_propuesta(linea):
            salida.append(linea)
            continue
        vistas += 1
        aprobada = linea.rstrip()[: -len(MARCA)].rstrip()
        respuesta = ""
        while respuesta not in ("s", "n", "e", "q"):
            respuesta = preguntar(PREGUNTA.format(vistas, total, escena, aprobada)).strip().lower()
        if respuesta == "s":
            salida.append(aprobada)
        elif respuesta == "e":
            sangria = re.match(r"\s*", linea)[0]
            salida.append(sangria + preguntar("  nueva línea: ").strip())
        elif respuesta == "q":
            salida.append(linea)
            sigue = False
    ruta.write_text("\n".join(salida) + "\n", encoding="utf-8")
    lectura.leer("\n".join(salida))
    return _pendientes(salida)


def _es_propuesta(linea):
    return linea.rstrip().endswith(MARCA)


def _pendientes(lineas):
    return sum(map(_es_propuesta, lineas))

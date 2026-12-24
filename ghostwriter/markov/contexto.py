"""El contexto narrativo de una predicción: cómo está la historia en un punto, sacado del modelo compartido.

Lo que da es un diccionario corriente (va en la petición): el motor no necesita la historia para predecir."""

from __future__ import annotations

from ghostwriter.flujo.ensayo import con_escena
from ghostwriter.lenguaje import lectura
from ghostwriter.markov import hechos
from ghostwriter.markov.voces import NARRA
from ghostwriter.nucleo import perspectiva
from ghostwriter.nucleo.nucleo import Nucleo


def detras_de(nucleo, texto, escena, presentes=None, lugar=None, sigue=False):
    """Cómo queda todo al acabar `escena`: quién sabe qué, quién lleva qué, qué sigue abierto. `presentes` y `lugar`:
    los de la escena que vendría (si no, los mismos). Con `sigue`, no viene otra: continúa la misma."""
    ultima = nucleo.libro.escenas[escena]
    presentes = list(presentes if presentes is not None else ultima.presentes)
    lugar = lugar or ultima.lugar and ultima.lugar[0]
    nueva = con_escena(nucleo, texto, escena, [])
    luego = Nucleo(lectura.leer(nueva.texto))
    return _contexto(luego, nueva.escena, presentes, lugar, ultima, nucleo) | (
        {"history": hechos.de_escena(ultima), "learned": True} if sigue else {}
    )


def _contexto(nucleo, ident, presentes, lugar, ultima, antes):
    historia, escenas = nucleo.historia, list(antes.libro.escenas)
    puesto = escenas.index(ultima.id)
    leidas = [antes.libro.escenas[otra] for otra in escenas[: puesto + 1]]
    abiertos = {args[0] for escena in leidas for verbo, args, _ in escena.lineas if verbo == "abre"}
    lector, situacion = nucleo.lector[ident], nucleo.situacion[ident]
    narrador = perspectiva.de_escena(antes.historia, ultima)
    return {
        "after_scene": ultima.id,
        "present": presentes,
        "place": lugar,
        "narrator": narrador and narrador[0],
        "voice": f"{NARRA}:{narrador[0]}" if narrador else NARRA,
        "secrets": list(historia.secretos),
        "knows": {personaje: sabe for personaje, _, _, sabe in nucleo.estado(ident) if sabe},
        "reader_knows": lector["sabe"],
        "holds": {objeto: quien for quien, suyo in situacion.items() for objeto in suyo.get("lleva", ())},
        "wounds": {quien: list(suyo["sufre"]) for quien, suyo in situacion.items() if suyo.get("sufre")},
        "dead": [quien for quien, suyo in situacion.items() if suyo.get("muerto")],
        "open_threads": lector["hilos"],
        "unopened_threads": [hilo for hilo in historia.hilos if hilo not in abiertos],
        "expected_events": _esperados(historia, leidas),
        "themes": list(historia.temas),
        "history": [],
        "position": hechos.tramo(min(puesto + 1, len(escenas) - 1), len(escenas)),
    }


def _esperados(historia, leidas):
    ya = {args[0] for escena in leidas for verbo, args, _ in escena.lineas if verbo in ("ocurre", "evita")}
    return [suceso for suceso in historia.posibles if suceso not in ya]

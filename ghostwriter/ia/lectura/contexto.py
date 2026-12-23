"""Lo que la IA necesita saber de una historia en un momento, en un texto que pueda leer de una vez."""

from __future__ import annotations


def hilos_abiertos(historia, escenas):
    """Las preguntas que, tras esas escenas, siguen sin respuesta."""
    estado = {}
    for verbo, args, _, hecho in historia.sucesos:
        if verbo in ("abre", "cierra") and hecho.escena in escenas:
            estado[args[0]] = verbo
    return [hilo for hilo, verbo in estado.items() if verbo == "abre" and hilo in historia.hilos]


def contexto_hasta(historia, escenas, muertos=(), mundo="", tope=9000):
    """(el texto para la IA, quién ha muerto): fichas, cabos sueltos y las escenas, enteras las últimas."""
    leidas = [escena for escena, _ in escenas]
    muertos = [*muertos, *_mueren(historia, leidas)]
    partes = ["PERSONAJES: " + ", ".join(_personajes(historia, leidas, muertos))]
    lazos = [f"{de} es {tipo} {con}" for de, tipo, con, hecho in historia.relaciones if _consta(hecho, leidas)]
    if lazos:
        partes.append("RELACIONES: " + "; ".join(lazos))
    abiertos = [historia.hilos[hilo] for hilo in hilos_abiertos(historia, leidas)]
    if abiertos:
        partes.append("PREGUNTAS SIN RESPONDER: " + " ".join(abiertos))
    if mundo:
        partes.append(mundo[:2000])
    enteras = _las_ultimas(escenas, tope - sum(map(len, partes)))
    resumidas = leidas[: len(leidas) - len(enteras)]
    antes = [historia.escenas[escena].titulo for escena in resumidas if escena in historia.escenas]
    if antes:
        partes.append("ANTES: " + "; ".join(antes)[-1500:])
    prosa = "\n\n".join(f"[Escena {escena}] {texto}" for escena, texto in enteras)
    return "\n".join(partes) + "\n\n" + prosa, muertos


def _consta(hecho, escenas):
    return hecho.escena is None or hecho.escena in escenas


def _mueren(historia, escenas):
    return [args[0] for verbo, args, _, hecho in historia.sucesos if verbo == "muere" and hecho.escena in escenas]


def _personajes(historia, escenas, muertos):
    gente = []
    for personaje in historia.personajes:
        dentro = [
            f"{tipo}: {texto}"
            for quien, tipo, texto, hecho in historia.psique
            if quien == personaje and _consta(hecho, escenas)
        ]
        ha_muerto = " (ha muerto)" if personaje in muertos else ""
        gente.append(personaje + ha_muerto + (f" ({'; '.join(dentro)})" if dentro else ""))
    return gente


def _las_ultimas(escenas, caben):
    """Las últimas escenas que quepan enteras; si ni la última cabe, su final."""
    enteras = []
    for escena, texto in reversed(escenas):
        if len(texto) > caben:
            return enteras or [(escena, texto[-caben:])]
        enteras.insert(0, (escena, texto))
        caben -= len(texto)
    return enteras

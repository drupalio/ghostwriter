"""Dónde está cada objeto al empezar una escena, y cuáles no pueden salir en ella: los lleva otro, o se quedaron en otro sitio.

Sin decírselo, quien escribe sacaba en la harinera el cuaderno que llevaba Irene, que no estaba, y en el camino, la maleta que se
había quedado en casa.
"""

from __future__ import annotations

from ghostwriter.lenguaje.vocabulario import DE_OBJETO

ROTO = "ya no existe"


def donde_estan(nucleo, escena):
    """{objeto: («persona», «lugar» o «destruido», quién o dónde)}, contando lo que ha pasado antes."""
    historia, antes = nucleo.historia, nucleo.cronologia[: list(nucleo.cronologia).index(escena)]
    sitio = {objeto: tuple(de[:2]) for objeto, de in historia.objetos.items() if de}
    for otra in antes:
        for verbo, args, _, hecho in historia.sucesos:
            if hecho.escena == otra and verbo in DE_OBJETO:
                _mover(sitio, verbo, args, historia.escenas[otra].lugar)
    return sitio


def _mover(sitio, verbo, args, lugar):
    if verbo in ("coge", "usa"):
        sitio[args[1]] = "persona", args[0]
    elif verbo == "da":
        sitio[args[1]] = "persona", args[3]
    elif verbo == "destruye":
        sitio[args[0]] = "destruido", ""
    elif verbo == "deja" and (len(args) > 3 or lugar):
        sitio[args[1]] = "lugar", args[3] if len(args) > 3 else lugar[0]


def que_no_estan(historia, sitio, presentes, lugar):
    """{objeto: por qué no está}: «lo lleva Irene, que no está», «se quedó en Casa». `sitio`: lo que dice `donde_estan`."""
    salida = {}
    for objeto, (clase, donde) in sitio.items():
        if clase == "persona" and presentes and donde not in presentes:
            salida[objeto] = f"lo lleva {donde}, que no está en la escena"
        elif clase == "destruido":
            salida[objeto] = ROTO
        elif clase == "lugar" and lugar and not (_dentro(historia, donde, lugar) or _dentro(historia, lugar, donde)):
            salida[objeto] = f"se quedó en {donde.replace('_', ' ')}"
    return salida


def _dentro(historia, lugar, otro):
    while lugar:
        if lugar == otro:
            return True
        lugar = historia.lugares.get(lugar)
    return False

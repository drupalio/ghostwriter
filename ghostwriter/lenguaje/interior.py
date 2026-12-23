"""Lo que pasa por dentro de los personajes: psique, emociones y vínculos."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.vocabulario import PSIQUE

VERBOS = ("psique", "vinculo", "emocion", "supera", "contradice")
FORMA_VINCULO = 'vinculo DE HACIA [afecto -3..3] [confianza -3..3] [porque "motivo"]'


def leer(historia, escena, verbo, args, hecho):
    args, porque = sintaxis.separar_porque(args)
    if porque is not None:
        sintaxis.exigir(verbo in ("vinculo", "contradice", "supera"), f"{verbo} sin «porque»")
    if verbo in ("emocion", "supera", "contradice"):
        sintaxis.exigir(escena, f"«{verbo}» dentro de una escena")
    if verbo == "emocion":
        _emocion(historia, args, hecho)
    elif verbo == "vinculo":
        _vinculo(historia, args, porque, hecho)
    else:
        _rasgo(historia, verbo, args, porque, hecho)


def _emocion(historia, args, hecho):
    sintaxis.exigir(len(args) == 3 and args[2] in ("1", "2", "3", "4", "5"), 'emocion PERSONAJE "emoción" 1-5')
    personaje, emocion, intensidad = args
    sintaxis.conocido(personaje, historia.personajes, "personaje")
    historia.emociones.append((personaje, emocion, int(intensidad), hecho))


def _vinculo(historia, args, porque, hecho):
    sintaxis.exigir(len(args) in (4, 6) and args[0] != args[1], FORMA_VINCULO)
    valores = dict(zip(args[2::2], args[3::2]))
    sintaxis.exigir(
        len(valores) == len(args) // 2 - 1
        and set(valores) <= {"afecto", "confianza"}
        and all(re.fullmatch(r"-?[0-3]", v) for v in valores.values()),
        FORMA_VINCULO,
    )
    de, hacia = (sintaxis.conocido(p, historia.personajes, "personaje") for p in args[:2])
    historia.vinculos.append((de, hacia, {k: int(v) for k, v in valores.items()}, porque, hecho))


def _rasgo(historia, verbo, args, porque, hecho):
    sintaxis.exigir(len(args) == 3 and args[1] in PSIQUE, f'{verbo} PERSONAJE {"|".join(PSIQUE)} "texto"')
    sintaxis.conocido(args[0], historia.personajes, "personaje")
    if verbo == "psique":
        historia.psique.append((*args, hecho))
    else:
        historia.giros.append((verbo, *args, porque, hecho))

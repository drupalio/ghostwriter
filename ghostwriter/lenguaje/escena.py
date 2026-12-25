"""Lo que se dice dentro de una escena: cuándo y dónde pasa, quién está y quién se entera de qué."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import fechas, sintaxis
from ghostwriter.lenguaje.fechas import DIA, SEMANA
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.vocabulario import DECLARA, TIPOS

UN_SOLO_CUANDO = "un solo «cuando FECHA [HH:MM]» por escena"


def leer(historia, escena, verbo, args, hecho):
    if verbo in VERBOS:
        VERBOS[verbo](historia, escena, args, hecho)
    elif verbo in DECLARA:
        raise ErrorGhost(
            f"«{verbo}» es una ficha y va antes de las escenas y los trasfondos, no dentro de "
            f"{'un trasfondo' if escena.fuera else 'una escena'}"
        )
    else:
        raise ErrorGhost(f"no entiendo «{verbo}» dentro de una escena")


def leer_encabezado(escena, args):
    sintaxis.negar(escena is not None, "«encabezado» va dentro de una escena")
    sintaxis.exigir(len(args) == 1 and args[0].strip(), 'encabezado "INT. COCINA – NOCHE"')
    escena.encabezado = args[0]


def _personaje(historia, nombre):
    return sintaxis.conocido(nombre, historia.personajes, "personaje")


def _secreto(historia, nombre):
    return sintaxis.conocido(nombre, historia.secretos, "secreto")


# Cuándo


def _cuando(_historia, escena, args, hecho):
    aproximada = args and sintaxis.llano(args[0]) in ("hacia", "antes", "despues", "entre")
    sintaxis.exigir(
        (aproximada or len(args) in (1, 2)) and escena.cuando is None and escena.sin_anio is None, UN_SOLO_CUANDO
    )
    if aproximada:
        escena.cuando = (*_minutos(*fechas.leer_periodo(args)), hecho)
        return
    minuto = _hora(args[1]) if len(args) == 2 else None
    if re.fullmatch(r"\d{2}-\d{2}", args[0]):  # «el 18 de noviembre», sin decir el año
        dia, _ = fechas.leer_fecha("2000-" + args[0])  # bisiesto: admite el 29 de febrero
        sintaxis.exigir(minuto is not None or len(args) == 1, "cuando MM-DD [HH:MM]")
        horas = (0, DIA - 1) if minuto is None else (minuto, minuto)
        escena.sin_anio = (dia.month, dia.day, *horas, hecho)
        return
    primero, ultimo = fechas.leer_fecha(args[0])
    if len(args) == 1:
        escena.cuando = (*_minutos(primero, ultimo), hecho)
    else:
        sintaxis.exigir(minuto is not None and primero == ultimo, "cuando AAAA-MM-DD HH:MM")
        momento = primero.toordinal() * DIA + minuto
        escena.cuando = (momento, momento, hecho)


def _hora(texto):
    """'09:30' -> 570; None si no es una hora."""
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", texto)
    return int(m[1]) * 60 + int(m[2]) if m else None


def _minutos(primero, ultimo):
    """Del primer minuto del primer día al último minuto del último."""
    return primero.toordinal() * DIA, (ultimo.toordinal() + 1) * DIA - 1


def _dia(_historia, escena, args, hecho):
    dias = [sintaxis.llano(d) for d in SEMANA]
    sintaxis.exigir(
        len(args) == 1 and sintaxis.llano(args[0]) in dias and escena.dia is None,
        f"un solo «dia {'|'.join(SEMANA)}» por escena",
    )
    escena.dia = (dias.index(sintaxis.llano(args[0])), hecho)


def _dura(_historia, escena, args, _hecho):
    sintaxis.exigir(len(args) == 1, "dura DURACIÓN")
    escena.dura = fechas.leer_duracion(args[0])


def _durante(_historia, escena, args, hecho):
    sintaxis.exigir(len(args) == 1, "durante ESCENA")
    escena.durante.append((args[0], hecho))


def _tras(_historia, escena, args, hecho):
    m = re.fullmatch(r"(\S+)(?: al menos (\S+))?(?: como mucho (\S+))?", " ".join(args))
    sintaxis.exigir(m, "tras ESCENA [al menos DURACIÓN] [como mucho DURACIÓN]")
    otra, minimo, maximo = m.groups()
    escena.tras.append(
        (
            otra,
            fechas.leer_duracion(minimo) if minimo else 0,
            fechas.leer_duracion(maximo) if maximo else None,
            hecho,
        )
    )


# Dónde y quién


def _en(historia, escena, args, hecho):
    sintaxis.exigir(len(args) == 1 and escena.lugar is None, "un solo «en LUGAR» por escena")
    escena.lugar = (sintaxis.conocido(args[0], historia.lugares, "lugar"), hecho)


def _presentes(historia, escena, args, hecho):
    sintaxis.exigir(args, "presentes PERSONAJE, PERSONAJE…")
    escena.presentes += [_personaje(historia, p) for p in args]
    for p in args:
        escena.quienes.setdefault(p, hecho)


def _edad(historia, escena, args, hecho):
    sintaxis.exigir(len(args) == 2 and args[1].isdecimal(), "edad PERSONAJE AÑOS")
    escena.edades.append((_personaje(historia, args[0]), int(args[1]), hecho))


def _mismo(historia, _escena, args, hecho):
    sintaxis.exigir(len(args) == 2, "mismo PERSONAJE PERSONAJE, en la escena en la que se descubre")
    a, b = (_personaje(historia, p) for p in args)
    sintaxis.negar(a != b, "dos nombres distintos de la misma persona")
    historia.identidades.append((a, b, hecho))


def _narra(historia, escena, args, hecho):
    sintaxis.exigir(len(args) == 1 and escena.narra is None, "un solo «narra PERSONAJE» por escena")
    escena.narra = (_personaje(historia, args[0]), hecho)


def _trata(historia, escena, args, hecho):
    sintaxis.exigir(args, "trata TEMA, TEMA…")
    escena.temas += [(sintaxis.conocido(tema, historia.temas, "tema"), hecho) for tema in args]


# Quién sabe qué


def _descubre(historia, escena, args, hecho):
    sintaxis.exigir(len(args) == 2, "descubre PERSONAJE SECRETO")
    escena.saberes.append(("descubre", _personaje(historia, args[0]), _secreto(historia, args[1]), [], hecho))


def _menciona(historia, escena, args, hecho):
    sintaxis.exigir(len(args) == 2, "menciona PERSONAJE SECRETO")
    escena.saberes.append(("menciona", _personaje(historia, args[0]), _secreto(historia, args[1]), [], hecho))


def _revela(historia, escena, args, hecho):
    sintaxis.exigir(len(args) > 3 and args[2] == "a", "revela PERSONAJE SECRETO a PERSONAJE…")
    quien, secreto = _personaje(historia, args[0]), _secreto(historia, args[1])
    oyentes = [_personaje(historia, p) for p in args[3:]]
    escena.saberes.append(("revela", quien, secreto, oyentes, hecho))


def _soliloquio(historia, escena, args, hecho):
    """Habla solo: lo que revela lo sabe el lector, pero ningún otro personaje."""
    _a_solas(historia, escena, "soliloquio", args, hecho)


def _aparte(historia, escena, args, hecho):
    """Lo dice delante de otros sin que lo oigan."""
    _a_solas(historia, escena, "aparte", args, hecho)


def _a_solas(historia, escena, verbo, args, hecho):
    sintaxis.exigir(len(args) in (1, 2), f"{verbo} PERSONAJE [SECRETO]")
    personaje = _personaje(historia, args[0])
    secreto = _secreto(historia, args[1]) if len(args) == 2 else None
    escena.a_solas.append((verbo, personaje, secreto, hecho))
    if secreto:
        escena.saberes.append((verbo, personaje, secreto, [], hecho))


def _version(historia, escena, args, hecho):
    """Lo que alguien cuenta de un secreto y no es la verdad: miente, se equivoca o es un narrador poco fiable."""
    sintaxis.exigir(
        len(args) == 3 or len(args) > 4 and args[3] == "a",
        'version PERSONAJE SECRETO "lo que cuenta" [a PERSONAJE…]; sin «a», se lo cuenta solo al lector',
    )
    quien, secreto, cuenta = _personaje(historia, args[0]), _secreto(historia, args[1]), args[2]
    oyentes = [_personaje(historia, p) for p in args[4:]]
    sintaxis.negar(quien not in oyentes, f"{quien} no puede contarse una versión a sí mismo")
    sintaxis.negar(oyentes or not escena.fuera, "en un trasfondo el lector no está: di a quién se lo cuenta")
    sintaxis.negar(
        sintaxis.llano(cuenta) != sintaxis.llano(historia.secretos[secreto]),
        "esa versión es la verdad del secreto: usa «revela»",
    )
    escena.versiones.append((quien, secreto, cuenta, oyentes, hecho))


def _intencional(_historia, escena, args, _hecho):
    sintaxis.exigir(len(args) == 2 and args[0] in TIPOS, f'intencional {"|".join(TIPOS)} "motivo"')
    escena.intencional[args[0]] = args[1]


VERBOS = {
    "cuando": _cuando,
    "dia": _dia,
    "dura": _dura,
    "durante": _durante,
    "tras": _tras,
    "en": _en,
    "presentes": _presentes,
    "edad": _edad,
    "mismo": _mismo,
    "narra": _narra,
    "trata": _trata,
    "descubre": _descubre,
    "menciona": _menciona,
    "revela": _revela,
    "soliloquio": _soliloquio,
    "aparte": _aparte,
    "version": _version,
    "intencional": _intencional,
}

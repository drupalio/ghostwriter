"""Las escenas van numeradas: si una cambia de número, cambian con ella las líneas que la nombran."""

from __future__ import annotations

import re

from ghostwriter.manuscrito.anotaciones import DE_ESCENA, EN_FRASE

NOMBRA = re.compile(r'(\s*(?:debe\s+)?(?:tras|durante)\s+)("?)([^"\s,]+)\2(.*)', re.S)
CABECERA = re.compile(r'^(\s*escena\s+)("[^"]*"|\S+)')
FUERA = None  # el número nuevo de una escena que se quita


def cabecera(linea, numero):
    """La línea «escena N "título"» con otro número."""
    return CABECERA.sub(rf"\g<1>{numero}", linea)


def renumerar(linea, nuevos):
    """La línea con los números nuevos, o None si nombraba una escena que ya no está: ir «tras» ella no significa nada.
    `nuevos`: {número de antes: el de ahora, o FUERA}. Lo que no esté ahí, como un trasfondo, se queda igual."""
    m = NOMBRA.fullmatch(linea)
    if not m or m[3] not in nuevos:
        return linea
    return None if nuevos[m[3]] is FUERA else f"{m[1]}{nuevos[m[3]]}{m[4]}"


def renumerar_lineas(lineas, nuevos):
    return [nueva for linea in lineas if (nueva := renumerar(linea, nuevos)) is not None]


def renumerar_texto(texto, nuevos):
    """Lo mismo, en las anotaciones que van dentro del texto de una escena."""

    def cambiar(m):
        nueva = renumerar(m[1], nuevos)
        return "" if nueva is None else m[0].replace(m[1], nueva, 1)

    nuevo = EN_FRASE.sub(cambiar, DE_ESCENA.sub(cambiar, texto))
    if None not in (renumerar(linea, nuevos) for linea in EN_FRASE.findall(texto) + DE_ESCENA.findall(texto)):
        return nuevo
    return re.sub(r"\n{3,}", "\n\n", nuevo).strip()  # sin el hueco que dejan las que se quitan

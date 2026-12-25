"""Cómo se escribe un guion en el manuscrito: la acción, en su línea, y lo que dice cada uno, detrás de su nombre.

    Marta entra con la chaqueta empapada.
    MARTA: (sin mirarlo) ¿Ya has cenado?
    TOMÁS: Se enfría.

Es cómodo de escribir a mano y no deja duda de quién habla. La forma de cine (el nombre en medio y el diálogo debajo) la
pone el programa al publicar.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import prosa

NOMBRE = r"[A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ0-9'’-]*(?: [A-ZÁÉÍÓÚÜÑ0-9][A-ZÁÉÍÓÚÜÑ0-9'’.-]*){0,3}"
COMO = r"\([^()\n]*\)"  # la acotación: cómo lo dice
HABLA = re.compile(rf"({NOMBRE})\s*({COMO})?\s*:\s*({COMO})?\s*(.*)")
SOLO_EL_NOMBRE = re.compile(rf"({NOMBRE})\s*({COMO})?\s*:?")
ENCABEZADO = re.compile(r"(?i)\s*(?:\d+[.)]\s*)?(?:INT|EXT)\b[./].*")
DE_LEJOS = re.compile(
    r"(?i)\b(?:off|v\.? ?o\.?|voz|tel[ée]fono|m[óo]vil|radio|televisi[óo]n|pantalla|grabaci[óo]n|fuera)\b"
)


DE_UNA_VEZ = 3  # frases


class Linea(NamedTuple):
    quien: str  # en mayúsculas; vacío si es una acción
    como: str  # la acotación, sin paréntesis
    dice: str  # o lo que se ve


def leer(texto):
    """[Linea] de una escena."""
    return [_linea(renglon) for renglon in texto.split("\n") if renglon.strip()]


def _linea(renglon):
    m = HABLA.fullmatch(renglon.strip())
    if not m:
        return Linea("", "", renglon.strip())
    return Linea(m[1], (m[2] or m[3] or "").strip("()").strip(), m[4].strip())


def escribir(lineas):
    """Lo contrario de `leer`: una línea para cada cosa."""
    return "\n\n".join(
        f"{linea.quien}: {f'({linea.como}) ' if linea.como else ''}{linea.dice}" if linea.quien else linea.dice
        for linea in lineas
    )


def ordenar(texto, personajes):
    """Lo que escribe el modelo, a esta forma: «Marta: hola», «MARTA» y debajo «hola», «MARTA.— hola». Sin el encabezado, que
    lo pone el programa."""
    suyos = {nombre.upper(): nombre.upper() for nombre in personajes}
    salida, espera = [], None  # quién va a hablar en el renglón que sigue
    for renglon in filter(str.strip, texto.split("\n")):
        renglon = _con_dos_puntos(_con_el_nombre_entero(renglon.strip(), suyos), suyos)
        if not renglon:
            continue
        if ENCABEZADO.fullmatch(renglon) and not salida:
            continue
        solo = SOLO_EL_NOMBRE.fullmatch(renglon)
        if solo and solo[1] in suyos:
            espera = Linea(solo[1], (solo[2] or "").strip("()"), "")
            continue
        if espera and re.fullmatch(COMO, renglon):
            espera = espera._replace(como=renglon.strip("()"))
            continue
        linea = _linea(renglon)
        if espera and not linea.quien:
            linea = espera._replace(dice=linea.dice.strip('«»" ').lstrip("—– "))
        espera = None
        linea = _si_no_dice_nada(linea)
        salida += [linea] if linea.quien else _por_planos(_sin_gritar(linea.dice, personajes))
    return escribir(salida)


def _con_el_nombre_entero(renglon, suyos):
    """«LO,LA: hola» → «LOLA: hola», y nada si es un trozo de nombre suelto: si se le frena para que no se repita, el modelo parte
    los nombres."""
    m = re.match(r"([A-ZÁÉÍÓÚÜÑ][A-ZÁÉÍÓÚÜÑ .,-]*?)(?=\s*(?:\(|:|$))", renglon)
    letras = re.sub(r"[ .,-]", "", m[1]) if m else ""
    if letras in suyos:
        return letras + renglon[m.end() :]
    return "" if m and m.end() == len(renglon) and any(nombre.startswith(letras) for nombre in suyos) else renglon


def _si_no_dice_nada(linea):
    """«ANA: (se sienta)» → «Ana se sienta.»: sin nada que decir, es una acción."""
    if not linea.quien or linea.dice or not linea.como:
        return linea
    return Linea("", "", f"{linea.quien} {linea.como.rstrip('.')}.")


def _sin_gritar(accion, personajes):
    """«ANA mira el suelo» → «Ana mira el suelo»: en mayúsculas, solo quien habla."""
    for nombre in personajes:
        accion = re.sub(rf"\b{re.escape(nombre.upper())}\b", nombre, accion)
    return accion


def _por_planos(accion):
    """Una acción larga, de pocas en pocas frases: en un guion, cada párrafo es lo que se ve de una vez."""
    seguidas = prosa.frases(accion)
    return [Linea("", "", " ".join(seguidas[n : n + DE_UNA_VEZ])) for n in range(0, len(seguidas), DE_UNA_VEZ)]


def _con_dos_puntos(renglon, suyos):
    """«Marta (seria): hola» y «MARTA.— hola», como «MARTA (seria): hola»."""
    m = re.match(rf"([^\W\d_][\w' -]{{0,30}}?)\s*({COMO})?\s*(?::|\.?\s?[—–-]\s?)\s*(?=\S)", renglon)
    if not m or m[1].upper() not in suyos:
        return renglon
    return f"{m[1].upper()}{f' {m[2]}' if m[2] else ''}: {renglon[m.end() :]}"


def vueltas(texto):
    """Cuántas réplicas repiten otra de la misma escena. Una puede ser a propósito; «Lo sabía» cuatro veces, no."""
    dichas = [llano(linea.dice) for linea in leer(texto) if linea.quien and len(linea.dice.split()) > 1]
    repetidas = len(dichas) - len(set(dichas))
    return repetidas if repetidas > 1 else 0


def sin_nombres(texto):
    """Lo que se ve y lo que se dice, sin quién lo dice ni cómo: en un guion, su nombre sale en cada línea."""
    return "\n".join(linea.dice for linea in leer(texto))


def solo_la_accion(texto):
    """Lo que se ve, sin lo que se dice."""
    return "\n".join(linea.dice for linea in leer(texto) if not linea.quien)

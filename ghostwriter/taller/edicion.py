"""Cambios en las líneas de un .ghost. Solo tocan texto: quien llama lee y guarda."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.vocabulario import DE_HILO, DE_OBJETO, MARCA
from ghostwriter.manuscrito import anotaciones, partes

DE_TIEMPO = ("cuando", "dia", "dura", "tras")
# De qué ficha depende cada hecho: verbo -> en qué pieza va su nombre
DE_FICHA = {
    "hilo": {verbo: puesto + 1 for verbo, puesto in DE_HILO.items()},
    "objeto": {verbo: puesto + 1 for verbo, puesto in DE_OBJETO.items()},
}


def _piezas(linea):
    return [pieza[0] for pieza in sintaxis.trocear(linea)]


def _abre_bloque(linea):
    return bool(re.match(r"\s*(escena|capitulo)\b", linea))


def tramo(lineas, escena):
    """(desde, hasta): las líneas de una escena, o de las fichas si es None, sin blancos al final."""
    if escena is None:
        desde, hasta = 0, _fin_de_las_fichas(lineas)
    else:
        cabeceras = (i for i, linea in enumerate(lineas) if re.match(r"\s*escena\b", linea))
        desde = next((i for i in cabeceras if _piezas(lineas[i])[1] == escena), None)
        if desde is None:
            raise ErrorGhost(f"no encuentro la escena {escena}")
        hasta = next((i for i in range(desde + 1, len(lineas)) if _abre_bloque(lineas[i])), len(lineas))
    while hasta > desde and not lineas[hasta - 1].strip():
        hasta -= 1
    return desde, hasta


def _fin_de_las_fichas(lineas):
    """Acaban en la primera escena o capítulo, y antes de los comentarios que los anuncian."""
    fin = next((i for i, linea in enumerate(lineas) if _abre_bloque(linea)), None)
    if fin is None:
        return len(lineas)
    while fin and (not lineas[fin - 1].strip() or lineas[fin - 1].lstrip().startswith("#")):
        fin -= 1
    return fin


def anadir(lineas, escena, hechos):
    """Pone los hechos al final de una escena (o de las fichas, si es None)."""
    _, fin = tramo(lineas, escena)
    sangria = "  " if escena else ""
    lineas[fin:fin] = [sangria + sintaxis.una_linea(hecho) for hecho in hechos]


def cambiar(lineas, accion, pide):
    """Aprueba, edita o quita una línea, si sigue como la vio el escritor."""
    i = pide["linea"] - 1
    if not 0 <= i < len(lineas) or lineas[i] != pide["original"]:
        raise ErrorGhost("el archivo ha cambiado; vuelve a cargarlo")
    if accion == "aprobar":
        lineas[i] = sintaxis.sin_marca(lineas[i])
    elif accion == "editar":
        lineas[i] = re.match(r"\s*", lineas[i])[0] + sintaxis.una_linea(pide["texto"])
    else:
        ficha = _piezas(lineas.pop(i))
        lineas[:] = [linea for linea in lineas if not _propuesta_de(linea, ficha)]


def _propuesta_de(linea, ficha):
    """¿Es una línea propuesta por la IA que habla de esa ficha? Si se quita la ficha, se va con ella."""
    piezas, verbos = _piezas(linea), DE_FICHA.get(ficha[0], {})
    if not piezas or piezas[0] not in verbos or not linea.rstrip().endswith(MARCA):
        return False
    return piezas[verbos[piezas[0]]] == ficha[1]


def cambiar_fecha(texto, lineas, prosa, pide):
    """Pone a la escena otra fecha (y hora, si se da), allí donde esté escrito su «cuando»: en el .ghost o
    anotado dentro del texto. Si no tenía, se añade en el .ghost. Devuelve el texto, cambiado o no."""
    fecha, hora = pide["fecha"], pide.get("hora")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha) or hora and not re.fullmatch(r"\d{1,2}:\d{2}", hora):
        raise ErrorGhost("fecha AAAA-MM-DD y hora HH:MM")
    nuevo = f"cuando {fecha}" + (f" {hora}" if hora else "")
    junto, origen = anotaciones.combinar(texto, prosa or "")
    escena = lectura.leer(junto).escenas.get(pide["escena"])
    if escena is None:
        raise ErrorGhost(f"no encuentro la escena {pide['escena']}")
    viejo = escena.cuando or escena.sin_anio
    if not viejo:
        anadir(lineas, pide["escena"], [nuevo])
        return prosa
    linea = viejo[-1].linea
    if linea not in origen:  # en el .ghost: se cambia la línea y se conserva su cita
        lineas[linea - 1] = re.sub(r"cuando\s+[^|#]*?(?=\s*(\||#|$))", nuevo, lineas[linea - 1], count=1)
        return prosa
    numero, desde, hasta = origen[linea]  # anotado en el texto: se cambia allí mismo
    del_texto = prosa.split("\n")
    entera = del_texto[numero - 1]
    anotacion = re.sub(r"cuando\s+[^\]|]*?(?=\s*(\]\]|\||$))", nuevo, entera[desde:hasta], count=1)
    del_texto[numero - 1] = entera[:desde] + anotacion + entera[hasta:]
    return "\n".join(del_texto)


def cambiar_tiempo(lineas, pide):
    """Sustituye cuándo ocurre la escena; lo que no cambia conserva su cita."""
    desde, hasta = tramo(lineas, pide["escena"])
    nuevas = [sintaxis.una_linea(linea) for linea in pide["lineas"]]
    quedan = []
    for linea in lineas[desde + 1 : hasta]:
        piezas = _piezas(linea)
        if piezas and piezas[0] in DE_TIEMPO:
            sin_cita = piezas[: piezas.index("|")] if "|" in piezas else piezas
            hecho = " ".join(sin_cita).removesuffix(MARCA).strip()
            if hecho not in nuevas:
                continue
            nuevas.remove(hecho)
        quedan.append(linea)
    lineas[desde + 1 : hasta] = ["  " + nueva for nueva in nuevas] + quedan


def con_hechos(ghost, md, escena, quita, pone):
    """(.ghost, texto) sin las líneas `quita` y con los hechos `pone` en la escena. Las líneas se numeran como en
    `anotaciones.combinar`: detrás de las del .ghost van las anotadas en el texto."""
    del_ghost, del_texto = ghost.splitlines(), (md or "").split("\n")
    origen = anotaciones.combinar(ghost, md or "")[1]
    for linea in sorted(quita, reverse=True):  # de atrás adelante, para que las demás posiciones sigan valiendo
        if linea in origen:
            numero, desde, hasta = origen[linea]
            del_texto[numero - 1] = del_texto[numero - 1][:desde] + del_texto[numero - 1][hasta:]
        else:
            del del_ghost[linea - 1]
    texto = None if md is None else "\n".join(del_texto)
    if pone and re.search(rf'(?m)^\s*escena\s+"?{re.escape(escena)}(?!\w)', ghost):
        anadir(del_ghost, escena, pone)
    elif pone:  # la escena solo está en el texto
        texto = _anotar_al_final(texto, escena, pone)
    return "\n".join(del_ghost).rstrip() + "\n", texto


def _anotar_al_final(texto, escena, hechos):
    """El texto con los hechos anotados al final de una escena."""
    fin = next(hasta for ident, _, hasta in partes.tramos(texto) if ident == escena)
    corte = len(texto[:fin].rstrip())
    anotados = "\n".join(":: " + sintaxis.una_linea(hecho) for hecho in hechos)
    return f"{texto[:corte]}\n\n{anotados}{texto[corte:]}"

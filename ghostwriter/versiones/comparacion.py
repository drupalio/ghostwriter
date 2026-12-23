"""Qué cambia de una versión a otra, escena a escena y frase a frase."""

from __future__ import annotations

import difflib
import re
from pathlib import Path
from typing import NamedTuple

from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.anotaciones import DE_ESCENA, EN_FRASE

IGUAL, FUERA, NUEVO, SALTO = "=", "-", "+", "…"  # los signos de cada frase
PARRAFO = "¶"  # la marca de que ahí acaba un párrafo


class Escena(NamedTuple):
    ident: str
    titulo: str
    texto: str  # con sus anotaciones


def comparar_contenidos(viejo, nuevo, nombre):
    """Qué cambia de `viejo` a `nuevo` ({ruta: bytes}): escena a escena, frase a frase, y las fichas."""
    ghost_viejo, escenas_viejas = _escenas(viejo, nombre)
    ghost_nuevo, escenas_nuevas = _escenas(nuevo, nombre)
    escenas = [_comparar_escena(antes, ahora) for antes, ahora in _parejas(escenas_viejas, escenas_nuevas)]
    fichas = _comparar_fichas(ghost_viejo, ghost_nuevo)
    cambiados = {ruta for ruta in {**viejo, **nuevo} if viejo.get(ruta) != nuevo.get(ruta)}
    return {
        "escenas": escenas,
        "fichas": fichas,
        "otros": sorted(ruta for ruta in cambiados if ruta != nombre and not ruta.endswith(".md")),
        "resumen": _resumen(escenas, fichas),
    }


def _resumen(escenas, fichas):
    cuentas = []
    for estado in ("cambiada", "nueva", "quitada"):
        n = sum(escena["estado"] == estado for escena in escenas)
        if n:
            cuentas.append(f"{n} {estado}" + ("s" if n > 1 else ""))
    if fichas:
        cuentas.append("cambios en fichas y reglas")
    return (", ".join(cuentas) or "Sin cambios").capitalize()


# Las escenas


def _escenas(contenido, nombre):
    """(el .ghost, sus escenas) de un contenido {ruta: bytes} de la historia."""
    ghost = contenido.get(nombre, b"").decode("utf-8", "replace")
    titulos = dict(re.findall(r'(?m)^\s*escena\s+(\S+)\s+"([^"]*)"', ghost))
    m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"', ghost)
    ruta = (Path(nombre).parent / m[1]).as_posix() if m else ""
    manuscrito = contenido.get(ruta, b"").decode("utf-8", "replace")
    if not manuscrito:  # las escenas son las del .ghost
        return ghost, [Escena(ident, titulo, "") for ident, titulo in titulos.items()]
    return ghost, [
        Escena(ident, titulos.get(ident, f"Escena {ident}"), texto) for ident, texto in partes.partir(manuscrito)
    ]


def _parejas(viejas, nuevas):
    """[(la de antes, la de ahora)], con None donde una escena es nueva o se ha quitado. Se emparejan por el título."""
    titulos = [[escena.titulo.strip().lower() for escena in escenas] for escenas in (viejas, nuevas)]
    parejas = []
    for que, i1, i2, j1, j2 in difflib.SequenceMatcher(None, *titulos, autojunk=False).get_opcodes():
        juntas = min(i2 - i1, j2 - j1) if que in ("equal", "replace") else 0
        parejas += zip(viejas[i1 : i1 + juntas], nuevas[j1 : j1 + juntas])
        parejas += [(vieja, None) for vieja in viejas[i1 + juntas : i2]]
        parejas += [(None, nueva) for nueva in nuevas[j1 + juntas : j2]]
    return parejas


def _comparar_escena(antes, ahora):
    frases = _diferencias(_frases_de(antes), _frases_de(ahora))
    notas_antes, notas_ahora = _anotaciones(antes), _anotaciones(ahora)
    notas = {
        "mas": [nota for nota in notas_ahora if nota not in notas_antes],
        "menos": [nota for nota in notas_antes if nota not in notas_ahora],
    }
    otro_titulo = bool(antes and ahora) and antes.titulo != ahora.titulo
    if not antes:
        estado = "nueva"
    elif not ahora:
        estado = "quitada"
    else:
        cambia = any(signo in (FUERA, NUEVO) for signo, _ in frases) or any(notas.values()) or otro_titulo
        estado = "cambiada" if cambia else "igual"
    escena = {
        "id": (ahora or antes).ident,
        "titulo": (ahora or antes).titulo,
        "estado": estado,
        "mas": _cuenta(frases, NUEVO),
        "menos": _cuenta(frases, FUERA),
        "anotaciones": notas,
    }
    if otro_titulo:
        escena["antes"] = antes.titulo
    if estado != "igual":
        escena["frases"] = [list(frase) for frase in frases]
    return escena


def _cuenta(frases, signo):
    return sum(suyo == signo and frase != PARRAFO for suyo, frase in frases)


def _anotaciones(escena):
    texto = escena.texto if escena else ""
    return [" ".join(nota.split()) for patron in (EN_FRASE, DE_ESCENA) for nota in patron.findall(texto)]


# Las fichas


def _comparar_fichas(viejo, nuevo):
    """Las líneas del .ghost que cambian. Las de escena no: ya salen con su escena."""
    fichas = []
    for signo, linea in _diferencias(viejo.splitlines(), nuevo.splitlines(), 0):
        if signo in (FUERA, NUEVO) and not re.match(r"\s*escena\s", linea):
            fichas.append([signo, linea])
        elif fichas and fichas[-1][0] != SALTO:
            fichas.append([SALTO, ""])
    if fichas and fichas[-1][0] == SALTO:
        fichas.pop()
    return fichas


# Las frases


def _frases_de(escena):
    return partir_frases(anotaciones.limpiar(escena.texto)) if escena else []


def partir_frases(texto):
    """El texto en frases, con ¶ entre párrafos, para comparar frase a frase."""
    frases = []
    for parrafo in re.split(r"\n\s*\n", texto):
        parrafo = " ".join(parrafo.split())
        if not parrafo:
            continue
        if frases:
            frases.append(PARRAFO)
        desde = 0
        for fin in re.finditer(r"[.!?…][»”\"')]*(\s+|$)", parrafo):
            frases.append(parrafo[desde : fin.end()].strip())
            desde = fin.end()
        if parrafo[desde:]:
            frases.append(parrafo[desde:])
    return frases


def _diferencias(viejas, nuevas, contexto=1):
    """[(signo, frase)]. De lo que sigue igual solo quedan `contexto` frases a cada lado; el resto se salta."""
    salida = []
    for que, i1, i2, j1, j2 in difflib.SequenceMatcher(None, viejas, nuevas, autojunk=False).get_opcodes():
        if que != "equal":
            salida += [(FUERA, frase) for frase in viejas[i1:i2]] + [(NUEVO, frase) for frase in nuevas[j1:j2]]
            continue
        iguales = [(IGUAL, frase) for frase in viejas[i1:i2]]
        if len(iguales) > 2 * contexto + 1:
            antes = iguales[:contexto] if salida else []
            despues = iguales[-contexto:] if i2 < len(viejas) else []
            iguales = [*antes, (SALTO, ""), *despues]
        salida += iguales
    return [frase for frase in salida if frase != (IGUAL, PARRAFO)]

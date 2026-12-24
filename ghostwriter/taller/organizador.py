"""Crear, mover, partir y borrar escenas y capítulos, en el .ghost y en el manuscrito a la vez."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ghostwriter.lenguaje import lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import emparejar, numeracion, partes

SIN_TITULO = "Escena nueva"


@dataclass
class Escena:
    id: str | None  # su número en el archivo, o None si es nueva
    lineas: list  # sus líneas del .ghost: la cabecera y lo que pasa en ella
    texto: str | None  # su parte del manuscrito, si lo hay y ya está escrita
    capitulo: str | None

    @property
    def titulo(self):
        return sintaxis.trocear(self.lineas[0])[2][0]

    @titulo.setter
    def titulo(self, nuevo):
        self.lineas[0] = re.sub(r'"[^"]*"', lambda _: f'"{nuevo}"', self.lineas[0], count=1)


# Partir y volver a montar el .ghost


def cabecera(ident, titulo, capitulo, anterior):
    """Las líneas que abren una escena, con su «capitulo» delante si empieza uno."""
    abre = f'\ncapitulo "{sintaxis.limpio(capitulo)}"' if capitulo and capitulo != anterior else ""
    return f'{abre}\nescena {ident} "{titulo}"\n'


def _partir(lineas):
    """(las líneas de las fichas, [las líneas de cada escena]), sin los capítulos."""
    lineas = [linea for linea in lineas if not re.match(r"\s*capitulo\b", linea)]
    cortes = [i for i, linea in enumerate(lineas) if re.match(r"\s*escena\b", linea)]
    fichas = lineas[: cortes[0]] if cortes else lineas
    return _sin_huecos(fichas), [_sin_huecos(lineas[i:j]) for i, j in zip(cortes, [*cortes[1:], len(lineas)])]


def _id(bloque):
    return sintaxis.trocear(bloque[0])[1][0]


def _sin_huecos(lineas):
    """Sin las líneas en blanco del final."""
    fin = len(lineas)
    while fin and not lineas[fin - 1].strip():
        fin -= 1
    return lineas[:fin]


def _montar(fichas, escenas, base, nuevos):
    """Las líneas del .ghost con las escenas en este orden, numeradas desde `base`."""
    lineas, capitulo = [*numeracion.renumerar_lineas(fichas, nuevos), ""], None
    for numero, escena in enumerate(escenas, base):
        if escena.capitulo and escena.capitulo != capitulo:
            lineas.append(f'capitulo "{escena.capitulo}"')
        capitulo = escena.capitulo
        lineas.append(numeracion.cabecera(escena.lineas[0], numero))
        lineas += [*numeracion.renumerar_lineas(escena.lineas[1:], nuevos), ""]
    return lineas


# Seguir a un texto que ha cambiado fuera (en Word)


def rehacer(lineas, prosa, nueva):
    """(las líneas del .ghost en el orden del texto nuevo, qué ha cambiado). Cada escena conserva sus hechos, y los
    capítulos salen de los títulos del texto nuevo."""
    fichas, bloques = _partir(lineas)
    viejas, nuevas = titulos(prosa) if prosa.strip() else [], titulos(nueva)
    if len(viejas) != len(bloques):  # el .ghost y el texto no iban a la par: se empareja por posición lo que se pueda
        viejas = (viejas + [("", "")] * len(bloques))[: len(bloques)]
    pares = emparejar.emparejar(viejas, nuevas)  # de cada escena nueva, qué vieja era o None
    cambios = {"escenas nuevas": [], "con cambios": [], "cambiadas de sitio": [], "quitadas": [], "hechos": 0}
    escenas, previa = [], -1
    for numero, (i, (titulo, texto), capitulo) in enumerate(zip(pares, nuevas, partes.capitulos_de(nueva)), 1):
        capitulo = sintaxis.limpio(capitulo)
        nombre = sintaxis.limpio(titulo) or f"Escena {numero}"
        if i is None:
            escenas.append(Escena(None, [f'escena {numero} "{nombre}"'], texto, capitulo))
            cambios["escenas nuevas"].append(f"{numero} «{nombre}»")
            continue
        escena = Escena(_id(bloques[i]), bloques[i], texto, capitulo)
        titulo_antes, texto_antes = viejas[i]
        if titulo and escena.titulo == titulo_antes != titulo:  # llevaba el título de Word: lo sigue
            escena.titulo = nombre
        escenas.append(escena)
        ahora = f"{numero} «{escena.titulo}»"
        if texto != texto_antes:
            cambios["con cambios"].append(ahora)
        if i < previa:
            cambios["cambiadas de sitio"].append(ahora)
        previa = max(previa, i)
    for i, bloque in enumerate(bloques):
        if i not in pares:
            cambios["quitadas"].append(f"«{sintaxis.trocear(bloque[0])[2][0]}»")
            cambios["hechos"] += sum(1 for linea in bloque[1:] if linea.strip())
    nuevos = dict.fromkeys(map(_id, bloques), numeracion.FUERA)
    nuevos.update({escena.id: str(numero) for numero, escena in enumerate(escenas, 1) if escena.id})
    return _montar(fichas, escenas, 1, nuevos), cambios


def titulos(md):
    """[(título, texto)] de cada escena: el de su capítulo si es la única que tiene, o ""."""
    capitulos = partes.capitulos_de(md)
    return [
        (capitulo if capitulos.count(capitulo) == 1 else "", texto)
        for capitulo, (_, texto) in zip(capitulos, partes.partir(md))
    ]


# Lo que se organiza desde la app


def organizar(lineas, prosa, pide):
    """Hace una de las ACCIONES (`d["accion"]`) y renumera ambos archivos a la vez. Devuelve (líneas, texto)."""
    fichas, escenas = _leer(lineas, prosa)
    antes = [escena.id for escena in escenas]
    ACCIONES[pide["accion"]](escenas, pide)
    base = int(antes[0]) if antes and antes[0].isdecimal() else 1
    nuevos = dict.fromkeys(antes, numeracion.FUERA)
    nuevos.update({escena.id: str(numero) for numero, escena in enumerate(escenas, base) if escena.id})
    salida = _montar(fichas, escenas, base, nuevos)
    if prosa is None:
        return salida, None
    montado = [(e.capitulo or "", e.texto and numeracion.renumerar_texto(e.texto, nuevos)) for e in escenas]
    nueva = partes.recomponer(prosa, montado, base)
    escritas = [(str(numero), texto) for numero, (_, texto) in enumerate(montado, base) if texto is not None]
    if partes.partir(nueva) != escritas:
        raise ErrorGhost("el texto no puede contener separadores de escena (***, ## o **1.**)")
    return salida, nueva


def _leer(lineas, prosa):
    """(las líneas de las fichas, [Escena])"""
    historia = lectura.leer("\n".join(lineas))
    capitulo_de = {escena.id: escena.capitulo for escena in historia.escenas.values()}
    if not historia.capitulos and prosa is not None and len(partes.capitulos_de(prosa)) == len(historia.escenas):
        # un .ghost de antes de los capítulos: los títulos ## del texto lo eran
        capitulo_de = dict(zip(historia.escenas, (titulo or None for titulo in partes.capitulos_de(prosa))))
    fichas, bloques = _partir(lineas)
    idents = [_id(bloque) for bloque in bloques]
    textos = [None] * len(bloques)
    if prosa is not None:
        escritas = partes.partir(prosa)
        # con números se sabe cuáles faltan por escribir; sin ellos, solo si faltan todas
        esperadas = [i for i in idents if i in dict(escritas)] if partes.numerado(prosa) or not escritas else idents
        if [ident for ident, _ in escritas] != esperadas:
            raise ErrorGhost("las escenas del manuscrito y las del .ghost no coinciden; iguálalas antes")
        textos = [dict(escritas).get(ident) for ident in idents]
    return fichas, [
        Escena(ident, bloque, texto, capitulo_de.get(ident)) for ident, bloque, texto in zip(idents, bloques, textos)
    ]


def _puesto(escenas, ident):
    """En qué puesto está una escena."""
    puesto = next((i for i, escena in enumerate(escenas) if escena.id == ident), None)
    if puesto is None:
        raise ErrorGhost(f"no encuentro la escena {ident}")
    return puesto


def _puesto_nuevo(escenas, pide):
    """Dónde va la escena: después de la que dice `despues_de`, o la primera si es None."""
    return 0 if pide["despues_de"] is None else _puesto(escenas, pide["despues_de"]) + 1


def _titulo_de_capitulo(escenas, titulo):
    nuevo = sintaxis.limpio(titulo)
    if nuevo in {escena.capitulo for escena in escenas}:
        raise ErrorGhost(f"ya hay un capítulo «{nuevo}»")
    return nuevo


def _cambiar_capitulo_desde(escenas, puesto, viejo, nuevo):
    """El capítulo nuevo se lleva las escenas seguidas que eran del viejo."""
    for escena in escenas[puesto:]:
        if escena.capitulo != viejo:
            break
        escena.capitulo = nuevo


def _nuevo_capitulo(escenas, pide):
    if not sintaxis.limpio(pide["titulo"]):
        raise ErrorGhost("el capítulo necesita un título")
    nuevo = _titulo_de_capitulo(escenas, pide["titulo"])
    puesto = _puesto(escenas, pide["desde"])
    _cambiar_capitulo_desde(escenas, puesto, escenas[puesto].capitulo, nuevo)


def _renombrar_capitulo(escenas, pide):
    nuevo = sintaxis.limpio(pide["nuevo"])
    if not nuevo:
        raise ErrorGhost("el capítulo necesita un título")
    for escena in escenas:
        if escena.capitulo == pide["viejo"]:
            escena.capitulo = nuevo


def _nueva_escena(escenas, pide):
    texto = pide["texto"].replace("\r\n", "\n").strip() or None  # vacía: está en el plan y falta escribirla
    puesto = _puesto_nuevo(escenas, pide)
    if "capitulo" in pide:
        capitulo = sintaxis.limpio(pide["capitulo"]) or None
    else:  # entra en el capítulo de la de antes
        vecina = escenas[max(puesto - 1, 0)] if escenas else None
        capitulo = vecina.capitulo if vecina else None
    hechos = ["  " + sintaxis.una_linea(hecho) for hecho in pide.get("hechos", [])]
    lineas = [_abre(pide.get("titulo")), *hechos]
    escenas.insert(puesto, Escena(None, lineas, texto, capitulo))


def _abre(titulo):
    """La cabecera de una escena nueva; el número lo pone _montar."""
    return f'escena 0 "{sintaxis.limpio(titulo or "") or SIN_TITULO}"'


def _partir_escena(escenas, pide):
    """Una escena nueva empieza donde estaba el cursor: `antes` se queda y `despues` se va con ella."""
    puesto = _puesto(escenas, pide["escena"])
    viejo = escenas[puesto].capitulo
    nuevo = (
        _titulo_de_capitulo(escenas, pide["capitulo_nuevo"])
        if sintaxis.limpio(pide.get("capitulo_nuevo") or "")
        else None
    )
    escenas[puesto].texto = pide["antes"]
    escenas.insert(puesto + 1, Escena(None, [_abre(pide.get("titulo"))], pide["despues"], viejo))
    if nuevo:
        _cambiar_capitulo_desde(escenas, puesto + 1, viejo, nuevo)


def _borrar(escenas, pide):
    del escenas[_puesto(escenas, pide["escena"])]


def _mover(escenas, pide):
    """Cambia una escena de sitio, de título o de capítulo."""
    escena = escenas.pop(_puesto(escenas, pide["escena"]))
    puesto = _puesto_nuevo(escenas, pide)
    titulo = sintaxis.limpio(pide.get("titulo") or "")
    if titulo:
        viejo, escena.titulo = escena.titulo, titulo
        if escena.capitulo == viejo and all(otra.capitulo != viejo for otra in escenas):
            escena.capitulo = titulo  # un capítulo de una sola escena con su mismo título: siguen juntos
    if "capitulo" in pide:
        escena.capitulo = sintaxis.limpio(pide["capitulo"]) or None
    escenas.insert(puesto, escena)


ACCIONES = {
    "escena": _nueva_escena,
    "organizar": _mover,
    "partir": _partir_escena,
    "borrar_escena": _borrar,
    "capitulo": _renombrar_capitulo,
    "nuevo_capitulo": _nuevo_capitulo,
}


# El texto de una escena


def cambiar_prosa(prosa, pide):
    """El manuscrito con el texto de una escena cambiado."""
    if prosa is None:
        raise ErrorGhost("no encuentro el manuscrito")
    tramo = next((t for t in partes.tramos(prosa) if t[0] == pide["escena"]), None)
    if not tramo or prosa[tramo[1] : tramo[2]] != pide["original"]:
        raise ErrorGhost("el manuscrito ha cambiado; vuelve a cargarlo")
    _, desde, hasta = tramo
    nuevo = pide["texto"].replace("\r\n", "\n").strip()
    salida = prosa[:desde] + nuevo + prosa[hasta:]
    espera = [(ident, nuevo if ident == pide["escena"] else texto) for ident, texto in partes.partir(prosa)]
    if partes.partir(salida) != espera:
        raise ErrorGhost("el texto no puede quedar vacío ni contener separadores de escena (***, ## o **1.**)")
    return salida


def prosas_de(md):
    """{escena: su texto}, si el manuscrito va numerado."""
    return {ident: md[a:b] for ident, a, b in partes.tramos(md) if ident} if md and partes.numerado(md) else {}

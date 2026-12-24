"""Leer los documentos del autor y subrayar lo que sirve para el tema.

El modelo no copia las frases: las elige por su número. Así una nota no puede decir algo que el documento no dice.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.escritor.ensayo.textos import ELEGIDAS, SUBRAYA
from ghostwriter.fuentes import documentos, notas
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost

PALABRAS = 900  # por trozo que lee el modelo de una vez
TROZOS = 24  # como mucho: cada uno tarda unos segundos
POR_TROZO = (4, 12)  # frases que se subrayan en cada uno: más si hay pocos
NOTAS = 36  # en total: más no caben en la cabeza de un modelo pequeño
UNA_FRASE = (5, 70)  # palabras: menos no dice nada, más no es una frase
FIN = re.compile(r"(?<=[.!?…])[»”\")]*\s+(?=[¿¡«“\"(]?[A-ZÁÉÍÓÚÜÑ\d])")
ABREVIADA = re.compile(r"(?i)\b(?:arts?|n[úu]ms?|n\.?º|sra?|dra?|p[áa]gs?|pp?|vol|ed|figs?|cap|aprox|uds?|vs|[A-Z])\.$")


class Trozo(NamedTuple):
    fuente: str
    frases: list


def reunir(idea, modelo, decir):
    """Lo que se puede citar: {"de": de dónde sale, "notas": [{"fuente", "texto"}]}, primero las que copió el autor.
    Si ya se había leído lo mismo para lo mismo, no se vuelve a leer."""
    historia = lectura.leer(idea.ghost)
    if not historia.fuentes:
        raise ErrorGhost("añade antes tus documentos en «Fuentes»: la IA solo escribe con lo que hay en ellos")
    propias = [{"fuente": nota.fuente, "texto": nota.texto} for nota in historia.notas.values()]
    de = [idea.texto, sorted(fuente.archivo for fuente in historia.fuentes.values()), [n["texto"] for n in propias]]
    if idea.material and idea.material["de"] == de:
        return idea.material
    elegidas = _subrayar(idea, _trozos(historia, idea.carpeta), modelo, decir)
    ya = {nota["texto"] for nota in propias}
    nuevas = [nota for nota in elegidas if nota["texto"] not in ya][: max(0, NOTAS - len(propias))]
    if not propias and not nuevas:
        raise ErrorGhost("en tus documentos no he encontrado nada sobre ese tema: cambia el encargo o añade otros")
    decir(f"Tengo {len(propias) + len(nuevas)} notas de tus documentos.")
    return {"de": de, "notas": propias + nuevas}


def _trozos(historia, carpeta):
    trozos = []
    for nombre, fuente in historia.fuentes.items():
        frases, palabras = [], 0
        for frase in en_frases(documentos.leer(carpeta, fuente.archivo).texto):
            frases.append(frase)
            palabras += len(frase.split())
            if palabras >= PALABRAS:
                trozos.append(Trozo(nombre, frases))
                frases, palabras = [], 0
        if frases:
            trozos.append(Trozo(nombre, frases))
    return trozos


def en_frases(texto):
    """Las frases de un documento que se pueden citar solas. No corta en «art. 5» ni en «J. Pérez»."""
    salida = []
    for parrafo in re.split(r"[\n\f]+", texto):
        junta = ""
        for frase in FIN.split(" ".join(parrafo.split())):
            junta = f"{junta} {frase}".strip()
            if not ABREVIADA.search(junta):
                salida.append(junta)
                junta = ""
        if junta:
            salida.append(junta)
    return [frase for frase in salida if UNA_FRASE[0] <= len(frase.split()) <= UNA_FRASE[1]]


def _subrayar(idea, trozos, modelo, decir):
    """Las frases elegidas, repartidas: primero la mejor de cada trozo, luego la segunda…"""
    leidos = _los_que_mas_tienen_que_ver(idea.texto, trozos)
    if len(leidos) < len(trozos):
        decir(f"Tus documentos son largos: leo {len(leidos)} trozos de {len(trozos)}, los que más tienen que ver.")
    cuantas, por_trozo = max(POR_TROZO[0], min(POR_TROZO[1], NOTAS // max(1, len(leidos)))), []
    for n, trozo in enumerate(leidos, 1):
        decir(f"Leyendo tus documentos: parte {n} de {len(leidos)}, de «{trozo.fuente}»…")
        numeradas = "\n".join(f"{i}. {frase}" for i, frase in enumerate(trozo.frases, 1))
        mensajes = [
            {"role": "system", "content": SUBRAYA.format(cuantas=cuantas)},
            {"role": "user", "content": f"TEMA: {idea.texto}\n\nTROZO DE «{trozo.fuente}»\n{numeradas}"},
        ]
        numeros = modelo.datos(mensajes, ELEGIDAS).get("frases") or []
        validos = dict.fromkeys(i for i in numeros if isinstance(i, int) and 1 <= i <= len(trozo.frases))
        por_trozo.append([(trozo.fuente, notas.limpia(trozo.frases[i - 1])) for i in list(validos)[:cuantas]])
    ordenadas = [suyas[puesto] for puesto in range(cuantas) for suyas in por_trozo if puesto < len(suyas)]
    return [{"fuente": fuente, "texto": texto} for fuente, texto in dict.fromkeys(ordenadas)]


def _los_que_mas_tienen_que_ver(tema, trozos):
    """Los trozos que comparten más palabras con el tema, con al menos uno de cada documento."""
    if len(trozos) <= TROZOS:
        return trozos
    buscadas = citas.palabras(tema)
    puntos = {n: len(buscadas & citas.palabras(" ".join(trozo.frases))) for n, trozo in enumerate(trozos)}
    mejores = sorted(puntos, key=puntos.get, reverse=True)
    uno_de_cada = {trozos[n].fuente: n for n in reversed(mejores)}.values()
    elegidos = list(dict.fromkeys([*uno_de_cada, *mejores]))[:TROZOS]
    return [trozos[n] for n in sorted(elegidos)]

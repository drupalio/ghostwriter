"""Los documentos del autor, leídos en trozos: qué frases sirven para algo.

El modelo no copia las frases: las elige por su número. Así una nota no puede decir algo que el documento no dice.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.fuentes import documentos, notas
from ghostwriter.ia.esquemas import lista, obj
from ghostwriter.ia.lectura import citas

PALABRAS = 900  # por trozo que lee el modelo de una vez
TROZOS = 24  # como mucho: cada uno tarda unos segundos
POR_TROZO = (4, 12)  # frases que se subrayan en cada uno: más si hay pocos
UNA_FRASE = (5, 70)  # palabras: menos no dice nada, más no es una frase
FIN = re.compile(r"(?<=[.!?…])[»”\")]*\s+(?=[¿¡«“\"(]?[A-ZÁÉÍÓÚÜÑ\d])")
ABREVIADA = re.compile(r"(?i)\b(?:arts?|n[úu]ms?|n\.?º|sra?|dra?|p[áa]gs?|pp?|vol|ed|figs?|cap|aprox|uds?|vs|[A-Z])\.$")
SE_APOYA = re.compile(
    r"(?:[\w,]+ ){0,3}(?:ell[oa]s|es[eoa]s?|amb[oa]s)\b", re.IGNORECASE
)  # al empezar: habla de algo dicho antes
ELEGIDAS = obj(frases=lista({"type": "integer"}))


class Trozo(NamedTuple):
    fuente: str
    frases: list


def trozos_de(historia, carpeta):
    """[Trozo]: los documentos, en lo que cabe leer de una vez."""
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
    """Las frases de un documento que se pueden citar solas. No corta en «art. 5» ni en «J. Pérez». «En dos de ellas las pérdidas
    aumentaron» va con la de antes, que dice quiénes son ellas."""
    salida = []
    for parrafo in re.split(r"[\n\f]+", texto):
        junta, suyas = "", []
        for frase in FIN.split(" ".join(parrafo.split())):
            junta = f"{junta} {frase}".strip()
            if not ABREVIADA.search(junta):
                suyas.append(_con_la_de_antes(junta, suyas))
                junta = ""
        if junta:
            suyas.append(junta)
        salida += suyas
    return [frase for frase in salida if UNA_FRASE[0] <= len(frase.split()) <= UNA_FRASE[1]]


def _con_la_de_antes(frase, suyas):
    juntas = f"{suyas[-1]} {frase}" if suyas and SE_APOYA.match(frase) else frase
    return juntas if len(juntas.split()) <= UNA_FRASE[1] else frase


def subrayar(tema, trozos, modelo, decir, que_busca, en_total):
    """[{fuente, texto}]: las frases elegidas, repartidas: primero la mejor de cada trozo, luego la segunda… `que_busca`: lo que
    se le explica al modelo, con el hueco {cuantas}."""
    leidos = los_que_mas_tienen_que_ver(tema, trozos)
    if len(leidos) < len(trozos):
        decir(f"Tus documentos son largos: leo {len(leidos)} trozos de {len(trozos)}, los que más tienen que ver.")
    cuantas, por_trozo = max(POR_TROZO[0], min(POR_TROZO[1], en_total // max(1, len(leidos)))), []
    for n, trozo in enumerate(leidos, 1):
        decir(f"Leyendo tus documentos: parte {n} de {len(leidos)}, de «{trozo.fuente}»…")
        numeradas = "\n".join(f"{i}. {frase}" for i, frase in enumerate(trozo.frases, 1))
        mensajes = [
            {"role": "system", "content": que_busca.format(cuantas=cuantas)},
            {"role": "user", "content": f"TEMA: {tema}\n\nTROZO DE «{trozo.fuente}»\n{numeradas}"},
        ]
        numeros = modelo.datos(mensajes, ELEGIDAS).get("frases") or []
        validos = dict.fromkeys(i for i in numeros if isinstance(i, int) and 1 <= i <= len(trozo.frases))
        por_trozo.append([(trozo.fuente, notas.limpia(trozo.frases[i - 1])) for i in list(validos)[:cuantas]])
    ordenadas = [suyas[puesto] for puesto in range(cuantas) for suyas in por_trozo if puesto < len(suyas)]
    enteras = [una for una in dict.fromkeys(ordenadas) if not _va_dentro_de_otra(una, ordenadas)]
    return [{"fuente": fuente, "texto": texto} for fuente, texto in enteras]


def _va_dentro_de_otra(una, todas):
    return any(una != otra and una[0] == otra[0] and otra[1].startswith(una[1]) for otra in todas)


def los_que_mas_tienen_que_ver(tema, trozos, cuantos=TROZOS):
    """Los trozos que comparten más palabras con el tema, con al menos uno de cada documento."""
    if len(trozos) <= cuantos:
        return trozos
    buscadas = citas.palabras(tema)
    puntos = {n: len(buscadas & citas.palabras(" ".join(trozo.frases))) for n, trozo in enumerate(trozos)}
    mejores = sorted(puntos, key=puntos.get, reverse=True)
    uno_de_cada = {trozos[n].fuente: n for n in reversed(mejores)}.values()
    elegidos = list(dict.fromkeys([*uno_de_cada, *mejores]))[:cuantos]
    return [trozos[n] for n in sorted(elegidos)]

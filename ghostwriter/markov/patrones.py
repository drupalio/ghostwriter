"""Lo que se repite: fórmulas de palabras, construcciones y formas de escena que vuelven más de lo que tocaría."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

LARGOS = (6, 5, 4, 3)  # estados seguidos, de más a menos: una fórmula larga tapa las cortas que lleva dentro
VECES = 3
SITIOS = 4


def repetidos(secuencias, veces=VECES, largos=LARGOS, sirve=lambda patron: True):
    """[{pattern, seen, expected, bits, places}], de lo más llamativo a lo menos. `secuencias`: [(dónde, [estados])].

    `expected`: cuántas veces saldría si cada estado dependiera solo del anterior. Se señala lo que sale al menos el
    doble de lo esperado."""
    solos, pares = Counter(), Counter()
    for _, estados in secuencias:
        solos.update(estados)
        pares.update(zip(estados, estados[1:]))
    salida, tapados = [], set()
    for largo in largos:
        donde = defaultdict(list)
        for sitio, estados in secuencias:
            for i in range(len(estados) - largo + 1):
                donde[tuple(estados[i : i + largo])].append(sitio)
        for patron, sitios in donde.items():
            if len(sitios) < veces or patron in tapados or not sirve(patron):
                continue
            esperadas = solos[patron[0]] * math.prod(pares[a, b] / solos[a] for a, b in zip(patron, patron[1:]))
            if len(sitios) < 2 * esperadas:
                continue
            tapados |= {patron[i:j] for i in range(largo) for j in range(i + 3, largo + 1)}
            salida.append(
                {
                    "pattern": list(patron),
                    "seen": len(sitios),
                    "expected": round(esperadas, 2),
                    "bits": round(math.log2(len(sitios) / esperadas), 1),
                    "places": list(dict.fromkeys(sitios))[:SITIOS],
                }
            )
    return sorted(salida, key=lambda uno: (-uno["seen"] * uno["bits"], uno["pattern"]))


def frecuentes(secuencias, veces=2, largos=(5, 4, 3, 2)):
    """[{pattern, seen, share, places}]: las secuencias que más salen, llamen o no la atención."""
    salida, tapados = [], {}
    for largo in largos:
        donde = defaultdict(list)
        for sitio, estados in secuencias:
            for i in range(len(estados) - largo + 1):
                donde[tuple(estados[i : i + largo])].append(sitio)
        todas = sum(map(len, donde.values()))
        for patron, sitios in donde.items():
            if len(sitios) < veces or tapados.get(patron, 0) >= len(sitios):
                continue
            for i in range(largo):
                for j in range(i + 2, largo + 1):
                    tapados[patron[i:j]] = max(tapados.get(patron[i:j], 0), len(sitios))
            salida.append(
                {
                    "pattern": list(patron),
                    "seen": len(sitios),
                    "share": round(len(sitios) / todas, 4),
                    "places": list(dict.fromkeys(sitios))[:SITIOS],
                }
            )
    return sorted(salida, key=lambda uno: (-uno["seen"] * len(uno["pattern"]), uno["pattern"]))

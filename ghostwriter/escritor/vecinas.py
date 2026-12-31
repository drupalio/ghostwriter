"""Que una frase cambiada no pise a las de al lado.

Al modelo se le pide que cambie frases sueltas, con su número. Cada una le queda bien, pero mira poco las demás: vuelve a contar lo que
ya cuenta la de antes («caminó hacia la puerta y la abrió. Mateo abrió la puerta…»), dice otra vez quién lo hace («Julia dio un paso.
Julia avanzó») o quita la que decía de quién hablan las demás («Fermín iba detrás. Se detuvo»).
"""

from __future__ import annotations

import re

from ghostwriter.escritor import retoques
from ghostwriter.revision.estilo import VACIAS

RAIZ, LARGA = 5, 4  # letras: con cuántas se reconocen «abrió» y «abrir», y las palabras que cuentan
CASI_TODAS, BASTANTES = 0.75, 3  # palabras que dicen algo, de la más corta de las dos
ENTERA = 4  # palabras: una frase así de larga, dentro de otra, no es casualidad
# Una frase que no dice quién lo hace: «No se movió», «Sus botas crujían», «Detuvo la pala»
SIN_QUIEN = re.compile(
    r"(?:no|se|le|les|sus?) \w|\w*(?:tuvo|puso|dijo|hizo|vino|quiso|supo|pudo|trajo)\b", re.IGNORECASE
)
PRIMERA = re.compile(r"\w+")


def sin_pisar(prosa, cambios):
    """Los cambios {índice: nueva}, sin lo que ya dicen las vecinas. El que solo diría eso se queda sin hacer."""
    frases, quedan, puestas = retoques.en_frases(prosa), {}, []
    for indice, (parrafo, frase) in enumerate(frases):
        nueva = cambios.get(indice, frase)
        if not nueva:
            antes = [otra for n, otra in puestas if n == parrafo]
            despues = [cambios.get(n, otra) for n, (suyo, otra) in enumerate(frases) if n > indice and suyo == parrafo]
            if _dice_de_quien_hablan(frase, antes, despues, prosa):
                nueva = frase
        elif nueva != frase:
            anterior = puestas[-1][1] if puestas else ""
            nueva = _con_lo_suyo(nueva, frase, anterior)
            siguiente = cambios.get(indice + 1, frases[indice + 1][1]) if indice + 1 < len(frases) else ""
            if len(_palabras(anterior)) >= ENTERA and retoques.empieza_por(nueva, anterior):
                nueva = retoques.lo_que_anade(nueva, anterior) or frase
            pisa = [una for una in (anterior, siguiente) if cuentan_lo_mismo(nueva, una)]
            if any(not cuentan_lo_mismo(frase, una) for una in pisa):
                nueva = frase
            else:
                nueva = _sin_decir_quien(nueva, frase, [otra for n, otra in puestas if n == parrafo], prosa)
        if nueva != frase:
            quedan[indice] = nueva
        if nueva:
            puestas.append((parrafo, nueva))
    return quedan


def _con_lo_suyo(nueva, frase, anterior):
    """Ni la de antes entera otra vez, «—Buenos días. Buenos días. Una barra», ni sin quién lo hace: de «El hombre dejó unas monedas»,
    detrás de «Remedios le dio el pan», «Dejó unas monedas»."""
    entera = f"{anterior.lstrip('—')} "
    if anterior and nueva.lstrip("—").startswith(entera) and not frase.lstrip("—").startswith(entera):
        nueva = nueva.lstrip("—")[len(entera) :].lstrip()
    sin = len(frase) - len(nueva)
    quita = frase[: max(sin, 0)]
    if quita and frase[sin:].lower() == nueva.lower() and _no_dice_quien(nueva) and not anterior.startswith(quita):
        return frase
    return nueva


def _no_dice_quien(frase):
    empieza = PRIMERA.match(frase)
    return bool(SIN_QUIEN.match(frase) or (empieza and retoques.DICE_ALGO.search(empieza[0])))


def _dice_de_quien_hablan(frase, antes, despues, prosa):
    """Si sin ella no se sabe quién hace lo que sigue: nombra a alguien, y alguna de las de después no lo dice."""
    dice = retoques.QUIEN_HACE.match(frase)
    if not dice or not _es_un_nombre(dice["quien"], prosa):
        return False
    nombra = lambda otra: (m := retoques.QUIEN_HACE.match(otra)) and _es_un_nombre(m["quien"], prosa) and m["quien"]
    if [quien for quien in map(nombra, antes) if quien][-1:] == [dice["quien"]]:
        return False
    for otra in filter(None, despues):
        if otra.startswith("—") or nombra(otra):
            return False
        if _no_dice_quien(otra):
            return True
    return False


def _es_un_nombre(palabra, prosa):
    """Si también va con mayúscula en mitad de una frase."""
    return bool(re.search(rf"(?<=[\w,—] ){palabra}\b|—\w+ {palabra}\b", prosa))


def cuentan_lo_mismo(una, otra):
    """Si casi todo lo que dice la más corta lo dice también la otra, aunque sea con otro verbo delante."""
    corta, larga = sorted((_que_dicen(una), _que_dicen(otra)), key=len)
    if len(corta) >= BASTANTES and len(corta & larga) >= CASI_TODAS * len(corta):
        return True
    if _seguidas(una) & _seguidas(otra):  # «…a buscar un rincón apartado. Había buscado un rincón apartado, lejos de…»
        return True
    corta, larga = sorted((_palabras(una), _palabras(otra)), key=len)
    return len(corta) >= ENTERA and f" {' '.join(corta)} " in f" {' '.join(larga)} "


def _palabras(frase):
    return re.findall(r"\w+", frase.lower())


def _que_dicen(frase):
    return set(_raices(frase))


def _raices(frase):
    return [palabra[:RAIZ] for palabra in _palabras(frase) if len(palabra) >= LARGA and palabra not in VACIAS]


def _seguidas(frase):
    raices = _raices(frase)
    return {tuple(raices[n : n + BASTANTES]) for n in range(len(raices) - BASTANTES + 1)}


def _sin_decir_quien(nueva, frase, antes, prosa):
    """«Avanzó», y no «Julia avanzó», si la de antes ya empieza por Julia. Solo un nombre propio, y si no estaba en la que se cambia."""
    dice = retoques.QUIEN_HACE.match(nueva)
    if not dice or frase.startswith(dice["quien"]) or not retoques.DICE_ALGO.search(dice["que"]):
        return nueva
    seguidas = [una for una in antes if not re.match(r"Sus? ", una)]  # «Mateo estaba sentado. Sus nudillos…»
    if (
        not _es_un_nombre(dice["quien"], prosa)
        or not seguidas
        or not re.match(rf"{dice['quien']} (?![ye] )", seguidas[-1])
    ):
        return nueva
    return dice["que"][0].upper() + dice["que"][1:] + nueva[dice.end() :]

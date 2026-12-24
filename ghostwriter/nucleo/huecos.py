"""Lo que un personaje sabe o dice sin que nadie explique cómo puede ser."""

from __future__ import annotations

import z3

from ghostwriter.nucleo import saber


def buscar(nucleo):
    """No es contradicción, pero nadie ha contado cómo lo supo."""
    escenas = [e for e in nucleo.historia.escenas.values() if "conocimiento" not in e.intencional]
    _saberes_sin_origen(nucleo, escenas)
    for escena in escenas:
        for verbo, personaje, _, hecho in escena.a_solas:
            _comprobar_a_solas(nucleo, escena, verbo, personaje, hecho)


def _saberes_sin_origen(nucleo, escenas):
    fuentes = nucleo.fuentes
    ya_avisado = {hecho.linea for choque in nucleo.conflictos for hecho in (choque.regla.hechos[0], *choque.hechos)}
    for escena in escenas:
        for i, (verbo, personaje, secreto, _, hecho) in enumerate(escena.saberes, 1):
            if verbo == "descubre" or hecho.linea in ya_avisado:
                continue
            momentos = fuentes.get((nucleo.uno[personaje], secreto), [])
            if momentos is None:  # lo sabe desde siempre
                continue
            ahora = saber.momento(nucleo, escena, i)
            if not nucleo.posible(z3.Or([momento < ahora for momento, _ in momentos])):
                habla = {"soliloquio": "habla para sí de", "aparte": "dice en un aparte"}.get(verbo, "habla de")
                nucleo.preguntar(
                    f"{personaje} {habla} «{nucleo.historia.secretos[secreto]}» en la escena {escena.id}, "
                    "pero no consta cómo lo supo" + _quien_estuvo_cerca(nucleo, escena, personaje, secreto),
                    hecho,
                )


def _quien_estuvo_cerca(nucleo, escena, personaje, secreto):
    """Una pista de por qué falta: alguien lo dijo sin que lo oyera, o solo le contaron una versión."""
    a_solas = [
        (personaje not in otra.presentes, otra.id, verbo, quien)
        for otra in nucleo.historia.escenas.values()
        for verbo, quien, cual, _ in otra.a_solas
        if cual == secreto and quien != personaje
    ]
    if a_solas:  # mejor una escena en la que estuviera delante
        _, ident, verbo, quien = min(a_solas, key=lambda x: x[0])
        como = "para sí" if verbo == "soliloquio" else "en un aparte"
        return f"; {quien} solo lo dijo {como} en la escena {ident}, y nadie lo oyó"
    oida = nucleo.situacion[escena.id][personaje].get("cree", {}).get(secreto)
    if oida:
        cuenta = "cuenta" if oida["quien"] == personaje else "le contó " + oida["quien"]
        return f"; solo consta lo que {cuenta} en la escena {oida['escena']}: «{oida['texto']}»"
    return ""


def _comprobar_a_solas(nucleo, escena, verbo, personaje, hecho):
    """Un soliloquio es a solas; un aparte necesita a alguien delante."""
    otros = [p for p in dict.fromkeys(escena.presentes) if p != personaje]
    if verbo == "soliloquio" and otros:
        estan = "está" if len(otros) == 1 else "están"
        nucleo.preguntar(
            f"{personaje} habla para sí en la escena {escena.id}, pero {estan} {_enumerar(otros)}: "
            "si los demás no lo oyen, es un aparte",
            hecho,
        )
    elif verbo == "aparte" and escena.presentes and not otros:
        nucleo.preguntar(
            f"{personaje} dice un aparte en la escena {escena.id}, pero no hay nadie más: es un soliloquio", hecho
        )
    if escena.presentes and personaje not in escena.presentes:
        como = "para sí" if verbo == "soliloquio" else "en un aparte"
        nucleo.preguntar(f"{personaje} habla {como} en la escena {escena.id}, pero no está entre los presentes", hecho)


def _enumerar(nombres):
    return " y ".join(filter(None, [", ".join(nombres[:-1]), nombres[-1]]))

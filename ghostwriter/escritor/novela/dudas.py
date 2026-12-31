"""Lo que un plan cambia de lo que ha contado el autor: por dentro cuadra, pero no es el libro que ha pedido.

En uno, el alcalde salió padre de la protagonista, que era huérfana desde la primera línea del encargo; y la viuda del
naufragio, con once años. El núcleo no puede verlo: solo compara el plan consigo mismo.
"""

from __future__ import annotations

import re

from ghostwriter.escritor import encargo
from ghostwriter.escritor.novela.entonces import anos_de, que_edad

ADULTO = 18  # años


def dudar(historia, ghost, idea, modelo):
    apuntes, idea = encargo.comentarios(ghost), idea.entera
    nacen = {quien: cuando[0].year for quien, cuando in historia.personajes.items() if cuando}
    son = {quien: apuntes.get(quien) for quien in historia.personajes}
    quienes = {quien: dicho_asi(quien, es) for quien, es in son.items() if es}
    relaciones = [f"{uno} es {que} {otro}" for uno, que, otro, _ in historia.relaciones]
    escenas = filter(None, (encargo.bloque(ghost, escena).get("que_pasa") for escena in historia.escenas))
    chocan = [
        dicho
        for dicho in filter(None, [apuntes.get("mundo"), *quienes.values(), *relaciones])
        if not modelo.cabe_en(dicho, idea)
    ]
    fechas = [suceso.cuando[2].texto for suceso in historia.trasfondos.values() if suceso.cuando]
    sabido = lo_sabido(
        idea, [(quien, son[quien], nacen.get(quien)) for quien in son], historia.secretos.values(), fechas
    )
    chocan += [dicho for dicho in escenas if not modelo.cabe_en(dicho, sabido)]
    return (
        [f"«{dicho}» contradice la idea de la que sale este plan: respétala" for dicho in chocan]
        + [
            f"En {ano}, {quien} tendría {ano - nace} años, y en la idea ya era una persona adulta: cambia el año en que nace"
            for quien, nace, ano in de_ninos(nacen, idea)
            if modelo.ya_era_adulto(quien, ano, idea)
        ]
        + _sin_nacer(historia, nacen, modelo)
    )


def _sin_nacer(historia, nacen, modelo):
    """A la madre, que nació en 1950, le habían robado el piano en 1939. Se ve cuando la idea habla de «la guerra» y no dice el año."""
    de_antes = [
        (suceso.titulo, anos_de(suceso.cuando[2].texto)) for suceso in historia.trasfondos.values() if suceso.cuando
    ]
    return [
        f"En {ano} no había nacido {quien}, que en este plan nace en {nace}, y es cuando «{que}»: cambia la época del libro, o los años en "
        "que nacen, para que quepa la vida de todos"
        for que, anos in de_antes
        for ano in anos[:1]
        for quien, nace in nacen.items()
        if ano < nace and re.search(rf"\b{re.escape(quien)}\b", que) and modelo.le_pasa(quien, que, ano)
    ]


def dicho_asi(quien, es):
    return f"{quien} es {es}"


def lo_sabido(idea, gente, secretos, fechas):
    """La idea, con lo que hace falta para saber si una escena la contradice. `gente`: [(nombre, quién es, el año en que nace)].

    Sin saber quién es la telefonista, que no sale en la idea, al modelo le parecía que la escena en que habla la contradecía; y sin las
    edades, que alguien viera lo que pasó antes de que naciera."""
    anos = anos_de(idea, *fechas)
    inventados = [dicho_asi(quien, es) for quien, es, _ in gente if es and quien not in idea]
    sin_nacer = [f"{quien}: {que_edad(nace, [ano for ano in anos if ano < nace])}." for quien, _, nace in gente if nace]
    sabiendo = " ".join(f"{secreto.rstrip('.')}." for secreto in secretos)
    return "\n".join(
        [
            idea,
            *([f"También sale gente que no nombra: {'; '.join(inventados)}."] if inventados else []),
            *(dicha for dicha in sin_nacer if not dicha.endswith(": .")),
            *([f"Y se acaba sabiendo que: {sabiendo}"] if sabiendo else []),
        ]
    )


def de_ninos(nacen, idea):
    """[(quién, el año en que nace, un año del que habla la idea)]: los que entonces eran menores, según el plan."""
    anos = anos_de(idea)
    return [(quien, nace, ano) for quien, nace in nacen.items() for ano in anos if ano - nace < ADULTO]

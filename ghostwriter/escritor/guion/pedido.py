"""Lo que el modelo necesita para escribir una escena de un guion: lo de una novela, y qué ha pasado antes.

Se le cuenta qué ha pasado, no lo que se han dicho: con el final de la escena anterior delante, o con la lista de lo que ya
está dicho, un modelo pequeño vuelve a escribir la misma conversación.
"""

from __future__ import annotations

from ghostwriter.escritor import encargo
from ghostwriter.escritor.novela.pedido import pedido as de_novela
from ghostwriter.textos import guion


def pedido(historia, ghost, escena, estado, palabras):
    sin_final = {clave: valor for clave, valor in estado.items() if clave != "anterior"}
    *lineas, cuanto = de_novela(historia, ghost, escena, sin_final, palabras).split("\n")
    orden = list(historia.escenas)
    antes = [encargo.bloque(ghost, otra).get("que_pasa") for otra in orden[: orden.index(escena)]]
    if any(antes):
        lineas += ["Antes ha pasado esto, y ya está contado:", *(f"- {paso}" for paso in antes if paso), ""]
    presentes = guion.presentes(historia.escenas[escena])
    nadie_mas = not guion.nombra(encargo.bloque(ghost, escena).get("que_pasa"), historia, historia.escenas[escena])
    # en el teatro, quien está solo puede hablarle al público
    if len(presentes) == 1 and nadie_mas and not guion.en_el_escenario(historia.genero):
        lineas += [f"{presentes[0]} está solo: nadie habla. Cuéntalo con lo que hace.", ""]
    return "\n".join([*lineas, cuanto])

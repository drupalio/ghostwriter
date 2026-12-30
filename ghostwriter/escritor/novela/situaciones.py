"""Las clases de escena de un libro largo, y a cuánta gente pide cada una.

Sin esto, dieciséis de veinte escenas eran el protagonista y otro hablando. Para añadir una, basta con ponerla en la tabla.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Situacion:
    dice: str
    menos: int
    mas: int
    sin_el: bool = False  # solo sin el protagonista: lo que hacen los demás cuando no está


SITUACIONES = {
    "a solas": Situacion("una sola persona hace algo que le cuesta, y lo que cambia lo hace con las manos", 1, 1),
    "un trabajo a medias": Situacion("tienen que acabar algo juntos, y lo importante sale mientras tanto", 2, 3),
    "mucha gente": Situacion("una cola, una fiesta, un entierro, una reunión; lo importante se dice a medias", 3, 5),
    "sale mal": Situacion("lo que alguien tenía previsto falla, y hay que improvisar", 2, 3),
    "mentira": Situacion("alguien miente, y el lector lo nota por un detalle", 2, 3),
    "a escondidas": Situacion("alguien hace lo que no debe cuando cree que no lo ven", 1, 1, True),
    "un no": Situacion("alguien pide algo y no se lo dan", 2, 2),
    "cara a cara": Situacion("dos que quieren lo contrario, y ninguno cede gratis", 2, 2),
    "alguien llega": Situacion(
        "aparece una persona o una noticia que nadie esperaba, y corta lo que estaban haciendo", 3, 4
    ),
    "se comprueba": Situacion("se va a ver con los propios ojos lo que hasta ahora solo se había contado", 1, 2),
    "un trato": Situacion("alguien ofrece algo a cambio de otra cosa", 2, 2),
    "se pierde algo": Situacion("desaparece, se rompe o se acaba algo que hacía falta", 2, 3),
    "todos a la mesa": Situacion("comen, beben o esperan juntos, y a uno se le escapa algo", 3, 4),
    "a sus espaldas": Situacion("dos hablan de quien no está delante, y deciden algo sin contar con él", 2, 2, True),
}
SIN_REPETIR = 6  # escenas que tarda una en volver a valer


def las_que_valen(recientes, gente, esta_el, menos=1):
    """Las que no han salido hace poco y se pueden hacer con esa gente. `esta_el`: si puede estar el protagonista. `menos`: los que tiene
    que haber por lo menos."""
    return {
        cual: situacion
        for cual, situacion in SITUACIONES.items()
        if cual not in recientes[-SIN_REPETIR:]
        and situacion.menos <= gente
        and situacion.mas >= menos
        and not (situacion.sin_el and esta_el)
    }

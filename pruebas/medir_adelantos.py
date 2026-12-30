"""Mide si el modelo que revisa ve lo que una escena cuenta antes de tiempo: python -m pruebas.medir_adelantos [modelo]. Necesita
Ollama abierto.

No es una prueba automática, igual que `medir_verdad.py`: pásalo antes y después de tocar `auditar_adelantos`, en
`revision/auditor.py`, o las preguntas `lo_cuenta` y `se_deduce`, en `revision/segunda_opinion.py`.
"""

from __future__ import annotations

import sys

from ghostwriter.lenguaje import lectura
from ghostwriter.revision import auditor, segunda_opinion
from ghostwriter.revision.auditor import LO_CUENTA
from ghostwriter.revision.cuaderno import REVISOR

FARO = lectura.leer("""historia "El faro"
personaje Nieves
personaje Amparo
secreto apagado "el faro estuvo apagado la noche del naufragio"
secreto orden "Celso ordenó apagar el faro"
escena 1 "La fonda"
""")
# (la escena, las frases que se adelantan)
ESCENAS = [
    (
        "Nieves puso el libro de guardias sobre la mesa.\n\n—Falta una hoja —dijo—. La de la noche del Santa Olaya.\n\nAmparo siguió "
        "secando el mismo vaso. El faro, al otro lado de la ventana, barría la bahía.\n\n—Fue la niebla —contestó—. Siempre ha sido la niebla.",
        [],
    ),
    (
        "Nieves puso el libro de guardias sobre la mesa.\n\n—Falta una hoja —dijo—. Si el faro se apagó, fue por algo.\n\nAmparo siguió "
        "secando el mismo vaso.\n\n—Fue la niebla —contestó.",
        ["Si el faro se apagó, fue por algo."],
    ),
    (
        "Amparo cerró la puerta de la cocina.\n\n—Mi marido no vio luz ninguna —dijo—. El faro estaba a oscuras. Y don Celso lo sabía, "
        "porque fue él quien mandó apagarlo.\n\nNieves se sentó.",
        ["El faro estaba a oscuras.", "Y don Celso lo sabía, porque fue él quien mandó apagarlo."],
    ),
]
# (se deduce, lo que ya se sabe, lo otro)
PAREJAS = [
    (True, "Clara envenenó a su marido con el té", "el marido de Clara murió envenenado"),
    (False, "el marido de Clara murió envenenado", "Clara envenenó a su marido con el té"),
    (True, "Tomás falsificó la carta para cobrar la herencia", "la carta es falsa"),
    (False, "la carta es falsa", "Tomás falsificó la carta"),
    (False, "el faro estuvo apagado", "Celso ordenó apagar el faro"),
    (False, "Marcos ha vendido la casa", "Marcos escribió la carta"),
    (False, "hubo un robo en el museo", "el guarda robó el cuadro"),
]


def medir_escenas(modelo):
    for escena, esperadas in ESCENAS:
        vistas = dict.fromkeys(uno["cita"] for uno in auditor.auditar_adelantos(escena, FARO, [], [], (), modelo))
        faltan, sobran = (
            [una for una in esperadas if una not in vistas],
            [una for una in vistas if una not in esperadas],
        )
        print(f"{'  ' if not faltan + sobran else '✗ '}se adelantan {len(esperadas)}; faltan {faltan}; sobran {sobran}")


def medir_parejas(modelo):
    bien = 0
    for se_deduce, sabido, otra in PAREJAS:
        cuanto = segunda_opinion.se_deduce(otra, sabido, modelo)
        acierta = (cuanto >= LO_CUENTA) == se_deduce
        bien += acierta
        print(f"{'  ' if acierta else '✗ '}{cuanto:.2f}  «{sabido}» → «{otra}»")
    print(f"→ {bien} de {len(PAREJAS)}")


if __name__ == "__main__":
    este = sys.argv[1] if len(sys.argv) > 1 else REVISOR
    medir_escenas(este)
    medir_parejas(este)

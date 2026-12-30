"""Mide si el modelo nota que una frase usa una palabra que ahí no se dice: python -m pruebas.medir_palabras_raras [modelo].
Necesita Ollama abierto.

No es una prueba automática, igual que `medir_criticas.py`: pásalo antes y después de tocar `suena_raro`, en
`revision/segunda_opinion.py`, o el umbral de `escritor/modelo.py`. Todas salen de un libro escrito con el modelo local: la primera es la que
había, y la segunda, la que puso al pulirla.
"""

from __future__ import annotations

import sys

from ghostwriter.escritor.modelo import RARA
from ghostwriter.ia import ollama
from ghostwriter.revision import segunda_opinion

LA_ESTROPEA = [
    ("Julia asintió, pero la respuesta no le dio la tranquilidad que buscaba.", "Julia apretó la correa de su bolso y observó el lomo del hombre mientras se alejaba."),
    ("Miró la lápida una última vez antes de dar media vuelta y empezar el camino de regreso hacia el pueblo.", "Tomas clavó la vista en la lápida un instante, dio media vuelta y puso pie en el camino que llevaba al pueblo."),
    ("Frunció el ceño y se inclinó hacia adelante, acercando la cara al papel.", "Entornó los ojos y se puso sobre el papel para ver mejor."),
    ("Bruno dejó el aparato sobre la superficie y soltó un suspiro.", "Bruno dejó el aparato sobre la superficie y echó el aire por la boca con un ruido seco."),
    ("El haz de la linterna recorrió las vetas de la pared hasta que se detuvo en un poste de madera.", "El haz de la linterna recorrió las vetas de la pared hasta que fijó su atención en un poste de madera."),
    ("El espacio estaba vacío, como si el nombre nunca hubiera sido tallado.", "El espacio estaba vacío, con la piedra pulida hasta la superficie o sin el nombre nunca tallado."),
    ("El sobre del informe técnico que debía entregar le oprimía el pecho.", "El peso de la responsabilidad por el informe técnico que debía entregar pesaba más que el frío del invierno."),
    ("Se detuvo un instante, limpiando una mancha invisible en la madera.", "Se aminoró el paso, frotó una mancha invisible en la madera a la altura de sus pies."),
]  # fmt: skip
ESTA_BIEN = [
    ("Bruno dejó el plano y miró a Julia.", "Bruno soltó el plano y sostuvo la mirada de Julia."),
    ("Sus dedos tocaron el metal.", "Sus dedos rozaron la superficie fría y áspera."),
    ("Mateo se fue por el camino.", "Mateo salió hacia el camino y se perdió entre el humo del camión y la bruma."),
    ("Se inclinó y dejó la pala.", "Terminó de cubrir los restos con un poco de arena y dejó la pala en el suelo."),
    ("Puso el dedo en el nombre de Ricardo.", "Tomas levantó el dedo y señaló el nombre de Ricardo, tallado con letras profundas y desgastadas."),
    ("El agua caía sobre el suelo.", "El agua golpeaba la tierra seca con un goteo irregular, abriendo un charco que crecía con cada impacto."),
    ("Miró la puerta.", "Miró hacia la puerta, donde el humo del camión seguía disipándose en el aire frío."),
    ("Buscó la fecha.", "Julia buscó el día en que se redactó la advertencia."),
]  # fmt: skip


def medir(que, casos, modelo, acierta):
    bien = 0
    for antes, ahora in casos:
        como = [segunda_opinion.suena_raro(frase, modelo) for frase in (antes, ahora)]
        bien += acierta(como[0] < RARA <= como[1])
        print(
            f"{'  ' if acierta(como[0] < RARA <= como[1]) else '✗ '}{como[0]:.2f} → {como[1]:.2f}  {ahora}", flush=True
        )
    print(f"→ {que}: {bien} de {len(casos)}\n")


if __name__ == "__main__":
    quien = sys.argv[1] if len(sys.argv) > 1 else ollama.el_que_sabe() or ollama.MODELO
    medir("cambios que estropean la frase", LA_ESTROPEA, quien, bool)
    medir("cambios que están bien", ESTA_BIEN, quien, lambda fuera: not fuera)

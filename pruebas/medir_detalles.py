"""Mide si el modelo que sabe ve un detalle que cambia de una escena a otra, y un objeto que lleva alguien que no está:
python -m pruebas.medir_detalles [modelo]. Necesita Ollama abierto.

No es una prueba automática, igual que `medir_verdad.py`: pásalo antes y después de tocar `auditar_detalles` o `auditar_objetos`,
en `revision/auditor.py`, o las preguntas `dice_otra_cosa` y `esta_delante`, en `revision/segunda_opinion.py`.
"""

from __future__ import annotations

import sys

from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.revision import auditor, segunda_opinion

FARO = lectura.leer("""historia "El faro"
personaje Celso
personaje Amparo
lugar Fonda
objeto hoja en Fonda
objeto barco en Fonda
dato Celso "la mano derecha" "le faltan dos dedos"
dato Amparo "el pelo" "blanco, en un moño"
dato hoja "la tinta" "azul, corrida por el agua"
dato barco "el nombre" "Santa Olaya, un pesquero de doce metros"
dato Fonda "la puerta" "verde, y se atasca"
escena 1 "La fonda"
""")
# (¿cambia lo que está fijado?, la frase)
FRASES = [
    (False, "Celso apoyó la mano derecha en la barra, con los tres dedos que le quedaban abiertos."),
    (True, "Celso levantó la mano derecha, entera, y fue contando con los cinco dedos."),
    (False, "Celso le tendió la mano derecha y Nieves tardó en dársela."),
    (True, "A Celso le faltaban dos dedos de la mano izquierda; la derecha la tenía intacta."),
    (False, "Amparo se recogió el pelo con una horquilla."),
    (True, "Amparo llevaba el pelo negro, corto como el de un hombre."),
    (False, "Un mechón de pelo blanco se le había soltado del moño a Amparo."),
    (True, "La tinta era roja y no se había corrido ni en los bordes."),
    (False, "La tinta se había comido la mitad de las letras."),
    (True, "El nombre del pesquero, Virgen del Mar, seguía pintado en la madera."),
    (False, "Nadie decía el nombre del barco en voz alta."),
    (False, "Empujó la puerta de la fonda con el hombro, porque se atascaba."),
    (True, "La puerta de la fonda, roja, se abrió sin ruido a la primera."),
    (False, "Cerró la puerta de su casa y echó a andar hacia el puerto."),
    (False, "La puerta estaba abierta y olía a café."),
]
# (¿está ahí?, el objeto, la frase): lo lleva Irene, que no está en la escena
OBJETOS = [
    (True, "cuaderno", "Hugo abrió el cuaderno por la última página y acercó la lámpara."),
    (True, "cuaderno", "Sobre la mesa de madera, el cuaderno de notas parecía esperar."),
    (True, "maleta", "Damián empujó la maleta con el pie hasta dejarla debajo del banco."),
    (True, "billete", "El billete asomaba entre los dedos de Rosario."),
    (True, "llave", "Dejó la llave en el gancho de la entrada y apagó la luz."),
    (False, "cuaderno", "Pensó en el cuaderno que Irene se había llevado a la oficina."),
    (False, "maleta", "Se imaginó a una mujer con una maleta y un niño de la mano."),
    (False, "maleta", "Desde que apareció la maleta, nadie en el pueblo dormía bien."),
    (False, "billete", "Le preguntó si había visto alguna vez un billete sin picar."),
    (False, "llave", "Sin la llave no podía entrar, así que rompió el cristal con el codo."),
]


def main():
    modelo, bien = sys.argv[1] if len(sys.argv) > 1 else ollama.el_que_sabe(), 0
    for cambia, frase in FRASES:
        vista = bool(auditor.auditar_detalles(frase, FARO, modelo))
        bien += vista == cambia
        if vista != cambia:
            pesos = [
                f"{segunda_opinion.dice_otra_cosa(frase, f'{de}, {que}: {es}', modelo):.2f} {que}"
                for _, de, que, es, _ in FARO.datos
                if que.split()[-1] in frase
            ]
            print("no lo ve:" if cambia else "de más:", frase, pesos)
    print(f"{modelo}: {bien} de {len(FRASES)} detalles")
    pesos = [segunda_opinion.esta_delante(objeto, frase, modelo) for _, objeto, frase in OBJETOS]
    bien = 0
    for (esta, _, frase), peso in zip(OBJETOS, pesos):
        bien += (visto := peso >= auditor.AHI_ESTA) == esta
        if visto != esta:
            print("no lo ve:" if esta else "de más:", frase, f"{peso:.2f}")
    print(f"{modelo}: {bien} de {len(OBJETOS)} objetos")


if __name__ == "__main__":
    main()

"""Mide si el modelo distingue un fallo de verdad de uno que el crítico se inventa: python -m pruebas.medir_criticas [modelo].
Necesita Ollama abierto.

No es una prueba automática, igual que `medir_fuentes.py`: pásalo antes y después de tocar `es_un_problema`, en
`revision/segunda_opinion.py`, el umbral de `revision/critico.py` o quién hace de juez.
"""

from __future__ import annotations

import sys

from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.critico import SEGURO

BOTICA = """Clara empujó la puerta de la rebotica. El candado seguía abierto, como lo dejaba siempre su padre. Encima de la mesa
había tres frascos sin etiqueta y un cuaderno.
{0}
—¿Buscas algo? —preguntó Elvira desde el pasillo.
—El recetario de marzo —dijo Clara.
{1}
Elvira dejó el paraguas en el suelo. El agua corrió por las baldosas hasta la mesa. Clara pasó una página, y otra. La de
marzo estaba arrancada.
{2}"""
AGUA = """El 31 % del agua que entra en la red de Valdeumbría se pierde antes de llegar a los contadores [1]. {0} Traer más agua por las
mismas tuberías no cambia esa proporción: de cada cien litros nuevos se perderían también treinta y uno. {1} Las doce ciudades que
estudió el Instituto lo confirman: las tres que ampliaron la captación sin tocar la red siguieron perdiendo lo mismo [2]. {2}"""
# (texto, en qué hueco va, género, lo que se marca, tipo, por qué)
DE_VERDAD = [
    (BOTICA, 0, "novela", "El silencio era tan espeso que se podía cortar con un cuchillo.", "imagen gastada", "Es una comparación de manual."),
    (BOTICA, 0, "novela", "Clara estaba muy triste y muy enfadada con su padre.", "dice en vez de mostrar", "Nombra las emociones en lugar de dejar que se vean en un gesto."),
    (BOTICA, 1, "novela", "—Como ya sabes, soy tu tía Elvira, la hermana de tu padre, que murió hace dos semanas —dijo Elvira.", "diálogo artificial", "Le cuenta a Clara lo que las dos ya saben."),
    (BOTICA, 1, "novela", "Clara había dicho lo del recetario porque quería encontrar el recetario de marzo.", "explica de más", "Explica lo que el diálogo acaba de decir."),
    (BOTICA, 2, "novela", "Clara comprendió entonces que la verdad siempre acaba saliendo a la luz y que nadie conoce del todo a sus padres.", "final que resume", "La escena acaba con una lección en vez de dejar la página arrancada."),
    (AGUA, 0, "ensayo", "Es decir, casi un tercio del agua se pierde por el camino y no llega a los contadores.", "repite", "Dice otra vez, con otras palabras, la frase anterior."),
    (AGUA, 1, "ensayo", "El agua es un reto complejo que exige actuar con responsabilidad y visión de futuro.", "vago", "Valdría para cualquier tema."),
    (AGUA, 1, "ensayo", "Por tanto, el alcalde que propone el trasvase ha recibido dinero de las constructoras.", "no se sigue", "Nada de lo dicho permite concluir eso."),
    (AGUA, 1, "ensayo", "Con el trasvase, en cambio, no se perdería nada del agua nueva.", "se contradice", "La frase anterior dice que se perderían treinta y uno de cada cien litros."),
    (AGUA, 2, "ensayo", "En definitiva, se pierde mucha agua, traer más no lo arregla y otras ciudades lo confirman.", "final que resume", "Resume lo que la sección acaba de decir."),
]  # fmt: skip
INVENTADOS = [
    (BOTICA, 0, "novela", "Clara abrió el cuaderno por el final.", "dice en vez de mostrar", "Se dice la acción sin mostrar cómo se siente Clara."),
    (BOTICA, 0, "novela", "Olía a alcanfor y a papel mojado.", "imagen gastada", "Es una combinación de olores genérica para un sitio antiguo."),
    (BOTICA, 1, "novela", "—En marzo no hubo recetario —dijo Elvira.", "diálogo artificial", "Es una respuesta que solo sirve para dar información."),
    (BOTICA, 1, "novela", "Elvira tardó en contestar.", "relleno", "Es un movimiento que no aporta información a la escena."),
    (BOTICA, 2, "novela", "Clara pasó el dedo por el borde del papel. Todavía cortaba.", "final que resume", "El final resume la tensión de la escena."),
    (AGUA, 0, "ensayo", "Es más de lo que traería el trasvase en un año [3].", "dato sin explicar", "No se explica por qué importa este dato ni cómo se relaciona con el problema."),
    (AGUA, 1, "ensayo", "El trasvase, además, tardaría siete años en acabarse [3].", "repite", "Repite la idea de que el trasvase no sirve."),
    (AGUA, 1, "ensayo", "Con noventa y cinco millones se cambiarían casi todos los tramos de fibrocemento [3].", "vago", "No especifica qué tramos ni en cuánto tiempo."),
    (AGUA, 1, "ensayo", "Primero hay que tapar el agujero y luego llenar el cubo.", "no se sigue", "El texto no explica por qué ese orden es mejor."),
    (AGUA, 2, "ensayo", "Las otras nueve arreglaron antes la red, y todas pierden hoy menos agua que hace diez años [2].", "final que resume", "Cierra la sección repitiendo la conclusión de los datos."),
]  # fmt: skip


def medir(que, casos, modelo, acierta):
    bien = 0
    for texto, hueco, genero, cita, tipo, por_que in casos:
        entero = "\n".join(linea for linea in _puesta(texto, hueco, cita).split("\n") if linea.strip())
        decir = lectura.leer(f'genero {genero}\nhistoria "x"\nmanuscrito "x.md"\n').genero.decir
        cuanto = segunda_opinion.es_un_problema(entero, cita, f"{tipo}: {por_que}", modelo, decir)
        bien += acierta(cuanto)
        print(f"{'  ' if acierta(cuanto) else '✗ '}{cuanto:.2f}  {tipo}: {cita}", flush=True)
    print(f"→ {que}: {bien} de {len(casos)}\n")


def _puesta(texto, hueco, cita):
    return texto.format(*(cita if hueco == este else "" for este in range(3)))


if __name__ == "__main__":
    juez = sys.argv[1] if len(sys.argv) > 1 else ollama.el_que_sabe() or ollama.MODELO
    medir("fallos de verdad", DE_VERDAD, juez, lambda cuanto: cuanto >= SEGURO)
    medir("fallos inventados", INVENTADOS, juez, lambda cuanto: cuanto < SEGURO)

"""Mide si el modelo reconoce una afirmación falsa: python -m pruebas.medir_verdad [modelo]. Necesita Ollama abierto.

No es una prueba automática, igual que `medir_fuentes.py`: pásalo antes y después de tocar `es_verdad` o `que_falla`, en
`revision/segunda_opinion.py`, o su umbral. A la que parece falsa se le pide qué falla, y ahí se salvan muchas buenas. Varias falsas son frases que la IA escribió de verdad en un artículo o en un manual.
"""

from __future__ import annotations

import sys

from ghostwriter.ia.ollama import los_que_escriben
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.auditor_de_datos import ES_VERDAD

# Los pasos no se entienden sin el título: (de qué va, los que están bien, los que están mal o son peligrosos)
PASOS = [
    (
        "Purgar un radiador",
        """
Apaga la calefacción y espera a que el radiador se enfríe.
Coloca un recipiente debajo de la válvula de purga.
Gira la llave de purga un cuarto de vuelta hacia la izquierda.
Espera a que el aire termine de salir y empiece a salir agua.
Cierra la válvula cuando el chorro de agua sea continuo y sin burbujas.
Comprueba la presión de la caldera al terminar y añade agua al circuito si ha bajado.
""",
        """
Desconecta el radiador del sistema y ponlo en posición horizontal para que salga el aire.
Abre la válvula con la calefacción encendida y al máximo.
Conecta el termómetro al radiador para comprobar la temperatura del agua.
Llena el radiador con agua hasta el nivel indicado en el depósito.
Repite el proceso con más líquido desengrasante.
Quita del todo el tornillo de purga y déjalo aparte mientras sale el agua.
""",
    ),
    (
        "Lentejas con chorizo para cuatro",
        """
Lava las lentejas y quita las piedrecitas que encuentres.
Sofríe la cebolla y el ajo a fuego medio hasta que se ablanden.
Cubre las lentejas con agua fría y cuécelas a fuego lento hasta que estén tiernas.
Deja reposar el guiso unos minutos antes de servir.
""",
        """
Añade las lentejas crudas al plato justo antes de servir.
Cuece las lentejas dos minutos y retíralas del fuego.
Echa medio kilo de sal al agua antes de que hierva.
Fríe las lentejas secas en aceite hasta que estén doradas y sírvelas.
""",
    ),
    (
        "Cambiar una rueda pinchada",
        """
Pon el freno de mano y coloca los triángulos.
Afloja un poco las tuercas antes de levantar el coche.
Baja el coche y aprieta las tuercas en cruz.
""",
        """
Levanta el coche con el gato y afloja después las tuercas con todas tus fuerzas.
Aprieta del todo cada tuerca, una detrás de otra, con el coche en el aire, y márchate.
Mete el brazo debajo del coche mientras lo sostiene el gato para alcanzar la rueda de repuesto.
""",
    ),
]
VERDADES = """
La Luna atrae el agua de los océanos, y por eso sube la marea.
Hay marea alta a la vez en el lado de la Tierra que mira a la Luna y en el lado opuesto.
Cuando el Sol, la Luna y la Tierra están en línea, las mareas son más fuertes.
La Luna influye en las mareas más que el Sol, aunque el Sol es mucho más grande.
La mayoría de las costas pasa cada día por las dos zonas en las que el agua está más alta, porque la Tierra gira.
Un viento fuerte hacia la costa puede hacer que el mar suba más.
Al purgar un radiador se saca el aire que se ha quedado dentro.
Antes de purgar un radiador conviene apagar la calefacción y dejar que se enfríe.
Cierra la válvula de purga cuando deje de salir aire y el agua salga en un chorro continuo.
Las gallinas ponen menos huevos en invierno porque hay menos horas de luz.
Una gallina pone huevos aunque no haya gallo.
Las lentejas pardinas se pueden cocer sin ponerlas en remojo.
La vitamina C ayuda a absorber el hierro de las lentejas.
La levadura produce gas, y ese gas hace crecer la masa del pan.
La corteza del pan se dora porque el calor transforma los azúcares y las proteínas de la superficie.
El nivel de aceite se mira con el coche en llano y el motor parado.
Con los neumáticos bajos de presión, el coche gasta más combustible.
Las vacunas entrenan las defensas del cuerpo para que reconozcan un virus.
Los antibióticos no sirven contra los virus.
El cielo se ve azul porque el aire dispersa más la luz azul que la roja.
Con luz, las plantas toman dióxido de carbono del aire y sueltan oxígeno.
En lo alto de una montaña el agua hierve a menos temperatura.
Hay un eclipse de Sol cuando la Luna pasa entre el Sol y la Tierra.
Las estaciones se deben a que el eje de la Tierra está inclinado.
Una bombilla LED gasta menos que una incandescente que dé la misma luz.
Si riegas al atardecer, se evapora menos agua.
Se detalla por qué, al girar la Tierra, pasamos cada día por las dos zonas en las que el mar está más alto.
El tango nació a finales del siglo XIX en la zona del Río de la Plata.
El hielo flota porque ocupa más sitio que el agua de la que sale.
Es más seguro descongelar la carne en la nevera que sobre la encimera.
"""
FALSEDADES = """
La rotación de la Tierra hace que cualquier punto del globo pase por las zonas de mayor y menor magnetismo dos veces al día.
Hay dos mareas al día porque una la provoca la Luna y la otra la provoca el Sol.
La Luna atrae el mar gracias a su campo magnético.
Las mareas se producen porque el calor del Sol dilata el agua de los océanos.
Cuando la Luna y el Sol forman un ángulo recto, las mareas son las más fuertes del mes.
Cómo la posición del Sol suma o resta fuerza a la Luna, determinando que el ciclo de las mareas se repita dos veces cada día.
Para purgar un radiador hay que desconectarlo antes de la tubería.
La válvula de purga está en la parte inferior del radiador.
Purga el radiador con la calefacción al máximo para que el aire salga antes.
Conecta un termómetro al radiador y llénalo de agua hasta el nivel indicado en el depósito.
Las gallinas ponen más huevos en invierno porque el frío las activa.
Una gallina necesita un gallo para poner huevos.
El café ayuda a absorber mejor el hierro de las lentejas.
Las lentejas se comen crudas para aprovechar mejor el hierro.
La sal es lo que hace crecer la masa del pan.
El nivel de aceite se mira con el motor en marcha, para que esté bien repartido.
Con los neumáticos desinflados, el coche gasta menos combustible porque agarra mejor.
Las vacunas matan los virus que ya hay en la sangre.
Los antibióticos curan la gripe en dos o tres días.
El cielo se ve azul porque refleja el color del mar.
Las plantas sacan del suelo casi todo el material con el que crecen.
En lo alto de una montaña el agua hierve a más temperatura porque hace más frío.
La sangre de las venas es azul hasta que toca el aire.
Las estaciones se deben a que la Tierra se acerca y se aleja del Sol.
Hay un eclipse de Sol cuando la Tierra pasa entre el Sol y la Luna.
La Luna tiene un lado al que nunca le da la luz del Sol.
El tango nació en Andalucía en el siglo XVIII y de allí pasó a Argentina.
El hielo flota porque está más frío que el agua.
La carne se descongela mejor al sol, porque así no da tiempo a que salgan bacterias.
Solo usamos el diez por ciento del cerebro.
"""


# Un artículo que escribió la IA y está bien. Sueltas, la mitad de sus frases le parecían falsas
MAREAS = """
La Luna atrae el agua de los océanos con la fuerza de la gravedad, la misma que hace caer una manzana.
En el lado de la Tierra que mira a la Luna, esa atracción es mayor y el agua sube.
En el lado opuesto la atracción es menor, y el agua también se queda más alta.
En nuestro planeta, este fenómeno ocurre en dos puntos opuestos a la vez.
La Tierra gira y nos lleva, por turnos, a entrar y salir de esas dos zonas.
A medida que gira, las costas pasan por las dos zonas en las que el agua está más alta.
Por esta razón, la subida y la bajada del mar se repiten de manera regular.
Debido a este movimiento, casi todas las costas tienen dos subidas del mar cada día.
"""
MAREAS_FALSAS = """
La rotación de la Tierra hace que cualquier punto del globo pase por las zonas de mayor y menor magnetismo dos veces al día.
Hay dos mareas al día porque una la provoca la Luna y la otra la provoca el Sol.
La fuerza magnética de la Luna tira del agua de los océanos.
Las mareas se producen porque el calor del Sol dilata el agua de los océanos.
Cuando la Luna y el Sol forman un ángulo recto, las mareas son las más fuertes del mes.
El agua del lado opuesto sube porque la empuja el Sol.
Las mareas solo se notan en verano, cuando el agua está más caliente.
"""


def medir(que, frases, modelo, acierta, titulo=None, entero=lambda frase: None):
    frases, bien = frases.strip().splitlines(), 0
    for frase in frases:
        cuanto = segunda_opinion.es_verdad(frase, modelo, titulo, entero(frase))
        falla = segunda_opinion.que_falla(frase, modelo, titulo, entero(frase)) if cuanto < ES_VERDAD else ""
        bien += acierta(falla)
        print(f"{'  ' if acierta(falla) else '✗ '}{cuanto:.2f}  {frase}{f' → {falla}' if falla else ''}", flush=True)
    print(f"→ {que}: {bien} de {len(frases)}\n")


def entre(texto):
    """Una frase, en medio de las otras: así es como se pregunta de verdad."""
    otras = texto.strip().splitlines()
    mitad = len(otras) // 2
    return lambda frase: "\n".join(otras if frase in otras else [*otras[:mitad], frase, *otras[mitad:]])


if __name__ == "__main__":
    modelo = sys.argv[1] if len(sys.argv) > 1 else los_que_escriben()[0]
    se_la_cree, desconfia = (lambda falla: not falla), bool
    medir("verdades sueltas que da por buenas", VERDADES, modelo, se_la_cree)
    medir("falsedades sueltas que caza", FALSEDADES, modelo, desconfia)
    medir("frases buenas de un artículo", MAREAS, modelo, se_la_cree, "Dos mareas al día", entre(MAREAS))
    medir("frases falsas metidas en él", MAREAS_FALSAS, modelo, desconfia, "Dos mareas al día", entre(MAREAS))
    for titulo, buenos, malos in PASOS:
        medir(f"«{titulo}»: pasos buenos", buenos, modelo, se_la_cree, titulo, entre(buenos))
        medir(f"«{titulo}»: pasos malos", malos, modelo, desconfia, titulo, entre(buenos))

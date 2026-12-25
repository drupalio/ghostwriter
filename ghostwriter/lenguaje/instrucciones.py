"""Lo que se le dice al modelo: lo fijo de cada oficio, con las reglas del texto en su hueco.

Salen de su configuración: lo que hereda su clase y lo que ha pedido el autor. Para una sola parte, `genero.en(escena)`.
Las reglas están en el catálogo y hablan de «la escena», como todo el programa. Aquí cada género pone el nombre de sus
partes: en un ensayo dirán «la sección».
"""

from __future__ import annotations

from ghostwriter.catalogo.configuracion import AUTOR
from ghostwriter.catalogo.piezas import CORTAR, CRITICAR, ESCRIBIR, FRASEAR, PLANEAR, PULIR, REESCRIBIR

CUANDO = {  # para enseñarlas
    "Al planear": (PLANEAR,),
    "Al escribir": (ESCRIBIR, CORTAR, FRASEAR),
    "Al corregir": (PULIR, REESCRIBIR),
    "Al criticar": (CRITICAR,),
}
HUECO = "{reglas}"  # donde van, en el texto de un oficio
CLASE = "{clase}"  # y donde va qué se está escribiendo: «una novela de terror»


def reglas(genero, *momentos):
    """Lo que dicen las reglas de unos momentos. De las que tienen nombre de falta, el crítico no lee lo que dicen: lee
    sus `faltas`."""
    suyas = [puesta.es for puesta in genero.configuracion().para(*momentos)]
    return [genero.decir(regla.dice) for regla in suyas if momentos != (CRITICAR,) or not regla.falta]


def faltas(genero):
    """{cómo se llama: en qué se nota}, de cada regla que mira el crítico."""
    suyas = [puesta.es for puesta in genero.configuracion().para(CRITICAR)]
    return {regla.falta[0]: genero.decir(regla.falta[1]) for regla in suyas if regla.falta}


def con_reglas(texto, genero, *momentos):
    """El texto de un oficio, con qué se escribe y esas reglas en una lista. Si no hay ninguna, sin el renglón."""
    texto, dichas = texto.replace(CLASE, genero.configuracion().es), en_lista(reglas(genero, *momentos))
    return texto.replace(HUECO, dichas) if dichas else texto.replace(HUECO + "\n", "").replace(HUECO, "")


def al_final(pedido, genero, *momentos):
    """El encargo de una parte, y detrás el molde de su clase (el de la más particular) y lo que ha pedido el autor. Ya
    está entre las reglas, pero ahí se pierde: con «en primera persona» solo allí, 0 de 5 textos la usaban; repetido al
    final, 5 de 5. Con los pasos de un manual pasó lo mismo."""
    puestas = genero.configuracion().para(*momentos)
    con_molde = sorted((puesta for puesta in puestas if puesta.es.molde), key=lambda puesta: puesta.nivel)
    dichas = [puesta.es.molde for puesta in con_molde[-1:]] + [p.es.dice for p in puestas if p.de == AUTOR]
    return "\n".join([pedido, *map(genero.decir, dichas)])


def por_momentos(genero):
    """{cuándo: [(lo que se le dice al modelo, de dónde sale)]}. Lo segundo es su Puesto."""
    suya = genero.configuracion()
    # el crítico de un poema todavía no lee reglas: mira si las palabras de cada frase encajan
    momentos = {cuando: de for cuando, de in CUANDO.items() if not (genero.versifica and de == (CRITICAR,))}
    return {
        cuando: [(genero.decir(_dicha(puesta.es, de)), puesta) for puesta in suya.para(*de)]
        for cuando, de in momentos.items()
        if suya.para(*de)
    }


def _dicha(regla, momentos):
    return ": ".join(regla.falta) if momentos == (CRITICAR,) and regla.falta else regla.dice


def en_lista(dichas):
    return "\n".join(f"- {dicha}" for dicha in dichas)

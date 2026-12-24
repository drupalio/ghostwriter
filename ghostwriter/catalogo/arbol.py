"""El árbol de clases de texto y las capacidades que usan. Para añadir una clase, basta con ponerla aquí.

Qué es cada pieza está en `piezas.py`. Aquí solo entra lo que ya cambia algo: una clase sin nada propio no es más que una
etiqueta, y hay una prueba que no la deja pasar.
"""

from __future__ import annotations

from ghostwriter.catalogo.piezas import Capacidad, Catalogo, Clase, Entre
from ghostwriter.verso.formas import FORMAS

NARRAR, CITAR, VERSIFICAR = "narrar", "citar", "versificar"
CAPACIDADES = (
    Capacidad(NARRAR),  # personajes, lugares y secretos que no se contradicen
    Capacidad(CITAR),  # lo que se dice, con su fuente
    Capacidad(VERSIFICAR),  # versos con su medida y su rima
)
CLASES = (
    Clase("texto", "Texto", parte=("parte", "partes")),
    Clase("literario", "Literario", "texto", "Cuenta, imagina o expresa."),
    Clase("academico", "Académico", "texto", "Estudia algo y lo demuestra con fuentes.", usa=(CITAR,)),
    Clase(
        "novela",
        "Novela",
        "literario",
        "Personajes, escenas y trama. Vigila que nada se contradiga.",
        usa=(NARRAR,),
        parte=("escena", "escenas"),
    ),
    Clase(
        "ensayo",
        "Ensayo o informe",
        "academico",
        "Defiende algo con tus documentos. Vigila que cada cita y cada dato tengan su fuente.",
        parte=("sección", "secciones"),
    ),
    Clase(
        "poema",
        "Poema o poemario",
        "literario",
        "Un poema o un libro de ellos, en verso libre o con forma. Cuenta sílabas, vigila la rima y te sugiere rimas.",
        usa=(VERSIFICAR,),
        parte=("poema", "poemas"),
        masculino=True,
    ),
    Clase("libre", "Verso libre", "poema", "Sin medida ni rima", fija={"forma": "libre"}),
)


def _de_las_formas():
    """Un soneto, un haiku… Lo que miden y cómo riman ya está en sus formas: aquí no se repite."""
    for forma in FORMAS.values():
        versos = sum(map(len, forma.estrofas))
        cuantos = Entre(versos, None if forma.sigue else versos, versos if forma.sigue == "estrofa" else 1)
        yield Clase(forma.clave, forma.nombre, "poema", forma.dice, fija={"forma": forma.clave, "versos": cuantos})


CATALOGO = Catalogo([*CLASES, *_de_las_formas()], CAPACIDADES)

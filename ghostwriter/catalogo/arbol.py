"""El árbol de clases de texto y las capacidades que usan. Los subgéneros están en `subgeneros.py`.

Qué es cada pieza está en `piezas.py`. Aquí solo entra lo que ya cambia algo: una clase sin nada propio no es más que una
etiqueta, y hay una prueba que no la deja pasar.
"""

from __future__ import annotations

from ghostwriter.catalogo import reglas
from ghostwriter.catalogo.piezas import Capacidad, Catalogo, Clase, Entre
from ghostwriter.catalogo.subgeneros import SUBGENEROS
from ghostwriter.verso.formas import FORMAS

NARRAR, DIALOGAR, CITAR, ARGUMENTAR, VERSIFICAR = "narrar", "dialogar", "citar", "argumentar", "versificar"
CAPACIDADES = (
    Capacidad(  # personajes, lugares y secretos que no se contradicen
        NARRAR,
        (
            reglas.EN_ESCENA,
            reglas.UN_LUGAR,
            reglas.LOS_PRESENTES,
            reglas.SECRETOS,
            reglas.SOLO_LO_PEDIDO,
            reglas.SIN_FRASES_HECHAS,
            reglas.SIN_EXPLICAR,
            reglas.SIN_COMO_SI,
        ),
    ),
    Capacidad(DIALOGAR, (reglas.DIALOGO,)),
    Capacidad(  # lo que se dice, con su fuente
        CITAR,
        (
            reglas.SOLO_LAS_NOTAS,
            reglas.CON_SU_PRUEBA,
            reglas.NADA_INVENTADO,
            reglas.CIFRAS_TAL_CUAL,
            reglas.GUARDA_LOS_NUMEROS,
            reglas.CON_TUS_PALABRAS,
            reglas.OPINION_ES_OPINION,
            reglas.SIN_PEDIR_DATOS,
        ),
    ),
    Capacidad(ARGUMENTAR, (reglas.UN_PARRAFO_POR_IDEA, reglas.POR_QUE_LO_PRUEBA, reglas.QUE_SE_SIGA)),
    Capacidad(VERSIFICAR),  # versos con su medida y su rima: eso no se le dice al modelo, lo mide el programa
)
EN_TERCERA = {"voz": "en tercera persona y en pasado, salvo que la idea del libro pida otra cosa"}
CLASES = (
    Clase(
        "texto",
        "Texto",
        parte=("parte", "partes"),
        es="un texto",
        agrupa=True,
        reglas=(reglas.ALGO_NUEVO, reglas.SIN_MORALEJA, reglas.SIGUE, reglas.SIN_RELLENO),
    ),
    Clase("literario", "Literario", "texto", "Cuenta, imagina o expresa.", reglas=(reglas.SE_NOTA,), agrupa=True),
    Clase(
        "academico",
        "Académico",
        "texto",
        "Estudia algo y lo demuestra con fuentes.",
        usa=(CITAR,),
        agrupa=True,
        reglas=(reglas.AL_GRANO, reglas.SIN_CONTRADECIRSE),
    ),
    Clase(
        "novela",
        "Novela",
        "literario",
        "Personajes, escenas y trama. Vigila que nada se contradiga.",
        usa=(NARRAR, DIALOGAR),
        valores=EN_TERCERA,
        reglas=(reglas.POCOS_Y_BIEN,),
        parte=("escena", "escenas"),
        es="una novela",
    ),
    Clase(
        "relato",
        "Cuento o relato",
        "literario",
        "Una historia corta: un cuento, un microrrelato, una fábula, una leyenda.",
        usa=(NARRAR, DIALOGAR),
        valores={**EN_TERCERA, "partes": 3},
        reglas=(reglas.UNA_SOLA_LINEA,),
        parte=("escena", "escenas"),
        es="un relato",
    ),
    Clase(
        "ensayo",
        "Ensayo o informe",
        "academico",
        "Defiende algo con tus documentos. Vigila que cada cita y cada dato tengan su fuente.",
        usa=(ARGUMENTAR,),
        es="un ensayo o informe",
        parte=("sección", "secciones"),
    ),
    Clase(
        "poema",
        "Poema o poemario",
        "literario",
        "Un poema o un libro de ellos, en verso libre o con forma. Cuenta sílabas, vigila la rima y te sugiere rimas.",
        usa=(VERSIFICAR,),
        valores={"partes": 1},
        reglas=(
            reglas.CADA_UNO_LO_SUYO,
            reglas.CLAROS_Y_CONCRETOS,
            reglas.SIN_GRANDES_PALABRAS,
            reglas.UNA_SOLA_COSA,
            reglas.SIN_REPETIR,
        ),
        parte=("poema", "poemas"),
        masculino=True,
        es="un poema",
    ),
    Clase(
        "libre",
        "Verso libre",
        "poema",
        "Sin medida ni rima",
        fija={"forma": "libre", "versos": Entre(1)},
        reglas=(reglas.DONDE_SE_CORTA, reglas.EN_ESTROFAS),
    ),
)


def _de_las_formas():
    """Un soneto, un haiku… Lo que miden y cómo riman ya está en sus formas: aquí no se repite."""
    for forma in FORMAS.values():
        versos = sum(map(len, forma.estrofas))
        cuantos = Entre(versos, None if forma.sigue else versos, versos if forma.sigue == "estrofa" else 1)
        yield Clase(forma.clave, forma.nombre, "poema", forma.dice, fija={"forma": forma.clave, "versos": cuantos})


CATALOGO = Catalogo([*CLASES, *SUBGENEROS, *_de_las_formas()], CAPACIDADES)

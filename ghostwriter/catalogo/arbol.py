"""El árbol de clases de texto y las capacidades que usan. Los subgéneros están en `subgeneros.py`.

Qué es cada pieza está en `piezas.py`. Aquí solo entra lo que ya cambia algo: una clase sin nada propio no es más que una
etiqueta, y hay una prueba que no la deja pasar.
"""

from __future__ import annotations

from ghostwriter.catalogo import reglas
from ghostwriter.catalogo.piezas import (
    ARGUMENTAR,
    CITAR,
    DIALOGAR,
    INFORMAR,
    NARRAR,
    VERSIFICAR,
    Capacidad,
    Catalogo,
    Clase,
    Entre,
)
from ghostwriter.catalogo.subgeneros import SUBGENEROS
from ghostwriter.verso.formas import FORMAS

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
    Capacidad(INFORMAR, (reglas.TUS_DATOS,)),  # con los datos que da el autor: que no falten ni aparezcan otros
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
        "no-ficcion",
        "No ficción",
        "texto",
        "Habla de cosas reales.",
        agrupa=True,
        reglas=(reglas.AL_GRANO, reglas.SIN_CONTRADECIRSE),
    ),
    Clase(
        "academico",
        "Académico",
        "no-ficcion",
        "Estudia algo y lo demuestra con fuentes.",
        usa=(CITAR,),
        agrupa=True,
    ),
    Clase(
        "profesional",
        "Profesional",
        "no-ficcion",
        "Sirve para que alguien haga algo o decida algo.",
        agrupa=True,
        reglas=(reglas.PARA_QUIEN_LEE,),
    ),
    Clase(
        "periodistico",
        "Periodístico",
        "no-ficcion",
        "Se publica para que lo lea mucha gente.",
        agrupa=True,
        reglas=(reglas.ENGANCHA,),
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
        "Ensayo",
        "academico",
        "Defiende algo con tus documentos. Vigila que cada cita y cada dato tengan su fuente.",
        usa=(ARGUMENTAR,),
        es="un ensayo",
        parte=("sección", "secciones"),
    ),
    Clase(
        "informe",
        "Informe",
        "profesional",
        "Cuenta lo que dicen tus documentos, y qué se concluye. Vigila que cada dato tenga su fuente.",
        usa=(CITAR,),
        valores={"partes": 4},
        reglas=(reglas.DEL_ENCARGO_A_LAS_CONCLUSIONES, reglas.LO_IMPORTANTE_PRIMERO),
        es="un informe",
        parte=("sección", "secciones"),
    ),
    Clase(
        "carta",
        "Carta o correo",
        "profesional",
        "Una carta, un correo, una reclamación. Vigila que no se invente ningún dato: lo que falte, lo deja en blanco.",
        usa=(INFORMAR,),
        valores={"voz": "en primera persona: habla quien firma", "registro": "formal, de usted", "palabras": 250},
        fija={"partes": Entre(1, 1)},
        reglas=(reglas.DE_PRINCIPIO_A_FIN, reglas.LO_PRIMERO_A_QUE_VIENE, reglas.DEJA_EL_HUECO),
        es="una carta",
        parte=("carta", "cartas"),
        con_titulo=False,
    ),
    Clase(
        "manual",
        "Manual o instrucciones",
        "profesional",
        "Cómo se hace algo, paso a paso. La IA propone los pasos y las medidas, y te pide que los compruebes.",
        usa=(INFORMAR,),
        valores={"voz": "de tú, a quien lo va a hacer", "partes": 4, "palabras": 150},
        reglas=(reglas.PASO_A_PASO, reglas.PROPON_MEDIDAS, reglas.EL_PELIGRO_ANTES, reglas.EN_EL_ORDEN),
        es="un manual",
        parte=("apartado", "apartados"),
        masculino=True,
    ),
    Clase(
        "articulo",
        "Artículo",
        "periodistico",
        "Para un blog, una revista o un periódico. Vigila que no salgan cifras ni nombres que tú no hayas dado.",
        usa=(INFORMAR,),
        valores={"partes": 3, "palabras": 250},
        reglas=(reglas.SIN_DATOS_NUEVOS,),
        es="un artículo",
        parte=("apartado", "apartados"),
        masculino=True,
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

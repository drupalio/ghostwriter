"""Las reglas del catálogo, tal como las lee el modelo. Cuáles lleva cada clase lo dice `arbol.py`.

Hablan de «la escena», como todo el programa: al montarlas, cada género pone el nombre de sus partes. Aquí va cómo tiene que
ser el texto; lo que depende de cómo contesta el modelo (los campos de un plan) está en su oficio, en `escritor/`.
"""

from __future__ import annotations

from ghostwriter.catalogo.piezas import CORTAR, CRITICAR, ESCRIBIR, FRASEAR, PLANEAR, PULIR, REESCRIBIR, Regla

# De cualquier texto

ALGO_NUEVO = Regla(
    "algo-nuevo", "No repitas la misma idea en dos escenas: que cada parte traiga algo nuevo.", (PLANEAR,)
)
SIGUE = Regla("sigue", "Sigue donde acabó la escena anterior, sin repetirla.", (ESCRIBIR,))
SIN_MORALEJA = Regla(
    "sin-moraleja",
    "No acabes con una moraleja ni resumiendo la escena.",
    (ESCRIBIR, CRITICAR),
    falta=("final que resume", "la escena acaba con una reflexión, una moraleja o un resumen de lo que ya ha dicho."),
)
SIN_RELLENO = Regla(
    "sin-relleno",
    "Que ninguna frase sobre.",
    (CRITICAR,),
    falta=("relleno", "frases que no aportan nada a la escena."),
)

# De lo literario

SE_NOTA = Regla(
    "se-nota",
    "El sentimiento no se nombra: se nota.",
    (FRASEAR, CRITICAR),
    falta=(
        "dice en vez de mostrar",
        "el narrador nombra una emoción o un rasgo («estaba furiosa», «era muy generoso») donde bastaría un gesto, una "
        "acción o un detalle.",
    ),
)

# Al narrar

EN_ESCENA = Regla(
    "en-escena",
    "Cuenta en escena, con gestos, objetos y diálogo, todo lo que pide «Tiene que quedar contado», con claridad: si "
    "alguien revela un secreto, que lo diga; si alguien coge un objeto, que se vea.",
    obliga=True,
)
UN_LUGAR = Regla(
    "un-lugar",
    "La escena pasa entera en el lugar que se indica: nadie se va a otro sitio a mitad de escena.",
    obliga=True,
)
LOS_PRESENTES = Regla(
    "los-presentes",
    "En la escena solo están los presentes. A los demás se les puede recordar, pero no aparecen ni hablan.",
    obliga=True,
)
SECRETOS = Regla(
    "secretos",
    "Nadie cuenta ni descubre secretos que la escena no pide. Quien sabe algo puede callarlo o insinuarlo.",
    obliga=True,
)
SOLO_LO_PEDIDO = Regla(
    "solo-lo-pedido",
    "Si el texto cuenta algo que la escena no pide (un secreto, una muerte, un objeto que cambia de manos), quítalo.",
    (REESCRIBIR,),
    obliga=True,
)
SIN_FRASES_HECHAS = Regla(
    "sin-frases-hechas",
    "Evita las frases hechas («un escalofrío le recorrió la espalda», «el silencio se hizo pesado») y los adverbios en "
    "-mente seguidos.",
    (FRASEAR, CRITICAR),
    falta=("imagen gastada", "una comparación o metáfora de manual."),
)
SIN_EXPLICAR = Regla(
    "sin-explicar",
    "No expliques lo que ya se ve.",
    (FRASEAR, CRITICAR),
    falta=("explica de más", "se explica lo que la escena ya ha mostrado, o lo que el lector ya sabe."),
)
SIN_COMO_SI = Regla(
    "sin-como-si",
    "«Como si» y «se quedó» como mucho una vez por escena: di lo que pasa, no a qué se parece.",
    (FRASEAR,),
)

# Al dialogar

DIALOGO = Regla(
    "dialogo",
    "Diálogos con raya (—). Cada personaje habla de sí mismo en primera persona y llama a los demás por su nombre; nadie "
    "dice lo que no sabe.",
    (FRASEAR, CRITICAR),
    falta=(
        "diálogo artificial",
        "alguien dice algo que nadie diría así, o le cuenta al otro lo que los dos ya saben.",
    ),
)

# De una novela

POCOS_Y_BIEN = Regla(
    "pocos-y-bien",
    "Pocos elementos y bien usados: de 2 a 4 personajes, de 2 a 4 lugares, uno o dos secretos, una o dos preguntas, como "
    "mucho dos objetos.",
    (PLANEAR,),
)

# De un relato

UNA_SOLA_LINEA = Regla(
    "una-sola-linea",
    "Una historia corta con un solo conflicto: de 1 a 3 personajes y uno o dos lugares. Secretos, preguntas y objetos, solo "
    "si hacen falta: esas listas pueden ir vacías.",
    (PLANEAR,),
)

# De lo académico

UN_PARRAFO_POR_IDEA = Regla(
    "un-parrafo-por-idea",
    "Un párrafo por idea, separados por una línea en blanco. No repitas lo mismo con otras palabras.",
    (ESCRIBIR, CRITICAR),
    falta=("repite", "dice otra vez, con otras palabras, algo que la escena ya ha dicho."),
)
AL_GRANO = Regla(
    "al-grano",
    "Frases claras y concretas. Nada de «es importante destacar», «en la actualidad», «cabe mencionar», «en conclusión», "
    "ni de anunciar lo que vas a decir.",
    (FRASEAR, CRITICAR),
    anula=("sin-relleno",),  # lo dice mejor
    falta=("vago", "una frase que valdría para cualquier tema («es un reto complejo», «es fundamental actuar»)."),
)
SIN_CONTRADECIRSE = Regla(
    "sin-contradecirse",
    "Que ninguna frase contradiga a otra.",
    (CRITICAR,),
    falta=("se contradice", "dos frases de la escena no pueden ser ciertas a la vez."),
)

# Al citar

SOLO_LAS_NOTAS = Regla(
    "solo-las-notas",
    "No pongas en el plan ninguna cifra, fecha ni nombre que no esté en las notas. Nada de lo que sepas por tu cuenta.",
    (PLANEAR,),
    obliga=True,
)
CON_SU_PRUEBA = Regla(
    "con-su-prueba",
    "Los datos salen SOLO de las pruebas numeradas que te dan. Detrás de cada frase que use una prueba pon su número entre "
    "corchetes: «La mitad de los alumnos trabaja [2].»",
    (ESCRIBIR, REESCRIBIR),
    obliga=True,
)
NADA_INVENTADO = Regla(
    "nada-inventado",
    "No des ninguna cifra, fecha, nombre, estudio ni ejemplo que no esté en las pruebas. Si falta un dato, no lo inventes: "
    "dilo sin él.",
    obliga=True,
)
CIFRAS_TAL_CUAL = Regla(
    "cifras-tal-cual",
    "Copia las cifras tal como están en la prueba. No hagas cuentas con ellas ni las redondees.",
    obliga=True,
)
GUARDA_LOS_NUMEROS = Regla(
    "guarda-los-numeros",
    "Conserva los números entre corchetes, como [1]: dicen de qué prueba sale cada cosa. Si falta uno, ponlo. Si una frase "
    "da por cierto algo que no está en las pruebas, devuélvela vacía.",
    (PULIR,),
    obliga=True,
)
CON_TUS_PALABRAS = Regla(
    "con-tus-palabras",
    "Cuenta las pruebas con tus palabras. Si copias una frase entera, ponla entre comillas «» y sin cambiar nada.",
)
OPINION_ES_OPINION = Regla(
    "opinion-es-opinion", "Lo que es opinión se dice como opinión: «cabe pensar», «parece razonable»."
)
SIN_PEDIR_DATOS = Regla(
    "sin-pedir-datos", "De dónde sale cada dato ya lo comprueba otro: no propongas datos nuevos.", (CRITICAR,)
)

# Al argumentar

POR_QUE_LO_PRUEBA = Regla(
    "por-que-lo-prueba",
    "Explica por qué cada prueba lleva a la idea: un dato suelto no demuestra nada.",
    (ESCRIBIR, CRITICAR),
    falta=("dato sin explicar", "se da un dato y no se dice por qué importa ni qué demuestra."),
)
QUE_SE_SIGA = Regla(
    "que-se-siga",
    "No saques más de lo que dan los datos.",
    (CRITICAR,),
    falta=("no se sigue", "se saca una conclusión que lo dicho no permite, o que dice mucho más que los datos."),
)

# De un poema

CADA_UNO_LO_SUYO = Regla(
    "cada-uno-lo-suyo",
    "En un libro de varios poemas, cada uno mira otra cosa: no repitas la situación ni las imágenes.",
    (PLANEAR,),
    anula=("algo-nuevo",),
)
CLAROS_Y_CONCRETOS = Regla(
    "claros-y-concretos",
    "Tus versos son claros y concretos: cosas que se ven, se tocan o se oyen, dichas con palabras corrientes y en su orden "
    "natural, como quien habla en voz baja.",
    (FRASEAR,),
)
SIN_GRANDES_PALABRAS = Regla(
    "sin-grandes-palabras",
    "Nada de «alma», «eterno», «infinito», «susurro» ni «silencio».",
    (PLANEAR, FRASEAR),
)
UNA_SOLA_COSA = Regla(
    "una-sola-cosa",
    "Es una sola cosa contada de principio a fin, no una lista: quien habla mira, hace o recuerda algo, y al final algo ha "
    "cambiado sin que nadie lo explique.",
    anula=("sigue",),  # un poema se entiende sin el anterior
)
SIN_REPETIR = Regla("sin-repetir", "No empieces varios versos igual ni repitas palabras.")
DONDE_SE_CORTA = Regla(
    "donde-se-corta",
    "Cada verso se corta donde uno respira o donde el corte sorprende. Una frase puede ocupar varios.",
    (CORTAR,),
)
EN_ESTROFAS = Regla("en-estrofas", "Agrupa los versos en estrofas, con una línea en blanco entre ellas.", (CORTAR,))

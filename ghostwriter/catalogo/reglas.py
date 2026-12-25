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
SIGUE = Regla("sigue", "Sigue donde acabó la escena anterior, sin repetir lo que ya dice.", (ESCRIBIR,))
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

# De un guion

SOLO_LO_QUE_SE_VE = Regla(
    "solo-lo-que-se-ve",
    "Solo lo que se puede ver o escuchar. Lo que alguien piensa, siente o recuerda no se escribe: que se note en lo que hace, "
    "en lo que dice o en lo que calla.",
    (ESCRIBIR, REESCRIBIR, CRITICAR),
    obliga=True,
    anula=("sin-explicar",),  # dice lo mismo, para una novela
    falta=("no se puede ver", "una acción que cuenta lo que alguien piensa, siente, sabe o recuerda."),
)
EN_PRESENTE = Regla(
    "en-presente", "La acción va en presente y es corta: una o dos frases cada vez, con lo que hace falta para rodarla."
)
CADA_UNO_HABLA_A_SU_MANERA = Regla(
    "cada-uno-habla-a-su-manera",
    "Hablan como se habla: frases cortas, a medias, que contestan a otra cosa. Cada uno a su manera. Nadie cuenta lo que el "
    "otro ya sabe ni dice lo que siente con todas las letras.",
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

# De lo que no es ficción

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

PARA_QUIEN_LEE = Regla(
    "para-quien-lee",
    "Escribe para quien lo va a leer: que sepa enseguida qué pasa, qué se le pide o qué tiene que hacer.",
    (PLANEAR, ESCRIBIR),
)
ENGANCHA = Regla(
    "engancha",
    "La primera frase ya cuenta algo concreto que da ganas de seguir. Nada de «en este artículo» ni de empezar por la "
    "historia del tema.",
    (ESCRIBIR, CRITICAR),
    falta=("arranque flojo", "el texto empieza anunciando de qué va a hablar, o con una frase que valdría para todo."),
)

# Al dar los datos del autor

TUS_DATOS = Regla(
    "tus-datos",
    "Pon todos los datos que da el autor, tal cual: los nombres, las fechas, las cantidades.",
    obliga=True,
)
DEJA_EL_HUECO = Regla(
    "deja-el-hueco",
    "No inventes ningún dato. Si hace falta un nombre, un número o una fecha que el autor no ha dado, deja el hueco entre "
    "corchetes diciendo qué va ahí: [número de contrato].",
    (ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)
SIN_DATOS_NUEVOS = Regla(
    "sin-datos-nuevos",
    "No des ninguna cifra, estudio, encuesta, cita ni nombre de experto que no haya dado el autor: di lo mismo sin ellos.",
    (PLANEAR, ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)

# De una noticia

DE_MAS_A_MENOS = Regla(
    "de-mas-a-menos",
    "El primer párrafo dice qué ha pasado, a quién, cuándo y dónde. Los demás dan los detalles, del que más importa al que "
    "menos: se tiene que poder cortar por el final.",
    anula=("sigue", "algo-nuevo"),  # es una sola parte
)
SIN_OPINAR = Regla(
    "sin-opinar",
    "Cuenta lo que ha pasado sin opinar: ni si es bueno o malo, ni lo que habría que hacer.",
    (ESCRIBIR, CRITICAR),
    falta=("opina", "una frase que juzga o recomienda, en vez de contar lo que ha pasado."),
)
SIN_DECLARACIONES = Regla(
    "sin-declaraciones",
    "Nadie dice, opina ni promete nada que no haya contado el autor, y no hay más motivos, consecuencias ni ambiente que los "
    "que él da. Entre comillas, solo palabras suyas.",
    (ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)

# De un discurso

SE_OYE = Regla(
    "se-oye",
    "Se va a decir en voz alta: frases cortas, pero seguidas, como quien cuenta algo; palabras fáciles de pronunciar, y nada "
    "de listas, paréntesis ni abreviaturas.",
    (ESCRIBIR, CRITICAR),
    falta=("no se puede decir", "una frase tan larga o tan enredada que quien la diga en voz alta se queda sin aire."),
)
DEL_SALUDO_AL_FINAL = Regla(
    "del-saludo-al-final",
    "Saluda a quien escucha, di pronto a qué vienes, cuenta algo concreto y acaba con la frase que quieres que recuerden.",
    anula=("sigue", "algo-nuevo", "sin-moraleja"),
    molde="La primera línea es el saludo a quien escucha. Después, párrafos de tres a cinco frases seguidas, con una línea en "
    "blanco entre ellos: nunca una frase en cada línea. La última frase es la que quieres que recuerden.",
)

# De un guion de vídeo o de pódcast

SOLO_LO_QUE_TE_CUENTAN = Regla(
    "solo-lo-que-te-cuentan",
    "Explica solo lo que ha contado el autor. Ni un paso, ni un material, ni una medida, ni un consejo que no estén en sus datos: "
    "quien lo siga lo va a hacer tal cual.",
    (PLANEAR, ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)
LO_QUE_SE_GANA = Regla(
    "lo-que-se-gana",
    "Lo primero que se dice es qué se va a llevar quien se quede hasta el final. Después, una cosa detrás de otra, sin "
    "saludos largos ni pedir que se suscriban.",
    (PLANEAR, ESCRIBIR),
)
SE_VE_Y_SE_DICE = Regla(
    "se-ve-y-se-dice",
    "Delante de lo que se dice va una línea con lo que sale en pantalla, que empieza por «Se ve:».",
    molde="Una línea «Se ve:» con lo que sale en pantalla, una línea en blanco y, debajo, lo que se dice. Cuando cambie lo que "
    "se ve, otra vez igual. Lo que se dice va sin comillas y sin poner quién habla.",
    se_ve="lo que se ve, delante",
)

# De un anuncio

UNA_COSA_QUE_HACER = Regla(
    "una-cosa-que-hacer",
    "La primera línea dice qué es y qué gana quien lo lee. Después, lo que hay que saber para decidirse. Acaba con una sola "
    "cosa que hacer: llamar, escribir, venir.",
    anula=("sigue", "algo-nuevo", "sin-moraleja"),
    molde="La última línea dice qué hacer y dónde. Si el teléfono, el correo o la dirección no están en los datos, "
    "[teléfono].",
)
SIN_PROMETER = Regla(
    "sin-prometer",
    "No prometas nada que no haya dicho el autor: ni «el mejor», ni garantías, ni descuentos, ni prisas.",
    (ESCRIBIR, PULIR, REESCRIBIR, CRITICAR),
    obliga=True,
    falta=(
        "adorno de vendedor",
        "una frase que valdría para vender cualquier cosa («calidad y confianza a tu alcance»).",
    ),
)

# De una biografía

SIN_NOVELAR = Regla(
    "sin-novelar",
    "Cuenta solo lo que da el autor. No inventes escenas, diálogos, motivos ni detalles, ni digas qué pensó, sintió o soñó "
    "nadie: lo que no se sabe no se dice.",
    (ESCRIBIR, PULIR, REESCRIBIR, CRITICAR),
    obliga=True,
    falta=(
        "se lo inventa",
        "una frase que dice lo que alguien sintió o pensó, o cómo fue algo, y que quien la escribe no puede saber.",
    ),
)
SIN_HACER_CUENTAS = Regla(
    "sin-hacer-cuentas",
    "No calcules edades ni los años que pasaron entre dos cosas: di el año. La edad, solo si la da el autor.",
    (ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)
POR_ETAPAS = Regla(
    "por-etapas",
    "Cada escena es una etapa de su vida, en el orden en que pasó. Su título dice qué la distingue, no «Infancia» ni "
    "«Madurez». No hagas una etapa de la que no haya datos: júntala con otra.",
    (PLANEAR,),
)
UNA_COSA_LLEVA_A_OTRA = Regla(
    "una-cosa-lleva-a-otra",
    "Enlaza los hechos en el orden en que pasaron, con frases seguidas: que no parezca una lista de fechas.",
)

# De un contrato

SOLO_LO_ACORDADO = Regla(
    "solo-lo-acordado",
    "Pon solo lo que han acordado. Lo que haya que decidir y nadie haya dicho no lo decides tú: deja el hueco entre "
    "corchetes, y dentro qué va ahí.",
    (ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)
SIN_LEYES = Regla(
    "sin-leyes",
    "No nombres ninguna ley, artículo, tribunal ni plazo legal que no dé el autor.",
    (PLANEAR, ESCRIBIR, REESCRIBIR),
    obliga=True,
)
SIEMPRE_IGUAL = Regla(
    "siempre-igual",
    "A cada uno de los que firman llámalo siempre como dice «Quiénes firman», con mayúscula: ni por su nombre ni de otra "
    "manera. Y a cada cosa, siempre con la misma palabra.",
    (ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
)
QUIEN_HACE_QUE = Regla(
    "quien-hace-que",
    "Di quién hace qué, cuándo y cuánto, si lo han dicho. Nada de «en su caso», «a la mayor brevedad» ni «los gastos "
    "que correspondan».",
    (FRASEAR, CRITICAR),
    falta=(
        "se puede entender mal",
        "una frase que no dice quién, cuánto o cuándo, o que se puede leer de dos maneras.",
    ),
)
CLAUSULAS = Regla(
    "clausulas",
    "Cada escena es una cláusula sobre una sola cosa, y su título dice cuál en una a cuatro palabras. Primero qué se acuerda; "
    "después cuánto dura, cuánto se paga y cómo, y qué hace cada uno; al final, qué pasa si alguien no cumple y cómo se acaba. "
    "Si de algo de eso no han dicho nada, la cláusula dice qué queda por decidir.",
    (PLANEAR,),
)
SOLO_ESTA_CLAUSULA = Regla(
    "solo-esta-clausula",
    "Escribe solo lo de esta escena, en una a cuatro frases. Ni presentes a quienes firman ni pongas su título, su número ni "
    "las firmas: eso ya está.",
    anula=("sigue", "algo-nuevo"),
)

# De una carta

DE_PRINCIPIO_A_FIN = Regla(
    "de-principio-a-fin",
    "Lleva el saludo en su propia línea al empezar y, al acabar, la despedida y la firma, cada una en la suya.",
    obliga=True,
    # sin nombres de ejemplo: con «Hola, Luis:» aquí, una carta a la abuela la firmó Luis
    molde="La primera línea es el saludo; si no se sabe a quién va, «A quien corresponda:». Al final, la despedida en su línea y, "
    "debajo, el nombre de quien firma; si no está en los datos, [tu nombre].",
    se_ve="un saludo y una despedida",
)
LO_PRIMERO_A_QUE_VIENE = Regla(
    "lo-primero-a-que-viene",
    "El primer párrafo dice para qué se escribe. Después, lo que ha pasado. Al final, qué se espera del otro.",
    anula=("sigue", "algo-nuevo", "sin-moraleja"),  # una carta es una sola parte, y acaba diciendo lo que pide
)

# De un manual

PASO_A_PASO = Regla(
    "paso-a-paso",
    "Lo que hay que hacer va en pasos numerados, cada uno en su línea: «1. Cierra la llave de paso.» Un paso es una sola "
    "acción y empieza por el verbo.",
    (ESCRIBIR, PULIR, REESCRIBIR),
    obliga=True,
    molde="Lo que haya que hacer, un paso en cada línea, así:\n1. El primer paso.\n2. El segundo paso.\nEmpieza donde "
    "acabó la escena anterior: lo que ya está hecho no se vuelve a decir. La escena de lo que hace falta tener es otra cosa: "
    "una lista con guiones, y ningún paso.",
)
PROPON_MEDIDAS = Regla(
    "propon-medidas",
    "Da medidas, tiempos y cantidades concretas, aunque no las haya dicho el autor: él las comprobará.",
)
EL_PELIGRO_ANTES = Regla(
    "el-peligro-antes",
    "Lo que haya que apagar, cerrar o dejar enfriar va lo primero. Si un paso tiene peligro, avísalo antes de ese paso, no "
    "después.",
    (PLANEAR, ESCRIBIR),
)
EN_EL_ORDEN = Regla(
    "en-el-orden",
    "Empieza por lo que hace falta tener, sigue en el orden en que se hacen las cosas y acaba con qué hacer si algo sale "
    "mal.",
    (PLANEAR,),
)

# De un informe

DEL_ENCARGO_A_LAS_CONCLUSIONES = Regla(
    "del-encargo-a-las-conclusiones",
    "Empieza por qué se ha mirado y para qué, sigue con lo que se ha encontrado y acaba con lo que se concluye y lo que se "
    "recomienda.",
    (PLANEAR,),
)
LO_IMPORTANTE_PRIMERO = Regla(
    "lo-importante-primero",
    "Empieza la escena por lo que se ha encontrado y después da los detalles. Varias cosas del mismo tipo pueden ir en una "
    "lista, cada una en su línea y con un guion delante.",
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

# De una tesis

POR_CAPITULOS = Regla(
    "por-capitulos",
    "El primer capítulo plantea la pregunta y por qué importa; el segundo, lo que ya se sabe; los siguientes la contestan, "
    "cada uno en una cosa; el último da la respuesta, lo que no se ha podido saber y qué faltaría por estudiar.",
    (PLANEAR,),
)
EL_METODO_ES_EL_TUYO = Regla(
    "el-metodo-es-el-tuyo",
    "Lo que se ha hecho para investigar (encuestas, entrevistas, experimentos) solo se cuenta si lo dicen los documentos. "
    "No digas que se ha hecho nada más.",
    (PLANEAR, ESCRIBIR),
    obliga=True,
)
CADA_TERMINO = Regla(
    "cada-termino",
    "La primera vez que sale un término importante, di qué significa, con la prueba que lo diga si la hay.",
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

# De una canción

SE_CANTA = Regla(
    "se-canta",
    "Se canta: palabras de todos los días, como se las dirías a alguien a la cara, y frases que acaban donde acaba el verso.",
    (FRASEAR,),
)
EL_ESTRIBILLO = Regla(
    "el-estribillo",
    "El estribillo dice en pocas palabras de qué va la canción: se entiende solo y vale después de cualquier estrofa.",
    (PLANEAR, ESCRIBIR),
)
CADA_ESTROFA_AVANZA = Regla(
    "cada-estrofa-avanza",
    "Cada estrofa cuenta un paso más: lo que se canta en la última no se podía cantar en la primera.",
    (PLANEAR, ESCRIBIR),
    anula=("sigue",),  # una canción se entiende sin la anterior
)

# Del verso libre

DONDE_SE_CORTA = Regla(
    "donde-se-corta",
    "Cada verso se corta donde uno respira o donde el corte sorprende. Una frase puede ocupar varios.",
    (CORTAR,),
)
EN_ESTROFAS = Regla("en-estrofas", "Agrupa los versos en estrofas, con una línea en blanco entre ellas.", (CORTAR,))

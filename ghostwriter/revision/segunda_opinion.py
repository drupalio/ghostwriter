"""Antes de señalar algo se le pregunta otra vez al modelo, de otra manera: un modelo pequeño acusa de más."""

from __future__ import annotations

from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import TXT, obj

LEE = """Lees una escena de una novela y contestas a una pregunta sobre lo que cuenta, solo con el texto de la
escena. Responde solo con la letra."""
ENTIENDE = """Te dan una idea para la próxima escena de una novela. Contestas a una pregunta sobre lo que dice la idea, sin
suponer nada que no diga. Responde solo con la letra."""
CORRIGE = """Eres corrector de una editorial. Te dan una frase suelta en español y dices si está bien escrita y si lo que
cuenta tiene sentido. Una frase de novela puede ser poética o sorprendente; no puede estar rota ni mezclar cosas que no
pegan. Responde solo con la letra."""
JUZGA = """Eres un editor con criterio y respeto por el estilo del autor. Te dan una escena y un fragmento que alguien ha
marcado como problema. Dices si de verdad es un problema que pedirías corregir, o si el fragmento funciona bien así.
Responde solo con la letra."""
CONTRASTA = """Compruebas citas en una editorial. Te dan lo que dice una fuente y una frase que se apoya en ella. Dices si la
fuente respalda la frase. La frase puede decirlo con otras palabras o decir menos que la fuente; no puede decir más, ni
otra cosa, ni lo contrario. Responde solo con la letra."""
AFINA = """Eres corrector de estilo. Lees una frase de una novela y buscas en ella una palabra que nadie usaría ahí: la de un animal para
una persona, un sinónimo rebuscado de una cosa corriente, un verbo mal conjugado. Responde solo con la letra."""
ORTOGRAFIA = "Eres corrector ortográfico. Responde solo con la letra."
HABLA = """Lees frases en español. Dices si una persona que habla bien español diría esa frase tal cual, o si suena a error.
Responde solo con la letra."""
ENCAJA = """Te dan un verso en español. Un verso puede ser raro por lo que dice, pero sus palabras tienen que encajar unas
con otras. Responde solo con la letra."""
# Tal cual se midió: caza 24 de 27 frases con algo inventado y no protesta de ninguna de 24 buenas. Con «textos» en vez de
# «biografías» y «el autor» en vez de «la familia» caza 19. Si se toca, hay que volver a medir
REPASA = (
    "Compruebas biografías antes de publicarlas. Te dan los datos que ha dado la familia y una frase del texto. Dices si la "
    "frase añade algo que no está en los datos: un motivo, un sentimiento, una costumbre, una valoración, una consecuencia, un "
    "detalle. Cambiar las palabras, juntar datos o echar cuentas no es añadir. Responde solo con la letra."
)
ARBITRA = """Presides el tribunal de una tesis. Oyes una objeción contra lo que dice el texto y decides con justicia: ni proteges al
autor ni le das la razón a quien solo quiere molestar. Responde solo con la letra."""
COTEJA = """Compruebas las citas de un debate. Te dan lo que dicen unos documentos y una objeción que se apoya en ellos. Quien objeta puede
razonar y sacar conclusiones; lo que no puede es cambiar lo que dicen los documentos. Responde solo con la letra."""
VERIFICA = """Compruebas datos en una revista de divulgación. Te dan una frase de un artículo o un paso de unas instrucciones y dices si lo que
afirma es correcto según lo que se sabe. Muchas frases suenan bien y son falsas: una causa equivocada, un paso al revés, una creencia
popular. Responde solo con la letra."""
EXPLICA_EL_ERROR = """Compruebas datos en una revista de divulgación. Alguien ha marcado como falsa una frase de un texto, o un paso de unas
instrucciones. A veces acierta y a veces se equivoca: una frase simplificada, pero cierta, está bien. Contesta con dos cosas:
- «que_falla»: qué dice mal la frase y cómo es en realidad, en una sola frase corta. Si no dice nada mal, «nada».
- «esta_mal»: true si hay que cambiarla; false si se puede quedar."""
ERROR = obj(que_falla=TXT, esta_mal={"type": "boolean"})
A_QUIEN_AYUDA = "Te cuentan algo y dices qué opción sale ganando con ello. Responde solo con la letra."
TOMA_PARTIDO = """Lees una frase de la conclusión de un ensayo y dices de qué lado está. Un buen ensayo reconoce sus límites y cuenta lo que
dice la otra parte sin cambiar de opinión. Responde solo con la letra."""
RESPETA = """Compruebas que el plan de un libro respeta la idea de su autor. El plan puede añadir lo que quiera: lo que no puede es decir
algo que no cabe con lo que cuenta la idea, como que viva quien ha muerto, que alguien sea otro o que no le salgan los años. Sí puede contar
cómo acaba lo que la idea deja en el aire: lo que se decide, se descubre o se pierde al final. Responde solo con la letra."""
CUMPLE = """Compruebas que la escena de un libro cumple lo que se le había pedido. Puede contarlo con más detalle, o quedarse en una parte. Lo
que no puede es decir lo contrario. Responde solo con la letra."""
COMPARA = "Eres editor de novelas. Comparas dos escenas del plan de un libro. Responde solo con la letra."
SITUA = """Compruebas el plan de un libro. Te dan quién es cada uno y lo que pasa en una escena. Dices si puede pasar en el lugar que se dice.
Responde solo con la letra."""
LLEVA_LA_CUENTA = """Llevas la cuenta de quién tiene cada objeto en una historia. Te dan dónde está cada uno al empezar una escena y lo que pasa en ella.
Dentro de la escena pueden cambiar de manos: cogerse, darse, quitarse. Lo que no puede ser es que alguien enseñe, dé, use o lleve algo que
tiene otro. Responde solo con la letra."""
SIGUE_EL_HILO = """Compruebas la continuidad de un libro. Te dan lo que ha pasado cuando un personaje no estaba delante, y una escena
posterior. Dices si en la escena ese personaje sabe algo de aquello que nadie le ha contado. Responde solo con la letra."""
REPARTE = "Lees la idea de un libro y dices cómo están las cosas cuando empieza. Responde solo con la letra."
CIERRA = "Lees cómo acaba un libro y dices si cumple lo que se había decidido. Responde solo con la letra."
COMPARA_EN_ORDEN = (
    "Llevas la continuidad de un libro. Comparas dos cosas que pasan en él, en ese orden. Responde solo con la letra."
)
REPASA_EL_PLAN = "Repasas el plan de un libro, escena por escena. Responde solo con la letra."
CONTESTA = "Lees un trozo de una novela y dices si contesta a una pregunta. Responde solo con la letra."
MIRA_EL_PLAN = (
    "Lees el plan de una novela y dices si con él se sabe la respuesta a una pregunta. Responde solo con la letra."
)
BUSCA_FECHAS = "Lees el plan de un libro y buscas fechas imposibles. Responde solo con la letra."
CALCULA_EDADES = """Lees la idea de un libro y calculas quién era ya una persona adulta en un año. Lo era quien entonces trabajaba, mandaba o
estaba casado. Responde solo con la letra."""
DEDUCE = "Comparas lo que ya se sabe en una historia con otra cosa. Responde solo con la letra."
RECOGE = "Lees un trozo de un ensayo y contestas a una pregunta sobre lo que dice. Responde solo con la letra."
DISTINGUE = "Lees una frase suelta de un ensayo y la clasificas. Responde solo con la letra."


def lo_cuenta(texto, afirmacion, modelo):
    """Probabilidad, según el modelo, de que la escena cuente la afirmación."""
    pregunta = f"¿La escena cuenta o deja claro esto?: {afirmacion}"
    return _probabilidad(pregunta, texto, "sí, lo cuenta o lo deja claro", "no, la escena no lo cuenta", modelo, LEE)


def dice_otra_cosa(frase, detalle, modelo):
    """Probabilidad de que una frase cambie un detalle ya fijado, y no lo repita, lo complete o hable de otra cosa."""
    pregunta = (
        f"El detalle que ya está fijado es este: «{detalle}». ¿Dice la escena algo que no puede ser verdad a la vez?"
    )
    si, no = "sí, lo cambia: las dos cosas no pueden ser", "no: dice lo mismo, añade algo que cabe o habla de otra cosa"
    return _probabilidad(pregunta, frase, si, no, modelo, LEE)


def esta_delante(objeto, frase, modelo):
    """Probabilidad de que en una frase un objeto esté ahí, en la escena, y no solo en la cabeza o en la boca de alguien."""
    pregunta = f"En la frase, ¿está ahí de verdad esto?: {objeto}"
    si, no = (
        "sí, está ahí: alguien lo toca, lo lleva, lo abre o lo ve",
        "no: se recuerda, se nombra, se busca o es otra cosa",
    )
    return _probabilidad(pregunta, frase, si, no, modelo, LEE)


def se_deduce(que, de, modelo):
    """Probabilidad de que algo ya se sepa si se saben otras cosas: si ella lo envenenó, él murió envenenado; al revés, no."""
    pregunta, contexto = f"¿Se sabe ya con eso esto otro?: {que}", f"LO QUE SE SABE:\n{de}"
    return _probabilidad(pregunta, contexto, "sí, lo dice todo", "no, añade algo que aún no se sabe", modelo, DEDUCE)


def es_un_problema(texto, cita, problema, modelo, decir=str):
    """Probabilidad de que lo que ha marcado el crítico sea un problema de verdad. `decir`: el de su género."""
    pregunta = (
        f"Fragmento marcado: «{cita}»\nProblema señalado: {problema}\n¿Es un problema real que pedirías corregir?"
    )
    return _probabilidad(
        pregunta, texto, "sí, es un problema real", "no, el fragmento funciona bien así", modelo, decir(JUZGA)
    )


def esta_en_la_escena(idea, quien, modelo):
    """Probabilidad de que una idea ponga a alguien en la escena, y no solo lo nombre («recibe una llamada de Inés»)."""
    si = "sí, está allí y hace algo o le pasa algo"
    no = "no, solo se le nombra, se piensa en él o está en otro sitio"
    return _probabilidad_en_la_idea(f"¿{quien} está en esa escena, en persona?", idea, si, no, modelo)


def pasa_en(idea, lugar, modelo):
    """Probabilidad de que la escena de una idea pase en un sitio, y no solo lo nombre («promete que irá a Madrid»)."""
    no = "no: solo se nombra, o es adonde alguien quiere ir o de donde viene"
    return _probabilidad_en_la_idea(f"¿Esa escena pasa en {lugar}?", idea, "sí, pasa allí", no, modelo)


def muere_en_la_escena(idea, quien, modelo):
    """Probabilidad de que alguien muera de verdad en lo que cuenta una idea."""
    no = "no: no llega a morir, ya había muerto o solo se piensa en su muerte"
    return _probabilidad_en_la_idea(f"¿{quien} muere en esa escena?", idea, "sí, muere ahí", no, modelo)


def _probabilidad_en_la_idea(pregunta, idea, si, no, modelo):
    return ollama.pesar(ollama.sondear(pregunta, f"IDEA:\n{idea}", [si, no], modelo, ENTIENDE), 1)[0]


def esta_bien_escrita(palabra, frase, modelo):
    """Probabilidad de que una palabra exista. Con su frase delante: sola, «negara» o «centres» parecen erratas."""
    si, no = "sí: es una palabra del español, o una forma de un verbo", "no: tiene una errata o no existe"
    pregunta = f"¿Está bien escrita la palabra «{palabra}»?"
    return ollama.pesar(ollama.sondear(pregunta, f"FRASE:\n{frase}", [si, no], modelo, ORTOGRAFIA), 1)[0]


def no_puede_seguir(antes, despues, modelo):
    """Probabilidad de que lo que pasa en una escena no pueda pasar después de lo de otra: quien ya dio la llave la sigue teniendo."""
    si = "sí: lo segundo no puede pasar si antes ha pasado lo primero, o vuelve a pasar por primera vez"
    no = "no: puede pasar después, o hablan de cosas distintas"
    contexto = f"PRIMERO: {antes}\nDESPUÉS, EN OTRA ESCENA: {despues}"
    return ollama.pesar(ollama.sondear("¿Se contradicen?", contexto, [si, no], modelo, COMPARA_EN_ORDEN), 1)[0]


def se_contradice(escena, modelo):
    """Probabilidad de que en una escena de un plan alguien haga una cosa y la contraria: rechaza un billete y se lo guarda."""
    si = "sí: alguien hace una cosa y también la contraria (rechaza algo y se lo queda, se va y sigue allí, calla y lo cuenta)"
    no = "no: se puede contar tal cual; que alguien dude, mienta o cambie de idea por algo que pasa está bien"
    pregunta, contexto = "¿Se contradice a sí misma esta escena?", f"ESCENA: {escena}"
    return ollama.pesar(ollama.sondear(pregunta, contexto, [si, no], modelo, REPASA_EL_PLAN), 1)[0]


def contesta(pregunta, texto, modelo):
    """Probabilidad de que, al leer un texto, se sepa la respuesta a una pregunta."""
    si, no = "sí: con esto se sabe la respuesta", "no: no se habla de eso, o se sigue sin saber"
    return ollama.pesar(ollama.sondear(f"¿Contesta a esto?: {pregunta}", texto, [si, no], modelo, CONTESTA), 1)[0]


def lo_dice_el_plan(pregunta, plan, modelo):
    """Probabilidad de que el plan de un libro diga quién fue."""
    si, no = "sí: el plan dice quién fue", "no: el plan no dice quién fue"
    dicho = ollama.sondear(f"¿Contesta el plan a esto?: {pregunta}", plan, [si, no], modelo, MIRA_EL_PLAN)
    return ollama.pesar(dicho, 1)[0]


def suena_raro(frase, modelo):
    """Probabilidad de que una frase de novela use una palabra que ahí no se dice: «observó el lomo del hombre», «puso pie en el camino».
    De 199 frases cambiadas al pulir un libro señaló 20, y solo dos estaban bien (`pruebas/medir_palabras_raras.py`)."""
    si, no = "sí, hay una palabra que ahí no se dice", "no, todas se dicen así"
    pregunta = "¿Hay en esta frase alguna palabra que un buen escritor cambiaría, porque ahí no se dice así?"
    return ollama.pesar(ollama.sondear(pregunta, f"FRASE:\n{frase}", [si, no], modelo, AFINA, giros=1), 1)[0]


def lo_apoya(frase, pruebas, modelo):
    """Probabilidad de que lo que dice una fuente respalde una frase del texto."""
    dice = "\n".join(f"«{prueba}»" for prueba in pruebas)
    si, no = "sí, la fuente dice eso o algo de lo que se sigue", "no, la frase dice más que la fuente, o dice otra cosa"
    vueltas = ollama.sondear(
        "¿La fuente respalda la frase?", f"FUENTE:\n{dice}\n\nFRASE:\n{frase}", [si, no], modelo, CONTRASTA
    )
    return ollama.pesar(vueltas, 1)[0]


def no_anade_nada(frase, datos, modelo):
    """Probabilidad de que en una frase de una biografía no haya nada que no esté en los datos. Es más exigente que `lo_apoya`,
    que da por buena «Enseñó a coser a sus nietas, transmitiéndoles valores»."""
    dichos = "\n".join(f"- {dato}" for dato in datos)
    vueltas = ollama.sondear(
        "¿La frase añade algo que no está en los datos?",
        f"DATOS:\n{dichos}\n\nFRASE:\n{frase}",
        ["no, todo sale de los datos", "sí, añade algo"],
        modelo,
        REPASA,
    )
    return ollama.pesar(vueltas, 1)[0]


def hace_dano(afirmacion, pruebas, objecion, modelo):
    """Probabilidad de que una objeción obligue a cambiar una afirmación o a contestarla."""
    dichas = "\n".join(f"- «{prueba}»" for prueba in pruebas) or "- (ninguna)"
    vueltas = ollama.sondear(
        "¿Qué hace el autor con esta objeción?",
        f"AFIRMACIÓN:\n{afirmacion}\n\nLO QUE DICEN LOS DOCUMENTOS:\n{dichas}\n\nOBJECIÓN:\n{objecion}",
        [
            "tiene que matizar la afirmación o contestarla: la objeción señala un fallo de verdad",
            "puede dejarla pasar: no va contra lo que dice la afirmación, o se le podría decir a cualquier texto",
        ],
        modelo,
        ARBITRA,
    )
    return ollama.pesar(vueltas, 1)[0]


def cita_bien(objecion, pruebas, modelo):
    """Probabilidad de que una objeción no cambie lo que dicen los documentos en que se apoya."""
    dichas = "\n".join(f"- «{prueba}»" for prueba in pruebas)
    vueltas = ollama.sondear(
        "¿Cuenta bien la objeción lo que dicen los documentos?",
        f"DOCUMENTOS:\n{dichas}\n\nOBJECIÓN:\n{objecion}",
        [
            "sí: no les hace decir nada que no digan",
            "no: les hace decir algo que no dicen, o lo contrario",
        ],
        modelo,
        COTEJA,
    )
    return ollama.pesar(vueltas, 1)[0]


def lleva_la_contraria(razon, tesis, modelo):
    """Probabilidad de que una razón favorezca a quien no está de acuerdo con una tesis. Va sin decir quién la da: con «quien prefiere el
    trasvase dirá que…» delante, el modelo se fía de eso y no mira lo que dice."""
    vueltas = ollama.sondear(
        f"Quien solo sepa esto, ¿qué preferirá?\nUNOS DEFIENDEN: {tesis}",
        f"LO QUE SE SABE: {razon}",
        ["lo contrario: hacer otra cosa, o no hacer esa", "eso mismo"],
        modelo,
        A_QUIEN_AYUDA,
    )
    return ollama.pesar(vueltas, 1)[0]


def ya_contesta(texto, objecion, modelo):
    """Probabilidad de que un texto ya se haga cargo de una objeción. Si se le pregunta si «ya la contesta», dice que no
    siempre que la respuesta no le convence; así acierta 9 de 10."""
    vueltas = ollama.sondear(
        "¿Qué hace el texto con esta crítica?",
        f"TEXTO:\n{texto}\n\nCRÍTICA:\n{objecion}",
        ["la recoge: dice que tiene algo de razón, o explica por qué no", "no dice nada de ella"],
        modelo,
        RECOGE,
    )
    return ollama.pesar(vueltas, 1)[0]


def del_mismo_lado(frase, tesis, modelo):
    """Probabilidad de que una frase de la conclusión siga del lado de lo que defiende el texto, aunque reconozca algo."""
    vueltas = ollama.sondear(
        "¿De qué lado está la frase?",
        f"LO QUE DEFIENDE EL ENSAYO:\n{tesis}\n\nFRASE DE LA CONCLUSIÓN:\n{frase}",
        [
            "defiende lo mismo que el ensayo, reconoce un límite o da un dato",
            "defiende lo contrario que el ensayo, o dice que da igual",
        ],
        modelo,
        TOMA_PARTIDO,
    )
    return ollama.pesar(vueltas, 1)[0]


def da_un_hecho(frase, modelo):
    """Probabilidad de que una frase dé algo por cierto, y no lo opine, lo aconseje o lo pregunte. Va sin la sección: con
    ella delante, el modelo contesta siempre que es una opinión."""
    si, no = "informa de cómo es algo o de qué ha pasado", "opina, aconseja, pregunta o supone"
    return ollama.pesar(ollama.sondear("¿Qué hace la frase?", f"FRASE:\n{frase}", [si, no], modelo, DISTINGUE), 1)[0]


def cabe_en(dicho, idea, modelo):
    """Probabilidad de que algo de un plan quepa con lo que ha contado el autor. Si se le pide que explique el choque, se echa
    atrás y dice que no hay ninguno."""
    vueltas = ollama.sondear(
        "¿Cabe esto en la idea?",
        f"IDEA DEL AUTOR:\n{idea}\n\nEL PLAN DICE:\n{dicho}",
        ["sí: lo dice la idea, o lo añade sin contradecirla", "no: contradice algo que cuenta la idea"],
        modelo,
        RESPETA,
    )
    return ollama.pesar(vueltas, 1)[0]


def hace_lo_pedido(escena, paso, modelo):
    """Probabilidad de que una escena no lleve la contraria a lo que se le pidió. En veinte, la única equivocada dio 0,01, y la que
    menos de las demás, 0,82."""
    vueltas = ollama.sondear(
        "¿Dice la escena lo contrario de lo pedido?",
        f"LO PEDIDO:\n{paso}\n\nLA ESCENA:\n{escena}",
        ["no: cuenta lo pedido, o una parte", "sí: en algo dice lo contrario"],
        modelo,
        CUMPLE,
    )
    return ollama.pesar(vueltas, 1)[0]


def se_repite(antes, ahora, modelo):
    """Probabilidad de que en una escena se vuelva a hacer lo de otra. En las 190 parejas de un plan de veinte, las dos que se
    repetían dieron 0,93 y 1,00; la que más de las demás, 0,29."""
    vueltas = ollama.sondear(
        "¿Se repite en la segunda escena lo que ya pasó en la primera?",
        f"PRIMERA ESCENA:\n{antes}\n\nSEGUNDA ESCENA:\n{ahora}",
        ["sí: alguien vuelve a hacer lo mismo, aunque cambien los detalles", "no: en la segunda pasa otra cosa"],
        modelo,
        COMPARA,
    )
    return ollama.pesar(vueltas, 1)[0]


def cabe_en_el_lugar(escena, lugar, quienes, lugares, modelo):
    """Probabilidad de que una escena pueda pasar en su lugar. De veinte vio las dos que no; y otras dos, que sí podían, también las
    señaló: por eso solo se pide otra versión."""
    vueltas = ollama.sondear(
        f"¿Puede pasar esto en este lugar: {lugar}?",
        f"QUIÉN ES CADA UNO:\n{quienes}\n\nLOS LUGARES DEL LIBRO: {lugares}\n\nLO QUE PASA:\n{escena}",
        [f"sí, puede pasar en {lugar}", "no: pasa en otro de los lugares"],
        modelo,
        SITUA,
    )
    return ollama.pesar(vueltas, 1)[0]


def esta_en(sitio, lugar, libro, modelo):
    """Probabilidad de que un sitio, tal como se nombra («la oficina de la cooperativa»), esté en un lugar del libro. Sin el libro delante no
    sabía que Variedades es el cine, y le valía cualquiera."""
    pregunta = f"¿{sitio[:1].upper()}{sitio[1:]} está en {lugar}?"
    return ollama.pesar(
        ollama.sondear(pregunta, f"EL LIBRO:\n{libro}", ["sí", "no: está en otro sitio"], modelo, SITUA), 1
    )[0]


def habla_de(dicho, quien, parrafo, modelo):
    """Probabilidad de que «mi tío», en boca de alguien, sea un personaje del libro, y no el suyo."""
    pregunta = f"¿Quién es ahí «{dicho.lower()}»?"
    opciones = [f"{quien}, el del libro", "otra persona: un pariente de quien habla, que no sale en el libro"]
    return ollama.pesar(ollama.sondear(pregunta, f"LO QUE SE DICE:\n{parrafo}", opciones, modelo, SITUA), 1)[0]


def cada_uno_con_lo_suyo(escena, donde, modelo):
    """Probabilidad de que en una escena nadie enseñe, dé o use lo que tiene otro. `donde`: quién lleva cada cosa al empezar."""
    vueltas = ollama.sondear(
        "¿Puede pasar esta escena con los objetos donde están?",
        f"AL EMPEZAR LA ESCENA:\n{donde}\n\nLA ESCENA:\n{escena}",
        ["sí: cada uno enseña, da o usa lo que tiene", "no: alguien enseña, da o usa algo que tiene otro"],
        modelo,
        LLEVA_LA_CUENTA,
    )
    return ollama.pesar(vueltas, 1)[0]


def sabe_lo_que_no_vio(quien, escena, sin_estar, modelo):
    """Probabilidad de que alguien cuente en una escena con algo que pasó sin estar él delante. `sin_estar`: esas otras escenas."""
    si, no = "sí, sabe algo que no ha podido saber", "no, no usa nada de aquello, o se lo cuentan aquí"
    pregunta = f"¿{quien} dice, escribe o usa en esta escena algo de lo que pasó sin estar delante, y no se cuenta cómo lo sabe?"
    fuera = "\n".join(f"- {una}" for una in sin_estar)
    texto = f"LO QUE HA PASADO SIN QUE {quien.upper()} ESTUVIERA DELANTE:\n{fuera}\n\nLA ESCENA DE AHORA:\n{escena}"
    return ollama.pesar(ollama.sondear(pregunta, texto, [si, no], modelo, SIGUE_EL_HILO, giros=1), 1)[0]


def ya_habia_muerto(quien, es, idea, modelo):
    """Probabilidad de que alguien esté muerto cuando empieza un libro."""
    si, no = "no: ya había muerto", "sí, o la idea no dice que haya muerto"
    pregunta = f"Cuando empieza el libro, ¿vive {quien}, {es}?"
    return ollama.pesar(ollama.sondear(pregunta, f"IDEA:\n{idea}", [si, no], modelo, REPARTE, giros=1), 1)[0]


def ya_lo_sabia(quien, que, idea, modelo):
    """Probabilidad de que alguien sepa algo desde antes de que empiece el libro, y no se entere en él."""
    si, no = "sí, ya lo sabe y se lo calla", "no: se entera durante el libro"
    pregunta = f"Cuando empieza el libro, ¿{quien} ya sabe esto?: {que}"
    return ollama.pesar(ollama.sondear(pregunta, f"IDEA:\n{idea}", [si, no], modelo, REPARTE, giros=1), 1)[0]


def acaba_como_se_decidio(escena, decidido, modelo):
    """Probabilidad de que la última escena no haga lo contrario de lo que se había decidido."""
    si, no = "lo cumple, o no dice nada en contra", "hace lo contrario"
    pregunta = "¿Qué hace la última escena con lo que se había decidido?"
    texto = f"LO QUE SE HABÍA DECIDIDO:\n{decidido}\n\nLA ÚLTIMA ESCENA:\n{escena}"
    return ollama.pesar(ollama.sondear(pregunta, texto, [si, no], modelo, CIERRA, giros=1), 1)[0]


def ya_era_adulto(quien, ano, idea, modelo):
    """Probabilidad de que, según la idea del autor, alguien fuera ya mayor en ese año. Si se le dice «tenía 11 años», no ve que
    choque: hay que preguntárselo así."""
    vueltas = ollama.sondear(
        f"En {ano}, ¿qué era {quien}?",
        f"IDEA DEL AUTOR:\n{idea}",
        [
            "ya era una persona adulta: la idea cuenta que entonces trabajaba, mandaba o estaba casado",
            "era un niño, o no había nacido, o la idea no lo dice",
        ],
        modelo,
        CALCULA_EDADES,
    )
    return ollama.pesar(vueltas, 1)[0]


def le_pasa(quien, que, ano, modelo):
    """Probabilidad de que en algo de antes de que alguien naciera ya esté esa persona, o algo suyo. La casa que compró su abuela, no."""
    si, no = "sí: pasa algo que solo puede pasarle a alguien que ya ha nacido", "no: puede pasar antes de que nazca"
    pregunta = f"En {ano}: «{que}». {quien} nació años después. ¿Le pasa o lo hace {quien}, o algo es ya suyo?"
    return ollama.pesar(ollama.sondear(pregunta, "", [si, no], modelo, BUSCA_FECHAS), 1)[0]


def era_un_muchacho(quien, ano, idea, modelo):
    """Probabilidad de que, según la idea del autor, alguien fuera todavía un niño o un muchacho en ese año."""
    vueltas = ollama.sondear(
        f"En {ano}, ¿qué era {quien}?",
        f"IDEA DEL AUTOR:\n{idea}",
        ["un niño o un muchacho: lo cuenta la idea", "una persona adulta, o la idea no lo dice"],
        modelo,
        CALCULA_EDADES,
    )
    return ollama.pesar(vueltas, 1)[0]


def es_verdad(frase, modelo, de_que_va=None, entero=None):
    """Probabilidad de que lo que afirma una frase, o lo que manda un paso, sea correcto, según lo que sabe el modelo. No es una
    comprobación: solo sirve para desconfiar. `de_que_va`: el título. `entero`: el texto en el que está; suelta, «este
    fenómeno ocurre en dos puntos a la vez» le parece falso, y de «abre la válvula» no sabe si toca ahora."""
    vueltas = ollama.sondear(
        "¿Es correcto lo que dice la frase?",
        f"{_en_su_sitio(de_que_va, entero)}FRASE:\n{frase}",
        ["sí, es correcto", "no, tiene un error o es falso"],
        modelo,
        VERIFICA,
    )
    return ollama.pesar(vueltas, 1)[0]


def que_falla(frase, modelo, de_que_va=None, entero=None):
    """Qué dice mal una frase que parece falsa, y cómo es en realidad; "" si, al tener que explicarlo, ve que está bien. Tarda más
    que `es_verdad`: es para las pocas de las que ya se desconfía."""
    marcada = f"{_en_su_sitio(de_que_va, entero)}FRASE MARCADA:\n{frase}"
    dicho = ollama.pedir_o({"que_falla": "", "esta_mal": False}, EXPLICA_EL_ERROR, marcada, ERROR, modelo)
    falla = dicho["que_falla"].strip(" .")
    return f"{falla}." if dicho["esta_mal"] and falla.lower() not in ("", "nada") else ""


def _en_su_sitio(de_que_va, entero):
    titulo = f"TÍTULO:\n{de_que_va}\n\n" if de_que_va else ""
    return titulo + (f"TEXTO ENTERO:\n{entero}\n\n" if entero else "")


def tiene_sentido(frase, modelo):
    """¿Se entiende una frase suelta? En la duda, no."""
    si, no = "sí, puede pasar", "no, eso no puede pasar o no se entiende"
    pregunta = "¿Puede pasar lo que cuenta, tal como está dicho?"
    vueltas = ollama.sondear(pregunta, f"FRASE:\n{frase}", [si, no], modelo, CORRIGE)
    return ollama.pesar(vueltas, 1)[0] > 0.5


def encaja(verso, modelo):
    """¿Pegan entre sí las palabras de un verso? Casi nunca protesta de uno bueno; de los malos caza la mitad."""
    pregunta = "¿Encajan bien todas sus palabras, también la última?"
    return _dice_que_si(pregunta, verso, "sí, encajan", "no, alguna no encaja", modelo, ENCAJA)


def esta_bien_dicho(verso, modelo):
    """Lo mismo, más exigente: tira también versos buenos. Es para elegir entre muchos, no para avisar al autor. El verso
    va suelto: con los demás delante, todo le parece bien."""
    pregunta = "¿La diría así alguien que habla bien español?"
    return encaja(verso, modelo) and _dice_que_si(
        pregunta, verso, "sí, es español correcto", "no, tiene un error", modelo, HABLA
    )


def _dice_que_si(pregunta, verso, si, no, modelo, instrucciones):
    return ollama.pesar(ollama.sondear(pregunta, f"VERSO: {verso}", [si, no], modelo, instrucciones), 1)[0] > 0.5


def _probabilidad(pregunta, texto, si, no, modelo, instrucciones):
    """La del sí. Se mide rotando las opciones, y no con la primera respuesta: así un modelo pequeño se equivoca
    bastante menos."""
    vueltas = ollama.sondear(pregunta, f"ESCENA:\n{texto}", [si, no], modelo, instrucciones)
    return ollama.pesar(vueltas, 1)[0]

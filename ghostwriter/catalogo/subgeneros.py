"""Los subgéneros: qué cambia en cada uno respecto al género del que cuelga.

Cada uno trae solo lo suyo, casi siempre una regla para planear y otra para escribir; lo demás lo hereda. Para añadir
uno, basta con ponerlo aquí: ni la app ni el escritor necesitan saber que existe. Qué es cada pieza está en `piezas.py`.
"""

from __future__ import annotations

from ghostwriter.catalogo.piezas import ARGUMENTAR, CRITICAR, ESCRIBIR, PLANEAR, Clase, Entre, Regla


def _al_planear(clave, dice, **mas):
    return Regla(f"plan-{clave}", dice, (PLANEAR,), **mas)


def _al_escribir(clave, dice, **mas):
    return Regla(clave, dice, (ESCRIBIR,), **mas)


DE_NOVELA = (
    Clase(
        "romantica",
        "Romántica",
        "novela",
        "Lo que importa es una relación, y si acabará bien.",
        es="una novela romántica",
        reglas=(
            _al_planear(
                "romantica",
                "El centro es una relación entre dos personajes: qué los acerca, qué los separa y qué tiene que cambiar en "
                "cada uno para que acabe bien o mal.",
            ),
            _al_escribir("atraccion", "La atracción se nota en lo que hacen, en lo que callan y en lo que miran."),
        ),
    ),
    Clase(
        "misterio",
        "Misterio",
        "novela",
        "Una pregunta desde el principio, pistas a la vista y una respuesta al final.",
        es="una novela de misterio",
        se_dice=("novela negra", "novela policíaca"),
        reglas=(
            _al_planear(
                "misterio",
                "Una pregunta recorre el libro: se plantea en la primera escena y se responde en la última. En medio salen "
                "las pistas para adivinarla, y al menos una que despista.",
                obliga=True,
            ),
            _al_escribir("pistas", "Deja ver las pistas entre otras cosas, sin señalarlas ni decir que lo son."),
        ),
    ),
    Clase(
        "terror",
        "Terror",
        "novela",
        "Una amenaza que crece y que no se acaba de ver.",
        es="una novela de terror",
        reglas=(
            _al_planear(
                "terror",
                "La amenaza crece de escena en escena: primero algo que no encaja, después algo que no se puede explicar, y "
                "al final no hay una salida fácil.",
            ),
            _al_escribir(
                "amenaza", "La amenaza se intuye por lo que cambia alrededor: no la enseñes entera ni la expliques."
            ),
        ),
    ),
    Clase(
        "suspense",
        "Suspense",
        "novela",
        "El lector sabe el peligro antes que los personajes.",
        es="una novela de suspense",
        reglas=(
            _al_planear(
                "suspense",
                "El lector sabe pronto qué peligro hay y los personajes no. Hay un plazo, y en cada escena queda menos.",
            ),
            _al_escribir("en-vilo", "Salvo en la última, acaba la escena con algo todavía por resolver."),
        ),
    ),
    Clase(
        "fantastica",
        "Fantástica",
        "novela",
        "Pasa algo imposible, con sus propias reglas.",
        es="una novela fantástica",
        reglas=(
            _al_planear(
                "fantastica",
                "Lo imposible tiene una regla y un precio, dichos en el plan, y nadie se los salta para salir de un apuro.",
            ),
            _al_escribir(
                "maravilla", "Lo imposible se cuenta con la misma naturalidad y el mismo detalle que lo demás."
            ),
        ),
    ),
    Clase(
        "ciencia-ficcion",
        "Ciencia ficción",
        "novela",
        "Un avance que aún no existe y lo que le hace a la gente.",
        es="una novela de ciencia ficción",
        reglas=(
            _al_planear(
                "ciencia-ficcion",
                "Todo sale de una sola idea técnica o científica que todavía no existe, y el conflicto es lo que esa idea le "
                "hace a la gente.",
            ),
            _al_escribir("tecnica", "La técnica se ve cuando alguien la usa: nadie explica cómo funciona."),
        ),
    ),
    Clase(
        "historica",
        "Histórica",
        "novela",
        "Pasa en otra época, y nada desentona.",
        es="una novela histórica",
        reglas=(
            _al_planear(
                "historica", "Pasa en un sitio y un año concretos del pasado, y las fechas del plan son de entonces."
            ),
            Regla(
                "de-su-epoca",
                "Nada que no existiera entonces: ni objetos, ni palabras, ni costumbres.",
                (ESCRIBIR, CRITICAR),
                falta=("anacronismo", "un objeto, una palabra o una costumbre que no existían cuando pasa la escena."),
            ),
        ),
    ),
)
DE_RELATO = (
    Clase(
        "microrrelato",
        "Microrrelato",
        "relato",
        "Menos de 300 palabras y un solo golpe.",
        es="un microrrelato",
        fija={"partes": Entre(1, 1), "palabras": Entre(20, 300)},
        valores={"palabras": 150},
        reglas=(
            _al_escribir(
                "un-golpe",
                "Cuenta solo el instante en el que algo cambia. Lo de antes y lo de después lo completa el lector.",
            ),
        ),
    ),
    Clase(
        "fabula",
        "Fábula",
        "relato",
        "Animales que hablan, y una moraleja.",
        es="una fábula",
        fija={"partes": Entre(1, 1)},
        valores={"palabras": 300},
        reglas=(
            _al_planear(
                "fabula",
                "Los personajes son animales que hablan, con nombre de animal (Zorro, Cigarra) y un solo rasgo cada uno. Lo "
                "que les pasa por ese rasgo es lo que enseña la fábula.",
                obliga=True,
            ),
            Regla(
                "moraleja",
                "Acaba con la moraleja: una frase sola, en el último párrafo, que diga lo que enseña la fábula.",
                (ESCRIBIR,),  # el crítico no la mira: la ve el programa, y él decía que faltaba también cuando estaba
                obliga=True,
                anula=("sin-moraleja",),
                se_ve="una frase aparte al final",
            ),
        ),
    ),
    Clase(
        "leyenda",
        "Leyenda",
        "relato",
        "De dónde viene algo que existe en un sitio.",
        es="una leyenda",
        reglas=(
            _al_planear(
                "leyenda",
                "Explica de dónde viene algo que aún se puede ver en ese lugar: una fuente, un nombre, una costumbre.",
            ),
            _al_escribir(
                "dicen-que", "Cuéntala como algo que se oye en ese lugar y nadie ha comprobado: «dicen que…»."
            ),
        ),
    ),
)
DE_ENSAYO = (
    Clase(
        "argumentativo",
        "Argumentativo",
        "ensayo",
        "Convence, y contesta a quien no está de acuerdo.",
        es="un ensayo argumentativo",
        reglas=(
            _al_planear(
                "argumentativo", "Una sección dice la mejor objeción que se le puede hacer a la tesis y la contesta."
            ),
            _al_escribir("objeciones", "Si alguien podría responder que no, dilo y contéstale: no lo escondas."),
        ),
    ),
    Clase(
        "expositivo",
        "Expositivo",
        "ensayo",
        "Explica algo sin tomar partido.",
        es="un texto expositivo",
        reglas=(
            _al_planear(
                "expositivo", "La tesis resume lo que se explica, no una opinión, y ninguna idea recomienda nada."
            ),
            Regla(
                "sin-tomar-partido",
                "Explica qué es, cómo funciona y qué se sabe, sin tomar partido: ninguna frase dice qué habría que hacer.",
                (ESCRIBIR, CRITICAR),
                falta=("toma partido", "una frase que opina o recomienda, en vez de explicar."),
            ),
        ),
    ),
    Clase(
        "comparativo",
        "Comparativo",
        "ensayo",
        "Dos o más cosas, medidas por lo mismo.",
        es="un ensayo comparativo",
        reglas=(
            _al_planear(
                "comparativo",
                "Cada sección es un criterio (el precio, el plazo…), y en todas salen todas las cosas que se comparan.",
            ),
            _al_escribir("con-lo-mismo", "En cada párrafo, di en qué se parecen y en qué no: no hables de una sola."),
        ),
    ),
    Clase(
        "critico",
        "Crítico",
        "ensayo",
        "Juzga una obra o una idea con criterios a la vista.",
        es="un ensayo crítico",
        reglas=(
            _al_planear("critico", "Cada sección juzga un aspecto de la obra o de la idea, y dice con qué criterio."),
            _al_escribir(
                "con-criterio", "Ni elogios ni reproches sueltos: cada juicio lleva su criterio y un ejemplo."
            ),
        ),
    ),
    Clase(
        "filosofico",
        "Filosófico",
        "ensayo",
        "Parte de una pregunta y piensa hasta una respuesta.",
        es="un ensayo filosófico",
        reglas=(
            _al_planear(
                "filosofico",
                "La primera sección plantea una pregunta; las demás aclaran sus palabras y prueban respuestas; la última se "
                "queda con una.",
            ),
            _al_escribir("con-un-caso", "Di qué significa cada palabra importante y pruébala con un caso concreto."),
        ),
    ),
)
DE_TESIS = (
    Clase(
        "fin-de-carrera",
        "Trabajo de fin de grado o de máster",
        "tesis",
        "Más corto que una tesis, y con una pregunta más pequeña.",
        es="un TFG",
        se_dice=("TFM", "trabajo de fin de grado", "trabajo de fin de máster", "trabajo de fin de carrera"),
        valores={"partes": 6},
        reglas=(
            _al_planear(
                "fin-de-carrera",
                "La pregunta es pequeña: se puede contestar entera con estos documentos y no pide otros.",
            ),
        ),
    ),
    Clase(
        "revision",
        "Revisión bibliográfica",
        "tesis",
        "Qué se sabe de un tema: en qué coinciden tus documentos y en qué no.",
        es="una revisión bibliográfica",
        reglas=(
            _al_planear(
                "revision", "Cada capítulo es una cuestión y reúne lo que dicen de ella varios documentos, no uno solo."
            ),
            _al_escribir(
                "quien-dice-que",
                "Di quién dice cada cosa, en qué coinciden los documentos y en qué no se ponen de acuerdo.",
                anula=("opinion-es-opinion",),  # aquí las opiniones son de los documentos
            ),
        ),
    ),
)
DE_POEMA = (  # la forma es otra cosa: una elegía puede ser un soneto
    Clase(
        "oda",
        "Oda",
        "poema",
        "Celebra algo, por pequeño que sea.",
        es="una oda",
        reglas=(
            _al_planear(
                "oda", "Cada poema celebra una cosa concreta: qué tiene, para qué sirve, qué pasaría sin ella."
            ),
            _al_escribir("celebra", "Háblale de tú a lo que celebras, y que se vea por qué lo merece."),
        ),
    ),
    Clase(
        "elegia",
        "Elegía",
        "poema",
        "Para alguien o algo que ya no está.",
        es="una elegía",
        reglas=(
            _al_planear(
                "elegia", "Cada poema mira algo que ha dejado quien ya no está: una cosa suya, un sitio, una costumbre."
            ),
            _al_escribir("lo-que-queda", "Quien falta se nota en lo que ha dejado, en un gesto o en un sitio vacío."),
        ),
    ),
)
DE_CANCION = (
    Clase(
        "corrido",
        "Corrido",
        "cancion",
        "Cuenta un suceso, con su día, su lugar y sus nombres. No lleva estribillo.",
        es="un corrido",
        parte=("corrido", "corridos"),
        masculino=True,
        valores={"versos": 24},
        reglas=(
            _al_planear(
                "corrido", "Es un suceso contado en orden: cuándo, dónde y a quién le pasó, qué hizo y cómo acabó."
            ),
            _al_escribir(
                "como-testigo",
                "Lo cuenta un testigo: la primera estrofa dice el día, el lugar y el nombre; las demás, lo que pasó, en orden; "
                "la última se despide.",
                anula=("el-estribillo", "cada-estrofa-avanza"),
            ),
            _al_escribir(
                "como-paso",
                "Los hechos son los del encargo: quien se salva, se salva; quien muere, muere; y no se añade a nadie más.",
            ),
        ),
    ),
    Clase(
        "nana",
        "Nana",
        "cancion",
        "Para dormir a un niño: versos cortos y palabras que se repiten.",
        es="una nana",
        se_dice=("canción de cuna",),
        parte=("nana", "nanas"),
        valores={"versos": 12},
        reglas=(
            _al_escribir(
                "arrulla",
                "Le habla al niño para que se duerma: repite palabras, todo va más despacio cada vez y nada da miedo.",
            ),
        ),
    ),
    Clase(
        "himno",
        "Himno",
        "cancion",
        "Para cantarlo muchos a la vez: un equipo, un colegio, un pueblo.",
        es="un himno",
        parte=("himno", "himnos"),
        masculino=True,
        reglas=(
            _al_escribir(
                "nosotros",
                "Habla de «nosotros»: de dónde somos, qué hacemos juntos y qué no vamos a dejar de hacer. El estribillo se "
                "puede gritar.",
            ),
        ),
    ),
)
DE_CARTA = (
    Clase(
        "reclamacion",
        "Reclamación",
        "carta",
        "Algo ha salido mal y pides que lo arreglen.",
        es="una reclamación",
        se_dice=("carta de reclamación", "queja"),
        reglas=(
            _al_escribir(
                "lo-que-paso-en-orden",
                "Cuenta lo que pasó en orden, con sus fechas, y di exactamente qué pides y, si lo ha dicho el autor, para cuándo. Firme "
                "y sin insultos: nada de amenazar con algo que el autor no ha dicho.",
            ),
        ),
    ),
    Clase(
        "solicitud",
        "Solicitud",
        "carta",
        "Pides algo a quien puede dártelo: una ayuda, un permiso, un trabajo.",
        es="una carta de solicitud",
        se_dice=("solicitud",),
        reglas=(
            _al_escribir(
                "por-que-a-mi",
                "Di qué pides en la primera frase y después por qué te corresponde o por qué eres quien buscan, con hechos y sin "
                "adornos.",
            ),
        ),
    ),
    Clase(
        "correo",
        "Correo",
        "carta",
        "Breve, con su asunto.",
        es="un correo",
        se_dice=("email", "correo electrónico"),
        parte=("correo", "correos"),
        masculino=True,
        valores={"palabras": 120, "registro": "correcto y cercano"},
        reglas=(
            _al_escribir(
                "asunto",
                "La primera línea es «Asunto: » y de qué va, en menos de diez palabras. En la siguiente, el saludo.",
                molde="La primera línea, «Asunto: » y de qué va. Debajo, el saludo. Al final, la despedida en su línea y, debajo, "
                "el nombre de quien firma; si no está en los datos, [tu nombre].",
            ),
        ),
    ),
    Clase(
        "personal",
        "Carta personal",
        "carta",
        "A alguien que conoces.",
        es="una carta personal",
        valores={"registro": "cercano, de tú"},
        reglas=(
            _al_escribir(
                "a-esa-persona",
                "Es para una persona, y solo para ella: cuéntale algo concreto que habéis vivido o que te ha pasado, con tus "
                "palabras de siempre.",
                anula=("lo-primero-a-que-viene", "sigue", "algo-nuevo", "sin-moraleja"),
                molde="Habla quien la firma: los datos los cuenta esa persona, no quien la recibe. La primera línea es el "
                "saludo, como se saluda a alguien a quien quieres. Al final, una despedida cariñosa en su línea y, debajo, el "
                "nombre de quien firma; si no está en los datos, [tu nombre].",
            ),
        ),
    ),
)
DE_MANUAL = (
    Clase(
        "receta",
        "Receta",
        "manual",
        "Un plato de cocina: ingredientes y pasos.",
        es="una receta",
        parte=("receta", "recetas"),
        fija={"partes": Entre(1, 1)},
        reglas=(
            _al_escribir(
                "ingredientes",
                "Primero los ingredientes, cada uno en su línea, con un guion delante y su cantidad. Después los pasos.",
                obliga=True,
                anula=("sigue", "algo-nuevo"),  # es una sola parte
                molde="Así, cada cosa en su línea:\nIngredientes:\n- 200 g de harina\n- …\n\nPreparación:\n1. El primer paso.\n"
                "2. El segundo paso.",
                se_ve="una lista y unos pasos",
            ),
        ),
    ),
)
DE_ARTICULO = (
    Clase(
        "opinion",
        "Artículo de opinión",
        "articulo",
        "Una columna: dices lo que piensas y por qué.",
        usa=(ARGUMENTAR,),
        es="un artículo de opinión",
        se_dice=("columna de opinión",),
        valores={"voz": "en primera persona"},
        reglas=(
            _al_planear(
                "opinion",
                "Una sola opinión recorre el artículo: se dice pronto, se defiende y se contesta a quien no la comparte.",
            ),
            _al_escribir(
                "moja", "Di lo que piensas sin rodeos: nada de «hay quien opina» ni de darle la razón a todos."
            ),
        ),
    ),
    Clase(
        "divulgativo",
        "Artículo divulgativo",
        "articulo",
        "Explica algo difícil a quien no sabe del tema.",
        es="un artículo divulgativo",
        reglas=(
            _al_planear(
                "divulgativo", "Va de lo que el lector ya conoce a lo que no: cada parte se entiende con la anterior."
            ),
            _al_escribir(
                "palabra-tecnica",
                "Cada palabra técnica se explica la primera vez, con un ejemplo de la vida de todos los días.",
            ),
        ),
    ),
)
DE_NOTICIA = (
    Clase(
        "cronica",
        "Crónica",
        "noticia",
        "Lo que pasó, en orden y con los detalles de quien estuvo allí.",
        es="una crónica",
        valores={"palabras": 400},
        reglas=(
            _al_escribir(
                "como-si-estuvieras",
                "Cuéntalo en el orden en que pasó, con lo que se vio y se oyó. Si el autor no ha dado un detalle, no lo pongas.",
                anula=("de-mas-a-menos", "sigue", "algo-nuevo"),
            ),
        ),
    ),
    Clase(
        "comunicado",
        "Nota de prensa",
        "noticia",
        "La escribe quien da la noticia (tu empresa, tu asociación) para que la publiquen los periodistas.",
        es="una nota de prensa",
        se_dice=("comunicado",),
        parte=("nota", "notas"),
        reglas=(
            _al_escribir(
                "a-quien-llamar",
                "Acaba con una línea de contacto: «Contacto: » y a quién llamar o escribir para saber más.",
                obliga=True,
                molde="La última línea, aparte: «Contacto: » y el nombre, el teléfono o el correo. Lo que no esté en los "
                "datos, entre corchetes: [teléfono].",
                se_ve="una línea de contacto",
            ),
        ),
    ),
)
DE_DISCURSO = (
    Clase(
        "brindis",
        "Brindis",
        "discurso",
        "Un minuto, una historia y una copa en alto.",
        es="un brindis",
        parte=("brindis", "brindis"),
        masculino=True,
        valores={"palabras": 130},
        reglas=(
            _al_escribir(
                "la-copa",
                "Cuenta una sola cosa que os haya pasado y acaba brindando: la última frase dice por qué o por quién.",
                obliga=True,
                molde="La primera línea es el saludo. Después, lo que os pasó, contado en un párrafo. La última frase, aparte, es "
                "el brindis: empieza por «Brindo por» o «Por».",
                se_ve="un brindis al final",
            ),
        ),
    ),
    Clase(
        "homenaje",
        "Homenaje o despedida",
        "discurso",
        "Palabras para alguien que se jubila, que cumple años o que ya no está.",
        es="un discurso de homenaje",
        se_dice=("homenaje",),
        reglas=(
            _al_escribir(
                "se-ve-como-es",
                "Que se vea cómo es esa persona por dos o tres cosas de las que cuenta el autor. Lo que él no cuenta, ni lo hizo ni "
                "lo dijo. Ningún elogio que valga para cualquiera.",
            ),
        ),
    ),
    Clase(
        "agradecimiento",
        "Agradecimiento",
        "discurso",
        "Recoges un premio o cierras algo, y das las gracias.",
        es="un discurso de agradecimiento",
        valores={"palabras": 200},
        reglas=(
            _al_escribir(
                "gracias-por-que",
                "A cada persona se le dan las gracias por su nombre y por algo concreto que ha hecho, nunca en una lista de "
                "nombres.",
            ),
        ),
    ),
)
DE_ANUNCIO = (
    Clase(
        "redes",
        "Publicación para redes",
        "anuncio",
        "Muy corta: se lee en diez segundos.",
        es="una publicación para redes sociales",
        se_dice=("tuit", "post de Instagram", "post de Facebook", "post de LinkedIn", "publicación de Instagram"),
        parte=("publicación", "publicaciones"),
        fija={"palabras": Entre(5, 70)},
        valores={"palabras": 45},
        reglas=(
            _al_escribir(
                "la-primera-linea-sola", "La primera línea se entiende sola: es lo único que se ve antes de «ver más»."
            ),
        ),
    ),
    Clase(
        "web",
        "Página web",
        "anuncio",
        "La portada de tu web o la página de un servicio.",
        es="un texto para una página web",
        se_dice=("página web",),
        parte=("página", "páginas"),
        valores={"palabras": 150},
        reglas=(
            _al_escribir(
                "que-haces-y-para-quien",
                "La primera línea dice qué haces y para quién. Debajo, tres motivos para elegirte, sacados de los datos, cada "
                "uno en su línea y con un guion delante.",
            ),
        ),
    ),
    Clase(
        "empleo",
        "Oferta de empleo",
        "anuncio",
        "Buscas a alguien para un puesto.",
        es="una oferta de empleo",
        se_dice=("oferta de trabajo",),
        parte=("oferta", "ofertas"),
        valores={"palabras": 180},
        reglas=(
            _al_escribir(
                "que-se-hace-y-que-se-cobra",
                "Di por este orden el puesto y dónde es, qué se hace en un día normal, qué hace falta saber, qué se ofrece y "
                "cómo apuntarse. El sueldo y el horario, siempre: si no están en los datos, [sueldo] y [horario]. De la edad, "
                "el sexo y el aspecto no se habla.",
            ),
        ),
    ),
)
DE_GUION = (
    Clase(
        "corto",
        "Cortometraje",
        "guion",
        "Una sola situación, en pocos sitios, que da un giro al final.",
        es="un cortometraje",
        se_dice=("corto", "guion de un corto"),
        valores={"partes": 4},
        reglas=(
            _al_planear(
                "corto",
                "Una sola situación, que ya ha empezado cuando se abre la primera escena, con dos o tres personajes y uno o dos "
                "sitios. La última escena cambia lo que se creía.",
                anula=("pocos-y-bien",),
            ),
        ),
    ),
    Clase(
        "serie",
        "Episodio de serie",
        "guion",
        "Una historia que se cierra y otra que sigue en el siguiente.",
        es="un episodio de serie",
        se_dice=("capítulo de serie", "capítulo de una serie", "serie"),
        reglas=(
            _al_planear(
                "serie",
                "En el episodio pasa algo que empieza y acaba en él. Debajo hay otra historia más larga, que da un paso y se queda "
                "abierta en la última escena.",
            ),
        ),
    ),
    Clase(
        "teatro",
        "Obra de teatro",
        "guion",
        "Para representarla en un escenario, con el público delante.",
        es="una obra de teatro",
        se_dice=("obra", "teatro", "comedia", "monólogo"),
        reglas=(
            _al_planear(
                "teatro",
                "Todo pasa en uno o dos sitios que se puedan montar en un escenario. Lo que ocurre fuera se sabe porque alguien "
                "lo cuenta, lo oye o llega de allí.",
            ),
            _al_escribir(
                "en-el-escenario",
                "Se representa en un escenario: ni primeros planos ni cambios de sitio. La historia avanza con lo que se dicen; la "
                "acción, solo entradas, salidas y lo que hacen con las manos.",
            ),
        ),
    ),
)
DE_BIOGRAFIA = (
    Clase(
        "memorias",
        "Memorias",
        "biografia",
        "Tu propia vida, contada por ti.",
        es="unas memorias",
        se_dice=("autobiografía", "memorias"),
        valores={"voz": "en primera persona y en pasado: habla quien lo vivió"},
        reglas=(
            _al_escribir(
                "lo-que-recuerda",
                "Cuenta lo que el autor recuerda, con sus palabras y sus detalles. Lo que sintió, solo si él lo dice.",
            ),
        ),
    ),
    Clase(
        "semblanza",
        "Semblanza o perfil",
        "biografia",
        "Quién es alguien, en una página: para una web, un libro o un premio.",
        es="una semblanza",
        se_dice=("biografía corta", "biografía breve", "perfil", "bio"),
        parte=("semblanza", "semblanzas"),
        fija={"partes": Entre(1, 1)},
        valores={"voz": "en tercera persona", "palabras": 150},
        reglas=(
            _al_escribir(
                "quien-es-hoy",
                "La primera frase dice quién es y por qué se le conoce. Después, lo que lo explica, en orden: solo lo más "
                "importante.",
                anula=("sigue", "algo-nuevo"),
            ),
        ),
    ),
    Clase(
        "diario",
        "Diario",
        "biografia",
        "Lo que te pasa, día a día.",
        es="un diario",
        se_dice=("diario personal", "diario de viaje"),
        parte=("día", "días"),
        masculino=True,
        valores={"voz": "en primera persona, el mismo día en que pasó", "palabras": 150},
        reglas=(
            _al_planear(
                "un-dia",
                "Cada escena es un día, en orden, y su título es la fecha o el día que da el autor.",
                anula=("por-etapas",),
            ),
            _al_escribir(
                "sin-saber-que-pasara",
                "Se escribe esa noche: no sabe lo que pasará después. Habla para sí mismo, sin explicar lo que ya sabe.",
                anula=("sigue",),
            ),
        ),
    ),
)
DE_CONTRATO = (
    Clase(
        "alquiler",
        "De alquiler",
        "contrato",
        "De una casa, un local, un garaje o una habitación.",
        es="un contrato de alquiler",
        se_dice=("contrato del alquiler", "contrato de arrendamiento", "alquiler"),
        reglas=(
            _al_planear(
                "alquiler",
                "Quienes firman son el Arrendador, que alquila lo suyo, y el Arrendatario, que lo usa. Las cláusulas: qué se alquila "
                "y para qué, cuánto dura, la renta y cómo se paga, la fianza, quién paga los gastos y los suministros, quién arregla "
                "lo que se estropea y cómo se acaba antes de tiempo.",
            ),
        ),
    ),
    Clase(
        "servicios",
        "De servicios",
        "contrato",
        "Alguien hace un trabajo para otro: una web, una obra, unas clases.",
        es="un contrato de servicios",
        se_dice=("contrato de prestación de servicios",),
        reglas=(
            _al_planear(
                "servicios",
                "Quienes firman son el Profesional, que hace el trabajo, y el Cliente, que lo encarga. Las cláusulas: qué se va a "
                "hacer, cuándo se entrega, cuánto se paga y cuándo, qué entrega el cliente, cuántos cambios entran, de quién es el "
                "resultado y qué pasa si alguien no cumple.",
            ),
        ),
    ),
    Clase(
        "compraventa",
        "De compraventa",
        "contrato",
        "De algo que se vende: un coche, un mueble, un cuadro.",
        es="un contrato de compraventa",
        se_dice=("contrato de venta",),
        reglas=(
            _al_planear(
                "compraventa",
                "Quienes firman son el Vendedor y el Comprador. Las cláusulas: qué se vende y cómo está, el precio y cómo se paga, "
                "cuándo y dónde se entrega, qué deudas o cargas tiene y quién paga los gastos de la venta.",
            ),
        ),
    ),
    Clase(
        "prestamo",
        "De préstamo",
        "contrato",
        "Dinero que se presta y cómo se devuelve.",
        es="un contrato de préstamo",
        reglas=(
            _al_planear(
                "prestamo",
                "Quienes firman son el Prestamista, que deja el dinero, y el Prestatario, que lo devuelve. Las cláusulas: cuánto se "
                "presta y cuándo se entrega, si hay intereses, en cuántos pagos y qué días se devuelve, si se puede devolver antes "
                "y qué pasa si falta un pago.",
            ),
        ),
    ),
    Clase(
        "confidencialidad",
        "De confidencialidad",
        "contrato",
        "Para contar algo a alguien sin que lo cuente él.",
        es="un acuerdo de confidencialidad",
        se_dice=("acuerdo de confidencialidad", "nda", "contrato de confidencialidad"),
        reglas=(
            _al_planear(
                "confidencialidad",
                "Quienes firman son el Informante, que cuenta algo, y el Receptor, que lo recibe. Las cláusulas: qué es confidencial y "
                "qué no, para qué se puede usar, a quién se le puede contar, cuánto dura, qué se hace al final con los papeles y qué "
                "pasa si alguien lo cuenta.",
            ),
        ),
    ),
)
DE_VIDEO = (
    Clase(
        "podcast",
        "Pódcast",
        "video",
        "Solo se escucha: no hay nada que ver.",
        es="un guion de pódcast",
        se_dice=("pódcast", "guion para un pódcast", "guion de un pódcast", "episodio de pódcast", "guion de radio"),
        valores={
            "voz": "en primera persona, como quien te lo cuenta, y de tú a quien está escuchando",
            "palabras": 260,
        },
        reglas=(
            _al_escribir(
                "solo-se-escucha",
                "Quien escucha no ve nada: dilo todo con palabras. Escribe solo lo que se dice, sin indicar músicas ni quién habla.",
                anula=("se-ve-y-se-dice",),
            ),
        ),
    ),
)
SUBGENEROS = (
    *DE_NOVELA,
    *DE_RELATO,
    *DE_GUION,
    *DE_ENSAYO,
    *DE_TESIS,
    *DE_POEMA,
    *DE_CANCION,
    *DE_CARTA,
    *DE_MANUAL,
    *DE_ARTICULO,
    *DE_NOTICIA,
    *DE_DISCURSO,
    *DE_ANUNCIO,
    *DE_BIOGRAFIA,
    *DE_CONTRATO,
    *DE_VIDEO,
)

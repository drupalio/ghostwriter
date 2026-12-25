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
DE_CARTA = (
    Clase(
        "reclamacion",
        "Reclamación",
        "carta",
        "Algo ha salido mal y pides que lo arreglen.",
        es="una reclamación",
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
SUBGENEROS = (*DE_NOVELA, *DE_RELATO, *DE_ENSAYO, *DE_POEMA, *DE_CARTA, *DE_MANUAL, *DE_ARTICULO)

"""Lo que se le pide al modelo que escribe."""

from __future__ import annotations

import json

from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de
from ghostwriter.lenguaje.peticiones import ESCENAS_POR_CAPITULO
from ghostwriter.textos.hace_anos import con_su_ano

NOMBRES = lista(TXT)
DE_ANTES, FIJOS = 5, 12  # como mucho: lo que pasó antes del libro, y los detalles que no cambian
# Cada acción, con lo que necesita: si «quien» se puede dejar fuera, el modelo se lo deja y el plan no vale
ACCION = {
    "anyOf": [
        obj(accion=uno_de(["coge", "usa", "deja"]), quien=TXT, objeto=TXT),
        obj(accion=uno_de(["da"]), quien=TXT, objeto=TXT, a=TXT),
        obj(accion=uno_de(["muestra", "destruye"]), objeto=TXT),
    ]
}
ESCENA = obj(
    titulo=TXT,
    fecha=TXT,
    hora=TXT,
    lugar=TXT,
    presentes=NOMBRES,
    mientras=TXT,
    que_pasa=TXT,
    plantea=NOMBRES,
    responde=NOMBRES,
    revelaciones=lista(obj(quien=TXT, secreto=TXT, a=TXT)),
    descubrimientos=lista(obj(quien=TXT, secreto=TXT)),
    objetos=lista(ACCION),
    muertes=NOMBRES,
)
PLAN = obj(
    titulo=TXT,
    mundo=TXT,
    personajes=lista(obj(nombre=TXT, nace={"type": "integer"}, quien_es=TXT, deseo=TXT, miedo=TXT)),
    relaciones=lista(obj(de=TXT, es=TXT, de_quien=TXT)),
    lugares=lista(obj(nombre=TXT, dentro_de=TXT)),
    antes_del_libro=lista(obj(clave=TXT, que=TXT, fecha=TXT), DE_ANTES),
    secretos=lista(obj(clave=TXT, que=TXT, lo_saben_al_empezar=NOMBRES)),
    preguntas=lista(obj(clave=TXT, pregunta=TXT, respuesta=TXT)),
    objetos=lista(obj(clave=TXT, que_es=TXT, lo_tiene=TXT, esta_en=TXT)),
    no_cambia=lista(obj(de=TXT, que=TXT, es=TXT), FIJOS),
    capitulos=lista(obj(titulo=TXT, escenas=lista(ESCENA))),
)
EJEMPLO = {
    "titulo": "La última carta",
    "mundo": "un pueblo de la sierra de Albacete, en España, en 2024: se paga en euros y el tren para dos veces al día",
    "personajes": [
        {
            "nombre": "Elena",
            "nace": 1990,
            "quien_es": "traductora que vuelve al pueblo tras nueve años",
            "deseo": "saber quién le escribió",
            "miedo": "parecerse a su padre",
        },
        {
            "nombre": "Marcos",
            "nace": 1958,
            "quien_es": "padre de Elena, viudo, terco",
            "deseo": "que su hija no se vaya otra vez",
            "miedo": "quedarse solo",
        },
    ],
    "relaciones": [{"de": "Marcos", "es": "padre de", "de_quien": "Elena"}],
    "lugares": [
        {"nombre": "Pueblo", "dentro_de": ""},
        {"nombre": "Estación", "dentro_de": "Pueblo"},
        {"nombre": "Casa", "dentro_de": "Pueblo"},
    ],
    "antes_del_libro": [{"clave": "entierro", "que": "Entierran a Julia, la madre de Elena", "fecha": "2015-03-08"}],
    "secretos": [{"clave": "venta", "que": "Marcos ha vendido la casa", "lo_saben_al_empezar": ["Marcos"]}],
    "preguntas": [
        {
            "clave": "firma",
            "pregunta": "¿Quién escribió la carta sin firma?",
            "respuesta": "Marcos, que no se atrevía a llamar",
        }
    ],
    "objetos": [
        {"clave": "sobre", "que_es": "un sobre del notario a nombre de Elena", "lo_tiene": "", "esta_en": "Casa"}
    ],
    "no_cambia": [
        {"de": "Marcos", "que": "la mano izquierda", "es": "le faltan dos dedos, de la serrería"},
        {"de": "sobre", "que": "la fecha del matasellos", "es": "9 de octubre de 2024"},
    ],
    "capitulos": [
        {
            "titulo": "I. La vuelta",
            "escenas": [
                {
                    "titulo": "La estación",
                    "fecha": "2024-11-02",
                    "hora": "18:00",
                    "lugar": "Estación",
                    "presentes": ["Elena"],
                    "mientras": "El jefe de estación baja la persiana a mano, porque el motor se ha quemado",
                    "que_pasa": "Elena baja del último tren con la carta sin firma en el bolso. El jefe de estación reconoce "
                    "el papel: solo lo venden en el pueblo.",
                    "plantea": ["firma"],
                    "responde": [],
                    "revelaciones": [],
                    "descubrimientos": [],
                    "objetos": [],
                    "muertes": [],
                },
                {
                    "titulo": "La casa",
                    "fecha": "2024-11-02",
                    "hora": "19:00",
                    "lugar": "Casa",
                    "presentes": ["Elena", "Marcos"],
                    "mientras": "Marcos vacía el agua de los cubos: hay goteras en el pasillo",
                    "que_pasa": "Marcos abre antes de que llame. Elena coge el sobre del "
                    "notario y él confiesa la venta.",
                    "plantea": [],
                    "responde": ["firma"],
                    "revelaciones": [{"quien": "Marcos", "secreto": "venta", "a": "Elena"}],
                    "descubrimientos": [],
                    "objetos": [{"accion": "coge", "quien": "Elena", "objeto": "sobre"}],
                    "muertes": [],
                },
            ],
        }
    ],
}
QUIEN = "{quien}"  # quien escribe: «un novelista», «un cuentista»
# Las reglas de un plan, según de qué son: las de las fichas valen también para el armazón de un libro largo
DE_LAS_FICHAS = """- Lo que cuenta la idea del autor es así: complétala, no la cambies. Quien ha muerto sigue muerto, no juntes a dos
  personas en una, y que a cada uno le salgan los años para lo que hizo entonces.
- «mundo»: el país, la región y la época, y dos cosas en que se note: la moneda, los trenes, cómo se llama por teléfono. Todo pasa ahí.
- Nombres de UNA sola palabra: personajes por su nombre de pila (Clara, Tomás), lugares en una palabra (Taller,
  Plaza, Estación) y claves en minúsculas y en una palabra para secretos, preguntas y objetos (copia, reloj, llave).
  Usa siempre exactamente esos nombres y claves en las escenas.
- «quien_es»: todo lo que la idea cuenta de esa persona, no solo su oficio. «nace» es el año de nacimiento. Un padre o una
  madre tiene al menos 15 años más que su hijo. «es» en las relaciones: «padre de», «madre de», «hijo de», «hija de», «hermano de», «amiga de»…
- «dentro_de»: el lugar que lo contiene, o "" si ninguno; ese lugar también tiene que estar en la lista.
- «antes_del_libro»: lo que pasó antes de empezar y se va a nombrar más de una vez, con su fecha (AAAA-MM-DD). Solo lo que ya
  se sabe al empezar: lo que alguien oculta es un secreto, y va con los secretos.
- «respuesta», en las preguntas: lo que se acaba sabiendo o decidiendo, con nombres y sin rodeos; nunca «depende» ni «no se sabe». Que
  quepa con los secretos.
- «no_cambia»: detalles que saldrán en varias escenas y tienen que ser siempre iguales: cómo es alguien, qué pone en una carta,
  cuántos eran. «de»: el personaje, el lugar o el objeto. «es», con palabras concretas: «le faltan dos dedos», no «es peculiar».
"""
DE_LAS_ESCENAS = """- Escenas: fecha AAAA-MM-DD y hora HH:MM, en orden. Nadie está en dos sitios a la vez. Cada escena pasa en un lugar
  declarado y tiene sus presentes (solo personajes declarados). «que_pasa»: dos o tres frases con lo
  que alguien hace, averigua o pierde, y qué cambia con eso. Pensar o mirar el mar no llena una escena.
- Ninguna escena se parece a otra: cambian el lugar, quién está y lo que hacen. Alguna es a solas, otra con mucha gente, en otra
  algo sale mal o alguien miente. Dos personas que se sientan a hablar, como mucho una de cada tres. «mientras»: la tarea que
  tienen entre manos o lo que ocurre alrededor. No es la intriga, es propia de ese lugar y no se repite.
- Un secreto es algo que unos saben y otros no. Lo que se descubre por partes son varios, uno por parte: que hubo un robo es uno, y
  quién lo hizo, otro. En «lo_saben_al_empezar», quién lo sabe ya antes del libro. Nadie
  revela un secreto que no sabe: o lo sabe al empezar, o lo descubre, o se lo revelan en una escena anterior. Quien
  revela y aquel «a» quien se lo revela tienen que estar presentes en esa escena. Cada secreto sale a la luz en
  alguna escena (alguien lo descubre o lo revela), para que el lector lo sepa.
- Cada pregunta (una intriga para el lector) se plantea en una escena y se responde en otra posterior.
- Un objeto empieza con alguien («lo_tiene») o en un lugar («esta_en»); deja el otro campo en "". Para usarlo o darlo,
  antes hay que tenerlo; para usarlo, antes tiene que haber salido en el libro (alguien lo coge o lo muestra).
- Quien muere no vuelve a aparecer en escenas posteriores.
"""
PLANEA = f"""Eres {QUIEN} que planea {{clase}} antes de escribir, escena a escena. Devuelve el plan en JSON.
Un comprobador de continuidad revisará el plan entero; cumple estas reglas:
{DE_LAS_FICHAS}{DE_LAS_ESCENAS}{{reglas}}

Ejemplo de la forma (un libro de dos escenas):
{json.dumps(EJEMPLO, ensure_ascii=False)}"""
ESCRIBE = """Eres {quien} que escribe en español una escena de {clase}. Devuelve SOLO la prosa de la escena:
sin título, sin número de escena, sin notas, sin comentarios, sin separadores y sin Markdown.
{reglas}"""
# Si no se le dice, el modelo empieza todas las escenas por el olor de la habitación y las acaba con alguien que mira por la ventana.
# Van por turnos: siete y cinco, para que no vuelvan a juntarse las mismas en todo el libro
EMPIEZA = (
    "en mitad de una acción, sin describir antes el sitio",
    "con alguien que ya está hablando",
    "con una cosa del sitio que hoy no está como siempre",
    "contando en pasado, en dos o tres frases, qué ha hecho desde la escena anterior uno de los que están",
    "con algo que sale mal",
    "con un ruido o una voz de fuera",
    "con lo que alguien está a punto de hacer y no hace",
)
ACABA = (
    "con lo último que alguien dice",
    "con alguien que se va",
    "con una decisión, ya en marcha",
    "con una pregunta que nadie contesta",
    "con un detalle que hasta ahora nadie había visto",
)
# Sin esto, una de cada tres frases del narrador hablaba de dedos, ojos o mandíbulas. Entre las reglas se pierde: va al final del encargo
POCO_CUERPO = (
    "El cuerpo, casi nada: en toda la escena, como mucho dos frases con ojos, mirada, manos, dedos, voz, labios, mandíbula, hombros o "
    "respiración. Lo que siente alguien se nota en lo que hace con las cosas, en lo que contesta y en lo que calla."
)
# Sin esto, un libro de veinte escenas acababa con «el metal de la llave brilló bajo la luz de la lámpara»
CIERRA = "cerrando el libro: lo que se ha decidido se hace, se ve cómo queda cada uno, y la última frase es algo que se ve, no una lección"
DE_UN_RELATO = """- Todas las escenas van en un solo elemento de «capitulos»: un relato no tiene capítulos.
- «nace»: 0 si la edad no importa.
"""
MUCHAS = 8  # escenas: con más, el modelo pierde la cuenta
BASTAN = (
    "Bastan de 2 a 4 personajes, de 2 a 4 lugares, uno o dos secretos, una o dos preguntas y, como mucho, dos objetos."
)
CONSERVA = "lo que pasa, quién está, quién habla y lo que tiene que quedar contado"


def encargar(idea):
    """La idea del autor, contada al que planea."""
    capitulos, en_cada_uno = reparto(idea.escenas)
    varios = f"{capitulos} capítulo{'s' if capitulos > 1 else ''}"
    tendra = f"{varios} de {en_cada_uno} escenas cada uno" if en_cada_uno else f"{_escenas(idea.escenas)} en {varios}"
    return _contar(idea, "libro", tendra)


def reparto(escenas):
    """(capítulos, escenas en cada uno, o None si da igual): lo que más se acerca a las que se piden."""
    if escenas <= MUCHAS:
        return max(1, round(escenas / ESCENAS_POR_CAPITULO)), None
    posibles = [(round(escenas / n), n) for n in (ESCENAS_POR_CAPITULO, ESCENAS_POR_CAPITULO + 1)]
    return min(posibles, key=lambda dos: abs(dos[0] * dos[1] - escenas))


def encargar_un_relato(idea):
    return encargar_que_no_se_parte(idea, "relato")


def encargar_que_no_se_parte(idea, que):
    """Lo que no tiene capítulos."""
    return _contar(idea, que, _escenas(idea.escenas))


def _escenas(cuantas):
    return f"{cuantas} escena{'s' if cuantas != 1 else ''}"


def _contar(idea, que, tendra):
    bastan = f" {BASTAN}" if idea.escenas <= MUCHAS else ""
    titulo = f"El título del {que}: «{idea.titulo}».\n" if idea.titulo else ""
    pide = "".join(f"\n- {peticion}" for peticion in idea.peticiones)
    return (
        f"{titulo}La idea del {que}: {con_su_ano(idea.texto)}\n\nEl {que} tendrá {tendra}.{bastan}"
        + (f"\n\nEl autor pide, además:{pide}\n\n" if pide else " ")
        + "Escribe el plan."
    )

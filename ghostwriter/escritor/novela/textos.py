"""Lo que se le pide al modelo que escribe."""

from __future__ import annotations

import json

from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de

NOMBRES = lista(TXT)
ACCION = obj(quien=TXT, accion=uno_de(["coge", "usa", "da", "deja", "muestra", "destruye"]), objeto=TXT, a=TXT)
ESCENA = obj(
    titulo=TXT,
    fecha=TXT,
    hora=TXT,
    lugar=TXT,
    presentes=NOMBRES,
    que_pasa=TXT,
    plantea=NOMBRES,
    responde=NOMBRES,
    revelaciones=lista(obj(quien=TXT, secreto=TXT, a=TXT)),
    descubrimientos=lista(obj(quien=TXT, secreto=TXT)),
    objetos=lista({**ACCION, "required": ["accion", "objeto"]}),  # «se ve una llave»: ni quién ni a quién
    muertes=NOMBRES,
)
PLAN = obj(
    titulo=TXT,
    personajes=lista(obj(nombre=TXT, nace={"type": "integer"}, quien_es=TXT, deseo=TXT, miedo=TXT)),
    relaciones=lista(obj(de=TXT, es=TXT, de_quien=TXT)),
    lugares=lista(obj(nombre=TXT, dentro_de=TXT)),
    secretos=lista(obj(clave=TXT, que=TXT, lo_saben_al_empezar=NOMBRES)),
    preguntas=lista(obj(clave=TXT, pregunta=TXT)),
    objetos=lista(obj(clave=TXT, que_es=TXT, lo_tiene=TXT, esta_en=TXT)),
    capitulos=lista(obj(titulo=TXT, escenas=lista(ESCENA))),
)
EJEMPLO = {
    "titulo": "La última carta",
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
    "secretos": [{"clave": "venta", "que": "Marcos ha vendido la casa", "lo_saben_al_empezar": ["Marcos"]}],
    "preguntas": [{"clave": "firma", "pregunta": "¿Quién escribió la carta sin firma?"}],
    "objetos": [
        {"clave": "sobre", "que_es": "un sobre del notario a nombre de Elena", "lo_tiene": "", "esta_en": "Casa"}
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
                    "que_pasa": "Elena baja del último tren con la carta sin firma en el bolso.",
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
                    "que_pasa": "Marcos abre antes de que llame. Elena coge el sobre del "
                    "notario y él confiesa la venta.",
                    "plantea": [],
                    "responde": ["firma"],
                    "revelaciones": [{"quien": "Marcos", "secreto": "venta", "a": "Elena"}],
                    "descubrimientos": [],
                    "objetos": [{"quien": "Elena", "accion": "coge", "objeto": "sobre", "a": ""}],
                    "muertes": [],
                },
            ],
        }
    ],
}
PLANEA = f"""Eres un novelista que planea un libro para escribirlo después escena a escena. Devuelve el plan en JSON.
Un comprobador de continuidad revisará el plan entero; cumple estas reglas:
- Nombres de UNA sola palabra: personajes por su nombre de pila (Clara, Tomás), lugares en una palabra (Taller,
  Plaza, Estación) y claves en minúsculas y en una palabra para secretos, preguntas y objetos (copia, reloj, llave).
  Usa siempre exactamente esos nombres y claves en las escenas.
- «nace» es el año de nacimiento. Un padre o una madre tiene al menos 15 años más que su hijo. «es» en las
  relaciones: «padre de», «madre de», «hijo de», «hija de», «hermano de», «amiga de»…
- «dentro_de»: el lugar que lo contiene, o "" si ninguno; ese lugar también tiene que estar en la lista.
- Escenas: fecha AAAA-MM-DD y hora HH:MM, en orden. Nadie está en dos sitios a la vez. Cada escena pasa en un lugar
  declarado y tiene sus presentes (solo personajes declarados). «que_pasa»: dos o tres frases concretas.
- Un secreto es algo que unos saben y otros no. En «lo_saben_al_empezar», quién lo sabe ya antes del libro. Nadie
  revela un secreto que no sabe: o lo sabe al empezar, o lo descubre, o se lo revelan en una escena anterior. Quien
  revela y aquel «a» quien se lo revela tienen que estar presentes en esa escena. Cada secreto sale a la luz en
  alguna escena (alguien lo descubre o lo revela), para que el lector lo sepa.
- Cada pregunta (una intriga para el lector) se plantea en una escena y se responde en otra posterior.
- Un objeto empieza con alguien («lo_tiene») o en un lugar («esta_en»); deja el otro campo en "". Para usarlo o darlo,
  antes hay que tenerlo; para usarlo, antes tiene que haber salido en el libro (alguien lo coge o lo muestra).
  «a» solo para «da» (a quién); en las demás acciones, "".
- Quien muere no vuelve a aparecer en escenas posteriores.
- Pocos elementos y bien usados: de 2 a 4 personajes, de 2 a 4 lugares, uno o dos secretos, una o dos preguntas, como
  mucho dos objetos.

Ejemplo de la forma (un libro de dos escenas):
{json.dumps(EJEMPLO, ensure_ascii=False)}"""
ESCRIBE = """Eres un novelista que escribe en español una escena de una novela. Devuelve SOLO la prosa de la escena:
sin título, sin número de escena, sin notas, sin comentarios, sin separadores y sin Markdown.
- Narrador en tercera persona y en pasado, salvo que la idea del libro pida otra cosa. Diálogos con raya (—).
- Cuenta en escena, con gestos, objetos y diálogo, todo lo que pide «Tiene que quedar contado», con claridad: si
  alguien revela un secreto, que lo diga; si alguien coge un objeto, que se vea.
- La escena pasa entera en el lugar que se indica: nadie se va a otro sitio a mitad de escena.
- En la escena solo están los presentes. A los demás se les puede recordar, pero no aparecen ni hablan.
- Nadie cuenta ni descubre secretos que la escena no pide. Quien sabe algo puede callarlo o insinuarlo.
- Continúa donde acabó la escena anterior, sin repetirla ni resumirla.
- Evita las frases hechas («un escalofrío le recorrió la espalda», «el silencio se hizo pesado»), los adverbios en
  -mente seguidos, explicar lo que ya se ve y acabar con una moraleja o un resumen.
- «Como si» y «se quedó» como mucho una vez por escena: di lo que pasa, no a qué se parece.
- Cada personaje habla de sí mismo en primera persona y llama a los demás por su nombre; nadie dice lo que no sabe."""
CAMBIA = """El autor ha leído la escena y pide esto: {peticion}

Reescribe la escena entera con ese cambio. Lo demás, como estaba: lo que pasa, quién está y lo que tiene que quedar
contado. Devuelve solo la prosa."""
PULE = """La escena tal como está:

{prosa}

Estas frases tienen problemas:

{frases}

Reescribe cada una (con su número) para corregir su problema, sin cambiar lo que pasa, quién habla ni el tono, y sin
repetir palabras de las frases vecinas. Si una frase sobra, devuélvela vacía. Devuelve JSON:
{{"frases": [{{"n": número, "nueva": frase}}]}}."""
REESCRIBE = """Reescribe la escena entera corrigiendo esto, sin cambiar lo que pasa ni quién está:
{problemas}
Si el texto cuenta algo que la escena no pide (un secreto, una muerte, un objeto que cambia de manos), quítalo. Devuelve
solo la prosa."""
ESCENAS_POR_CAPITULO = 3


def encargar(idea):
    """La idea del autor, contada al que planea."""
    capitulos = max(1, round(idea.escenas / ESCENAS_POR_CAPITULO))
    titulo = f"El título del libro: «{idea.titulo}».\n" if idea.titulo else ""
    pide = "".join(f"\n- {peticion}" for peticion in idea.peticiones)
    return (
        f"{titulo}La idea del libro: {idea.texto}\n\nEl libro tendrá {idea.escenas} escenas en {capitulos} "
        f"capítulo{'s' if capitulos > 1 else ''}."
        + (f"\n\nEl autor pide, además:{pide}\n\n" if pide else " ")
        + "Escribe el plan."
    )

"""Lo que se le dice al modelo: instrucciones, herramientas y límites."""

from __future__ import annotations

PASOS = 8  # rondas de consultas antes de contestar
TOPE_RESULTADO = 7000  # caracteres de cada consulta que lee el modelo
TOPE_ENTRADA = 4500  # caracteres de cada ficha que se le da ya mirada
TOPE_CATALOGO = 8000  # caracteres de la lista de elementos que va en las instrucciones
TOPE_CHARLA = 60000  # caracteres de toda la conversación: por encima, se sueltan las consultas más viejas
TOPE_RESPUESTA = 1200  # tokens
TOPE_PENSANDO = 4000  # tokens, contando lo que piensa
TOPE_REPASO = 5  # escenas que se le enseñan al repasar
ANTES = 4  # preguntas anteriores que recuerda
CLASES = {
    "choque": "Contradicción",
    "hueco": "Sin explicar",
    "cita": "Revisar",
    "pendiente": "Pendiente",
    "saga": "No encaja con otro libro",
}
ORDEN = (
    "libro",
    "personaje",
    "secreto",
    "hilo",
    "objeto",
    "lugar",
    "suceso",
    "institucion",
    "tema",
    "trasfondo",
    "capitulo",
    "escena",
)
FRASES = ("secreto", "hilo", "suceso", "tema")  # su nombre es una frase entera
QUITADA = "(Consulta quitada por espacio: repítela si la necesitas.)"
SISTEMA = """Ayudas a un escritor con su novela y contestas a sus preguntas sobre ella. Todo lo de la novela (personajes, \
lugares, objetos, secretos, hilos, escenas) está en un grafo que consultas con las herramientas.

Cómo trabajar:
- Consulta antes de contestar. No contestes de memoria ni inventes: si las consultas no lo dicen, dilo.
- Los identificadores son tipo:nombre, como en la lista de abajo. Si no encuentras uno, usa «buscar».
{como}
- Antes de contar cómo o por qué pasa algo en una escena, mírala con «ver».
- «Al empezar la escena» dice lo que cada uno sabe y lleva ANTES de esa escena; lo que pasa en ella está en «Qué pasa».
- Si la pregunta da por hecho algo que no pasa en la novela, dilo.
- No puedes cambiar la novela: propones, y el escritor decide.

Cómo contestar:
- En español, breve y concreto, en frases normales, sin tablas ni títulos. Solo lo que se pregunta, sin ofrecerte a más.
- Di en qué escena pasa cada cosa, con su número: «en la escena {ej}»."""
COMO_HISTORIA = """- Quién es alguien, con quién se relaciona, en qué escenas sale: «ver» su ficha (personaje:…).
- Qué pasa en una escena: «ver» escena:{ej}; su texto, «leer». Quién sabe un secreto y desde cuándo: «ver» secreto:…
- Dónde está cada uno, qué edad tiene, qué sabe y qué lleva al empezar una escena: «estado».
- Qué pasaría si algo cambia, o qué hay que releer: «impacto» sobre la escena donde pasa y sobre el personaje.
- Si hay contradicciones o algo pendiente: «avisos». Es quien lo decide: si no da un aviso, no hay error.
- Qué ha cambiado desde la última versión guardada: «cambios»."""
COMO_SAGA = """- Es una saga: varios libros. En los identificadores, la escena lleva su libro delante: escena:L2-3 es la \
escena 3 del libro 2, y así hay que decirla.
- Un libro entero: «ver» libro:2. Quién es alguien y en qué libros sale: «ver» su ficha (personaje:…).
- Qué pasa en una escena: «ver» escena:{ej}; su texto, «leer». Quién sabe un secreto y desde cuándo: «ver» secreto:…
- Si algo no encaja entre los libros: «avisos». Es quien lo decide: si no da un aviso, no hay error.
- Qué pasaría si algo cambia, también en otros libros: «impacto» sobre la escena donde pasa y sobre el personaje."""
CORRIGE = """Tu respuesta nombra cosas que no existen en la novela: {malas}. Contesta otra vez a «{pregunta}» solo con \
lo que dicen las consultas; si algo no consta, dilo. Da solo la respuesta, sin hablar de esta corrección."""
MIRA = """Además de lo que ya has visto, esto es lo que pasa de verdad en las escenas que vienen al caso, en orden:

{escenas}

Contesta a «{pregunta}» solo con lo que dicen las consultas y estas escenas. Cuenta las cosas como pasan ahí: quién lo \
hace, cómo y por qué. Sé breve: si algo no lo dicen, no lo pongas ni lo supongas. Si la pregunta da por hecho algo que en esta \
historia no pasa, empieza por decirlo."""
BREVE = (
    "Contesta en una a tres frases, solo con hechos que consten arriba o en tus consultas. No añadas motivos, "
    "sentimientos ni consecuencias de tu cosecha."
)
CONSULTA = "Antes de contestar, consulta la novela con las herramientas: busca de qué trata la pregunta y míralo."
YA = "Contesta ya a la pregunta con lo que has consultado, sin más consultas."
_T = {"type": "string"}
HERRAMIENTAS = [
    (
        "ver",
        "Una ficha o una vista de la novela. Cada nombre lleva detrás, entre corchetes, el identificador que puedes "
        "pedir después.",
        {
            "que": {
                **_T,
                "description": "Un identificador (personaje:…, escena:…, objeto:…, secreto:…, hilo:…, lugar:…, "
                "capitulo:…), «historia» para verla entera, o una capa: capa:tiempo, "
                "capa:personajes, capa:objetos, capa:saber, capa:trama (con las reglas).",
            }
        },
        ["que"],
    ),
    ("buscar", "El identificador de algo por su nombre.", {"nombre": _T}, ["nombre"]),
    ("leer", "El texto de una escena, como lo leerá el lector.", {"escena": _T}, ["escena"]),
    (
        "estado",
        "Al empezar una escena: dónde está cada uno, su edad, qué sabe, qué lleva, qué heridas tiene, qué sabe el "
        "lector y qué hilos siguen abiertos.",
        {"escena": _T},
        ["escena"],
    ),
    (
        "impacto",
        "Qué escenas habría que releer si cambia algo, y por qué.",
        {"que": {**_T, "description": "Un identificador: la escena donde pasa, un personaje, un objeto…"}},
        ["que"],
    ),
    ("avisos", "Las contradicciones, lo que queda sin explicar y lo pendiente.", {}, []),
    ("cambios", "Qué ha cambiado desde la última versión guardada y qué hay que releer.", {}, []),
]
SOLO_HISTORIA = ("estado", "cambios")
PRUEBAN = ("impacto", "avisos", "cambios")  # dicen el porqué de cada escena: nombrarlas después no pide mirarlas


def recortar(texto, tope):
    return texto if len(texto) <= tope else texto[:tope].rsplit("\n", 1)[0] + "\n… (cortado: pide algo más concreto)"

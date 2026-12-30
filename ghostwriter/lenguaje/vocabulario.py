"""Las palabras del lenguaje .ghost y lo que lleva cada una."""

from __future__ import annotations

TIPOS = ("tiempo", "edad", "lugar", "conocimiento", "vida", "dato", "ley", "identidad", "narrador")
PSIQUE = ("rasgo", "deseo", "necesidad", "miedo", "herida", "creencia", "limite")
NOMBRE_PSIQUE = {"limite": "límite"}  # las que llevan tilde al decirlas
# Un vínculo va de -3 a 3; dicho con palabras se entiende sin saber la escala
AFECTO = {-3: "odio", -2: "rechazo", -1: "frialdad", 0: "indiferencia", 1: "simpatía", 2: "cariño", 3: "devoción"}
CONFIANZA = {-3: "ninguna", -2: "muy poca", -1: "poca", 0: "neutra", 1: "algo", 2: "bastante", 3: "ciega"}
# Lo que pasa en una escena con los hilos, el lector, los objetos y los cuerpos
SUCESOS = {
    "abre": "abre HILO",
    "avanza": "avanza HILO",
    "cierra": "cierra HILO",
    "lector": "lector sabe|pista|necesita|ignora SECRETO",
    "presenta": "presenta PERSONAJE",
    "muestra": "muestra OBJETO",
    "destruye": "destruye OBJETO",
    "coge": "coge PERSONAJE OBJETO",
    "usa": "usa PERSONAJE OBJETO",
    "da": "da PERSONAJE OBJETO a PERSONAJE",
    "deja": "deja PERSONAJE OBJETO [en LUGAR]",
    "ocurre": "ocurre SUCESO [PERSONAJE]",
    "evita": "evita SUCESO [PERSONAJE]",
    "muere": "muere PERSONAJE",
    "sufre": 'sufre PERSONAJE "brazo roto"',
    "sana": 'sana PERSONAJE "brazo roto"',
}


def _que_nombran(casilla):
    """{suceso: en qué argumento nombra un OBJETO o un HILO}, de los que lo hacen."""
    formas = {verbo: forma.split()[1:] for verbo, forma in SUCESOS.items()}
    return {verbo: casillas.index(casilla) for verbo, casillas in formas.items() if casilla in casillas}


DE_OBJETO = _que_nombran("OBJETO")  # muestra y destruye, 0; coge, usa, da y deja, 1: antes va quien lo lleva
DE_HILO = _que_nombran("HILO")
EFECTOS = ("causa", "puede", "impide")
# Qué nombre va en cada posición de un «debe», para avisar de una errata en el plan antes de escribir.
NOMBRES_DEBE = {
    "en": ["lugar"],
    "muere": ["personaje"],
    "presenta": ["personaje"],
    "edad": ["personaje"],
    "sufre": ["personaje"],
    "sana": ["personaje"],
    "abre": ["hilo"],
    "avanza": ["hilo"],
    "cierra": ["hilo"],
    "coge": ["personaje", "objeto"],
    "usa": ["personaje", "objeto"],
    "muestra": ["objeto"],
    "destruye": ["objeto"],
    "descubre": ["personaje", "secreto"],
    "menciona": ["personaje", "secreto"],
    "revela": ["personaje", "secreto"],
    "version": ["personaje", "secreto"],
    "mismo": ["personaje", "personaje"],
    "narra": ["personaje"],
    "trata": ["tema"],
    "cita": ["nota"],
    "sostiene": ["idea"],
    "contesta": ["objecion"],
}
# Lo que puede pasar dentro de una escena: lo que un «debe» del plan puede pedir.
EN_ESCENA = set(SUCESOS) | {
    "cuando",
    "dia",
    "dura",
    "tras",
    "durante",
    "en",
    "presentes",
    "edad",
    "descubre",
    "menciona",
    "revela",
    "soliloquio",
    "aparte",
    "version",
    "mismo",
    "narra",
    "trata",
    "intencional",
    "psique",
    "vinculo",
    "emocion",
    "supera",
    "contradice",
    "dato",
    "cambia",
}
# Un trasfondo es lo que pasó fuera de las páginas: cuenta para el tiempo, los objetos y lo que sabe cada uno, pero el
# lector no lo vive. Por eso no lleva lo que toca al lector ni al plan.
FUERA_NO = {
    "debe",
    "abre",
    "avanza",
    "cierra",
    "lector",
    "presenta",
    "soliloquio",
    "aparte",
    "menciona",
    "mismo",
    "narra",
    "trata",
}
# Tipos: lo que el escritor declara (tipo Color := negro | verde) y los que trae el núcleo.
DOMINIOS = {"Personaje": "personajes", "Lugar": "lugares", "Objeto": "objetos"}
BASICOS = {*DOMINIOS, "Número"}
DECLARA = {
    "historia",
    "manuscrito",
    "personaje",
    "lugar",
    "viaje",
    "secreto",
    "hilo",
    "suceso",
    "institucion",
    "tema",
    "narra",
    "regla",
    "objeto",
    "sabe",
    "tipo",
    "propiedad",
    "estado",
    "ley",
    "escena",
    "capitulo",
    "sigue",
    "trasfondo",
    "pendiente",
    "relacion",
    "debe",
}
RESERVADAS = set(SUCESOS) | EN_ESCENA | DECLARA
# Las de un texto que argumenta. No están entre las reservadas: una novela puede tener una propiedad «nota».
ARGUMENTOS_EN_PARTE = frozenset({"cita", "sostiene", "propio", "contesta"})
FUENTES = frozenset({"fuente", "nota", "idea", "cita", "sostiene", "propio"})  # lo que se apoya en documentos
ARGUMENTOS = FUENTES | {"tesis", "objecion", "contesta"}  # y lo que se defiende
APORTADO = frozenset({"dato"})  # lo que da por cierto el autor de una carta. En una novela, «dato» es otra cosa
VIDA = frozenset({"vida"})  # de quién es una biografía, y cuándo nació y murió
FIRMANTES = frozenset({"firmante"})  # quién firma un contrato, y cómo se le llama en él
ESCENARIO = frozenset({"encabezado"})  # en un guion, dónde y cuándo pasa la escena, como lo lee quien la rueda
VERSOS = frozenset({"forma", "licencia"})  # las de un poema; tampoco están reservadas
# Lo que una ley puede preguntar de una escena. Los sucesos pasan en ella; los estados valen en ella.
EVENTOS_LEY = {
    "muere": ["personaje"],
    "coge": ["personaje", "objeto"],
    "usa": ["personaje", "objeto"],
    "da": ["personaje", "objeto", "personaje"],
    "deja": ["personaje", "objeto"],
    "destruye": ["objeto"],
    "muestra": ["objeto"],
    "descubre": ["personaje", "secreto"],
    "revela": ["personaje", "secreto"],
    "sufre": ["personaje"],
    "sana": ["personaje"],
    "presenta": ["personaje"],
}
ESTADOS_LEY = {
    "presente": ["personaje"],
    "en": ["personaje", "lugar"],
    "tiene": ["personaje", "objeto"],
    "sabe": ["personaje", "secreto"],
    "vivo": ["personaje"],
    "muerto": ["personaje"],
}
COMPARA = {
    "=": lambda a, b: a == b,
    "≠": lambda a, b: a != b,
    "<": lambda a, b: a < b,
    ">": lambda a, b: a > b,
    "≤": lambda a, b: a <= b,
    "≥": lambda a, b: a >= b,
}
FICHAS_LEY = {"personaje": "personajes", "objeto": "objetos", "lugar": "lugares", "secreto": "secretos"}
MARCA = "#?"  # al final de la línea: lo propone la IA y nadie lo ha aprobado
MARCA_DUDA = "#??"  # al final de la línea: el escritor no lo tiene decidido

"""Antes de señalar algo se le pregunta otra vez al modelo, de otra manera: un modelo pequeño acusa de más."""

from __future__ import annotations

from ghostwriter.ia import ollama

LEE = """Lees una escena de una novela y contestas a una pregunta sobre lo que cuenta, solo con el texto de la
escena. Responde solo con la letra."""
ENTIENDE = """Te dan una idea para la próxima escena de una novela. Contestas a una pregunta sobre lo que dice la idea, sin
suponer nada que no diga. Responde solo con la letra."""
CORRIGE = """Eres corrector de una editorial. Te dan una frase suelta en español y dices si está bien escrita y si lo que
cuenta tiene sentido. Una frase de novela puede ser poética o sorprendente; no puede estar rota ni mezclar cosas que no
pegan. Responde solo con la letra."""
JUZGA = """Eres un editor literario con criterio y respeto por el estilo del autor. Te dan una escena y un fragmento
que alguien ha marcado como problema. Dices si de verdad es un problema que pedirías corregir, o si el fragmento
funciona bien así. Responde solo con la letra."""


JUZGA_UN_ENSAYO = """Eres editor de ensayos e informes, con criterio y respeto por el estilo del autor. Te dan una sección
y un fragmento que alguien ha marcado como problema. Dices si de verdad es un problema que pedirías corregir, o si el
fragmento funciona bien así. Responde solo con la letra."""
CONTRASTA = """Compruebas citas en una editorial. Te dan lo que dice una fuente y una frase que se apoya en ella. Dices si la
fuente respalda la frase. La frase puede decirlo con otras palabras o decir menos que la fuente; no puede decir más, ni
otra cosa, ni lo contrario. Responde solo con la letra."""
HABLA = """Lees frases en español. Dices si una persona que habla bien español diría esa frase tal cual, o si suena a error.
Responde solo con la letra."""
ENCAJA = """Te dan un verso en español. Un verso puede ser raro por lo que dice, pero sus palabras tienen que encajar unas
con otras. Responde solo con la letra."""
DISTINGUE = "Lees una frase suelta de un ensayo y la clasificas. Responde solo con la letra."


def lo_cuenta(texto, afirmacion, modelo):
    """Probabilidad, según el modelo, de que la escena cuente la afirmación."""
    pregunta = f"¿La escena cuenta o deja claro esto?: {afirmacion}"
    return _probabilidad(pregunta, texto, "sí, lo cuenta o lo deja claro", "no, la escena no lo cuenta", modelo, LEE)


def es_un_problema(texto, cita, problema, modelo, juzga=JUZGA):
    """Probabilidad de que lo que ha marcado el crítico sea un problema de verdad."""
    pregunta = (
        f"Fragmento marcado: «{cita}»\nProblema señalado: {problema}\n¿Es un problema real que pedirías corregir?"
    )
    return _probabilidad(
        pregunta, texto, "sí, es un problema real", "no, el fragmento funciona bien así", modelo, juzga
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


def lo_apoya(frase, pruebas, modelo):
    """Probabilidad de que lo que dice una fuente respalde una frase del texto."""
    dice = "\n".join(f"«{prueba}»" for prueba in pruebas)
    si, no = "sí, la fuente dice eso o algo de lo que se sigue", "no, la frase dice más que la fuente, o dice otra cosa"
    vueltas = ollama.sondear(
        "¿La fuente respalda la frase?", f"FUENTE:\n{dice}\n\nFRASE:\n{frase}", [si, no], modelo, CONTRASTA
    )
    return ollama.pesar(vueltas, 1)[0]


def da_un_hecho(frase, modelo):
    """Probabilidad de que una frase dé algo por cierto, y no lo opine, lo aconseje o lo pregunte. Va sin la sección: con
    ella delante, el modelo contesta siempre que es una opinión."""
    si, no = "informa de cómo es algo o de qué ha pasado", "opina, aconseja, pregunta o supone"
    return ollama.pesar(ollama.sondear("¿Qué hace la frase?", f"FRASE:\n{frase}", [si, no], modelo, DISTINGUE), 1)[0]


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

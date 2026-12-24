"""Lee la escena como un editor y señala lo que no funciona."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import sintaxis
from ghostwriter.manuscrito import anotaciones
from ghostwriter.revision import segunda_opinion

MUY_CORTA = 60  # palabras: con menos no hay escena que juzgar
MAXIMO = 5  # problemas por escena
CRITICO = """Eres un editor literario exigente. Lees UNA escena de una novela y marcas solo problemas claros, de los que
un editor marcaría en rojo. Tipos:
- "dice en vez de mostrar": el narrador nombra una emoción o un rasgo («estaba furiosa», «era muy generoso») donde
  bastaría un gesto, una acción o un detalle.
- "explica de más": se explica lo que la escena ya ha mostrado, o lo que el lector ya sabe.
- "diálogo artificial": alguien dice algo que nadie diría así, o le cuenta al otro lo que los dos ya saben.
- "imagen gastada": una comparación o metáfora de manual.
- "final que resume": la escena acaba con una reflexión o una moraleja en vez de con una acción o una imagen.
- "relleno": frases que no aportan nada a la escena.
Cada problema lleva «cita»: el trozo exacto, copiado LETRA POR LETRA de la escena (una frase o menos); «por_que», en
una frase; y «propuesta», cómo arreglarlo sin escribirlo por el autor. Pocos y seguros: si la escena está bien,
devuelve la lista vacía. Responde en español."""
TIPOS_CRITICA = [
    "dice en vez de mostrar",
    "explica de más",
    "diálogo artificial",
    "imagen gastada",
    "final que resume",
    "relleno",
]
CRITICO_DE_ENSAYOS = """Eres un editor exigente de ensayos e informes. Lees UNA sección y marcas solo problemas claros, de los
que un editor marcaría en rojo. De dónde sale cada dato ya lo comprueba otro. Tipos:
- "no se sigue": se saca una conclusión que lo dicho no permite, o que dice mucho más que los datos.
- "dato sin explicar": se da un dato y no se dice por qué importa ni qué demuestra.
- "vago": una frase que valdría para cualquier tema («es un reto complejo», «es fundamental actuar»).
- "repite": dice otra vez, con otras palabras, algo que la sección ya ha dicho.
- "se contradice": dos frases de la sección no pueden ser ciertas a la vez.
- "final que resume": la sección acaba repitiendo lo que ya ha dicho.
Cada problema lleva «cita»: el trozo exacto, copiado LETRA POR LETRA de la sección (una frase o menos); «por_que», en
una frase; y «propuesta», cómo arreglarlo sin escribirlo por el autor y sin pedir datos nuevos. Pocos y seguros: si la
sección está bien, devuelve la lista vacía. Responde en español."""
TIPOS_DE_ENSAYO = ["no se sigue", "dato sin explicar", "vago", "repite", "se contradice", "final que resume"]


def criticar_ensayo(texto, modelo=MODELO):
    return criticar(texto, modelo, 0.6, CRITICO_DE_ENSAYOS, TIPOS_DE_ENSAYO, segunda_opinion.JUZGA_UN_ENSAYO)


FIN_DE_FRASE = re.compile(r"(?<=[.?!…;:])\s+|\n\s*\n")
RARO = "Puede que no se entienda, o que algo no concuerde. Si es a propósito, déjalo."


def criticar_poema(texto, modelo=MODELO):
    """Las frases de un poema que no parecen español. Frase a frase, y no verso a verso: un verso puede acabar a medias."""
    hallazgos = []
    for frase in FIN_DE_FRASE.split(anotaciones.limpiar(texto).strip()):
        dicha = " ".join(frase.split())
        if len(dicha.split()) > 2 and not segunda_opinion.encaja(dicha, modelo):
            hallazgos.append(
                {"tipo": "raro", "cita": " / ".join(map(str.strip, frase.strip().split("\n"))), "motivo": RARO}
            )
    return hallazgos


def criticar(texto, modelo=MODELO, umbral=0.6, critico=CRITICO, tipos=TIPOS_CRITICA, juez=segunda_opinion.JUZGA):
    """Los problemas que ve un editor, como hallazgos. Un crítico local marca de más: lo que no supera el umbral en la
    segunda opinión es ruido."""
    prosa = anotaciones.limpiar(texto).strip()
    en_una_linea = " ".join(prosa.split())
    if len(en_una_linea.split()) < MUY_CORTA:
        return []
    problema = esquemas.obj(tipo=esquemas.uno_de(tipos), cita=TXT, por_que=TXT, propuesta=TXT)
    respuesta = ollama.pedir(critico, prosa, esquemas.obj(problemas=esquemas.lista(problema, MAXIMO)), modelo)
    hallazgos, vistas = [], set()
    for problema in respuesta["problemas"]:
        cita = citas.citada(problema["cita"], en_una_linea)
        if not cita or len(cita.split()) < 3 or cita in vistas:
            continue  # sin cita literal, no hay problema que mirar
        vistas.add(cita)
        tipo, por_que = problema["tipo"], sintaxis.limpio(problema["por_que"]).rstrip(".") + "."
        if segunda_opinion.es_un_problema(prosa, cita, f"{tipo}: {por_que}", modelo, juez) < umbral:
            continue
        motivo = f"{tipo[:1].upper()}{tipo[1:]}: {por_que} Propuesta: {sintaxis.limpio(problema['propuesta'])}"
        hallazgos.append({"tipo": tipo, "cita": cita, "motivo": motivo})
    return hallazgos

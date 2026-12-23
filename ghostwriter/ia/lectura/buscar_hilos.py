"""Las preguntas que abre un libro y dónde las contesta."""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje import sintaxis

HILOS = """Di qué hilos deja abiertos ese trozo, en dos listas. Si de alguna no hay nada claro, déjala vacía.
- planes: lo que alguien trama, promete, teme o quiere conseguir y todavía no ha pasado. La pregunta empieza por ¿Logrará,
  ¿Hará o ¿Cumplirá.
- misterios: algo raro que nadie explica, o un secreto que alguien calla. La pregunta empieza por ¿Quién, ¿Qué o ¿Por qué.
  No son misterios: qué significa una palabra, quién es alguien a quien el trozo ya describe, cómo es un sitio ni qué
  siente alguien.
En cada uno:
- cita: primero, las ocho primeras palabras de la frase del trozo que lo plantea, copiadas letra por letra.
- pregunta: corta y concreta, con los nombres propios. No des por hecho nada que el trozo no diga."""
# Todo lo que se pregunta sobre una escena empieza igual, con la escena delante: así el modelo la lee una sola vez.
LECTOR = "Lees un trozo de una novela y contestas a lo que se te pide sobre él. Usa solo lo que dice el texto."
RESPONDE = """Decides si una escena responde a una pregunta. Usa solo lo que dice la escena.
«respuesta»: la respuesta que da la escena, en una frase, o «no lo dice».
«veredicto»: sí = la escena da la respuesta concreta; a medias = solo la insinúa; no = no la da."""
ESCOGE = """Un lector acaba de leer estos momentos de una novela, en orden. Cada uno lleva la pregunta que plantea.
Elige las preguntas que sostienen la intriga: las que un buen final no podría dejar sin responder. Como mucho {}.
Si varias preguntan por lo mismo, elige solo la más clara. No elijas las que preguntan por un detalle, por algo que se
arregla solo o por algo que el momento ya cuenta."""
SIN_RESPUESTA = re.compile(r"\bno (lo |se )?(dice|sabe|explica)|^(alguien|una persona|un desconocido)\b", re.IGNORECASE)
VOCABULARIO = re.compile(r"\b(planean?|significa)\b")  # «¿qué significa…?» casi siempre es vocabulario
EN_CADA_TANDA = 12  # preguntas entre las que escoger de una vez


class Hilo(NamedTuple):
    pregunta: str
    escena: str  # donde se plantea
    cita: str


class Cierre(NamedTuple):
    escena: str | None = None
    cita: str | None = None


def buscar_hilos(escenas, modelo, avance=lambda n: None):
    """[(pregunta, escena que abre, cita, escena que cierra o None, cita)]. La IA propone de más y luego juzga una a una
    si es una intriga o un detalle: propone mal, pero juzga bien. Lee las escenas sueltas, porque si ve la respuesta en
    la siguiente ya no propone la pregunta."""
    hilos, descartes = [], []
    for n, (escena, prosa) in enumerate(escenas):
        avance(n)
        for propuesta in _proponer(escena, prosa, modelo, descartes):
            hilo = _hilo(propuesta, escena, prosa, hilos)
            if hilo and _es_intriga(hilo.pregunta, prosa, modelo):
                hilos.append(hilo)
            else:
                descartes.append(f'hilo "{_pregunta(propuesta)}"')
    cierres = _cerrar(hilos, escenas, modelo, lambda n: avance(len(escenas) + n))
    quedan = _los_que_importan(hilos, cierres, modelo)
    descartes += [f'hilo "{hilo.pregunta}"' for hilo in hilos if hilo.pregunta not in quedan]
    return [(*hilo, *cierres.get(hilo.pregunta, Cierre())) for hilo in hilos if hilo.pregunta in quedan], descartes


def _proponer(escena, prosa, modelo, descartes):
    dos = esquemas.lista(esquemas.obj(cita=TXT, pregunta=TXT), 2)
    respuesta = ollama.pedir_o(
        {"planes": [], "misterios": []},
        LECTOR,
        f"TROZO:\n{prosa}\n\n{HILOS}",
        esquemas.obj(planes=dos, misterios=dos),
        modelo,
        descartes,
        f"hilos de la escena {escena}",
    )
    return respuesta["planes"] + respuesta["misterios"]


def _pregunta(propuesta):
    return sintaxis.limpio(propuesta["pregunta"]).replace(" en el trozo", "")


def _hilo(propuesta, escena, prosa, hilos):
    """El hilo propuesto, si tiene una pregunta, una cita del texto y no repite otro."""
    plano, pregunta = " ".join(prosa.split()), _pregunta(propuesta)
    cita = citas.situar(propuesta["cita"], plano)
    if not cita or not pregunta.endswith("?") or VOCABULARIO.search(pregunta):
        return None
    if any(citas.parecidas(pregunta, otro.pregunta) for otro in hilos):
        return None
    if not citas.palabras(cita) & citas.palabras(pregunta):
        cita = citas.mejor(cita, plano, pregunta)
    return Hilo(pregunta, escena, cita)


def _es_intriga(pregunta, prosa, modelo):
    """Si la historia tendrá que resolverla, y la escena que la plantea no la contesta ya."""
    intriga, _ = ollama.pesar(
        ollama.sondear(
            "¿Qué es esa pregunta para quien lee la novela? Contesta solo con la letra.",
            f"TROZO:\n{prosa}\n\nPREGUNTA: {pregunta}",
            [
                "una intriga que la historia tendrá que resolver más adelante",
                "un detalle, una curiosidad o algo que ya se entiende",
            ],
            modelo,
            LECTOR,
        ),
        1,
    )
    if intriga < 0.9:
        return False
    la_contesta, _, _ = _sondeo(pregunta, prosa, modelo)
    return la_contesta <= 0.5 or not _responde(pregunta, prosa, modelo)


def _sondeo(pregunta, prosa, modelo):
    """Pesos de: la escena da la respuesta, da una pista, no la da."""
    return ollama.pesar(
        ollama.sondear(
            "¿La escena responde a la pregunta? Contesta solo con la letra.",
            f"TROZO:\n{prosa}\n\nPREGUNTA: {pregunta}",
            ["sí, da la respuesta concreta", "solo da una pista", "no la responde"],
            modelo,
            LECTOR,
        ),
        1,
    )


def _responde(pregunta, prosa, modelo):
    """La respuesta que da la escena, o None si no la da del todo."""
    dicho = ollama.pedir_o(
        {"respuesta": "", "veredicto": "no"},
        LECTOR,
        f"TROZO:\n{prosa}\n\nPREGUNTA: {pregunta}\n\n{RESPONDE}",
        esquemas.obj(respuesta=TXT, veredicto=esquemas.uno_de(["sí", "a medias", "no"])),
        modelo,
    )
    respuesta = dicho["respuesta"]
    return respuesta if dicho["veredicto"] == "sí" and not SIN_RESPUESTA.search(respuesta) else None


def _cerrar(hilos, escenas, modelo, avance):
    """{pregunta: Cierre}. Recorre el libro una vez y en cada escena prueba los hilos aún abiertos: así el modelo lee
    cada escena una sola vez."""
    orden, cierres = [escena for escena, _ in escenas], {}
    # La pregunta sola no basta: «¿quién es el hombre sin rostro?» necesita saber que salía en una fotografía.
    completas = {
        hilo.pregunta: f"{hilo.pregunta} (Se plantea antes, cuando se cuenta: «{citas.corta(hilo.cita)}»)"
        for hilo in hilos
    }
    donde = {hilo.pregunta: _candidatas(hilo, escenas[orden.index(hilo.escena) + 1 :]) for hilo in hilos}
    for n, (escena, prosa) in enumerate(escenas):
        avance(n)
        abiertas = [pregunta for pregunta in donde if escena in donde[pregunta] and pregunta not in cierres]
        dudosas = [pregunta for pregunta in abiertas if _sondeo(completas[pregunta], prosa, modelo)[2] < 0.1]
        for pregunta in dudosas:
            respuesta = _responde(completas[pregunta], prosa, modelo)
            if respuesta:
                cita = citas.mejor("", " ".join(prosa.split()), f"{respuesta} {pregunta}")
                cierres[pregunta] = Cierre(escena, cita)
    return cierres


def _candidatas(hilo, despues, tope=8):
    """Las escenas posteriores que más hablan de lo mismo: cuanto más rara la palabra, más cuenta."""
    clave = citas.palabras(f"{hilo.pregunta} {hilo.cita}")
    de_cada_una = {escena: citas.palabras(prosa) for escena, prosa in despues}
    veces = {palabra: sum(palabra in suyas for suyas in de_cada_una.values()) for palabra in clave}
    puntos = {
        escena: sum(1 / n for palabra, n in veces.items() if palabra in suyas) for escena, suyas in de_cada_una.items()
    }
    return set(sorted(filter(puntos.get, puntos), key=puntos.get, reverse=True)[:tope])


def _los_que_importan(hilos, cierres, modelo):
    """Si el libro lo responde más adelante, era un hilo. De los demás, solo los que sostienen la intriga."""
    quedan, respondido = set(), set()
    for hilo in hilos:
        cierre = cierres.get(hilo.pregunta)
        if cierre and cierre not in respondido:
            respondido.add(cierre)
            quedan.add(hilo.pregunta)
    sueltos = [hilo for hilo in hilos if hilo.pregunta not in cierres]
    for k in range(0, len(sueltos), EN_CADA_TANDA):
        quedan |= _escoger(sueltos[k : k + EN_CADA_TANDA], modelo)
    return quedan


def _escoger(hilos, modelo):
    """De cada tres preguntas sin respuesta, la que más importa."""
    tope = max(1, round(len(hilos) / 3))
    momentos = [
        f"{n}. [escena {hilo.escena}] «{citas.corta(hilo.cita)}» {hilo.pregunta}" for n, hilo in enumerate(hilos, 1)
    ]
    numero = esquemas.uno_de([str(n) for n in range(1, len(hilos) + 1)])
    respuesta = ollama.pedir_o(
        {"elegidas": []},
        ESCOGE.format(tope),
        "\n".join(momentos),
        esquemas.obj(elegidas=esquemas.lista(esquemas.obj(numero=numero), tope)),
        modelo,
    )
    return {hilos[int(elegida["numero"]) - 1].pregunta for elegida in respuesta["elegidas"]}


def apodo(pregunta, personajes, usados):
    """Nombre corto para un hilo: su última palabra con sustancia."""
    vetadas = {"quién", "quien", "sobre", "entre", "desde"}
    vetadas |= {parte.lower() for personaje in personajes for parte in re.findall(r"\w+", personaje)}
    con_sustancia = [palabra for palabra in re.findall(r"\w{4,}", pregunta.lower()) if palabra not in vetadas]
    base = nombre = con_sustancia[-1] if con_sustancia else "hilo"
    n = 2
    while nombre in usados:
        nombre, n = f"{base}{n}", n + 1
    return nombre

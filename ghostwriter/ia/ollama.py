"""La única puerta a la IA: Ollama, en este mismo equipo. La novela no sale de aquí."""

from __future__ import annotations

import functools
import json
import math
import time
import urllib.request

from ghostwriter.lenguaje.modelo import ErrorGhost

URL = "http://localhost:11434/api/chat"
# Solo Ollama en este equipo, y sin pasar por los proxies del sistema: con HTTP_PROXY definido, urllib mandaría por
# el proxy hasta las peticiones a localhost, y la novela saldría del equipo.
RED = urllib.request.build_opener(urllib.request.ProxyHandler({}))
MODELO = "qwen3:8b"  # el que lee, clasifica y revisa: sus umbrales están medidos con él
# Los que escriben, de mejor a peor: {modelo: lo que se le dice al autor}. Se usa el primero que tenga instalado
QUE_ESCRIBEN = {
    "gemma4:12b-it-qat": "Gemma 4: escribe mejor, tarda más",
    MODELO: "Qwen 3: más rápido, escribe peor",
}
# A los que se les puede preguntar si algo es verdad, o si una objeción es buena. Medido con `pruebas/medir_verdad.py` y
# `medir_objeciones.py`: Gemma 4 caza 29 falsedades de 30; Qwen 3 llama falso a casi todo, también a lo que es verdad
SABEN = {"gemma4:12b-it-qat"}
CONTEXTO = 8192  # tokens
PACIENCIA = 600  # segundos
MUY_LENTO = 5  # tokens por segundo, en un equipo modesto


class SinIA(ErrorGhost):
    """Ollama no contesta: no tiene sentido seguir."""


class FaltaIA(ErrorGhost):
    """No está Ollama, o no está el modelo. La app ofrece prepararlo (taller/modelos.py)."""


class Cortada(ErrorGhost):
    """La IA se enrolló y no terminó: se salta lo que fuera y se sigue."""


# Que cueste repetir lo que se acaba de decir. qwen3 lo trae apagado, y en un texto corto con dos personajes se queda en
# bucle («La cigarra no… La hormiga no…»): sin esto, 4 veces de cada 5; con esto, ninguna
CASI_IMPOSIBLE = (
    0.05  # lo que es veinte veces menos probable que lo más probable no sale: de ahí venían letras y palabras raras
)
SIN_BUCLES = {"repeat_penalty": 1.1, "repeat_last_n": 256}
EN_BUCLE = (
    "token repeat limit"  # lo dice Ollama si el modelo repite una palabra sin parar. Vale como respuesta a medias
)
ESPERAS = (5, 10, 20, 30, None)


def llamar(instrucciones, texto, modelo, tope, temperatura=0, **mas):
    cuerpo = {
        "model": modelo,
        "stream": False,
        "think": False,
        "options": {
            "temperature": temperatura,
            "seed": 1,
            "num_ctx": CONTEXTO + tope - 3000 if tope > 3000 else CONTEXTO,
            "num_predict": tope,
        },
        "messages": [{"role": "system", "content": instrucciones}, {"role": "user", "content": texto}],
        **mas,
    }
    if len(instrucciones + texto) / 2.5 > CONTEXTO - 3000:
        raise ErrorGhost("el texto es demasiado largo para leerlo de una vez; divídelo")
    return _enviar(cuerpo)


def charlar(
    mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1, herramientas=None, pensar=False, sin_bucles=False
):
    """Una conversación ya hecha (sistema, usuario, asistente…) con el modelo local. El contexto crece si hace falta:
    8192 tokens, como el resto, mientras quepa (así Ollama no recarga el modelo), y si no, hasta 32768."""
    largo = sum(len(m.get("content") or "") for m in mensajes) / 2.5 + tope + 500
    if herramientas:  # sus descripciones también ocupan
        largo += len(json.dumps(herramientas, ensure_ascii=False)) / 2.5
    contexto = next((c for c in (CONTEXTO, 16384, 32768) if largo <= c), None)
    if contexto is None:
        raise ErrorGhost("la conversación es demasiado larga para el modelo")
    cuerpo = {
        "model": modelo,
        "stream": False,
        "think": pensar,
        "messages": mensajes,
        "options": {
            "temperature": temperatura,
            "seed": semilla,
            "num_ctx": contexto,
            "num_predict": tope,
            "min_p": CASI_IMPOSIBLE,
            **(SIN_BUCLES if sin_bucles else {}),
        },
    }
    if formato is not None:
        cuerpo["format"] = formato
    if herramientas:
        cuerpo["tools"] = herramientas
    return _enviar(cuerpo)


def _enviar(cuerpo):
    peticion = urllib.request.Request(URL, json.dumps(cuerpo).encode(), {"Content-Type": "application/json"})
    paciencia = max(PACIENCIA, cuerpo["options"]["num_predict"] // MUY_LENTO)  # no contesta hasta que acaba
    for espera in ESPERAS:  # Ollama se reinicia solo al actualizarse: se le da un minuto para volver
        try:
            with RED.open(peticion, timeout=paciencia) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            dicho = e.read().decode(errors="replace")
            if EN_BUCLE in dicho:
                return {"message": {"role": "assistant", "content": ""}, "done_reason": "length"}
            if e.code < 500 or espera is None:
                raise ErrorGhost(f"Ollama: {dicho}") from None
        except OSError as e:
            if espera is None:
                raise SinIA(f"no puedo hablar con Ollama ({e}); ¿está abierto?") from None
        time.sleep(espera)


def instalados():
    """Los nombres de los modelos que hay en este equipo."""
    try:
        with RED.open(URL.replace("/api/chat", "/api/tags"), timeout=3) as r:
            return {m["name"] for m in json.load(r).get("models", [])}
    except (OSError, ValueError):
        raise FaltaIA("La IA no está disponible: abre Ollama (ollama.com) y vuelve a intentarlo.") from None


def los_que_escriben():
    """[modelo]: los de QUE_ESCRIBEN que hay en este equipo, de mejor a peor. Si no se sabe, el de siempre."""
    try:
        hay = instalados()
    except ErrorGhost:
        hay = set()
    return [modelo for modelo in QUE_ESCRIBEN if modelo in hay] or [MODELO]


def el_que_sabe():
    """El mejor de los que hay en este equipo que está en SABEN, o None: entonces, mejor no preguntar."""
    return next((modelo for modelo in los_que_escriben() if modelo in SABEN), None)


def comprobar_ia(modelo):
    """Antes de una lectura larga: ¿está Ollama abierto y tiene el modelo?"""
    nombres = instalados()
    if modelo not in nombres and f"{modelo}:latest" not in nombres:
        raise FaltaIA(f"Falta el modelo de IA. Abre la Terminal y escribe: ollama pull {modelo}")


def descargar(modelo, avance, sigue=lambda: True):
    """Le pide a Ollama que baje un modelo; de aquí solo sale su nombre. `avance(bajado, total)`, en bytes. Contesta False
    si `sigue()` dice que se pare: lo bajado se queda, y la próxima vez continúa por ahí."""
    cuerpo = json.dumps({"model": modelo, "stream": True}).encode()
    peticion = urllib.request.Request(
        URL.replace("/api/chat", "/api/pull"), cuerpo, {"Content-Type": "application/json"}
    )
    trozos = {}  # un modelo viene en varios: {cuál: (bajado, total)}
    try:
        with RED.open(peticion, timeout=PACIENCIA) as respuesta:
            for linea in respuesta:
                dice = json.loads(linea)
                if dice.get("error"):
                    raise ErrorGhost(f"Ollama no ha podido descargarlo: {dice['error']}")
                if dice.get("status") == "success":
                    return True
                if dice.get("total"):
                    trozos[dice.get("digest")] = (dice.get("completed", 0), dice["total"])
                    avance(*(sum(cuanto) for cuanto in zip(*trozos.values())))
                if not sigue():
                    return False
    except (OSError, ValueError):
        pass
    raise ErrorGhost("La descarga se ha cortado. Vuelve a pulsar «Descargar»: sigue por donde iba.")


def pedir(instrucciones, texto, esquema, modelo, pensar=False):
    datos = llamar(instrucciones, texto, modelo, 3000, format=esquema, think=pensar)
    if datos.get("done_reason") != "stop":  # casi siempre, una lista que se repite: otra vez, con algo de azar
        datos = llamar(instrucciones, texto, modelo, 3000, temperatura=0.4, format=esquema, think=pensar)
    if datos.get("done_reason") != "stop":
        raise Cortada("la respuesta de la IA quedó cortada")
    return json.loads(datos["message"]["content"])


def pedir_o(si_falla, instrucciones, texto, esquema, modelo, descartes=None, que=""):
    """Como `pedir`, pero si la respuesta llega cortada devuelve `si_falla`: una escena no tira el libro. `que` se
    estaba leyendo se apunta en `descartes`, para que lo sepa quien escribe."""
    try:
        return pedir(instrucciones, texto, esquema, modelo)
    except Cortada:
        if descartes is not None:
            descartes.append(f"{que}: la IA no dio una respuesta completa")
        return si_falla


def sondear(pregunta, contexto, opciones, modelo, instrucciones=None, giros=None):
    """Por cada orden de las opciones, el logaritmo de la probabilidad que el modelo da a cada una. `giros`: con cuántos órdenes, si no
    hacen falta todos: donde el modelo no duda, con uno basta, y se tarda la mitad."""
    n, vueltas = len(opciones), []
    for giro in range(giros or n):
        orden = [(i + giro) % n for i in range(n)]
        carta = "\n".join(f"{chr(65 + j)}) {opciones[i]}" for j, i in enumerate(orden))
        vistas = _primera_letra(instrucciones or ELIGE, f"{contexto}\n\n{pregunta}\n{carta}", modelo)
        vueltas.append([vistas.get(chr(65 + orden.index(i)), -40) for i in range(n)])
    return vueltas


@functools.lru_cache(maxsize=4096)
def _primera_letra(instrucciones, texto, modelo):
    """{letra: logaritmo de su probabilidad}. A la misma pregunta contesta siempre lo mismo: se recuerda. Al arreglar una frase se
    vuelve a preguntar por todas las demás, que no han cambiado."""
    d = llamar(instrucciones, texto, modelo, 1, logprobs=True, top_logprobs=20)
    if not d.get("logprobs"):
        raise ErrorGhost("esta versión de Ollama no da probabilidades; actualízala")
    return {x["token"].strip(): x["logprob"] for x in reversed(d["logprobs"][0]["top_logprobs"])}


def pesar(vueltas, calma):
    """Pesos que suman 1. Rotar las opciones anula la ventaja de la posición; `calma` rebaja el exceso de seguridad."""
    medias = [sum(v) / len(v) / calma for v in zip(*vueltas)]
    e = [math.exp(m - max(medias)) for m in medias]
    return [x / sum(e) for x in e]


ELIGE = """Eres lector editorial. Lees una novela a medias y dices cuál de las opciones es más probable que ocurra,
según lo que ha pasado, cómo son los personajes y lo que está en juego. Responde solo con la letra."""
# El modelo se cree demasiado seguro: 8 reparte los pesos para que se puedan comparar. No es una probabilidad
# calibrada: miden lo previsible, no lo que hará el autor.
CALMA = 8

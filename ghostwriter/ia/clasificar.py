"""De lo que cuenta el autor («algo triste para mi abuelo, que rime») a qué clase de texto quiere y qué pide para él.

El modelo solo propone: lo confirma el autor. Va de lo general a lo particular: primero elige entre todas las clases, y
después baja por el árbol desde el género de la que ha elegido.

Lo que pide el autor (el tono, quién lo cuenta) se queda con sus palabras. El modelo escribe de más en cuanto se le deja,
así que solo puede señalar trozos del encargo, y después dice qué es cada uno. Lo largo y la forma no necesitan modelo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.aun_no import AUN_NO
from ghostwriter.catalogo.piezas import FECHAR, NARRAR, VERSIFICAR
from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import lista, obj, uno_de
from ghostwriter.lenguaje import cantidades, versos
from ghostwriter.lenguaje.sintaxis import llano

RESPONDE = "Lees el encargo de un autor. Responde solo con la letra."
LEE = "Lees una frase. Responde solo con la letra."
QUE_DICE = "¿Qué dice el encargo?"  # medida contra otras cuatro: es la que mejor separa «algo sobre el mar»
DICE_LA_CLASE = (
    "dice qué escribir: nombra una clase de texto (cuento, novela, poema, ensayo, carta…) o cuenta lo que pasa en él"
)
DICE_EL_TEMA = "solo dice un tema"
QUE_HACE = (
    "¿Qué hace esa frase?"  # medida contra otras seis: reconoce diez de doce historias, y casi nunca duda de un encargo
)
PIDE, CUENTA = "pide {} y dice de qué trata", "cuenta algo que le pasa a alguien o a algo"
ES_HISTORIA = 0.9  # a partir de aquí, se le cree
ELIGE = "Dices qué clase de texto pide un autor. Elige la más concreta que encaje.\nClases:\n"
QUE_CLASE = "¿Qué clase de texto pide el autor?"
NINGUNA = "ninguna de esas en particular, o no lo dice"
SIN_MAS = "{}, sin más: no dice de qué tipo"  # si ya ha nombrado su género, acierta más que con «ninguna»
SENALA = """Lees el encargo de un autor y copias, tal cual, los trozos que dicen CÓMO quiere el texto: cómo tiene que sonar,
quién lo cuenta, con qué lenguaje, cómo son las frases, qué tiene que conseguir en quien lo lee. Cada trozo, lo más corto
posible. De qué trata no se copia. Si no dice nada de eso, la lista va vacía."""
QUE_ES = "¿Qué dice «{trozo}» en ese encargo?"
DIMENSION = {
    "tono": "cómo tiene que sonar: triste, irónico, divertido, tierno, serio",
    "voz": "quién cuenta la historia, o en qué persona",
    "registro": "con qué lenguaje: formal, sencillo, de la calle, de un lugar",
    "estilo": "cómo son las frases: cortas, sin adjetivos, sin adornos",
    "proposito": "qué tiene que conseguir en quien lo lee: que dude, convencerlo",
}
CON_VARIAS_PALABRAS = {"voz", "proposito"}  # «irónico» puede ser un tono, pero no un propósito
NADA = "nada de eso: es el tema, lo que pasa, para quién es, lo largo o la clase de texto"
# «Contado por el perro», «desde una panadera». Sin esto, el modelo toma por narrador a cualquier personaje
ALGUIEN_CUENTA = re.compile(r"\b(cont|cuent|narr|desde|voz|habl|persona\b)")
# Quien empieza así ya ha dicho para qué es el texto, aunque no nombre su clase: «reclamar al gimnasio que…»
PARA_ALGO = re.compile(
    r"\W*(?:(?:quiero|quisiera|necesito|tengo que|hay que|para)\s+)?"
    r"(?:reclamar|quejar|solicitar|pedir|avisar|responder|contestar|agradecer|devolver|explicar|como\s+(?:se\s+)?\w+"
    r"|anunciar|vender|alquilar|brindar|felicitar|despedir|dar las gracias)"
)
LO_PIDE = re.compile(  # «quiero escribir una…», «mi…»: lo que va delante del nombre
    r"^\W*(?:(?:quiero|quisiera|necesito|escrib\w+|haz\w*|hacer|redact\w+)\s+)*(?:(?:un|una|unos|unas|dos|tres|el|la|los|las|mis?|otr[oa])\s+)?"
)
SEGURO = (
    r"\W*$|\s*[,.:;(]|\s+(?:sobre|para)\b"  # «una carta para…» ya no puede ser una carta que aparece en una historia
)
DE_LOS_SUYOS = r"\s+de\s+(?:mis?|nuestr[oa]s?)\b"  # «la vida de mi padre» no es una historia inventada
TROZOS, PALABRAS = 4, 8  # cuántos señala como mucho, y lo largo que puede ser uno
ARTICULOS = frozenset("un una unos unas el la los las sea escribe escribeme hazme haz quiero necesito".split())
SUELTAS = ARTICULOS | frozenset("de que con en y muy algo pero lo".split())
DE_CUALQUIERA = frozenset("texto historia libro columna trabajo".split())  # los demás nombres los dice el catálogo


@dataclass(frozen=True)
class Encargo:
    clase: str | None = None  # la clave de una clase del catálogo; None si no está claro o aún no se sabe escribir
    forma: str | None = None  # la de un poema
    aun_no: str | None = None  # la clave en AUN_NO, si es de esas
    dichos: dict = field(default_factory=dict)  # dimensión -> las palabras del autor
    medidas: dict = field(default_factory=dict)  # unidad -> (cuánto, las palabras del autor)


def leer(cuenta, modelo=ollama.MODELO):
    """El Encargo de lo que cuenta el autor."""
    clase, forma, medidas = None, None, cantidades.leer(cuenta)
    nombrada, es_historia = _lo_que_nombra(cuenta, modelo)
    if (
        nombrada
        or es_historia
        or _nombra_una_clase(cuenta)
        or _cual(QUE_DICE, cuenta, [DICE_LA_CLASE, DICE_EL_TEMA], modelo) == 0
    ):
        elegida = nombrada or _de_golpe(cuenta, medidas, modelo, es_historia)
        if elegida in AUN_NO:
            return Encargo(aun_no=elegida)
        linaje = CATALOGO.linaje(elegida)
        genero = next(clase for clase in linaje if not clase.agrupa)
        desde, ninguna = (linaje[-1], SIN_MAS.format(linaje[-1].nombre)) if nombrada else (genero, NINGUNA)
        clase = _bajar(desde, cuenta, medidas, modelo, ninguna)
        if VERSIFICAR in genero.usa:
            forma = versos.nombrada(cuenta) or linaje[-1].fija.get("forma")  # las de los poemas le valen a una canción
    return Encargo(clase, forma, None, _como_lo_quiere(cuenta, medidas, modelo), medidas)


def _cual(pregunta, cuenta, opciones, modelo):
    """El puesto de la opción que elige."""
    pesos = ollama.pesar(ollama.sondear(pregunta, f"El autor pide: «{cuenta}»", opciones, modelo, RESPONDE), 1)
    return pesos.index(max(pesos))


# Qué clase de texto es


def _lo_que_nombra(cuenta, modelo):
    """(la clase que pide, si es una historia). «Una nota de prensa del festival» la pide: lo que ya ha dicho no se
    pregunta. «Una carta aparece en un cajón» no pide una carta: cuenta lo que pasa."""
    clave, seguro = por_su_nombre(cuenta)
    if clave is None or seguro or _es_para(NARRAR, clave):
        return clave, False
    opciones = [PIDE.format(_es(clave)), CUENTA]
    pesos = ollama.pesar(ollama.sondear(QUE_HACE, f"El autor escribe: «{cuenta}»", opciones, modelo, LEE), 1)
    return (None, True) if pesos[1] > ES_HISTORIA else (clave, False)


def por_su_nombre(cuenta):
    """(la clave de la clase con la que empieza, si es seguro que la pide)"""
    nombres, dicho = dict(_como_se_llaman()), LO_PIDE.sub("", llano(cuenta))
    for nombre in sorted(nombres, key=len, reverse=True):  # «canción de cuna» antes que «canción»
        if empieza := re.match(rf"{re.escape(nombre)}(?:e?s)?\b", dicho):
            clave, sigue = nombres[nombre], dicho[empieza.end() :]
            return clave, bool(re.match(SEGURO, sigue) or _es_para(FECHAR, clave) and re.match(DE_LOS_SUYOS, sigue))
    return None, False


def _es_para(capacidad, clave):
    return clave in CATALOGO.clases and any(capacidad in clase.usa for clase in CATALOGO.linaje(clave))


def _es(clave):
    """«una carta»"""
    return AUN_NO[clave][0] if clave in AUN_NO else CATALOGO.clases[clave].es


def _como_se_llaman():
    """(nombre, clave) de cada clase, con todos los suyos. Si una madre y su hija se llaman igual, después va la hija."""
    yield from ((llano(es.split(" ", 1)[1]), clave) for clave, (es, _) in AUN_NO.items())
    for clase in CATALOGO.clases.values():
        if clase.agrupa or "forma" in clase.fija:
            continue
        del_genero = clase.nombre.split(" o ") if _es_genero(clase) else ()
        yield from (
            (nombre, clase.clave) for nombre in {*map(llano, [clase.es.split(" ", 1)[1], *clase.se_dice, *del_genero])}
        )


def _nombra_una_clase(cuenta):
    """«Un haiku de la lluvia» ya lo dice: no hay que preguntárselo al modelo. «Reclamar al banco», también."""
    return bool(PARA_ALGO.match(llano(cuenta))) or any(_nombra(cuenta, nombre) for nombre in _nombres())


def _nombra(cuenta, nombre):
    return bool({nombre, f"{nombre}s", f"{nombre}es"} & set(re.findall(r"\w+", llano(cuenta))))


def _nombres():
    """«Cuento o relato» -> cuento, relato; «Soneto» -> soneto; «una novela de misterio» -> novela. «Un texto para vender»
    no nombra ninguna."""
    con_nombre = [clase.nombre for clase in CATALOGO.clases.values() if _es_genero(clase) or "forma" in clase.fija]
    se_dicen = [*(clase.es for clase in CATALOGO.clases.values() if clase.es), *(es for es, _ in AUN_NO.values())]
    nombres = [una for nombre in con_nombre for una in nombre.split(" o ")] + [es.split(" ", 1)[1] for es in se_dicen]
    return {llano(nombre).split()[0] for nombre in nombres} - {"texto"}


def _es_genero(clase):
    return not clase.agrupa and CATALOGO.linaje(clase.clave)[-2].agrupa


def _puede_ser(clase, cuenta, medidas):
    """Lo que se distingue por lo corto (un microrrelato) lo es si lo dice el autor: para el modelo, todos los cuentos."""
    tope = clase.fija.get("palabras")
    if tope is None or _nombra(cuenta, llano(clase.nombre)):
        return True
    largo = cantidades.en_palabras(medidas)
    return largo is not None and tope.cabe(round(largo[0]))


def _de_golpe(cuenta, medidas, modelo, es_historia=False):
    posibles = [c for c in CATALOGO.clases.values() if not c.agrupa and _puede_ser(c, cuenta, medidas)]
    clases = {clase.clave: f"{clase.nombre}. {clase.dice}" for clase in posibles}
    clases |= {clave: que_es for clave, (_, que_es) in AUN_NO.items()}
    if es_historia:
        clases = {clave: dice for clave, dice in clases.items() if _es_para(NARRAR, clave)}
    manda = ELIGE + "\n".join(f"{clave}: {dice}" for clave, dice in clases.items())
    return ollama.pedir(manda, cuenta, obj(clase=uno_de(clases)), modelo)["clase"]


def _bajar(clase, cuenta, medidas, modelo, ninguna):
    """La más particular que encaja, desde esa. Las formas de un poema no cuentan: una elegía puede ser un soneto."""
    de_ella = [hija for hija in CATALOGO.hijas(clase.clave) if "forma" not in hija.fija]
    hijas = [hija for hija in de_ella if _puede_ser(hija, cuenta, medidas)]
    if not hijas:
        return clase.clave
    cual = _cual(QUE_CLASE, cuenta, [*(f"{hija.nombre}: {hija.dice}" for hija in hijas), ninguna], modelo)
    return clase.clave if cual == len(hijas) else _bajar(hijas[cual], cuenta, medidas, modelo, NINGUNA)


# Cómo lo quiere


def _como_lo_quiere(cuenta, medidas, modelo):
    """{dimensión: las palabras del autor}"""
    de_lo_largo = " ".join(dice for _, dice in medidas.values())
    esquema = obj(trozos=lista(uno_de(_trozos(cuenta)), TROZOS))
    dichos = {}
    for trozo in dict.fromkeys(map(_pelar, ollama.pedir(SENALA, cuenta, esquema, modelo)["trozos"])):
        if not trozo or trozo in de_lo_largo:
            continue
        pueden = [dimension for dimension in DIMENSION if " " in trozo or dimension not in CON_VARIAS_PALABRAS]
        opciones = [*(DIMENSION[dimension] for dimension in pueden), NADA]
        cual = _cual(QUE_ES.format(trozo=trozo), cuenta, opciones, modelo)
        if cual < len(pueden):
            dichos.setdefault(pueden[cual], trozo)
    if not ALGUIEN_CUENTA.search(llano(dichos.get("voz", ""))):
        dichos.pop("voz", None)
    return dichos


def _trozos(cuenta):
    """Todo lo que se puede señalar: de una a ocho palabras seguidas, sin saltar un punto ni una coma."""
    frases = [frase.split() for frase in re.split(r"[.,;:()!?¡¿\n]+", cuenta)]
    return list(
        dict.fromkeys(
            " ".join(frase[desde:hasta])
            for frase in frases
            for desde in range(len(frase))
            for hasta in range(desde + 1, min(desde + PALABRAS, len(frase)) + 1)
        )
    )


def _pelar(trozo):
    """Sin lo que solo dice la clase de texto: de «un ensayo formal», «formal»."""
    palabras, nombres = (
        trozo.split(),
        DE_CUALQUIERA | _nombres() | {nombre.split()[0] for nombre, _ in _como_se_llaman()},
    )
    nombres |= {f"{nombre}s" for nombre in nombres}
    while palabras and llano(palabras[0]) in nombres | ARTICULOS:
        palabras.pop(0)
    while palabras and llano(palabras[-1]) in nombres | SUELTAS:
        palabras.pop()
    return " ".join(palabras)

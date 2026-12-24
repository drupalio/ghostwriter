"""Limpiar, partir y corregir la prosa que escribe el modelo."""

from __future__ import annotations

import re

from ghostwriter.arnes.texto import ESTRUCTURA
from ghostwriter.lenguaje import frases

FIN_DE_FRASE = re.compile(r"(?<=[.!?…])\s+(?=[¿¡«\"A-ZÁÉÍÓÚÑ]|—\s*[¿¡«\"A-ZÁÉÍÓÚÑ])")  # «—¿Qué? —dijo» es una
COPIA = 8  # palabras seguidas iguales: ya no es casualidad
CERCA = 4  # frases: a esa distancia, la misma dos veces es un eco
SEPARADOR = re.compile(r"[*_=·~-]{3,}")
TITULO = re.compile(r"(?i)(escena|cap[ií]tulo)\s+[\dIVXLC]+\b")


MARCA = re.compile(r"\s*\[(?:[\d,; y]+|propio)\]")  # las citas de un ensayo: [1]


def en_frases(prosa):
    """La prosa partida en frases: [(párrafo, frase)], sin perder los párrafos."""
    return [
        (n, frase)
        for n, parrafo in enumerate(prosa.split("\n"))
        for frase in FIN_DE_FRASE.split(parrafo.strip())
        if frase
    ]


def sustituir(prosa, cambios):
    """La prosa con las frases {índice: nueva} cambiadas, párrafos incluidos."""
    parrafos = [[] for _ in prosa.split("\n")]
    for indice, (parrafo, frase) in enumerate(en_frases(prosa)):
        parrafos[parrafo].append(cambios.get(indice, frase))
    return _sin_huecos("\n".join(" ".join(filter(None, frases)) for frases in parrafos))


def sin_ecos(prosa):
    """Sin las frases del narrador que ya se han dicho tal cual: el modelo a veces se queda en bucle. Una corta solo
    sobra si está cerca de la otra; en un diálogo, repetir es hablar."""
    puestas, sobran = {}, {}
    for indice, (_, frase) in enumerate(en_frases(prosa)):
        palabras = re.findall(r"\w+", frase.lower())
        antes = puestas.get(tuple(palabras))
        cerca = antes is not None and indice - antes <= CERCA
        if len(palabras) >= 3 and not frase.startswith("—") and antes is not None and (cerca or len(palabras) >= COPIA):
            sobran[indice] = ""
        puestas[tuple(palabras)] = indice
    return sustituir(prosa, sobran) if sobran else prosa


def _sin_huecos(texto):
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


# Encontrar la frase de la que habla un aviso


def localizar(prosa, cita, motivo=""):
    """Los índices (en en_frases(prosa)) de las frases que toca una cita: un trozo literal, con «…» en los bordes, o
    una lista de palabras sueltas («lentamente, finalmente»). Vacío si no se encuentra."""
    seguidas = [" ".join(MARCA.sub("", frase).split()) for _, frase in en_frases(prosa)]
    buscado = " ".join((cita or "").strip().strip("…").strip().split())
    if not buscado:
        return []
    donde = " ".join(seguidas).find(buscado)
    if donde >= 0:
        return _que_toca(seguidas, donde, donde + len(buscado), motivo)
    palabras = [palabra.strip() for palabra in buscado.split(",") if palabra.strip()]
    if len(palabras) > 1 and all(len(palabra.split()) <= 3 for palabra in palabras):
        alguna = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, palabras))})(?!\w)", re.I)
        return [indice for indice, frase in enumerate(seguidas) if alguna.search(frase)]
    return []


def _que_toca(seguidas, desde, hasta, motivo):
    """Las frases que ocupan ese trozo. Las citas llevan algo de contexto: una vecina solo cuenta si entra buena parte
    de ella. Si el motivo dice qué falla («andén» sale dos veces), solo las que lo contienen."""
    solape, inicio = {}, 0
    for indice, frase in enumerate(seguidas):
        solape[indice] = min(inicio + len(frase), hasta) - max(inicio, desde)
        inicio += len(frase) + 1
    tocadas = [indice for indice, letras in solape.items() if letras > 0]
    dichas = [dicha.lower() for dicha in re.findall(r"«([^»]{2,60})»", motivo or "")]
    return (
        [indice for indice in tocadas if any(dicha in seguidas[indice].lower() for dicha in dichas)]
        or [indice for indice in tocadas if solape[indice] >= min(len(seguidas[indice]) * 0.6, 30)]
        or [max(solape, key=solape.get)]
    )


# Copias de otra escena


def copiadas(prosa, otras):
    """Las frases de la prosa que entran en ocho palabras seguidas iguales a las de otra escena: [(frase, escena)]."""
    dichas = {}
    for escena, texto in otras.items():
        for trozo in _trozos(re.findall(r"\w+", texto.lower())):
            dichas.setdefault(trozo, escena)
    todas = [frase for _, frase in en_frases(prosa)]
    palabras = [(palabra, n) for n, frase in enumerate(todas) for palabra in re.findall(r"\w+", frase.lower())]
    halladas = {}  # el trozo puede ocupar varias frases cortas
    for i, trozo in enumerate(_trozos([palabra for palabra, _ in palabras])):
        if trozo in dichas:
            for _, n in palabras[i : i + COPIA]:
                halladas.setdefault(n, dichas[trozo])
    return [(todas[n], escena) for n, escena in sorted(halladas.items())]


def _trozos(palabras):
    """Todas las tiras de ocho palabras seguidas, en orden."""
    return [" ".join(palabras[i : i + COPIA]) for i in range(len(palabras) - COPIA + 1)]


# Hablar con el modelo


def para_el_modelo(hallazgo, historia):
    """Un hallazgo de la revisión dicho para el que escribe: sin la sintaxis de las anotaciones (que acabaría copiada
    en la prosa), y con la cita como sitio que arreglar cuando el arreglo cabe en esa frase."""
    tipo, motivo, cita = hallazgo.get("tipo"), hallazgo.get("motivo", ""), hallazgo.get("cita") or None
    hecho = re.search(r"«([^»]+)»", motivo)
    if tipo == "sin anotar" and hecho:
        sobra = frases.de_linea(hecho[1], historia)
        motivo = (
            f"Esta frase cuenta algo que no toca en esta escena ({sobra}): que no "
            "lo cuente, como mucho que lo insinúe; si sobra, devuélvela vacía."
        )
    elif tipo == "auditor" and hecho:
        falta = frases.de_linea(hecho[1], historia)
        motivo, cita = f"La escena tiene que contar esto y no queda claro: {falta}.", None
    return {"motivo": motivo, "cita": cita}


def limpiar_prosa(texto):
    """Solo la prosa: fuera títulos, números de escena, separadores, anotaciones, negritas y el razonamiento."""
    texto = re.sub(r"(?s)<think>.*?</think>", "", texto or "")
    texto = re.sub(r"\[\[[^\]]*\]\]", "", texto)
    texto = "\n".join(linea.rstrip() for linea in texto.strip().split("\n") if not _no_es_prosa(linea.strip()))
    texto = re.sub(r"\*\*(.+?)\*\*", r"\1", texto)
    texto = re.sub(r"(?<=\S)[ \t]{2,}", " ", texto)
    texto = "\n".join(linea.replace("*", "") if linea.count("*") % 2 else linea for linea in texto.split("\n"))
    return _sin_huecos(texto)


def _no_es_prosa(linea):
    return bool(
        linea.startswith("::")
        or ESTRUCTURA.match(linea)
        or SEPARADOR.fullmatch(linea.replace(" ", ""))
        or (TITULO.match(linea) and len(linea) < 80)
    )

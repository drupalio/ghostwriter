"""Qué parte de una idea pasa de verdad en la escena, y qué parte solo se teme, se promete, se cuenta o se supone.

«Inés teme que Mateo hable» no pone a Mateo en la escena. En español eso se ve en la construcción, y es más de fiar que
preguntárselo a un modelo pequeño."""

from __future__ import annotations

import re

DICE_O_PIENSA = """teme cree finge sueña imagina promete jura asegura espera sospecha piensa supone quiere desea sabe
    recuerda dice cuenta confiesa revela confía admite niega explica escribe contesta responde grita insiste repite avisa
    advierte anuncia descubre averigua comprende entiende oye lee pregunta pide exige ordena ruega convence entera
    acusa contarle decirle confesarle contar decir confesar explicarle""".split()
QUE = "que si quién quiénes dónde cómo cuándo cuánto qué por".split()  # «pregunta por Clara»: tampoco está
NO_PASA = [
    # «le jura a Clara que Tomás no murió en la torre»
    rf"\b(?:{'|'.join(DICE_O_PIENSA)})n?\b(?: (?!(?:que|si)\b)[^\s,.;:]+){{0,6}}? (?P<no>(?:{'|'.join(QUE)})\b[^,.;?!]*)",
    r"\b(?P<no>para (?:que )?[^,.;?!]*)",  # «para que Clara vuelva a Valdemora»
    r"\b(?P<no>(?:en vez|en lugar|antes|lejos) de [^,.;?!]*)",  # «en vez de ir a la finca»
]
PROPONE = r"^\W*(?:y si|qué tal si|qué pasa si|qué pasaría si|imagina que|supongamos que)\s+"  # «¿Y si Vidal muere?»
SI_FUERA = r"[ae](?:ra|se)[sn]?$"  # «si muriera», «si llamase»
SERIA = r"(?:[aeid]|hab|sab|cab)ría(?:s|n|mos)?$"  # «se quedaría», «tendría»
NO_SON_VERBO = set(
    """cara cámara hora ahora manera madera escalera primera cartera carretera espera frase clase base quería querían
    librería panadería tubería avería batería galería lotería portería tontería""".split()
)


def propuesta(texto):
    """La idea sin el «¿y si…?» con el que se propone: «¿Y si Vidal muere?» propone que muera."""
    return re.sub(PROPONE, "", " ".join(texto.split()), flags=re.I)


def lo_que_pasa(texto):
    """La idea con lo que no pasa en blanco: todo lo demás sigue en su sitio."""
    texto = propuesta(texto)
    frases = re.split(r"(?<=[.!?])(?= )", texto)
    texto = "".join(" " * len(frase) if _es_suposicion(frase) else frase for frase in frases)
    for patron in NO_PASA:
        texto = re.sub(patron, _borrar, texto, flags=re.I)
    return texto


def nada_pasa(texto):
    """¿Se queda sin nada al quitar lo que solo se supone?"""
    return not re.search(r"\w", lo_que_pasa(texto))


def _es_suposicion(texto):
    """«Si Teresa muriera, Irene no volvería»: ni muere nadie ni vuelve nadie."""
    texto = propuesta(texto)
    verbos = [una for una in re.findall(r"(?<!\w)[a-záéíóúñ]\w*", texto) if una not in NO_SON_VERBO]  # sin los nombres
    si_fuera = re.search(r"\bsi\b", texto, re.I) and any(re.search(SI_FUERA, una) for una in verbos)
    return bool(si_fuera) and any(re.search(SERIA, una) for una in verbos)


def _borrar(m):
    empieza, acaba = (sitio - m.start() for sitio in m.span("no"))
    return m[0][:empieza] + " " * (acaba - empieza) + m[0][acaba:]

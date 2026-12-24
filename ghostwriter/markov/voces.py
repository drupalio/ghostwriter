"""Quién habla en cada trozo del texto: el narrador o un personaje."""

from __future__ import annotations

import re

HABLA = re.compile(
    r"\b(?:dijo|preguntó|contestó|respondió|gritó|susurró|murmuró|añadió|repitió|admitió|insistió|explicó|replicó|"
    r"pidió|ordenó|exclamó|contó|aseguró|corrigió|concedió|propuso|quiso saber|llamó|siguió|continuó|empezó|soltó|"
    r"confesó|mintió|anunció|advirtió|recordó|leyó|rió|decía|preguntaba|dice|pregunta|contesta|responde|añade)\b",
    re.I,
)
NARRA, DICE, TODO = "narra", "dice", "todo"


def de_parrafo(parrafo, personajes=(), narrador=None):
    """[(voz, trozo)]. «dice:Clara» solo si el texto lo dice con su verbo («—dijo Clara—»); si no, «dice»."""
    narra = f"{NARRA}:{narrador}" if narrador else NARRA
    if not parrafo.startswith("—"):
        return [(narra, parrafo)]
    trozos = [trozo.strip() for trozo in parrafo.split("—")[1:]]
    incisos = trozos[1::2]
    quien = next(filter(None, (_quien(inciso, personajes) for inciso in incisos)), None)
    voz = f"{DICE}:{quien}" if quien else DICE
    partes = [(narra, _frases_enteras(trozo)) if k % 2 else (voz, trozo) for k, trozo in enumerate(trozos)]
    return [(de, trozo) for de, trozo in partes if re.search(r"\w", trozo)]


def _frases_enteras(inciso):
    """De «dijo Clara. Abrió la puerta.», «Abrió la puerta.»: lo que solo acompaña a la réplica no es una frase."""
    return inciso if inciso[:1].isupper() else inciso.partition(". ")[2]


def _quien(inciso, personajes):
    """El personaje que nombra el inciso, si lleva un verbo de habla: el primero que aparezca detrás del verbo."""
    verbo = HABLA.search(inciso)
    if not verbo:
        return None
    primera = re.split(r"[.;:]", inciso[verbo.end() :])[0]
    donde = {}
    for personaje in personajes:
        m = re.search(rf"\b{re.escape(personaje.split()[0])}\b", primera)
        if m:
            donde.setdefault(m.start(), personaje)
    return donde[min(donde)] if donde else None

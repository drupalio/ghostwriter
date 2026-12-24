"""Comparar frases: si una cita está en el texto y si dos dicen lo mismo."""

from __future__ import annotations

import re

COMILLAS = "«»\"“”'… "
FIN_DE_FRASE = r"(?<=[.!?…])\s"
ARTICULOS = ("el", "la", "los", "las", "un", "una", "su", "de", "del")


# ¿Está en el texto?


def limpia(cita):
    """La cita sin comillas ni espacios de más. Si lleva comillas dentro, su trozo más largo: en el .ghost no caben."""
    return max(" ".join((cita or "").split()).strip(COMILLAS).split('"'), key=len).strip()


def hallada(cita, plano):
    """El trozo del texto que copia la cita, tal como está en él, o None. `plano`: el texto en una sola línea."""
    cita = limpia(cita)
    m = re.search(re.escape(cita), plano, re.IGNORECASE) if cita else None
    return m[0] if m else None


def citada(cita, plano):
    """Como `hallada`, pero con las muy cortas no basta: «ya» está en cualquier texto."""
    return hallada(cita, plano) if len(limpia(cita)) > 3 else None


def situar(cita, plano):
    """La frase de donde sale una cita. Si la IA no la copió exacta, la que comparte casi todas sus palabras."""
    copiada = citada(cita, plano)
    if copiada:
        sigue = plano[plano.index(copiada) + len(copiada) :].split('"')[0]
        return copiada + ("" if copiada[-1] in ".!?…" else re.split(FIN_DE_FRASE, sigue)[0])
    clave = palabras(cita)
    frases = [frase.split('"')[0].strip("—«» ") for frase in re.split(FIN_DE_FRASE, plano)]
    comparte = {frase: len(clave & palabras(frase)) / max(len(clave), 1) for frase in frases}
    mejor = max(frases, key=comparte.get)
    return mejor if comparte[mejor] >= 0.7 and len(clave) > 2 else None


# ¿Dicen lo mismo?


def palabras(texto):
    """El principio de cada palabra con sustancia: así «cavó» y «cavando» se parecen."""
    return {palabra[:5] for palabra in re.findall(r"\w{4,}", texto.lower())}


def parecidas(a, b):
    a, b = palabras(a), palabras(b)
    return bool(a and b) and len(a & b) >= 0.7 * min(len(a), len(b))


def se_rozan(a, b):
    """Comparten al menos dos palabras que pesan y más de la mitad de la más corta: quizá hablan de lo mismo."""
    a, b = palabras(a), palabras(b)
    return len(a & b) >= max(2, 0.6 * min(len(a), len(b)))


def corta(cita):
    """La primera frase basta si la cita se alarga."""
    return re.split(FIN_DE_FRASE, cita)[0] if len(cita) > 90 else cita


def mejor(cita, plano, respuesta):
    """La frase de la escena que más se parece a la respuesta; si ninguna, la cita dada."""
    clave = palabras(respuesta)
    frases = [frase.split('"')[0].strip("—«» ") for frase in re.split(FIN_DE_FRASE, plano)]
    candidata = max(frases, key=lambda frase: len(clave & palabras(frase)))
    gana = len(clave & palabras(candidata)) > len(clave & palabras(corta(cita)))
    return candidata if gana else corta(cita)


# Objetos y relaciones


def raiz(tipo):
    """«hermana de» y «hermano de» -> «herman»."""
    return tipo.split()[0].lower().rstrip("aeos")


def sin_articulos(objeto):
    """Forma comparable: sin artículos ni plural."""
    sueltas = [palabra for palabra in re.findall(r"\w+", objeto.lower()) if palabra not in ARTICULOS]
    return tuple(re.sub(r"(?<=[aeiouáéíóú])s$", "", palabra) for palabra in sueltas)


def nombra(objeto, texto):
    """La frase del texto donde sale el objeto, o None."""
    buscadas = set(sin_articulos(objeto))
    for frase in re.split(r"(?<=[.!?…;])\s+|\n+", texto):
        frase = " ".join(frase.split()).strip('—«»" ')
        # «sobre la mesa» no es un sobre
        limpia = re.sub(r"\bsobre (?=(el|la|los|las|un|una|su|sus|mi|tu|todo|ell)\b)", "", frase, flags=re.IGNORECASE)
        if buscadas and buscadas <= set(sin_articulos(limpia)):
            return frase.split('"')[0]
    return None

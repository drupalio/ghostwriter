"""¿Está una frase, tal cual, en un documento?

Se compara sin contar los espacios ni la forma de las comillas y las rayas: un PDF los cambia por su cuenta. Las palabras,
las tildes y las cifras sí cuentan.
"""

from __future__ import annotations

import functools
import re
import unicodedata

OMITIDO = re.compile(r"\s*[\[(](?:…|\.\.\.)[\])]\s*")  # […] o (…): ahí falta texto, a sabiendas
IGUALES = str.maketrans(
    {**dict.fromkeys("“”„«»‘’'", '"'), **dict.fromkeys("–—‑−", "-"), "…": "...", "\u00ad": None, "\u200b": None}
)


def buscar(frase, documento):
    """Dónde empieza la frase en el texto del documento, o None si no está."""
    sitio = tramo(frase, documento)
    return sitio and sitio[0]


def tramo(frase, documento):
    """(dónde empieza la frase en el documento, dónde acaba), o None si no está. Vale con trozos omitidos: «esto […] y
    esto», si están todos y en ese orden."""
    junto, sitios = _junto(documento.texto)
    desde, primero = 0, None
    trozos = [_comparable(trozo) for trozo in OMITIDO.split(frase)]
    for trozo in filter(None, trozos):
        donde = junto.find(trozo, desde)
        if donde < 0:
            return None
        primero = donde if primero is None else primero
        desde = donde + len(trozo)
    return None if primero is None else (sitios[primero], sitios[desde - 1] + 1)


def pagina(frase, documento):
    """La página en la que empieza la frase; None si no está o el documento no tiene páginas."""
    donde = buscar(frase, documento)
    return None if donde is None else documento.pagina(donde)


def _comparable(texto):
    return _junto.__wrapped__(texto)[0].strip('".')


@functools.lru_cache(maxsize=64)
def _junto(texto):
    """(el texto sin espacios y con todo igualado, de dónde sale cada letra)."""
    letras, sitios = [], []
    for sitio, letra in enumerate(unicodedata.normalize("NFC", texto)):
        for igual in unicodedata.normalize("NFKC", letra).translate(IGUALES).casefold():
            if not igual.isspace():
                letras.append(igual)
                sitios.append(sitio)
    return "".join(letras), sitios

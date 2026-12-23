"""De quién y de qué habla una pregunta, aunque no lo diga con su nombre exacto."""

from __future__ import annotations

import re

from ghostwriter.ia.asistente import textos
from ghostwriter.ia.asistente.textos import FRASES, ORDEN
from ghostwriter.lenguaje import sintaxis
from ghostwriter.saga import referencias
from ghostwriter.saga.formato import DEL_LIBRO

VACIAS = set(
    "llega saber sabe sabia quien donde cuand algun tiene estab hacer puede sobre entre desde hasta despu antes nunca "
    "siemp porqu libro escen".split()
)  # raíces que no dicen de qué se habla
MADRE, PADRE, HIJOS = ("madre",), ("padre",), ("hijo", "hija", "hijos")
NIETOS = ("nieto", "nieta", "nietos")
AL_REVES = {
    **dict.fromkeys(("madre", "padre"), HIJOS),
    "esposa": ("esposo", "marido"),
    "esposo": ("esposa", "mujer"),
    **dict.fromkeys(("tio", "tia"), ("sobrino", "sobrina", "sobrinos")),
    **dict.fromkeys(("abuelo", "abuela"), NIETOS),
    **dict.fromkeys(("hermano", "hermana"), ("hermano", "hermana")),
}  # Ana es madre de Eva: Eva es su hija


def en_minusculas(novela, pregunta):
    """Los personajes que la pregunta nombra sin mayúscula o sin tilde: «el narrador», «rodrigo»."""
    dicho = sintaxis.llano(pregunta)
    return [
        ident
        for ident in novela.de_tipo("personaje")
        if any(
            re.search(rf"(?<!\w){re.escape(sintaxis.llano(nombre))}(?!\w)", dicho) for nombre in novela.nombres(ident)
        )
    ]


def parientes(novela, pregunta, gente):
    """{personaje: palabra}: a quién se refiere «su abuela» cuando la pregunta nombra al nieto. La abuela es la madre
    de la madre o del padre, aunque nadie lo haya anotado."""
    dichas, lazos, hallados = _palabras(pregunta), _lazos(novela), {}
    for ident in gente:
        for pariente, palabras in _familia(lazos, ident):
            if pariente not in gente and dichas & set(palabras):
                hallados.setdefault(pariente, next(palabra for palabra in palabras if palabra in dichas))
    return hallados


def _lazos(novela):
    """{personaje: [(pariente, cómo lo llama)]}, en los dos sentidos."""
    lazos = {}
    for arista in novela.aristas:
        de, con = arista["de"], arista["a"]
        palabra, _, preposicion = sintaxis.llano(arista["tipo"]).rpartition(" ")
        if preposicion == "de" and de.startswith("personaje:") and con.startswith("personaje:"):
            lazos.setdefault(con, []).append((de, (palabra,)))
            lazos.setdefault(de, []).append((con, AL_REVES.get(palabra, ())))
    return lazos


def _familia(lazos, ident):
    """Los parientes directos y, a través de ellos, los abuelos y los nietos."""
    directos = lazos.get(ident, ())
    familia = list(directos)
    for pariente, palabras in directos:
        for lejano, suyas in lazos.get(pariente, ()):
            if palabras in (MADRE, PADRE) and suyas in (MADRE, PADRE):
                familia.append((lejano, ("abuela" if suyas == MADRE else "abuelo",)))
            elif palabras == HIJOS and suyas == HIJOS:
                familia.append((lejano, NIETOS))
    return familia


def tocayos(novela, ident):
    """Los que se llaman igual en otro libro de la saga y no son la misma persona, contándole."""
    if not novela.es_saga:
        return []
    return [otro for otro in novela.de_tipo("personaje") if pila(novela, otro) == pila(novela, ident)]


def pila(novela, ident):
    """El nombre sin el «(libro 2)» que distingue a los tocayos."""
    return DEL_LIBRO.sub("", novela.nodos[ident]["clave"])


def frase_con(novela, ident, nombre):
    """(escena, frase) donde el texto nombra a alguien por primera vez con ese nombre, si está escrito."""
    libros = novela.nombrados.get(novela.nodos[ident]["clave"], {}).get(nombre)
    for escena in novela.lectura:
        if libros and referencias.de_escena(escena)[0] not in libros:
            continue
        prosa = novela.prosa.get(escena) or ""
        m = re.search(rf"[^.!?\n]*(?<!\w){re.escape(nombre)}(?!\w)[^.!?\n]*[.!?]?", prosa)
        if m:
            return escena, textos.recortar(m[0].strip(), 300)
    return None, None


def de_que_trata(novela, pregunta, familia=(), tope=3):
    """Los secretos, hilos, sucesos y objetos de los que habla la pregunta: los que nombra («la venta», «la llave») y,
    de los que son una frase, el que más palabras comparte con ella (dos o más, y no solo nombres de personajes)."""
    dichas = _palabras(pregunta)
    suyas = _raices(" ".join([pregunta, *(novela.nodos[ident]["clave"] for ident in familia)]))
    gente = {raiz for ident in novela.de_tipo("personaje") for raiz in _raices(novela.nodos[ident]["clave"])}
    puntos = {}
    for ident in novela.de_tipo(*FRASES, "objeto"):
        nodo = novela.nodos[ident]
        lo_nombra = sintaxis.llano(nodo["clave"]) in dichas and nodo["tipo"] in ("secreto", "objeto")
        comunes = suyas & _raices(nodo["nombre"]) if nodo["tipo"] in FRASES else set()
        comparte = len(comunes) if len(comunes) > 1 and comunes - gente else 0
        if lo_nombra or comparte:
            puntos[ident] = 3 * lo_nombra + comparte
    return sorted(puntos, key=lambda ident: (-puntos[ident], ORDEN.index(novela.nodos[ident]["tipo"])))[:tope]


def _palabras(texto):
    return set(re.findall(r"\w+", sintaxis.llano(texto)))


def _raices(texto):
    return {palabra[:5] for palabra in re.findall(r"\w{4,}", sintaxis.llano(texto))} - VACIAS

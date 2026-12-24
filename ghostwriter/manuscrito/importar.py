"""De un libro ya escrito, en texto corrido o en Word, a capítulos y escenas."""

from __future__ import annotations

import re

from ghostwriter.manuscrito import leer_word
from ghostwriter.manuscrito.leer_word import SEPARADOR

NUMERO = (
    r"(?:[IVXLCDM]+|\d+|primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|sext[oa]|s[ée]ptim[oa]|octav[oa]|noven[oa]|"
    r"d[ée]cim[oa]|[uú]ltim[oa]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen)"
)
CAPITULO = re.compile(
    rf"^(?:(?:cap[ií]tulo|chapter|letter|carta)\s+{NUMERO}\b.{{0,200}}|(?:ep[ií]logo|epilogue|pr[óo]logo)\b.{{0,60}})$",
    re.IGNORECASE,
)
# «IV», «IV. El regreso» o «IV =El regreso=», pero no una frase inglesa que empieza por «I»
SOLO_NUMERO = re.compile(r"^(?:[IVXLC]+(?:\.?|\. .{1,80}| =.{1,80})|(?:Ep[ií]logo|EP[IÍ]LOGO|Epilogue|EPILOGUE))$")
LARGO = 9000  # caracteres: lo que la IA lee de una vez con holgura


def _trozos(parrafo, tope=2000):
    """Un párrafo que no cabe en una escena, en trozos de frases enteras."""
    if len(parrafo) <= LARGO:
        return [parrafo]
    trozos = [""]
    for frase in re.split(r"(?<=[.!?»”])\s+(?=\S)", parrafo):
        if trozos[-1] and len(trozos[-1]) + len(frase) > tope:
            trozos.append("")
        trozos[-1] += (" " if trozos[-1] else "") + frase
    return trozos


def importar(texto):
    """De un libro en texto corrido a [(título, prosa)], partido por capítulos. Los muy largos, en varias partes."""
    texto = texto.replace("\r\n", "\n").lstrip("\ufeff")
    if m := re.search(r"\*\*\* ?START OF.*?\*\*\*", texto, re.DOTALL):  # avisos de Project Gutenberg
        fin = re.search(r"\*\*\* ?END OF", texto)
        texto = texto[m.end() : fin.start() if fin else None]
    parrafos = [p.strip("\n") for p in re.split(r"\n[ \t]*\n", texto) if p.strip()]
    corto = lambda p: " ".join(p.split()).strip("_=[] ")

    def cortar(patron, por_linea):
        cortes = []
        for i, p in enumerate(parrafos):
            t = corto(p.split("\n")[0] if por_linea else p)
            if patron.match(t) and not re.search(r"\.{4}|\s{2}\d+$", p):
                cortes.append((i, corto(p) if len(p) < 400 else t))
        capitulos = []
        for (i, t), (j, _) in zip(cortes, cortes[1:] + [(len(parrafos), "")]):
            cuerpo = parrafos[i + 1 : j]
            if sum(map(len, cuerpo)) >= 400:  # menos es una línea del índice o la portada de una parte
                capitulos.append((t, cuerpo))
        return capitulos

    capitulos = cortar(CAPITULO, True)
    romanos = cortar(SOLO_NUMERO, False)
    if len(romanos) > len(capitulos):
        capitulos = romanos
    if not capitulos:
        titulos = re.compile(r"^(?=.*[A-ZÁÉÍÓÚÑ]{3})[^a-záéíóúñ]{6,120}$")
        capitulos = cortar(titulos, False) or [("", parrafos)]
    return repartir(capitulos)


TITULO_DE_POEMA = re.compile(r"^#+\s+(.+?)\s*#*$")


def poemas(texto):
    """De unos versos a [("", título, poema)], sin mover ni uno de su línea. Un título (#) o un separador (***) empieza
    otro poema; el que no tiene título se llama como su primer verso."""
    sueltos = [["", []]]
    for linea in texto.replace("\r\n", "\n").lstrip("\ufeff").split("\n"):
        titulo = TITULO_DE_POEMA.match(linea)
        if titulo or SEPARADOR.fullmatch(linea.strip()) or re.fullmatch(r"-{3,}\s*", linea):
            sueltos.append([titulo[1] if titulo else "", []])
        else:
            sueltos[-1][1].append(linea.rstrip())
    salida = []
    for titulo, lineas in sueltos:
        poema = re.sub(r"(?m)^(\*\*\d)", r" \1", "\n".join(lineas).strip("\n"))  # que no parezca un número de poema
        if poema.strip():
            salida.append(("", titulo or poema.strip().split("\n")[0].strip(" .,;:")[:80], poema))
    return salida


def desde_word(ruta):
    """(título, [(capítulo, título, prosa)]) de un .docx, con las escenas muy largas en varias partes."""
    titulo, capitulos, con_titulos = leer_word.leer(ruta)
    if con_titulos:
        return titulo, repartir(capitulos)
    return titulo, importar("\n\n".join(capitulos[0][1]))


def repartir(capitulos):
    """[(capítulo, [párrafos])] -> [(capítulo, título, prosa)]. Un separador (* * *) empieza otra escena del mismo
    capítulo, y las escenas que la IA no puede leer de una vez se parten."""
    escenas = []
    for titulo, parrafos in capitulos:
        corto, partes = titulo[:120], _en_partes(parrafos)
        for n, parte in enumerate(partes, 1):
            cual = f" ({n} de {len(partes)})" if titulo and len(partes) > 1 else ""
            escenas.append((corto, corto + cual, "\n\n".join(parte)))
    return escenas


def _en_partes(parrafos):
    partes = [[]]
    for trozo in (trozo for parrafo in parrafos for trozo in _trozos(parrafo)):
        if SEPARADOR.fullmatch(trozo) or re.fullmatch(r"[\s*\-–—]+", trozo):
            partes.append([])
            continue
        trozo = trozo.strip() if trozo.startswith("    ") else " ".join(trozo.split())
        trozo = re.sub(r"(?m)^(#|\*{3}|-{3}|\*\*\d)", r" \1", trozo)  # que no parezca un título ni un separador
        if partes[-1] and sum(map(len, partes[-1])) + len(trozo) > LARGO:
            partes.append([])
        partes[-1].append(trozo)
    return [parte for parte in partes if parte]

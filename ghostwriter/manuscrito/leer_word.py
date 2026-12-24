"""Lee un .docx: su texto, sus títulos y sus cursivas."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SEPARADOR = re.compile(r"\s*(#|[⁂❦§]|[*∗✱✳~·•]( ?[*∗✱✳~·•])+|[-–—]{3,})\s*")  # #, ***, * * *, ⁂, ~~~, ---
DEL_LIBRO = 0  # el nivel del título del libro; 1, 2… son los de los capítulos


class Parrafo(NamedTuple):
    nivel: int | None  # de título; None si es texto
    texto: str
    letra: int | None = None  # el tamaño mayor, en medios puntos


def leer(ruta):
    """(título, [(título del capítulo, [párrafos])], hay_titulos)."""
    try:
        with zipfile.ZipFile(ruta) as z:
            niveles = _estilos(z)
            cuerpo = ElementTree.fromstring(z.read("word/document.xml")).find(W + "body")
            titulo = _titulo_guardado(z)
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError):
        raise _no_se_lee(ruta) from None
    parrafos = [_parrafo(elemento, niveles) for elemento in cuerpo.iter(W + "p")]
    parrafos = [parrafo for parrafo in parrafos if parrafo.texto]
    if not any(parrafo.nivel for parrafo in parrafos):
        parrafos = _titulos_a_mano(parrafos)
    if parrafos and parrafos[0].nivel == DEL_LIBRO:
        titulo = _sin_marcas(parrafos.pop(0).texto)
    titulo = titulo or Path(ruta).stem
    if any(parrafo.nivel for parrafo in parrafos):
        return titulo, _en_capitulos(parrafos), True
    textos = [parrafo.texto for parrafo in parrafos]
    if any(map(SEPARADOR.fullmatch, textos)):  # sin capítulos, solo escenas separadas por * * *
        return titulo, [("", ["***" if SEPARADOR.fullmatch(texto) else texto for texto in textos])], True
    return titulo, [("", textos)], False


def en_parrafos(ruta):
    """Todo el texto, sin marcas ni capítulos: los párrafos, las tablas y, al final, las notas al pie."""
    textos = []
    try:
        with zipfile.ZipFile(ruta) as z:
            for parte in ("word/document.xml", "word/footnotes.xml", "word/endnotes.xml"):
                if parte == "word/document.xml" or parte in z.namelist():
                    textos += [_parrafo(p, {}).texto for p in ElementTree.fromstring(z.read(parte)).iter(W + "p")]
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, OSError):
        raise _no_se_lee(ruta) from None
    return [_sin_marcas(texto) for texto in textos if texto]


def _no_se_lee(ruta):
    return ValueError(f"no puedo leer {Path(ruta).name}: ¿es un Word (.docx) y está cerrado?")


def _titulo_guardado(z):
    """El título que lleva el archivo en sus propiedades, si lo lleva."""
    try:
        propiedades = ElementTree.fromstring(z.read("docProps/core.xml"))
    except KeyError:
        return None
    return next((dato.text for dato in propiedades if dato.tag.endswith("}title") and dato.text), None)


# Los párrafos


def _estilos(z):
    """{estilo: nivel de título} de los estilos que son de título."""
    try:
        raiz = ElementTree.fromstring(z.read("word/styles.xml"))
    except KeyError:
        return {}
    niveles = {}
    for estilo in raiz.iter(W + "style"):
        nombre = estilo.find(W + "name")
        nombre = "" if nombre is None else nombre.get(W + "val").lower()
        nivel = _nivel_escrito(estilo)
        m = re.fullmatch(r"(heading|título|titulo|überschrift|titre)\s*(\d)", nombre)
        if nombre in ("title", "título", "titulo"):
            nivel = DEL_LIBRO
        elif nivel is None and m:
            nivel = int(m[2])
        if nivel is not None:
            niveles[estilo.get(W + "styleId", "")] = nivel
    return niveles


def _nivel_escrito(elemento):
    """El nivel de esquema que un estilo o un párrafo dice tener. El 9 de Word es «texto normal»."""
    nivel = elemento.find(f"{W}pPr/{W}outlineLvl")
    valor = "" if nivel is None else nivel.get(W + "val", "9")
    return int(valor) + 1 if valor.isdigit() and int(valor) < 9 else None


def _parrafo(elemento, niveles):
    estilo = elemento.find(f"{W}pPr/{W}pStyle")
    nivel = None if estilo is None else niveles.get(estilo.get(W + "val"))
    if nivel is None:
        nivel = _nivel_escrito(elemento)
    letras = [letra.get(W + "val") or "" for letra in elemento.iter(W + "sz")]
    return Parrafo(
        nivel, _texto(elemento).strip(), max((int(letra) for letra in letras if letra.isdigit()), default=None)
    )


def _texto(elemento):
    """El párrafo con *cursiva* y **negrita**. Lo borrado con control de cambios no cuenta."""
    borrados = {tramo for borrado in elemento.iter(W + "del") for tramo in borrado.iter(W + "r")}
    tramos = []
    for tramo in elemento.iter(W + "r"):
        texto = "" if tramo in borrados else "".join(map(_caracteres, tramo))
        if not texto:
            continue
        marca = ("**" if _activo(tramo, "b") else "") + ("*" if _activo(tramo, "i") else "")
        if tramos and tramos[-1][0] == marca:  # Word parte el texto en tramos sin motivo: se juntan
            texto = tramos.pop()[1] + texto
        tramos.append((marca, texto))
    return "".join(_marcar(texto, marca) for marca, texto in tramos)


def _caracteres(pieza):
    if pieza.tag == W + "t":
        return pieza.text or ""
    if pieza.tag in (W + "br", W + "cr") and pieza.get(W + "type") != "page":
        return "\n"
    return {W + "tab": " ", W + "noBreakHyphen": "-"}.get(pieza.tag, "")


def _activo(tramo, propiedad):
    formato = tramo.find(f"{W}rPr/{W}{propiedad}")
    return formato is not None and formato.get(W + "val", "true") not in ("0", "false", "none")


def _marcar(texto, marca):
    """Las marcas no pueden abrazar espacios: «* hola*» no es cursiva."""
    dentro = texto.strip()
    if not marca or not dentro:
        return texto
    antes, _, despues = texto.partition(dentro)
    return f"{antes}{marca}{dentro}{marca[::-1]}{despues}"


def _sin_marcas(texto):
    return re.sub(r"\*+", "", texto).strip()


# Los capítulos


def _titulos_a_mano(parrafos):
    """Sin estilos de título, muchos escriben el capítulo en negrita o con letra más grande."""
    letras = [parrafo.letra for parrafo in parrafos]
    del_texto = max({letra for letra in letras if letra}, key=letras.count, default=None)
    tamanos = {}  # {párrafo que parece un título: su letra, o 0 si solo va en negrita}
    for i, (_, texto, letra) in enumerate(parrafos):
        grande = del_texto and letra and letra > del_texto
        negrita = re.fullmatch(r"\*\*[^*].*[^*]\*\*|\*\*\*.+\*\*\*", texto)
        if _es_corto(texto) and (grande or negrita):
            tamanos[i] = letra if grande else 0
    nivel = {letra: n for n, letra in enumerate(sorted(set(tamanos.values()), reverse=True), 1)}
    con_nivel = [
        parrafo._replace(nivel=nivel[tamanos[i]] if i in tamanos else None) for i, parrafo in enumerate(parrafos)
    ]
    del_mayor = [i for i, parrafo in enumerate(con_nivel) if parrafo.nivel == 1]
    if del_mayor == [0] and len(tamanos) > 1:  # el único con la letra más grande, al principio, es el título del libro
        con_nivel[0] = con_nivel[0]._replace(nivel=DEL_LIBRO)
    return con_nivel if sum(1 for parrafo in con_nivel if parrafo.nivel) > 1 else parrafos


def _es_corto(texto):
    return len(texto) < 120 and "\n" not in texto and not re.search(r"[.,;:]\**$", texto)


def _en_capitulos(parrafos):
    """[(título, [párrafos])]. El nivel de título más alto que se repite marca los capítulos."""
    niveles = [parrafo.nivel for parrafo in parrafos if parrafo.nivel]
    de_capitulo = next((nivel for nivel in sorted(set(niveles)) if niveles.count(nivel) > 1), min(niveles))
    capitulos = []
    for nivel, texto, _ in parrafos:
        if nivel and nivel <= de_capitulo:
            capitulos.append((_sin_marcas(texto), []))
        elif capitulos:  # la dedicatoria, el índice…, lo que va antes del primer capítulo, no cuenta
            capitulos[-1][1].append(_sin_marcas(texto) if nivel else texto)
    return [(titulo, cuerpo) for titulo, cuerpo in capitulos if cuerpo]

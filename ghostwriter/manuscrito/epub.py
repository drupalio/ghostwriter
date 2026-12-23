"""El manuscrito como libro electrónico.

Un EPUB 3 es un zip: «mimetype» sin comprimir y primero, el índice del paquete (content.opf), la tabla de contenidos
(nav.xhtml, y toc.ncx para los lectores antiguos) y un XHTML por capítulo. Lo que se lee es lo mismo que en Word: el texto
sin anotaciones ni notas."""

from __future__ import annotations

import io
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

from ghostwriter.manuscrito import anotaciones, paginas, xhtml
from ghostwriter.manuscrito.xhtml import SEPARADOR, Imagenes, escapar

EPUB = "application/epub+zip"
MEDIOS = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}
XML = '<?xml version="1.0" encoding="UTF-8"?>\n'
CONTENEDOR = (
    XML + '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
    '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>\n'
)
ESTILO_EPUB = """body{margin:0 5%;font-family:serif;line-height:1.5}
h1{font-size:1.5em;text-align:center;margin:2.5em 0 1.5em;font-weight:bold;page-break-after:avoid}
h2,h3,h4{font-size:1.1em;margin:1.5em 0 .8em}
p{margin:0;text-indent:1.3em;text-align:justify}
h1+p,h2+p,h3+p,.separador+p,figure+p,blockquote+p,ul+p,ol+p,pre+p,p.primero{text-indent:0}
.separador{text-align:center;text-indent:0;margin:1.2em 0}
blockquote{margin:1em 1.5em;font-style:italic}
figure{margin:1em 0;text-align:center}
img{max-width:100%}
pre{white-space:pre-wrap;font-size:.9em}
.portada{text-align:center;margin-top:30%}
.portada h1{font-size:2em;margin:0 0 1em}
.portada .autor{text-align:center;text-indent:0;font-size:1.2em}"""


class Libro(NamedTuple):
    titulo: str
    autor: str
    idioma: str
    ident: str
    fecha: datetime


class Pagina(NamedTuple):
    archivo: str
    titulo: str | None  # con el que sale en el índice
    html: str


def a_epub(texto, titulo, autor="", leer_imagen=lambda direccion: None, idioma="es", ahora=None, ident=None):
    """El manuscrito como libro electrónico. Devuelve (bytes del .epub, imágenes que no se pudieron meter)."""
    titulo, autor = " ".join(titulo.split()) or "Sin título", " ".join((autor or "").split())
    ident = ident or f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'ghostwriter:' + titulo + '|' + autor)}"
    libro = Libro(titulo, autor, idioma, ident, ahora or datetime.now(timezone.utc))
    imagenes = Imagenes(leer_imagen)
    capitulos = _capitulos(libro, anotaciones.limpiar(texto), imagenes)
    paginas_del_libro, fotos = [_portada(libro), *capitulos], sorted(imagenes.dentro.values())
    archivos = {
        "META-INF/container.xml": CONTENEDOR,
        "OEBPS/content.opf": _paquete(libro, paginas_del_libro, fotos),
        "OEBPS/nav.xhtml": _indice(libro, capitulos),
        "OEBPS/toc.ncx": _indice_antiguo(libro, capitulos),
        "OEBPS/estilo.css": ESTILO_EPUB,
        **{f"OEBPS/{pagina.archivo}": pagina.html for pagina in paginas_del_libro},
        **{f"OEBPS/{ruta}": datos for ruta, datos in fotos},
    }
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), EPUB, compress_type=zipfile.ZIP_STORED)
        for ruta, datos in archivos.items():
            z.writestr(ruta, datos)
    return salida.getvalue(), imagenes.faltan


# Las páginas


def _portada(libro):
    autor = f'<p class="autor">{escapar(libro.autor)}</p>' if libro.autor else ""
    cuerpo = f'<div class="portada"><h1>{escapar(libro.titulo)}</h1>{autor}</div>'
    return Pagina("portada.xhtml", None, _pagina(libro, libro.titulo, cuerpo, "titlepage"))


def _capitulos(libro, texto, imagenes):
    """Cada título ## empieza uno; lo que va antes del primero es el comienzo, sin título."""
    capitulos = []
    for capitulo, prosa, escena in paginas.en_orden(texto):
        if not capitulos or capitulo != capitulos[-1][0]:
            capitulos.append((capitulo, []))
        capitulos[-1][1].append((prosa, escena))
    if not capitulos:
        raise ValueError("el manuscrito no tiene texto")
    sin_titulo = "Comienzo" if len(capitulos) > 1 else libro.titulo
    salida = []
    for n, (capitulo, prosas) in enumerate(capitulos, 1):
        cuerpo = [f"<h1>{xhtml.en_linea(capitulo, imagenes)}</h1>"] if capitulo else []
        tras_escena = False
        for prosa, escena in prosas:
            if escena and tras_escena:
                cuerpo.append(SEPARADOR)
            cuerpo.append(xhtml.bloques(prosa, imagenes))
            tras_escena = escena
        titulo = capitulo or sin_titulo
        html = _pagina(libro, titulo, "\n".join(cuerpo), "chapter")
        salida.append(Pagina(f"capitulo-{n:03}.xhtml", titulo, html))
    return salida


def _pagina(libro, titulo, cuerpo, tipo=None):
    seccion = f' epub:type="{tipo}"' if tipo else ""
    return (
        XML + "<!DOCTYPE html>\n"
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
        f'xml:lang="{libro.idioma}" lang="{libro.idioma}">\n'
        f'<head><meta charset="UTF-8"/><title>{escapar(titulo)}</title>'
        '<link rel="stylesheet" type="text/css" href="estilo.css"/></head>\n'
        f"<body><section{seccion}>\n{cuerpo}\n</section></body></html>\n"
    )


# Los índices


def _indice(libro, capitulos):
    entradas = "".join(
        f'<li><a href="{capitulo.archivo}">{escapar(capitulo.titulo)}</a></li>' for capitulo in capitulos
    )
    return _pagina(
        libro,
        "Índice",
        f'<nav epub:type="toc" id="toc"><h1>Índice</h1><ol>{entradas}</ol></nav>\n'
        '<nav epub:type="landmarks" hidden=""><ol>'
        '<li><a epub:type="titlepage" href="portada.xhtml">Portada</a></li>'
        f'<li><a epub:type="bodymatter" href="{capitulos[0].archivo}">Comienzo</a></li></ol></nav>',
    )


def _indice_antiguo(libro, capitulos):
    entradas = "".join(
        f'<navPoint id="p{n}" playOrder="{n}"><navLabel><text>{escapar(capitulo.titulo)}</text></navLabel>'
        f'<content src="{capitulo.archivo}"/></navPoint>'
        for n, capitulo in enumerate(capitulos, 1)
    )
    return (
        XML + '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
        f'<head><meta name="dtb:uid" content="{escapar(libro.ident)}"/><meta name="dtb:depth" content="1"/>'
        '<meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>'
        f"<docTitle><text>{escapar(libro.titulo)}</text></docTitle><navMap>{entradas}</navMap></ncx>\n"
    )


def _paquete(libro, paginas_del_libro, fotos):
    """Qué archivos lleva el libro y en qué orden se leen."""
    autor = f"<dc:creator>{escapar(libro.autor)}</dc:creator>" if libro.autor else ""
    de_paginas = "".join(
        f'<item id="x{n}" href="{pagina.archivo}" media-type="application/xhtml+xml"/>'
        for n, pagina in enumerate(paginas_del_libro)
    )
    de_fotos = "".join(
        f'<item id="i{n}" href="{escapar(ruta)}" media-type="{MEDIOS[Path(ruta).suffix.lower()]}"/>'
        for n, (ruta, _) in enumerate(fotos)
    )
    orden = "".join(f'<itemref idref="x{n}"/>' for n in range(len(paginas_del_libro)))
    return (
        XML + '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id" '
        f'xml:lang="{libro.idioma}"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="id">{escapar(libro.ident)}</dc:identifier><dc:title>{escapar(libro.titulo)}</dc:title>'
        f"<dc:language>{libro.idioma}</dc:language>{autor}"
        f'<meta property="dcterms:modified">{libro.fecha.strftime("%Y-%m-%dT%H:%M:%SZ")}</meta></metadata><manifest>'
        '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
        '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
        '<item id="estilo" href="estilo.css" media-type="text/css"/>'
        f'{de_paginas}{de_fotos}</manifest><spine toc="ncx">{orden}</spine></package>\n'
    )

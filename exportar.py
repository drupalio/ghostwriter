"""Convierte el manuscrito .md en un Word (.docx) o un libro electrónico (.epub) con formato de novela."""
from __future__ import annotations
import io
import re
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

import anotaciones
import extraer

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
TIPOS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>"""
REL = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{}" Target="{}"/></Relationships>"""


def _estilo(ident, nombre, parrafo, letra, base='<w:basedOn w:val="Normal"/>'):
    defecto = ' w:default="1"' if ident == "Normal" else ""
    return (f'<w:style w:type="paragraph"{defecto} w:styleId="{ident}"><w:name w:val="{nombre}"/>'
            f"{'' if ident == 'Normal' else base}<w:qFormat/><w:pPr>{parrafo}</w:pPr><w:rPr>{letra}</w:rPr></w:style>")


ESTILOS = f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {W}>' + "".join([
    _estilo("Normal", "Normal", '<w:spacing w:line="360" w:lineRule="auto"/><w:ind w:firstLine="425"/>',
            '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
            '<w:sz w:val="24"/><w:lang w:val="es-ES"/>'),
    _estilo("Title", "Title", '<w:spacing w:before="2400" w:after="960"/><w:ind w:firstLine="0"/><w:jc w:val="center"/>',
            '<w:b/><w:sz w:val="40"/>'),
    _estilo("Heading1", "heading 1", '<w:keepNext/><w:spacing w:before="720" w:after="360"/>'
            '<w:ind w:firstLine="0"/><w:outlineLvl w:val="0"/>', '<w:b/><w:sz w:val="30"/>'),
    _estilo("Separador", "Separador", '<w:keepNext/><w:spacing w:before="240" w:after="240"/>'
            '<w:ind w:firstLine="0"/><w:jc w:val="center"/>', ""),
]) + "</w:styles>"


def _parrafo(texto, estilo=None):
    trozos = []
    for t in re.split(r"(\*\*[^*\n]+\*\*|\*[^*\n]+\*)", texto):
        formato = ""
        if re.fullmatch(r"\*\*[^*]+\*\*", t):
            t, formato = t[2:-2], "<w:rPr><w:b/></w:rPr>"
        elif re.fullmatch(r"\*[^*]+\*", t):
            t, formato = t[1:-1], "<w:rPr><w:i/></w:rPr>"
        if t:
            t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)
            trozos.append(f'<w:r>{formato}<w:t xml:space="preserve">{escape(t)}</w:t></w:r>')
    p = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f"<w:p>{p}{''.join(trozos)}</w:p>"


def lectura(texto):
    """Lo que lee el lector, en orden: [(capítulo, prosa, es_escena)]. Las escenas, y también lo que en un manuscrito
    numerado queda fuera de ellas (un epígrafe, una dedicatoria), que no es escena pero se lee: eso no lleva
    separador."""
    titulo = re.match(r"\s*# .*(\n|\Z)", texto)
    desde = titulo.end() if titulo else 0
    titulos = [(m.start(), m[0].lstrip("#").strip()) for m in re.finditer(r"(?m)^#{2,} .*$", texto)]
    capitulo = lambda pos: next((t for i, t in reversed(titulos) if i < pos), "")
    trozos, a = [], desde
    for _, inicio, fin in extraer.tramos(texto):
        trozos.append((a, inicio, False))
        trozos.append((inicio, fin, True))
        a = fin
    trozos.append((a, len(texto), False))
    salida = []
    for inicio, fin, escena in trozos:
        if escena:
            salida.append((capitulo(inicio), texto[inicio:fin], True))
            continue
        # Fuera de las escenas: lo que no es un título ni un separador también se lee.
        pos = inicio
        for linea in texto[inicio:fin].splitlines(keepends=True):
            if re.match(r"#{2,} |\s*((\*\s*){3,}|-{3,})\s*$", linea) or not re.sub(r"^\*\*\d+\.\*\*", "", linea).strip():
                pos += len(linea)
                continue
            if not salida or salida[-1][2] is True or salida[-1][2] != pos - 1:
                salida.append((capitulo(pos), "", pos))
            cap, prosa, _ = salida[-1]
            salida[-1] = (cap, prosa + linea, pos + len(linea) - 1)
            pos += len(linea)
    return [(c, p.strip(), e is True) for c, p, e in salida if p.strip()]


def a_word(texto, titulo):
    texto = anotaciones.limpiar(texto)  # el lector no ve las anotaciones
    cuerpo = [_parrafo(titulo, "Title")]
    previo, antes_escena = None, False
    for capitulo, prosa, escena in lectura(texto):
        if capitulo and capitulo != previo:
            cuerpo.append(_parrafo(capitulo, "Heading1"))
        elif escena and antes_escena:
            cuerpo.append(_parrafo("* * *".replace("*", "∗"), "Separador"))
        previo, antes_escena = capitulo, escena
        cuerpo += [_parrafo(" ".join(p.split())) for p in re.split(r"\n\s*\n", prosa) if p.strip()]
    pagina = ('<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" '
              'w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>')
    doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>'
           + "".join(cuerpo) + pagina + "</w:body></w:document>")
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", TIPOS)
        z.writestr("_rels/.rels", REL.format("officeDocument", "word/document.xml"))
        z.writestr("word/_rels/document.xml.rels", REL.format("styles", "styles.xml"))
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", ESTILOS)
    return salida.getvalue()


# ----------------------------------------------------------------------------------------------------------------- EPUB
# Un EPUB 3 es un zip: «mimetype» sin comprimir y primero, el índice del paquete (content.opf), la tabla de contenidos
# (nav.xhtml, y toc.ncx para los lectores antiguos) y un XHTML por capítulo. Lo que se lee es lo mismo que en Word: el
# texto sin anotaciones ni notas.
EPUB = "application/epub+zip"
MEDIOS = {".png": "image/png", ".jpg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp"}


def _formato(datos):
    """La extensión de una imagen por lo que contiene, no por cómo se llama: una foto HEIC renombrada a .jpg
    no la abre ningún lector, y las tiendas rechazan el libro. None si no es PNG, JPEG, GIF ni WebP."""
    if datos.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if datos.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if datos[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if datos[:4] == b"RIFF" and datos[8:12] == b"WEBP":
        return ".webp"
    return None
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


def _x(t):
    return escape(t, {'"': "&quot;"})


def _xhtml(titulo, cuerpo, idioma, tipo=None):
    seccion = f' epub:type="{tipo}"' if tipo else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" '
            f'xml:lang="{idioma}" lang="{idioma}">\n<head><meta charset="UTF-8"/><title>{_x(titulo)}</title>'
            '<link rel="stylesheet" type="text/css" href="estilo.css"/></head>\n'
            f'<body><section{seccion}>\n{cuerpo}\n</section></body></html>\n')


class _Imagenes:
    """Las imágenes que salen en el texto: se meten en el libro las que existen; las demás se quedan en su texto
    alternativo, porque un EPUB no puede cargar nada de fuera."""

    def __init__(self, leer):
        self.leer, self.dentro, self.faltan = leer, {}, []

    def ruta(self, src):
        src = src.strip()
        if src in self.dentro:
            return self.dentro[src][0]
        datos = None if re.match(r"(?i)^[a-z]+:", src) else self.leer(src)
        tipo = _formato(datos) if datos else None
        if not tipo:
            self.faltan.append(src)
            return None
        nombre = re.sub(r"[^\w.-]+", "-", Path(src).stem) + tipo
        usados = {n for n, _ in self.dentro.values()}
        base, n = nombre, 1
        while f"imagenes/{nombre}" in usados:
            n += 1
            nombre = f"{Path(base).stem}-{n}{Path(base).suffix}"
        self.dentro[src] = (f"imagenes/{nombre}", datos)
        return self.dentro[src][0]


def _en_linea(t, imagenes):
    codigos = []

    def guardar(m):
        codigos.append(m[1])
        return f"\x00{len(codigos) - 1}\x00"

    t = re.sub(r"`([^`\n]+)`", guardar, t)
    # La raya de diálogo no se separa de su palabra al cambiar de línea («luz—.», «—dijo»): unión invisible.
    t = re.sub(r"(?<=\S)—", "\u2060—", t)
    t = re.sub(r"—(?=\S)", "—\u2060", t)
    t = _x(t)

    def imagen(m):
        ruta = imagenes.ruta(m[2].replace("&amp;", "&"))
        if ruta:
            return f'<img src="{_x(ruta)}" alt="{m[1]}"/>'
        return f"<em>{m[1]}</em>" if m[1] else ""

    def enlace(m):
        url = m[2].replace("&amp;", "&")
        return f'<a href="{_x(url)}">{m[1]}</a>' if re.match(r"(?i)^(https?:|mailto:)", url) else m[1]

    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\)", imagen, t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", enlace, t)
    t = re.sub(r"(\*\*\*|___)(.+?)\1", r"<strong><em>\2</em></strong>", t)
    t = re.sub(r"(\*\*|__)(.+?)\1", r"<strong>\2</strong>", t)
    t = re.sub(r"(^|[^\w*])\*(?!\s)(.+?)\*(?!\w)", r"\1<em>\2</em>", t)
    t = re.sub(r"(^|[^\w])_(?!\s)(.+?)_(?!\w)", r"\1<em>\2</em>", t)
    t = re.sub(r"~~(.+?)~~", r"<del>\1</del>", t)
    t = re.sub(r" {2,}\n", "<br/>", t)
    t = re.sub(r"\s*\n\s*", " ", t)
    t = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f]", "", t)
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{_x(codigos[int(m[1])])}</code>", t)


def _bloques(texto, imagenes):
    """El Markdown de una escena en XHTML: párrafos, citas, listas, imágenes sueltas y bloques de código."""
    lineas, salida, i = texto.split("\n"), [], 0
    while i < len(lineas):
        linea = lineas[i]
        if not linea.strip():
            i += 1
            continue
        if linea.startswith("```"):
            fin = next((k for k in range(i + 1, len(lineas)) if lineas[k].startswith("```")), len(lineas))
            salida.append(f"<pre><code>{_x(chr(10).join(lineas[i + 1:fin]))}</code></pre>")
            i = fin + 1
            continue
        m = re.match(r"(#{1,6})\s+(.*)$", linea)
        if m:
            nivel = min(max(len(m[1]), 2), 4)
            salida.append(f"<h{nivel}>{_en_linea(m[2].rstrip('# '), imagenes)}</h{nivel}>")
            i += 1
            continue
        if re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", linea):
            salida.append('<p class="separador">* * *</p>')
            i += 1
            continue
        if re.match(r"\s*>", linea):
            dentro = []
            while i < len(lineas) and re.match(r"\s*>", lineas[i]):
                dentro.append(re.sub(r"^\s*>\s?", "", lineas[i]))
                i += 1
            salida.append(f"<blockquote>{_bloques(chr(10).join(dentro), imagenes)}</blockquote>")
            continue
        m = re.match(r"\s*([-*+]|\d+[.)])\s+", linea)
        if m:
            tipo, elementos = ("ol" if m[1][0].isdigit() else "ul"), []
            while i < len(lineas) and lineas[i].strip():
                m = re.match(r"\s*([-*+]|\d+[.)])\s+(.*)$", lineas[i])
                if m:
                    elementos.append(m[2])
                elif elementos:
                    elementos[-1] += "\n" + lineas[i].strip()
                i += 1
            salida.append(f"<{tipo}>" + "".join(f"<li>{_en_linea(x, imagenes)}</li>" for x in elementos) + f"</{tipo}>")
            continue
        parrafo = []
        while i < len(lineas) and lineas[i].strip() and not lineas[i].startswith("```") \
                and not re.match(r"#{1,6}\s|\s*>|\s*([-*_])(\s*\1){2,}\s*$", lineas[i]):
            parrafo.append(lineas[i])
            i += 1
        sola = re.fullmatch(r"\s*!\[[^\]]*\]\([^)]+\)\s*", "\n".join(parrafo))
        html = _en_linea("\n".join(parrafo), imagenes)
        if html.strip():
            salida.append(f"<figure>{html.strip()}</figure>" if sola and html.startswith("<img") else f"<p>{html}</p>")
    return "\n".join(salida)


def a_epub(texto, titulo, autor="", leer_imagen=lambda src: None, idioma="es", ahora=None, ident=None):
    """El manuscrito como libro electrónico. Devuelve (bytes del .epub, imágenes que no se pudieron meter)."""
    texto = anotaciones.limpiar(texto)
    titulo, autor = " ".join(titulo.split()) or "Sin título", " ".join((autor or "").split())
    imagenes = _Imagenes(leer_imagen)
    # Los capítulos: cada título ## empieza uno; lo que va antes del primero es el comienzo, sin título.
    capitulos = []
    for capitulo, prosa, escena in lectura(texto):
        if not capitulos or capitulo != capitulos[-1][0]:
            capitulos.append((capitulo, []))
        capitulos[-1][1].append((prosa, escena))
    if not capitulos:
        raise ValueError("el manuscrito no tiene texto")
    archivos = []  # (archivo, título para el índice, xhtml)
    portada = (f'<div class="portada"><h1>{_x(titulo)}</h1>'
               + (f'<p class="autor">{_x(autor)}</p>' if autor else "") + "</div>")
    archivos.append(("portada.xhtml", None, _xhtml(titulo, portada, idioma, "titlepage")))
    for n, (capitulo, prosas) in enumerate(capitulos, 1):
        partes = [f"<h1>{_en_linea(capitulo, imagenes)}</h1>"] if capitulo else []
        for k, (prosa, escena) in enumerate(prosas):
            if k and escena and prosas[k - 1][1]:
                partes.append('<p class="separador">* * *</p>')
            partes.append(_bloques(prosa, imagenes))
        nombre = capitulo or ("Comienzo" if len(capitulos) > 1 else titulo)
        archivos.append((f"capitulo-{n:03}.xhtml", nombre, _xhtml(nombre, "\n".join(partes), idioma, "chapter")))
    ahora = ahora or datetime.now(timezone.utc)
    ident = ident or f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'ghostwriter:' + titulo + '|' + autor)}"
    indice = [(a, t) for a, t, _ in archivos if t]
    nav = _xhtml("Índice", '<nav epub:type="toc" id="toc"><h1>Índice</h1><ol>'
                 + "".join(f'<li><a href="{a}">{_x(t)}</a></li>' for a, t in indice) + "</ol></nav>\n"
                 '<nav epub:type="landmarks" hidden=""><ol>'
                 '<li><a epub:type="titlepage" href="portada.xhtml">Portada</a></li>'
                 f'<li><a epub:type="bodymatter" href="{indice[0][0]}">Comienzo</a></li></ol></nav>', idioma)
    ncx = ('<?xml version="1.0" encoding="UTF-8"?>\n<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
           f'<head><meta name="dtb:uid" content="{_x(ident)}"/><meta name="dtb:depth" content="1"/>'
           '<meta name="dtb:totalPageCount" content="0"/><meta name="dtb:maxPageNumber" content="0"/></head>'
           f"<docTitle><text>{_x(titulo)}</text></docTitle><navMap>"
           + "".join(f'<navPoint id="p{i}" playOrder="{i}"><navLabel><text>{_x(t)}</text></navLabel>'
                     f'<content src="{a}"/></navPoint>' for i, (a, t) in enumerate(indice, 1))
           + "</navMap></ncx>\n")
    fotos = sorted(imagenes.dentro.values())
    opf = ('<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id" xml:lang="{idioma}">'
           '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f'<dc:identifier id="id">{_x(ident)}</dc:identifier><dc:title>{_x(titulo)}</dc:title>'
           f"<dc:language>{idioma}</dc:language>" + (f"<dc:creator>{_x(autor)}</dc:creator>" if autor else "")
           + f'<meta property="dcterms:modified">{ahora.strftime("%Y-%m-%dT%H:%M:%SZ")}</meta></metadata><manifest>'
           '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
           '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
           '<item id="estilo" href="estilo.css" media-type="text/css"/>'
           + "".join(f'<item id="x{i}" href="{a}" media-type="application/xhtml+xml"/>'
                     for i, (a, _, _) in enumerate(archivos))
           + "".join(f'<item id="i{i}" href="{_x(r)}" media-type="{MEDIOS[Path(r).suffix.lower()]}"/>'
                     for i, (r, _) in enumerate(fotos))
           + '</manifest><spine toc="ncx">'
           + "".join(f'<itemref idref="x{i}"/>' for i in range(len(archivos))) + "</spine></package>\n")
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), EPUB, compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml",
                   '<?xml version="1.0" encoding="UTF-8"?>\n<container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
                   "</rootfiles></container>\n")
        z.writestr("OEBPS/content.opf", opf)
        z.writestr("OEBPS/nav.xhtml", nav)
        z.writestr("OEBPS/toc.ncx", ncx)
        z.writestr("OEBPS/estilo.css", ESTILO_EPUB)
        for a, _, html in archivos:
            z.writestr(f"OEBPS/{a}", html)
        for r, datos in fotos:
            z.writestr(f"OEBPS/{r}", datos)
    return salida.getvalue(), imagenes.faltan

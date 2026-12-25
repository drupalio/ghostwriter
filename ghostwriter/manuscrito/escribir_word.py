"""El manuscrito como documento de Word."""

from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape

from ghostwriter.manuscrito import anotaciones, notas_al_pie, paginas

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
EN_ALTO = '<w:rPr><w:vertAlign w:val="superscript"/></w:rPr>'
TITULO = re.compile(r"(#{2,6})\s+(.*)")
SALTO = re.compile(r" {2,}\n")
VINETA = re.compile(r"\s*([-*+]|\d+[.)])\s+((?:.|\n)*)")
XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
OFICINA = "application/vnd.openxmlformats-officedocument.wordprocessingml"
RELACION = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
# Las partes del documento, además del texto: {nombre: su tipo}
CON_ESTILOS, CON_NOTAS = ("styles",), ("styles", "footnotes")


def _tipos(piezas):
    dentro = "".join(
        f'<Override PartName="/word/{pieza}.xml" ContentType="{OFICINA}.{tipo}+xml"/>'
        for pieza, tipo in [("document", "document.main"), *((pieza, pieza) for pieza in piezas)]
    )
    return (
        XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        f'<Default Extension="xml" ContentType="application/xml"/>{dentro}</Types>'
    )


def _relaciones(*cuales):
    """cuales: [(tipo, archivo)]."""
    dentro = "".join(
        f'<Relationship Id="rId{n}" Type="{RELACION}/{tipo}" Target="{archivo}"/>'
        for n, (tipo, archivo) in enumerate(cuales, 1)
    )
    return (
        XML + f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{dentro}'
        "</Relationships>"
    )


def _estilo(ident, nombre, parrafo, letra, base='<w:basedOn w:val="Normal"/>'):
    defecto = ' w:default="1"' if ident == "Normal" else ""
    return (
        f'<w:style w:type="paragraph"{defecto} w:styleId="{ident}"><w:name w:val="{nombre}"/>'
        f"{'' if ident == 'Normal' else base}<w:qFormat/><w:pPr>{parrafo}</w:pPr><w:rPr>{letra}</w:rPr></w:style>"
    )


# Un guion va con letra de máquina: así una página dura más o menos un minuto
DE_MAQUINA = '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/>'
ESTILOS = (
    XML
    + f"<w:styles {W}>"
    + "".join(
        [
            _estilo(
                "Normal",
                "Normal",
                '<w:spacing w:line="360" w:lineRule="auto"/><w:ind w:firstLine="425"/>',
                '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
                '<w:sz w:val="24"/><w:lang w:val="es-ES"/>',
            ),
            _estilo(
                "Title",
                "Title",
                '<w:spacing w:before="2400" w:after="960"/><w:ind w:firstLine="0"/><w:jc w:val="center"/>',
                '<w:b/><w:sz w:val="40"/>',
            ),
            _estilo(
                "Heading1",
                "heading 1",
                '<w:keepNext/><w:spacing w:before="720" w:after="360"/>'
                '<w:ind w:firstLine="0"/><w:outlineLvl w:val="0"/>',
                '<w:b/><w:sz w:val="30"/>',
            ),
            _estilo(
                "Heading2",
                "heading 2",
                '<w:keepNext/><w:spacing w:before="480" w:after="240"/>'
                '<w:ind w:firstLine="0"/><w:outlineLvl w:val="1"/>',
                '<w:b/><w:sz w:val="26"/>',
            ),
            _estilo("Lista", "Lista", '<w:spacing w:after="120"/><w:ind w:left="425" w:hanging="425"/>', ""),
            _estilo(
                "Quote", "Quote", '<w:spacing w:before="120" w:after="240"/><w:ind w:left="567" w:firstLine="0"/>', ""
            ),
            _estilo("Accion", "Acción", '<w:spacing w:after="240"/><w:ind w:firstLine="0"/>', DE_MAQUINA),
            _estilo(
                "Encabezado",
                "Encabezado",
                '<w:keepNext/><w:spacing w:before="360" w:after="240"/><w:ind w:firstLine="0"/><w:outlineLvl w:val="0"/>',
                f"<w:b/>{DE_MAQUINA}",
            ),
            _estilo("Personaje", "Personaje", '<w:keepNext/><w:ind w:left="2835" w:firstLine="0"/>', DE_MAQUINA),
            _estilo("Acotacion", "Acotación", '<w:keepNext/><w:ind w:left="2268" w:firstLine="0"/>', DE_MAQUINA),
            _estilo(
                "Dialogo",
                "Diálogo",
                '<w:spacing w:after="240"/><w:ind w:left="1418" w:right="1418" w:firstLine="0"/>',
                DE_MAQUINA,
            ),
            _estilo("Verso", "Verso", '<w:keepLines/><w:spacing w:after="240"/><w:ind w:firstLine="0"/>', ""),
            _estilo(
                "FootnoteText",
                "footnote text",
                '<w:spacing w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/>',
                '<w:sz w:val="20"/>',
            ),
            _estilo(
                "Separador",
                "Separador",
                '<w:keepNext/><w:spacing w:before="240" w:after="240"/><w:ind w:firstLine="0"/><w:jc w:val="center"/>',
                "",
            ),
        ]
    )
    + "</w:styles>"
)


def _parrafo(texto, estilo=None, delante=""):
    trozos = [delante]
    for trozo in re.split(r"(\*\*[^*\n]+\*\*|\*[^*\n]+\*|\[\^\d+\])", texto):
        formato = ""
        if llamada := notas_al_pie.LLAMADA.fullmatch(trozo):
            trozos.append(f'<w:r>{EN_ALTO}<w:footnoteReference w:id="{llamada[1]}"/></w:r>')
            continue
        if re.fullmatch(r"\*\*[^*]+\*\*", trozo):
            trozo, formato = trozo[2:-2], "<w:rPr><w:b/></w:rPr>"
        elif re.fullmatch(r"\*[^*]+\*", trozo):
            trozo, formato = trozo[1:-1], "<w:rPr><w:i/></w:rPr>"
        if trozo:
            trozo = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", trozo))
            trozo = trozo.replace("\n", '</w:t><w:br/><w:t xml:space="preserve">')
            trozos.append(f'<w:r>{formato}<w:t xml:space="preserve">{trozo}</w:t></w:r>')
    propiedades = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f"<w:p>{propiedades}{''.join(trozos)}</w:p>"


def a_word(texto, titulo):
    """Una novela: capítulos, y un separador entre sus escenas."""
    texto = anotaciones.limpiar(texto)  # el lector no ve las anotaciones
    cuerpo = [_parrafo(titulo, "Title")]
    previo, antes_escena = None, False
    for capitulo, prosa, escena in paginas.en_orden(texto):
        if capitulo and capitulo != previo:
            cuerpo.append(_parrafo(capitulo, "Heading1"))
        elif escena and antes_escena:
            cuerpo.append(_parrafo("* * *".replace("*", "∗"), "Separador"))
        previo, antes_escena = capitulo, escena
        cuerpo += [_de_corrido(parrafo) for parrafo in _parrafos(prosa)]
    return _documento(cuerpo)


def publicado_a_word(texto, titulo, en_verso=False):
    """Un texto ya listo para el lector (textos/publicar.py): con títulos ##, notas al pie y versos. `en_verso`: todo
    él, también las estrofas de un verso solo. Una carta va sin título."""
    texto, notas = notas_al_pie.separar(texto)
    cuerpo = [_parrafo(titulo, "Title")] if titulo else []
    for bloque in _parrafos(re.sub(r"\A\s*# .*", "", texto)):
        cuerpo += _bloque(bloque, en_verso)
    return _documento(cuerpo, notas)


def guion_a_word(texto, titulo):
    """Un guion ya listo (textos/guion.py): quien habla, en medio de la página; lo que dice, debajo y con más margen."""
    cuerpo = [_parrafo(titulo, "Title")]
    for bloque in _parrafos(re.sub(r"\A\s*# .*", "", texto)):
        cuerpo += _de_guion(bloque.strip())
    return _documento(cuerpo)


def _de_guion(bloque):
    if titulo := TITULO.fullmatch(bloque):
        return [_parrafo(titulo[2], "Encabezado")]
    quien, *resto = [renglon.strip() for renglon in SALTO.split(bloque)]
    if not re.fullmatch(r"\*\*[^*]+\*\*", quien):
        return [_parrafo(" ".join(bloque.split()), "Accion")]
    *como, dice = resto or [""]
    return [
        _parrafo(quien.strip("*"), "Personaje"),
        *(_parrafo(uno, "Acotacion") for uno in como),
        _parrafo(dice, "Dialogo"),
    ]


def _parrafos(texto):
    return [parrafo for parrafo in re.split(r"\n\s*\n", texto) if parrafo.strip()]


def _bloque(bloque, en_verso=False):
    """Un título, una lista, una cita larga o un párrafo."""
    lineas = [linea.strip() for linea in bloque.strip().split("\n")]
    if titulo := TITULO.fullmatch(lineas[0]):
        resto = "\n".join(lineas[1:])
        return [
            _parrafo(titulo[2], "Heading1" if len(titulo[1]) == 2 else "Heading2"),
            *(_bloque(resto, en_verso) if resto else []),
        ]
    if VINETA.match(lineas[0]):
        return [_vineta(elemento) for elemento in re.split(r"\n(?=\s*(?:[-*+]|\d+[.)])\s)", bloque.strip())]
    if all(linea.startswith(">") for linea in lineas):
        return [_parrafo(" ".join(linea.lstrip("> ") for linea in lineas), "Quote")]
    return [_de_corrido(bloque, en_verso)]


def _de_corrido(parrafo, en_verso=False):
    """Un párrafo; si lleva saltos de línea (dos espacios al final), son versos."""
    renglones = [" ".join(renglon.split()) for renglon in SALTO.split(parrafo.strip())]
    return _parrafo("\n".join(renglones), "Verso" if en_verso or len(renglones) > 1 else None)


def _vineta(elemento):
    marca, dice = VINETA.match(elemento).groups()
    marca = marca if marca[0].isdigit() else "•"
    return _parrafo(" ".join(dice.split()), "Lista", f"<w:r><w:t>{marca}</w:t></w:r><w:r><w:tab/></w:r>")


def _documento(cuerpo, notas=None):
    pagina = (
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" '
        'w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
    )
    piezas = CON_NOTAS if notas else CON_ESTILOS
    archivos = {
        "[Content_Types].xml": _tipos(piezas),
        "_rels/.rels": _relaciones(("officeDocument", "word/document.xml")),
        "word/_rels/document.xml.rels": _relaciones(*((pieza, f"{pieza}.xml") for pieza in piezas)),
        "word/document.xml": f"{XML}<w:document {W}><w:body>{''.join(cuerpo)}{pagina}</w:body></w:document>",
        "word/styles.xml": ESTILOS,
        **({"word/footnotes.xml": _notas(notas)} if notas else {}),
    }
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as archivo:
        for ruta, contenido in archivos.items():
            archivo.writestr(ruta, contenido)
    return salida.getvalue()


def _notas(notas):
    """Las notas al pie. Word pide además dos que no se ven: las rayas que las separan del texto."""
    rayas = "".join(
        f'<w:footnote w:type="{tipo}" w:id="{n}"><w:p><w:r><w:{tipo}/></w:r></w:p></w:footnote>'
        for n, tipo in ((-1, "separator"), (0, "continuationSeparator"))
    )
    numero = f'<w:r>{EN_ALTO}<w:footnoteRef/></w:r><w:r><w:t xml:space="preserve"> </w:t></w:r>'
    suyas = "".join(
        f'<w:footnote w:id="{n}">{_parrafo(dice, "FootnoteText", numero)}</w:footnote>' for n, dice in notas.items()
    )
    return f"{XML}<w:footnotes {W}>{rayas}{suyas}</w:footnotes>"

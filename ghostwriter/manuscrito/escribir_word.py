"""El manuscrito como documento de Word."""

from __future__ import annotations

import io
import re
import zipfile
from xml.sax.saxutils import escape

from ghostwriter.manuscrito import anotaciones, paginas

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
TIPOS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>"""
REL = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/{}" Target="{}"/></Relationships>"""


def _estilo(ident, nombre, parrafo, letra, base='<w:basedOn w:val="Normal"/>'):
    defecto = ' w:default="1"' if ident == "Normal" else ""
    return (
        f'<w:style w:type="paragraph"{defecto} w:styleId="{ident}"><w:name w:val="{nombre}"/>'
        f"{'' if ident == 'Normal' else base}<w:qFormat/><w:pPr>{parrafo}</w:pPr><w:rPr>{letra}</w:rPr></w:style>"
    )


ESTILOS = (
    f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {W}>'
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
                "Separador",
                "Separador",
                '<w:keepNext/><w:spacing w:before="240" w:after="240"/><w:ind w:firstLine="0"/><w:jc w:val="center"/>',
                "",
            ),
        ]
    )
    + "</w:styles>"
)


def _parrafo(texto, estilo=None):
    trozos = []
    for trozo in re.split(r"(\*\*[^*\n]+\*\*|\*[^*\n]+\*)", texto):
        formato = ""
        if re.fullmatch(r"\*\*[^*]+\*\*", trozo):
            trozo, formato = trozo[2:-2], "<w:rPr><w:b/></w:rPr>"
        elif re.fullmatch(r"\*[^*]+\*", trozo):
            trozo, formato = trozo[1:-1], "<w:rPr><w:i/></w:rPr>"
        if trozo:
            trozo = escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", trozo))
            trozos.append(f'<w:r>{formato}<w:t xml:space="preserve">{trozo}</w:t></w:r>')
    propiedades = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
    return f"<w:p>{propiedades}{''.join(trozos)}</w:p>"


def a_word(texto, titulo):
    texto = anotaciones.limpiar(texto)  # el lector no ve las anotaciones
    cuerpo = [_parrafo(titulo, "Title")]
    previo, antes_escena = None, False
    for capitulo, prosa, escena in paginas.en_orden(texto):
        if capitulo and capitulo != previo:
            cuerpo.append(_parrafo(capitulo, "Heading1"))
        elif escena and antes_escena:
            cuerpo.append(_parrafo("* * *".replace("*", "∗"), "Separador"))
        previo, antes_escena = capitulo, escena
        cuerpo += [_parrafo(" ".join(p.split())) for p in re.split(r"\n\s*\n", prosa) if p.strip()]
    pagina = (
        '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" '
        'w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr>'
    )
    doc = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {W}><w:body>'
        + "".join(cuerpo)
        + pagina
        + "</w:body></w:document>"
    )
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr("[Content_Types].xml", TIPOS)
        archivo.writestr("_rels/.rels", REL.format("officeDocument", "word/document.xml"))
        archivo.writestr("word/_rels/document.xml.rels", REL.format("styles", "styles.xml"))
        archivo.writestr("word/document.xml", doc)
        archivo.writestr("word/styles.xml", ESTILOS)
    return salida.getvalue()

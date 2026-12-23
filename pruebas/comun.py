"""Lo que comparten las pruebas: dónde está cada cosa y cómo se hace un Word de mentira."""

import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parents[1]
CODIGO = RAIZ / "ghostwriter"
ESTATICO = CODIGO / "web" / "estatico"

ESTILOS = """<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:style w:styleId="Ttulo"><w:name w:val="Title"/></w:style>
<w:style w:styleId="Ttulo1"><w:name w:val="heading 1"/><w:pPr><w:outlineLvl w:val="0"/></w:pPr></w:style>
</w:styles>"""


def docx(ruta, parrafos):
    """Un Word mínimo. Cada párrafo: texto, o (estilo, texto), o [(texto, «b»/«i»/«»)…] con formato."""
    cuerpo = ""
    for p in parrafos:
        estilo, p = p if isinstance(p, tuple) else (None, p)
        tramos = p if isinstance(p, list) else [(p, "")]
        rs = "".join(
            f"<w:r><w:rPr>{'<w:b/>' if 'b' in f else ''}{'<w:i/>' if 'i' in f else ''}</w:rPr>"
            f'<w:t xml:space="preserve">{escape(t)}</w:t></w:r>'
            for t, f in tramos
        )
        ps = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
        cuerpo += f"<w:p>{ps}{rs}</w:p>"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr(
            "word/document.xml",
            '<w:document xmlns:w="http://schemas.openxmlformats.org/'
            f'wordprocessingml/2006/main"><w:body>{cuerpo}</w:body></w:document>',
        )
        z.writestr("word/styles.xml", ESTILOS)

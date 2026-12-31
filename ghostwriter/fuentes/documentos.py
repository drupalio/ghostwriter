"""Leer los documentos del autor: Word, PDF y texto. Todo en este equipo."""

from __future__ import annotations

import functools
import platform
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import leer_word

PAGINA = "\f"  # lo que separa las páginas de un PDF
ESPERA = 120  # segundos para leer un PDF


class Documento(NamedTuple):
    texto: str
    con_paginas: bool = False

    def pagina(self, posicion):
        """El número de página de un sitio del texto; None si el documento no las tiene."""
        return self.texto.count(PAGINA, 0, posicion) + 1 if self.con_paginas else None


def leer(carpeta, archivo):
    """El documento que nombra una fuente. Solo los que están en la carpeta de la historia, o más adentro."""
    ruta = (Path(carpeta) / archivo).resolve()
    if not ruta.is_relative_to(Path(carpeta).resolve()):
        raise ErrorGhost(f"{archivo} no está en la carpeta de la historia")
    if not ruta.is_file():
        raise ErrorGhost(f"no encuentro el documento {archivo}")
    return leer_ruta(ruta)


def leer_ruta(ruta):
    """Como `leer`, sin mirar dónde está."""
    datos = ruta.stat()
    return _leido(ruta, datos.st_mtime_ns, datos.st_size)


@functools.lru_cache(maxsize=64)
def _leido(ruta, _cuando, _tamano):  # con la fecha y el tamaño, un documento cambiado se vuelve a leer
    lector = LECTORES.get(ruta.suffix.lower())
    if lector is None:
        raise ErrorGhost(f"no sé leer {ruta.name}: tiene que ser {EN_PALABRAS}")
    documento = lector(ruta)
    if not re.search(r"\w", documento.texto):
        raise ErrorGhost(f"{ruta.name} no tiene texto: ¿es un documento escaneado, solo con imágenes?")
    return documento


def _de_word(ruta):
    try:
        return Documento("\n\n".join(leer_word.en_parrafos(ruta)))
    except ValueError as e:
        raise ErrorGhost(str(e)) from None


def _de_texto(ruta):
    datos = ruta.read_bytes()
    for codigo in ("utf-8-sig", "cp1252", "latin-1"):  # el último lo admite todo
        try:
            return Documento(datos.decode(codigo).replace("\r\n", "\n").replace(PAGINA, "\n"))
        except UnicodeDecodeError:
            continue
    raise AssertionError("latin-1 lo lee todo")


# PDF: lo lee el propio Mac; en otro sistema, pypdf (requirements.txt)

DE_MAC = """ObjC.import("PDFKit");
function run([ruta]) {
  const pdf = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(ruta));
  if (pdf.isNil() || pdf.isLocked) return "";
  const paginas = [];
  for (let n = 0; n < pdf.pageCount; n++) paginas.push(ObjC.unwrap(pdf.pageAtIndex(n).string) || "");
  return paginas.join("\\f");
}"""


def _de_pdf(ruta):
    try:
        leido = _con_el_mac(ruta) if platform.system() == "Darwin" else _con_pypdf(ruta)
    except ImportError:
        raise ErrorGhost("para leer un PDF falta un paquete: python -m pip install -r requirements.txt") from None
    except Exception:  # un PDF roto falla de cualquier manera
        raise ErrorGhost(f"no puedo leer {ruta.name}: ¿es un PDF y se abre sin contraseña?") from None
    return Documento(_sin_cortes(leido), con_paginas=True)


def _con_el_mac(ruta):
    orden = ["/usr/bin/osascript", "-l", "JavaScript", "-e", DE_MAC, str(ruta)]
    hecho = subprocess.run(orden, capture_output=True, timeout=ESPERA, check=True)
    return hecho.stdout.decode("utf-8", "replace").rstrip("\n")


def _con_pypdf(ruta):
    import pypdf  # en un Mac no está: no le hace falta

    return PAGINA.join(pagina.extract_text() for pagina in pypdf.PdfReader(ruta).pages)


# «modiﬁcar»: la imprenta junta algunas letras en una sola, y así no se encuentran al buscarlas
LETRAS_PEGADAS = str.maketrans({"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"})


def _sin_cortes(texto):
    """Un PDF parte las palabras al final de la línea y corta los párrafos donde acaba el papel."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").translate(LETRAS_PEGADAS)
    texto = re.sub(r"(?<=[^\W\d_])[-\u00ad\u2010]\n(?=[^\W\d_])", "", texto)
    return re.sub(r"(?<=[^\s.:;?!])\n(?=[a-záéíóúüñ(«\d])", " ", texto)


LECTORES = {".docx": _de_word, ".pdf": _de_pdf, ".txt": _de_texto, ".md": _de_texto}
EN_PALABRAS = "Word (.docx), PDF o texto (.txt, .md)"

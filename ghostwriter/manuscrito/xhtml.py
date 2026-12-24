"""El Markdown de una escena, en el XHTML que entiende un libro electrónico."""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape

SEPARADOR = '<p class="separador">* * *</p>'
UNION = "\u2060"  # unión invisible: la línea no se parte por ahí


def escapar(texto):
    return escape(texto, {'"': "&quot;"})


# Imágenes


class Imagenes:
    """Las imágenes que salen en el texto: se meten en el libro las que existen; las demás se quedan en su texto
    alternativo, porque un EPUB no puede cargar nada de fuera."""

    def __init__(self, leer):
        self.leer = leer  # dirección en el Markdown -> sus datos, o None
        self.dentro, self.faltan = {}, []  # {dirección: (ruta en el libro, datos)}

    def ruta(self, direccion):
        """Dónde queda en el libro, o None si no se puede meter."""
        direccion = direccion.strip()
        if direccion not in self.dentro:
            datos = None if re.match(r"(?i)^[a-z]+:", direccion) else self.leer(direccion)
            extension = _extension(datos) if datos else None
            if not extension:
                self.faltan.append(direccion)
                return None
            self.dentro[direccion] = (self._ruta_libre(Path(direccion).stem, extension), datos)
        return self.dentro[direccion][0]

    def _ruta_libre(self, nombre, extension):
        nombre = Path(re.sub(r"[^\w.-]+", "-", nombre) + extension)
        usadas, ruta, n = {ruta for ruta, _ in self.dentro.values()}, f"imagenes/{nombre}", 1
        while ruta in usadas:
            n += 1
            ruta = f"imagenes/{nombre.stem}-{n}{nombre.suffix}"
        return ruta


def _extension(datos):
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


# Dentro de un párrafo


def en_linea(texto, imagenes):
    """Negritas, cursivas, enlaces, imágenes y código."""
    codigos = []

    def apartar(m):  # lo que va entre ` no se toca: se guarda y se repone al final
        codigos.append(m[1])
        return f"\x00{len(codigos) - 1}\x00"

    def imagen(m):
        ruta = imagenes.ruta(m[2].replace("&amp;", "&"))
        if ruta:
            return f'<img src="{escapar(ruta)}" alt="{m[1]}"/>'
        return f"<em>{m[1]}</em>" if m[1] else ""

    def enlace(m):
        direccion = m[2].replace("&amp;", "&")
        fuera = re.match(r"(?i)^(https?:|mailto:)", direccion)
        return f'<a href="{escapar(direccion)}">{m[1]}</a>' if fuera else m[1]

    texto = re.sub(r"`([^`\n]+)`", apartar, texto)
    # La raya de diálogo no se separa de su palabra al cambiar de línea («luz—.», «—dijo»).
    texto = re.sub(r"(?<=\S)—", UNION + "—", texto)
    texto = re.sub(r"—(?=\S)", "—" + UNION, texto)
    texto = escapar(texto)
    for patron, por in [
        (r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^)]*&quot;)?\)", imagen),
        (r"\[([^\]]+)\]\(([^)\s]+)\)", enlace),
        (r"(\*\*\*|___)(.+?)\1", r"<strong><em>\2</em></strong>"),
        (r"(\*\*|__)(.+?)\1", r"<strong>\2</strong>"),
        (r"(^|[^\w*])\*(?!\s)(.+?)\*(?!\w)", r"\1<em>\2</em>"),
        (r"(^|[^\w])_(?!\s)(.+?)_(?!\w)", r"\1<em>\2</em>"),
        (r"~~(.+?)~~", r"<del>\1</del>"),
        (r" {2,}\n", "<br/>"),
        (r"\s*\n\s*", " "),
        (r"[\x01-\x08\x0b\x0c\x0e-\x1f]", ""),  # el XML no admite caracteres de control
        (r"\x00(\d+)\x00", lambda m: f"<code>{escapar(codigos[int(m[1])])}</code>"),
    ]:
        texto = re.sub(patron, por, texto)
    return texto


# Bloques

TITULO = re.compile(r"(#{1,6})\s+(.*)$")
RAYA = re.compile(r"\s*([-*_])(\s*\1){2,}\s*$")
CITA = re.compile(r"\s*>\s?")
ELEMENTO = re.compile(r"\s*([-*+]|\d+[.)])\s+(.*)$")
IMAGEN_SOLA = re.compile(r"\s*!\[[^\]]*\]\([^)]+\)\s*")


def bloques(texto, imagenes):
    """Párrafos, citas, listas, imágenes sueltas y bloques de código."""
    lineas, salida, i = texto.split("\n"), [], 0
    while i < len(lineas):
        if not lineas[i].strip():
            i += 1
            continue
        html, i = _lector(lineas[i])(lineas, i, imagenes)
        if html:
            salida.append(html)
    return "\n".join(salida)


def _lector(linea):
    """La función que lee el bloque que empieza en esa línea. Todas: (líneas, dónde, imágenes) -> (html, dónde sigue)."""
    corta = _corta_parrafo(linea)
    return corta or (_lista if ELEMENTO.match(linea) else _parrafo)


def _corta_parrafo(linea):
    """Lo que empieza un bloque aunque no haya línea en blanco antes."""
    if linea.startswith("```"):
        return _codigo
    for patron, leer in ((TITULO, _titulo), (RAYA, _raya), (CITA, _cita)):
        if patron.match(linea):
            return leer
    return None


def _codigo(lineas, i, _imagenes):
    fin = next((k for k in range(i + 1, len(lineas)) if lineas[k].startswith("```")), len(lineas))
    codigo = "\n".join(lineas[i + 1 : fin])
    return f"<pre><code>{escapar(codigo)}</code></pre>", fin + 1


def _titulo(lineas, i, imagenes):
    almohadillas, titulo = TITULO.match(lineas[i]).groups()
    nivel = min(max(len(almohadillas), 2), 4)  # el 1 es el del capítulo
    return f"<h{nivel}>{en_linea(titulo.rstrip('# '), imagenes)}</h{nivel}>", i + 1


def _raya(_lineas, i, _imagenes):
    return SEPARADOR, i + 1


def _cita(lineas, i, imagenes):
    dentro = []
    while i < len(lineas) and CITA.match(lineas[i]):
        dentro.append(CITA.sub("", lineas[i], count=1))
        i += 1
    citado = "\n".join(dentro)
    return f"<blockquote>{bloques(citado, imagenes)}</blockquote>", i


def _lista(lineas, i, imagenes):
    tipo, elementos = "ol" if ELEMENTO.match(lineas[i])[1][0].isdigit() else "ul", []
    while i < len(lineas) and lineas[i].strip():
        m = ELEMENTO.match(lineas[i])
        if m:
            elementos.append(m[2])
        else:
            elementos[-1] += "\n" + lineas[i].strip()
        i += 1
    dentro = "".join(f"<li>{en_linea(elemento, imagenes)}</li>" for elemento in elementos)
    return f"<{tipo}>{dentro}</{tipo}>", i


def _parrafo(lineas, i, imagenes):
    inicio = i
    while i < len(lineas) and lineas[i].strip() and not _corta_parrafo(lineas[i]):
        i += 1
    texto = "\n".join(lineas[inicio:i])
    html = en_linea(texto, imagenes)
    if not html.strip():
        return "", i
    if IMAGEN_SOLA.fullmatch(texto) and html.startswith("<img"):
        return f"<figure>{html.strip()}</figure>", i
    clase = ' class="versos"' if "<br/>" in html else ""
    return f"<p{clase}>{html}</p>", i

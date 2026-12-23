"""El EPUB que sale del manuscrito: bien formado, con su índice, y con lo mismo que lee el lector."""

from __future__ import annotations

import io
import posixpath
import xml.etree.ElementTree as ET
import zipfile

import pytest
from comun import RAIZ

from ghostwriter.manuscrito import epub, paginas

OPF = "{http://www.idpf.org/2007/opf}"
XH = "{http://www.w3.org/1999/xhtml}"
PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\rIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
)


def abrir(datos):
    """Comprueba lo que exige un lector de EPUB y devuelve {ruta: contenido} y el content.opf."""
    z = zipfile.ZipFile(io.BytesIO(datos))
    primero = z.infolist()[0]
    assert primero.filename == "mimetype" and primero.compress_type == zipfile.ZIP_STORED
    assert z.read("mimetype") == b"application/epub+zip"
    raiz = (
        ET.fromstring(z.read("META-INF/container.xml"))
        .find(".//{urn:oasis:names:tc:opendocument:xmlns:container}rootfile")
        .get("full-path")
    )
    opf = ET.fromstring(z.read(raiz))
    base = posixpath.dirname(raiz)
    archivos = {n: z.read(n) for n in z.namelist()}
    for n, x in archivos.items():  # todo lo que es XML tiene que estar bien formado
        if n.endswith((".xhtml", ".opf", ".ncx", ".xml")):
            ET.fromstring(x)
    md = opf.find(f"{OPF}metadata")
    assert md.find("{http://purl.org/dc/elements/1.1/}identifier").get("id") == opf.get("unique-identifier")
    assert any(m.get("property") == "dcterms:modified" for m in md.iter(f"{OPF}meta"))
    items = {i.get("id"): i for i in opf.iter(f"{OPF}item")}
    for i in items.values():
        assert posixpath.join(base, i.get("href")) in archivos, i.get("href")
    assert [i for i in items.values() if "nav" in (i.get("properties") or "")]
    espina = [items[r.get("idref")].get("href") for r in opf.iter(f"{OPF}itemref")]
    # Cada enlace e imagen de cada página apunta a algo que está en el libro y en el manifiesto.
    declarados = {posixpath.join(base, i.get("href")) for i in items.values()}
    for n in declarados:
        if n.endswith(".xhtml"):
            arbol = ET.fromstring(archivos[n])
            for e in arbol.iter():
                destino = e.get("src") if e.tag == f"{XH}img" else e.get("href") if e.tag == f"{XH}a" else None
                if destino and not destino.startswith(("http:", "https:", "mailto:")):
                    assert posixpath.join(posixpath.dirname(n), destino.split("#")[0]) in declarados, destino
    return archivos, espina, opf


def texto(xhtml):
    """Lo que se ve de la página: el cuerpo, sin la cabecera."""
    return " ".join("".join(ET.fromstring(xhtml).find(f"{XH}body").itertext()).split())


def test_la_novela_de_ejemplo_sale_por_capitulos_con_su_indice():
    md = (RAIZ / "valdemora.md").read_text(encoding="utf-8")
    datos, faltan = epub.a_epub(md, "Las horas de Valdemora", "Ana Autora")
    archivos, espina, opf = abrir(datos)
    assert faltan == []
    assert espina[0] == "portada.xhtml" and len(espina) == 1 + md.count("\n## ")
    assert "Ana Autora" in texto(archivos["OEBPS/portada.xhtml"])
    assert opf.find(".//{http://purl.org/dc/elements/1.1/}creator").text == "Ana Autora"
    indice = texto(archivos["OEBPS/nav.xhtml"])
    assert all(c in indice for c in [linea[3:].strip() for linea in md.splitlines() if linea.startswith("## ")])
    todo = " ".join(texto(archivos["OEBPS/" + a]) for a in espina)
    assert "[[" not in todo and "::" not in todo and "<!--" not in todo  # ni anotaciones ni notas
    assert "**" not in todo  # ni los números de escena


def test_formato_imagenes_y_caracteres_raros():
    md = (
        "# Libro\n\nUna dedicatoria, *en cursiva*.\n\n## Uno & dos\n\n"
        "**1.** Ana dijo <hola> & se fue.  \nOtra línea[[presentes Ana]].<!-- nota mía -->\n\n"
        "![Un mapa](imagenes/mapa.png)\n\n> Una cita\n> de dos líneas\n\n- uno\n- dos\n\n"
        "![Lejos](https://ejemplo.org/x.png) y ![Perdida](imagenes/no-esta.png)\n\n"
        "**2.** La segunda escena, con [un enlace](https://ejemplo.org) y [otro](javascript:alert(1)).\n"
        ":: presentes Ana\n"
    )
    leer = lambda src: PNG if src == "imagenes/mapa.png" else None
    datos, faltan = epub.a_epub(md, "Libro", leer_imagen=leer)
    archivos, espina, _ = abrir(datos)
    assert faltan == ["https://ejemplo.org/x.png", "imagenes/no-esta.png"]
    assert espina == ["portada.xhtml", "capitulo-001.xhtml", "capitulo-002.xhtml"]
    comienzo, uno = (archivos["OEBPS/" + a].decode() for a in espina[1:])
    assert (
        texto(comienzo) == "Una dedicatoria, en cursiva."
        and "<em>en cursiva</em>" in comienzo
        and "<h1>" not in comienzo
    )
    assert "<h1>Uno &amp; dos</h1>" in uno and "&lt;hola&gt; &amp; se fue.<br/>Otra línea" in uno
    assert "nota mía" not in uno and "presentes" not in uno
    assert '<figure><img src="imagenes/mapa.png" alt="Un mapa"/></figure>' in uno
    assert "OEBPS/imagenes/mapa.png" in archivos
    assert (
        "<blockquote><p>Una cita de dos líneas</p></blockquote>" in uno and "<ul><li>uno</li><li>dos</li></ul>" in uno
    )
    assert "<em>Lejos</em>" in uno and "<em>Perdida</em>" in uno
    assert '<p class="separador">* * *</p>' in uno
    assert '<a href="https://ejemplo.org">un enlace</a>' in uno and "javascript" not in uno and "otro" in uno
    assert "Comienzo" in texto(archivos["OEBPS/nav.xhtml"])


def test_sin_capitulos_un_solo_archivo_con_el_titulo():
    datos, _ = epub.a_epub("Una escena.\n\n***\n\nOtra escena.\n", "Cuento")
    archivos, espina, _ = abrir(datos)
    assert espina == ["portada.xhtml", "capitulo-001.xhtml"]
    assert texto(archivos["OEBPS/capitulo-001.xhtml"]) == "Una escena. * * * Otra escena."
    assert "Cuento" in texto(archivos["OEBPS/nav.xhtml"])


def test_mismo_libro_mismo_identificador_y_sin_texto_avisa():
    a = epub.a_epub("Texto.\n", "Uno", "Ana")[0]
    b = epub.a_epub("Otro texto.\n", "Uno", "Ana")[0]
    ident = lambda d: abrir(d)[2].find(".//{http://purl.org/dc/elements/1.1/}identifier").text
    assert ident(a) == ident(b) != ident(epub.a_epub("Texto.\n", "Dos", "Ana")[0])
    with pytest.raises(ValueError):
        epub.a_epub("# Solo el título\n\n[[en Casa]]\n", "Nada")


def test_lo_que_no_es_escena_se_lee_sin_separador():
    md = (
        "# Libro\n\nPara mi madre.\n\n## Uno\n\n> Un epígrafe\n\n**1.** Ana dijo.\n\n**2.** La segunda.\n\n"
        "## Dos\n\n**3.** La tercera.\n"
    )
    assert paginas.en_orden(md) == [
        ("", "Para mi madre.", False),
        ("Uno", "> Un epígrafe", False),
        ("Uno", "Ana dijo.", True),
        ("Uno", "La segunda.", True),
        ("Dos", "La tercera.", True),
    ]
    archivos, espina, _ = abrir(epub.a_epub(md, "Libro")[0])
    assert [texto(archivos["OEBPS/" + a]) for a in espina[1:]] == [
        "Para mi madre.",
        "Uno Un epígrafe Ana dijo. * * * La segunda.",
        "Dos La tercera.",
    ]


def test_la_raya_no_se_separa_de_su_palabra():
    archivos, espina, _ = abrir(epub.a_epub("—Ven —dijo ella—. Ya.\n", "R")[0])
    pagina = archivos["OEBPS/" + espina[1]].decode()
    assert "—\u2060Ven —\u2060dijo ella\u2060—\u2060. Ya." in pagina


def test_la_imagen_se_reconoce_por_dentro_no_por_su_nombre():
    """Una foto que no es imagen (o en un formato que los lectores no abren) se queda fuera; una con la
    extensión equivocada entra con la buena."""
    md = "Uno ![a](imagenes/a.jpg) dos ![b](imagenes/b.jpg) tres ![c](imagenes/c.png).\n"
    fotos = {
        "imagenes/a.jpg": PNG,
        "imagenes/b.jpg": b"\x00\x00\x00\x18ftypheic" + bytes(40),
        "imagenes/c.png": b"no soy una imagen",
    }
    datos, faltan = epub.a_epub(md, "F", leer_imagen=fotos.get)
    archivos, espina, _ = abrir(datos)
    assert faltan == ["imagenes/b.jpg", "imagenes/c.png"]
    assert "OEBPS/imagenes/a.png" in archivos and "OEBPS/imagenes/a.jpg" not in archivos
    assert 'media-type="image/png"' in archivos["OEBPS/content.opf"].decode()
    assert texto(archivos["OEBPS/" + espina[1]]) == "Uno dos b tres c."

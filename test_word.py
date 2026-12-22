import os
import zipfile
from xml.sax.saxutils import escape

import pytest

import extraer
import ghostwriter as g
import interfaz
import word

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
        rs = "".join(f'<w:r><w:rPr>{"<w:b/>" if "b" in f else ""}{"<w:i/>" if "i" in f else ""}</w:rPr>'
                     f'<w:t xml:space="preserve">{escape(t)}</w:t></w:r>' for t, f in tramos)
        ps = f'<w:pPr><w:pStyle w:val="{estilo}"/></w:pPr>' if estilo else ""
        cuerpo += f"<w:p>{ps}{rs}</w:p>"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/'
                   f'wordprocessingml/2006/main"><w:body>{cuerpo}</w:body></w:document>')
        z.writestr("word/styles.xml", ESTILOS)


def test_lee_capitulos_con_estilo_y_formato(tmp_path):
    docx(tmp_path / "a.docx", [("Ttulo", "El pozo"), "Para nadie.", ("Ttulo1", "Uno"),
                               [("Julia vio el ", ""), ("reloj", "i"), (" y ", ""), ("calló", "b"), (".", "")],
                               ("Ttulo1", "Dos"), "Alguien cavaba."])
    titulo, capitulos, con = word.leer(tmp_path / "a.docx")
    assert (titulo, con) == ("El pozo", True)
    assert capitulos == [("Uno", ["Julia vio el *reloj* y **calló**."]), ("Dos", ["Alguien cavaba."])]


def test_sin_estilos_por_separadores_o_negritas(tmp_path):
    docx(tmp_path / "a.docx", ["Ana llegó.", "* * *", "Ana se fue."])
    assert word.leer(tmp_path / "a.docx")[1] == [("", ["Ana llegó.", "***", "Ana se fue."])]
    assert [(c, t, p) for c, t, p in extraer.desde_word(tmp_path / "a.docx")[1]] == [("", "", "Ana llegó."), ("", "", "Ana se fue.")]
    docx(tmp_path / "b.docx", [[("Capítulo 1", "b")], "Ana llegó.", [("Capítulo 2", "b")], "Ana se fue."])
    assert word.leer(tmp_path / "b.docx")[1] == [("Capítulo 1", ["Ana llegó."]), ("Capítulo 2", ["Ana se fue."])]


def test_lo_que_no_es_un_word(tmp_path):
    (tmp_path / "a.docx").write_text("hola")
    with pytest.raises(ValueError, match="no puedo leer"):
        word.leer(tmp_path / "a.docx")


def test_ida_y_vuelta_con_el_exportador(tmp_path):
    import exportar
    md = (tmp_path / "x.md")
    import anotaciones
    texto = open("valdemora.md", encoding="utf-8").read()
    (tmp_path / "r.docx").write_bytes(exportar.a_word(texto, "R"))
    vuelta = extraer.a_manuscrito(*extraer.desde_word(tmp_path / "r.docx"))
    assert "[[" not in vuelta and "::" not in vuelta  # las anotaciones no llegan al Word
    assert [t for _, t in extraer.partir(vuelta)] == [t for _, t in extraer.partir(anotaciones.limpiar(texto))]


def test_emparejar_por_contenido():
    a = ("Uno", "Julia encontró el reloj de su padre en el fondo del cajón y no dijo nada a nadie.")
    b = ("Dos", "Alguien había estado cavando junto al pozo durante la noche, y la tierra seguía blanda.")
    c = ("Tres", "Mateo abrió el sobre en el coche y dentro solo había una llave oxidada.")
    nueva = ("Prólogo", "Una escena que no estaba antes, sobre la nieve y el silencio del valle.")
    b2 = ("Dos", b[1].replace("durante la noche", "aquella noche de enero"))
    assert extraer.emparejar([a, b, c], [nueva, c, b2]) == [None, 2, 1]  # insertada, movida y retocada
    assert extraer.emparejar([a, b, c], [a, c]) == [0, 2]  # quitada


def _historia(tmp_path, capitulos):
    docx(tmp_path / "novela.docx", [p for t, x in capitulos for p in [("Ttulo1", t), *x]])
    t = interfaz.Taller(tmp_path)
    h = t.crear({"titulo": "Novela", "word": "novela.docx"})
    return t, h


def test_seguir_el_word(tmp_path):
    uno = "Julia encontró el reloj de su padre en el fondo del cajón y no dijo nada a nadie aquella tarde."
    dos = "Alguien había estado cavando junto al pozo durante la noche, y la tierra seguía blanda al amanecer."
    tres = "Mateo abrió el sobre en el coche y dentro solo había una llave oxidada y una palabra escrita."
    t, h = _historia(tmp_path, [("Uno", [uno]), ("Dos", [dos]), ("Tres", [tres])])
    assert h["origen"] == "novela.docx" and [e["titulo"] for e in h["escenas"]] == ["Uno", "Dos", "Tres"]
    ghost = tmp_path / "novela.ghost"
    assert 'manuscrito "novela.md" desde "novela.docx"' in ghost.read_text()
    texto = ghost.read_text().replace('escena 2 "Dos"', 'escena 2 "Dos"\n  presentes Julia | "cavando junto al pozo"')
    texto = texto.replace('escena 3 "Tres"', 'escena 3 "Tres"\n  tras 2\n  presentes Julia | "abrió el sobre en el coche"')
    ghost.write_text(texto.replace('manuscrito', 'personaje Julia\nmanuscrito', 1))
    with pytest.raises(g.ErrorGhost, match="cámbialo en Word"):
        t.cambiar({"archivo": "novela.ghost", "accion": "prosa", "escena": "1", "original": uno, "texto": "x"})

    # En Word: un prólogo nuevo, el capítulo uno quitado, el dos y el tres cambiados de sitio, y el tres retocado
    tres_b = tres.replace("en el coche", "en la cocina")
    docx(tmp_path / "novela.docx", [("Ttulo1", "Prólogo"), "Nevaba sobre el valle desde hacía tres días seguidos.",
                                    ("Ttulo1", "Tres"), tres_b, ("Ttulo1", "Dos"), dos])
    os.utime(tmp_path / "novela.docx", ns=(1, 2_000_000_000_000_000_000))
    h = t.historia("novela.ghost")
    assert [e["titulo"] for e in h["escenas"]] == ["Prólogo", "Tres", "Dos"]
    assert "escenas nuevas 1 «Prólogo»" in h["word"] and "quitadas «Uno»" in h["word"]
    assert "con cambios 2 «Tres»" in h["word"] and "cambiadas de sitio 3 «Dos»" in h["word"]
    nuevo = ghost.read_text()
    assert 'escena 3 "Dos"\n  presentes Julia | "cavando junto al pozo"' in nuevo  # cada hecho sigue a su escena
    assert 'escena 2 "Tres"\n  tras 3\n' in nuevo  # y las referencias, a su número nuevo
    assert any("cita" in a["tipo"] for a in h["avisos"])  # «en el coche» ya no está en el texto
    assert t.historia("novela.ghost")["word"] is None  # sin cambios en Word, nada que hacer


def test_word_ilegible_no_toca_nada(tmp_path):
    t, _ = _historia(tmp_path, [("Uno", ["Ana llegó al pueblo con una maleta y ninguna explicación."])])
    antes = (tmp_path / "novela.ghost").read_text(), (tmp_path / "novela.md").read_text()
    (tmp_path / "novela.docx").write_text("a medio guardar")
    os.utime(tmp_path / "novela.docx", ns=(1, 3_000_000_000_000_000_000))
    assert "última versión" in t.historia("novela.ghost")["word"]
    assert ((tmp_path / "novela.ghost").read_text(), (tmp_path / "novela.md").read_text()) == antes


def test_crear_desde_word_por_el_servidor(tmp_path):
    """Por el servidor, cada acción ya va con el cerrojo puesto: seguir el Word no puede bloquearla."""
    import http.client
    import json
    import threading
    docx(tmp_path / "novela.docx", [("Ttulo1", "Uno"), "Ana llegó al pueblo con una maleta y ninguna explicación."])
    s = interfaz.servidor(tmp_path, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        c = http.client.HTTPConnection("127.0.0.1", s.server_port, timeout=5)
        c.request("POST", "/api/crear", json.dumps({"titulo": "Novela", "word": "novela.docx"}),
                  {"Content-Type": "application/json", "Host": f"127.0.0.1:{s.server_port}"})
        r = c.getresponse()
        assert r.status == 200 and json.loads(r.read())["origen"] == "novela.docx"
    finally:
        s.shutdown()
        s.server_close()



def test_escenas_dentro_de_un_capitulo(tmp_path):
    """Un separador dentro de un capítulo empieza otra escena del mismo capítulo."""
    docx(tmp_path / "a.docx", [("Ttulo1", "Uno"), "Ana llegó.", "* * *", "Ana se fue.", ("Ttulo1", "Dos"), "Fin."])
    escenas = extraer.desde_word(tmp_path / "a.docx")[1]
    assert escenas == [("Uno", "Uno (1 de 2)", "Ana llegó."), ("Uno", "Uno (2 de 2)", "Ana se fue."), ("Dos", "Dos", "Fin.")]
    md = extraer.a_manuscrito("Libro", escenas)
    assert md == "# Libro\n\n## Uno\n\nAna llegó.\n\n***\n\nAna se fue.\n\n## Dos\n\nFin.\n"
    assert extraer.capitulos_de(md) == ["Uno", "Uno", "Dos"]

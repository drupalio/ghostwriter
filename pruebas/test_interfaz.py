from __future__ import annotations

import http.client
import io
import json
import threading
import time
import xml.dom.minidom
import zipfile

import pytest

from ghostwriter.ia import ollama
from ghostwriter.ia.lectura import futuros
from ghostwriter.ia.ollama import RED
from ghostwriter.lenguaje import frases, lectura, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import escribir_word
from ghostwriter.taller import edicion, organizador, sumar
from ghostwriter.taller.taller import Taller
from ghostwriter.versiones import repositorio
from ghostwriter.versiones.versiones import Versiones
from ghostwriter.web import servidor
from ghostwriter.web.servidor import Servidor

GHOST = """personaje A  #?
lugar X
escena 1 "uno"
  en X | "en x"  #?
  edad A 30  #?
escena 2 "dos"
  presentes A
"""


@pytest.fixture
def taller(tmp_path):
    (tmp_path / "h.ghost").write_text(GHOST, encoding="utf-8")
    return Taller(tmp_path)


def pedir(taller, accion, linea=None, **k):
    original = (taller.carpeta.raiz / "h.ghost").read_text(encoding="utf-8").splitlines()[linea - 1] if linea else None
    return taller.cambios.cambiar({"archivo": "h.ghost", "accion": accion, "linea": linea, "original": original, **k})


def test_aprobar_editar_anadir_y_deshacer(taller):
    h = pedir(taller, "aprobar", 5)
    assert [f["duda"] for f in h["hechos"] if f["escena"] == "1"] == [True, False]
    pedir(taller, "editar", 5, texto="edad A 31")
    pedir(taller, "anadir", escena="1", texto="presentes A")
    pedir(taller, "aprobar_escena", escena="1")
    e = lectura.leer((taller.carpeta.raiz / "h.ghost").read_text(encoding="utf-8")).escenas
    assert e["1"].edades[0][1] == 31 and e["1"].presentes == ["A"] and e["2"].presentes == ["A"]
    for _ in range(4):
        h = pedir(taller, "deshacer")
    assert (taller.carpeta.raiz / "h.ghost").read_text(encoding="utf-8") == GHOST and not h["deshacer"]


def test_un_cambio_invalido_no_se_guarda(taller):
    for accion, linea, k in [
        ("editar", 5, {"texto": "edad Z 3"}),
        ("rechazar", 1, {}),
        ("anadir", None, {"escena": "1", "texto": 'escena 9 "x"'}),
    ]:
        with pytest.raises(ErrorGhost):
            pedir(taller, accion, linea, **k)
    with pytest.raises(ErrorGhost, match="ha cambiado"):
        taller.cambios.cambiar({"archivo": "h.ghost", "accion": "rechazar", "linea": 5, "original": "otra"})
    assert (taller.carpeta.raiz / "h.ghost").read_text(encoding="utf-8") == GHOST


def test_un_cambio_que_choca_con_lo_anotado_en_el_texto_no_se_guarda(tmp_path):
    ghost = 'manuscrito "h.md"\npersonaje A\nlugar X\nlugar Y\nescena 1 "uno"\n  presentes A\n'
    (tmp_path / "h.ghost").write_text(ghost, encoding="utf-8")
    (tmp_path / "h.md").write_text("## Escena 1\n\nA entra[[en X]] y espera.\n", encoding="utf-8")
    taller = Taller(tmp_path)
    with pytest.raises(ErrorGhost, match="un solo «en LUGAR»"):
        pedir(taller, "anadir", escena="1", texto="en Y")
    assert (tmp_path / "h.ghost").read_text(encoding="utf-8") == ghost
    assert taller.historias.ver("h.ghost")["escenas"]  # y la historia se sigue abriendo


def test_no_sale_de_la_carpeta(taller):
    with pytest.raises(ErrorGhost):
        taller.historias.ver("../h.ghost")


def test_rechaza_otras_paginas(taller):
    s = Servidor(taller.carpeta.raiz, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    p = s.server_address[1]

    def estado(cabeceras):
        c = http.client.HTTPConnection("127.0.0.1", p)
        c.request(
            "POST",
            "/api/cambiar",
            json.dumps({"archivo": "h.ghost", "accion": "deshacer"}),
            {"Content-Type": "application/json", **cabeceras},
        )
        return c.getresponse().status

    assert estado({}) == 200
    assert estado({"Origin": "http://malo.example"}) == 403
    assert estado({"Host": "malo.example"}) == 403
    s.shutdown()


@pytest.fixture
def con_texto(tmp_path):
    t = Taller(tmp_path)
    t.historias.crear({"titulo": "Mi Novela: uno"})
    return t


def hacer(t, accion, **k):
    return t.cambios.cambiar({"archivo": "mi-novela-uno.ghost", "accion": accion, **k})


def test_escribir_desde_cero(con_texto):
    t = con_texto
    hacer(t, "anadir", escena=None, texto="personaje Ana")
    hacer(t, "anadir", escena=None, texto="personaje Eva")
    hacer(t, "escena", titulo="Alba", texto="Ana despierta.", despues_de=None)
    h = hacer(t, "escena", titulo="Noche", texto="Eva duerme.", despues_de="1")
    assert [(e["id"], e["prosa"]) for e in h["escenas"]] == [("1", "Ana despierta."), ("2", "Eva duerme.")]
    h = hacer(t, "prosa", escena="1", original="Ana despierta.", texto="Ana ríe.\n\nY calla.")
    assert h["escenas"][0]["prosa"] == "Ana ríe.\n\nY calla." and h["escenas"][1]["prosa"] == "Eva duerme."
    md = t.carpeta.raiz / "mi-novela-uno.md"
    antes = md.read_text(encoding="utf-8")
    for malo in ("", "a\n\n***\n\nb", "a\n## b\nc"):
        with pytest.raises(ErrorGhost):
            hacer(t, "prosa", escena="1", original="Ana ríe.\n\nY calla.", texto=malo)
    assert md.read_text(encoding="utf-8") == antes
    assert hacer(t, "deshacer")["escenas"][0]["prosa"] == "Ana despierta."
    assert len(hacer(t, "deshacer")["escenas"]) == 1 and "Eva" not in md.read_text(encoding="utf-8")
    md.write_text("otra cosa", encoding="utf-8")
    with pytest.raises(ErrorGhost, match="fuera"):
        hacer(t, "deshacer")


def test_tiempo_conserva_la_cita(taller):
    pedir(taller, "anadir", escena="2", texto='cuando 2020 | "x"')
    h = pedir(taller, "tiempo", escena="2", lineas=["cuando 2020", "dura 2h", "tras 1 al menos 1h"])
    crudos = [f["crudo"] for f in h["hechos"] if f["escena"] == "2"]
    assert sorted(crudos) == sorted(["dura 2h", "tras 1 al menos 1h", "presentes A", 'cuando 2020 | "x"'])
    h = pedir(taller, "tiempo", escena="2", lineas=[])
    assert [f["crudo"] for f in h["hechos"] if f["escena"] == "2"] == ["presentes A"]


def test_releer_solo_anade_lo_nuevo():
    e = lectura.leer('personaje A\npersonaje B\nlugar X\nescena 1 "u"\n en X\n presentes A').escenas["1"]
    n = sumar.no_anotadas(
        ['en X | "x"', "presentes A, B", 'edad A 3 | "tres"', 'edad B 4 | "c"'],
        ["  en X", "  presentes A", "  edad A 3  #?"],
        e,
    )
    assert n == ["presentes B", 'edad B 4 | "c"']


ESTILOS = {
    "titulos": "# T\n\n## A\n\nuno\n\n## B\n\ndos\n\n## C\n\ntres\n",
    "rayas": "# T\n\nuno\n\n***\n\ndos\n\n***\n\ntres\n",
    "numeros": "# T\n\n**1.** uno\n\n**2.** dos\n\n**3.** tres\n",
}


@pytest.mark.parametrize("estilo", ESTILOS)
def test_organizar_escenas(tmp_path, estilo):
    (tmp_path / "m.md").write_text(ESTILOS[estilo], encoding="utf-8")
    ghost = (
        'manuscrito "m.md"\npersonaje P\n\nescena 1 "A"\n  edad P 1\n\nescena 2 "B"\n  tras 1 al menos 2h\n\n'
        'escena 3 "C"\n  tras 2 | "tres"\n'
    )
    (tmp_path / "h.ghost").write_text(ghost, encoding="utf-8")
    t = Taller(tmp_path)

    def ver(h):
        return [
            (e["id"], e["titulo"], e["prosa"], [f["crudo"] for f in h["hechos"] if f["escena"] == e["id"]])
            for e in h["escenas"]
        ]

    # la última pasa a ser la primera: las referencias siguen a su escena
    assert ver(pedir(t, "organizar", escena="3", titulo="Z", despues_de=None)) == [
        ("1", "Z", "tres", ['tras 3 | "tres"']),
        ("2", "A", "uno", ["edad P 1"]),
        ("3", "B", "dos", ["tras 2 al menos 2h"]),
    ]
    if estilo == "titulos":
        assert "## Z" in (tmp_path / "m.md").read_text(encoding="utf-8")
    # insertar en medio y borrar
    h = pedir(t, "escena", titulo="N", texto="nueva", despues_de="1")
    assert [x[:3] for x in ver(h)] == [("1", "Z", "tres"), ("2", "N", "nueva"), ("3", "A", "uno"), ("4", "B", "dos")]
    assert ver(h)[0][3] == ['tras 4 | "tres"']
    h = pedir(t, "borrar_escena", escena="4")
    assert [x[2] for x in ver(h)] == ["tres", "nueva", "uno"] and ver(h)[0][3] == []
    # deshacer sigue funcionando tras cerrar y abrir el programa
    t = Taller(tmp_path)
    for _ in range(3):
        h = pedir(t, "deshacer")
    assert (tmp_path / "h.ghost").read_text(encoding="utf-8") == ghost and not h["deshacer"]
    assert (tmp_path / "m.md").read_text(encoding="utf-8") == ESTILOS[estilo]


REFERENCIAS = """manuscrito "m.md"
personaje P

trasfondo venta "La venta"
  cuando 2020-01-01

escena 1 "A"
  tras venta al menos 1d

escena 2 "B"
  tras 1

escena 3 "C"
  durante 2
"""


@pytest.fixture
def con_referencias(tmp_path):
    """Tres escenas que se nombran entre sí, en el .ghost y dentro del texto."""
    (tmp_path / "h.ghost").write_text(REFERENCIAS, encoding="utf-8")
    texto = "# T\n\nuno\n\n***\n\n:: edad P 9\n\ndos\n\n***\n\n:: tras 1 al menos 2h\n\ntres[[presentes P]]\n"
    (tmp_path / "m.md").write_text(texto, encoding="utf-8")
    return Taller(tmp_path)


def test_mover_una_escena_lleva_consigo_a_las_que_la_nombran(con_referencias):
    pedir(con_referencias, "organizar", escena="1", titulo="A", despues_de="2")
    ghost, texto = _archivos(con_referencias)
    escenas = lectura.leer(ghost).escenas
    assert [escena.titulo for escena in escenas.values()] == ["B", "A", "C"]
    assert "tras venta al menos 1d" in ghost  # un trasfondo no tiene número: se queda igual
    assert "tras 2\n" in ghost and "durante 1\n" in ghost
    assert ":: tras 2 al menos 2h" in texto and "[[presentes P]]" in texto


def test_borrar_una_escena_quita_lo_que_la_nombraba(con_referencias):
    pedir(con_referencias, "borrar_escena", escena="1")
    ghost, texto = _archivos(con_referencias)
    assert [escena.titulo for escena in lectura.leer(ghost).escenas.values()] == ["B", "C"]
    assert "tras" not in ghost.split("escena 1")[1] and "durante 1\n" in ghost
    assert ":: tras" not in texto and ":: edad P 9" in texto and "tres[[presentes P]]" in texto


def test_seguir_a_un_word_que_cambia_de_orden_conserva_las_referencias():
    antes, ahora = "# T\n\nuno\n\n***\n\ndos\n\n***\n\ntres\n", "# T\n\ndos\n\n***\n\nuno\n\n***\n\ntres\n"
    lineas, cambios = organizador.rehacer(REFERENCIAS.splitlines(), antes, ahora)
    ghost = "\n".join(lineas) + "\n"
    assert [escena.titulo for escena in lectura.leer(ghost).escenas.values()] == ["B", "A", "C"]
    assert "tras venta al menos 1d" in ghost and "tras 2\n" in ghost and "durante 1\n" in ghost
    assert cambios["cambiadas de sitio"] == ["2 «A»"]


def _archivos(taller):
    return [(taller.carpeta.raiz / nombre).read_text(encoding="utf-8") for nombre in ("h.ghost", "m.md")]


def test_organizar_exige_archivos_iguales(tmp_path):
    (tmp_path / "m.md").write_text(ESTILOS["rayas"], encoding="utf-8")
    (tmp_path / "h.ghost").write_text('manuscrito "m.md"\nescena 1 "A"\n', encoding="utf-8")
    with pytest.raises(ErrorGhost, match="no coinciden"):
        pedir(Taller(tmp_path), "borrar_escena", escena="1")


def test_word():

    z = zipfile.ZipFile(
        io.BytesIO(escribir_word.a_word("# T\n## A & B\nuno *dos* **tres** <x>\n\n—Hola\n***\nfin", "T"))
    )
    for n in z.namelist():
        xml.dom.minidom.parseString(z.read(n))
    d = z.read("word/document.xml").decode()
    assert "A &amp; B" in d and '<w:i/></w:rPr><w:t xml:space="preserve">dos<' in d and d.count("Separador") == 1


@pytest.mark.parametrize(
    "linea, espera",
    [
        ('usa Marta llave porque "la robó"', "Marta usa «llave», porque la robó"),
        ("deja Marta llave en Piso", "Marta deja «llave» en Piso"),
        ("lector pista soborno", "El lector recibe una pista de «soborno»"),
        ('hilo carta "¿Quién?" abierto "tomo 2"', "Hilo «carta»: ¿Quién? (queda abierto: tomo 2)"),
    ],
)
def test_frases_de_trama(linea, espera):
    assert frases.frase([p[0] for p in sintaxis.trocear(linea)]) == espera


def test_sumar_trama_sin_repetir():
    texto = """personaje Ana
personaje Leo
hilo pozo "¿Quién cavó junto al pozo?"
objeto llave de Ana
escena 1 "a"
  coge Ana llave
escena 2 "b"
"""
    fichas = [
        'hilo pozo "¿Quién ha cavado junto al pozo?"',
        'hilo carta "¿Quién escribió la carta?"',
        "objeto llaves",
        "objeto sobre",
    ]
    hechos = {
        "1": ['abre pozo | "x"', 'muestra llaves | "x"', 'abre carta | "x"'],
        "2": ['da Ana llaves a Leo | "x"', 'muestra sobre | "x"', 'sufre Leo "brazo roto" | "x"', 'muere Ana | "x"'],
    }
    robo = sumar.trama(texto, [], {"2": ['coge Leo llave porque "se lo quita a otro" | "x"']})[0]
    assert '  coge Leo llave porque "se lo quita a otro" | "x"  #?' in robo
    assert sumar.trama(robo, [], {"2": ['coge Leo llave porque "otra razón" | "x"']})[1] == 0
    nuevo, n = sumar.trama(texto, fichas, hechos)
    h = lectura.leer(nuevo)
    assert list(h.hilos) == ["pozo", "carta"] and list(h.objetos) == ["llave", "sobre"] and n == 7
    assert [(v, a) for v, a, _, _ in h.sucesos] == [
        ("coge", ["Ana", "llave"]),
        ("abre", ["carta"]),
        ("da", ["Ana", "llave", "a", "Leo"]),
        ("muestra", ["sobre"]),
        ("sufre", ["Leo", "brazo roto"]),
        ("muere", ["Ana"]),
    ]
    assert sumar.trama(nuevo, fichas, hechos)[1] == 0
    lineas = nuevo.splitlines()
    i = next(i for i, linea in enumerate(lineas) if linea.startswith("hilo carta"))
    edicion.cambiar(lineas, "rechazar", {"linea": i + 1, "original": lineas[i]})
    assert "carta" not in "\n".join(lineas) and lectura.leer("\n".join(lineas))


def test_reglas_en_la_historia(tmp_path):
    (tmp_path / "a.ghost").write_text(
        """personaje Ana
suceso magia "alguien usa magia"
suceso luna "es luna llena"
suceso olvido "pierde un recuerdo"
regla magia y luna causa olvido "siempre se cobra"
escena 1 "a"
  ocurre luna
  ocurre magia Ana porque "tiene prisa"
""",
        encoding="utf-8",
    )
    h = Taller(tmp_path).historias.ver("a.ghost")
    frases = [x["frase"] for x in h["hechos"]]
    assert "Si «alguien usa magia» y «es luna llena», pasa «pierde un recuerdo»: siempre se cobra" in frases
    assert frases[-1].startswith("Ocurre «alguien usa magia» a Ana") and "tiene prisa" in frases[-1]
    assert len(h["momentos"]) == 2 and h["reglas"][0]["causas"] == ["magia", "luna"]
    assert [p["suceso"] for p in h["momentos"][-1]["predicciones"]] == ["olvido"]


def test_futuros_se_guardan_y_caducan(tmp_path, monkeypatch):
    (tmp_path / "a.md").write_text("**1.** Ana llegó.\n\n**2.** Ana huyó.\n", encoding="utf-8")
    original = 'manuscrito "a.md"\npersonaje Ana\nescena 1 "a"\nescena 2 "b"\n'
    (tmp_path / "a.ghost").write_text(original, encoding="utf-8")
    leido = []

    def buscar(h, escenas, *a):
        leido.extend(i for i, _ in escenas)
        o = lambda q, p: {"que": q, "cita": "Ana llegó.", "escena": "1", "peso": p}
        return {"corto": [o("A", 0.6), o("B", 0.3), o("C", 0.1)], "medio": [], "largo": []}, []

    monkeypatch.setattr(futuros, "buscar_futuros", buscar)
    monkeypatch.setattr(ollama, "comprobar_ia", lambda m: None)
    t = Taller(tmp_path)
    t.ideas.buscar({"archivo": "a.ghost", "escena": "1"})
    while t.tareas.actual["estado"] == "leyendo":
        time.sleep(0.01)
    assert t.tareas.actual["estado"] == "listo" and leido == ["1"]  # no mira el futuro ya escrito
    h = t.historias.ver("a.ghost")
    assert not h["futuros"]["1"]["vieja"] and not h["deshacer"]
    assert (tmp_path / "a.ghost").read_text(encoding="utf-8") == original
    t.ideas.descartar({"archivo": "a.ghost", "escena": "1", "plazo": "corto", "que": "A"})
    h = t.historias.ver("a.ghost")
    assert [round(x["peso"], 2) for x in h["futuros"]["1"]["plazos"]["corto"]] == [0.75, 0.25]
    (tmp_path / "a.md").write_text("**1.** Ana llegó.\n\n**2.** Otra cosa.\n", encoding="utf-8")
    assert not t.historias.ver("a.ghost")["futuros"]["1"]["vieja"]  # cambió algo posterior
    (tmp_path / "a.md").write_text("**1.** Leo llegó.\n\n**2.** Otra cosa.\n", encoding="utf-8")
    assert t.historias.ver("a.ghost")["futuros"]["1"]["vieja"]


def test_descartar_una_idea_y_una_nota_son_cosas_distintas(con_texto):
    """Las dos se llamaban igual y «Descartar…» en una nota fallaba siempre."""
    raiz = con_texto.carpeta.raiz
    ghost = 'manuscrito "h.md"\npersonaje A\nescena 1 "uno"\n  presentes A\n'
    texto = "# T\n\n**1.** Un escalofrío le recorrió la espalda a A.\n"
    (raiz / "h.ghost").write_text(ghost, encoding="utf-8")
    (raiz / "h.md").write_text(texto, encoding="utf-8")
    s = Servidor(raiz, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def pedir_(ruta, **pide):
        c = http.client.HTTPConnection("127.0.0.1", s.server_address[1], timeout=10)
        c.request("POST", ruta, json.dumps({"archivo": "h.ghost", **pide}), {"Content-Type": "application/json"})
        respuesta = c.getresponse()
        return respuesta.status, json.loads(respuesta.read())

    def notas():
        _, estado = pedir_("/api/estado_en", ghost=ghost, md=texto, escena="1")
        return [nota["id"] for nota in estado["revision"]["abiertos"]]

    try:
        assert pedir_("/api/descartar", escena="1", plazo="corto", que="x")[0] == 200
        primera, *otras = notas()
        estado, dice = pedir_("/api/descartar_nota", id=primera, motivo="Es la voz del narrador.")
        assert estado == 200 and dice["quedan"] == len(otras) and notas() == otras
    finally:
        s.shutdown()


def test_ensayar_no_guarda_y_escena_con_hechos(tmp_path):
    (tmp_path / "a.md").write_text("**1.** Ana llegó.\n\n**2.** Leo huyó.\n", encoding="utf-8")
    original = """manuscrito "a.md"
personaje Ana
personaje Leo
hilo robo "¿Quién robó?"

escena 1 "a"
  abre robo

escena 2 "b"
  presentes Leo
"""
    (tmp_path / "a.ghost").write_text(original, encoding="utf-8")
    t = Taller(tmp_path)
    r = t.cambios.ensayar({"archivo": "a.ghost", "despues_de": "1", "hechos": ["presentes Ana, Leo", "cierra robo"]})
    assert r == {"choca": [], "duda": [], "abre": [], "cierra": ["¿Quién robó?"]}
    assert t.cambios.ensayar({"archivo": "a.ghost", "despues_de": "1", "hechos": ["muere Leo"]})["choca"]
    assert not t.cambios.ensayar({"archivo": "a.ghost", "escena": "2", "hechos": ["muere Leo"]})["choca"]
    assert (tmp_path / "a.ghost").read_text(encoding="utf-8") == original
    h = t.cambios.cambiar(
        {
            "archivo": "a.ghost",
            "accion": "escena",
            "titulo": "Idea",
            "texto": "[Idea.]",
            "despues_de": "1",
            "hechos": ["presentes Ana, Leo", "cierra robo"],
        }
    )
    assert [e["presentes"] for e in h["escenas"]] == [[], ["Ana", "Leo"], ["Leo"]] and not h["avisos"]
    t.cambios.cambiar({"archivo": "a.ghost", "accion": "deshacer"})
    assert (tmp_path / "a.ghost").read_text(encoding="utf-8") == original


def test_avisa_si_falta_la_ia(monkeypatch):
    def sin_ollama(*a, **k):
        raise OSError("connection refused")

    monkeypatch.setattr(RED, "open", sin_ollama)
    with pytest.raises(ErrorGhost, match="abre Ollama"):
        ollama.comprobar_ia("qwen3:8b")

    class Respuesta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    monkeypatch.setattr(RED, "open", lambda *a, **k: Respuesta(b'{"models": [{"name": "llama3:latest"}]}'))
    with pytest.raises(ErrorGhost, match="ollama pull qwen3:8b"):
        ollama.comprobar_ia("qwen3:8b")
    ollama.comprobar_ia("llama3")


def test_se_cierra_sin_pagina(tmp_path):
    s = Servidor(tmp_path, 0)
    s.visto -= 400
    servidor.cerrar_sin_pagina(s, paso=0.01)
    s.serve_forever()  # vuelve en cuanto el vigilante lo cierra
    s.server_close()


def test_organizar_capitulos(tmp_path):
    (tmp_path / "m.md").write_text(
        "# T\n\n## Uno\n\n**1.** uno\n\n**2.** dos\n\n## Dos\n\n**3.** tres\n", encoding="utf-8"
    )
    (tmp_path / "h.ghost").write_text(
        'manuscrito "m.md"\npersonaje P\n\ncapitulo "Uno"\nescena 1 "A"\n  edad P 1\n\n'
        'escena 2 "B"\n\ncapitulo "Dos"\nescena 3 "C"\n',
        encoding="utf-8",
    )
    t = Taller(tmp_path)
    caps = lambda h: [(e["id"], e["capitulo"]) for e in h["escenas"]]
    # una escena nueva entra en el capítulo de la de antes, y los hechos se añaden en su sitio
    h = pedir(t, "escena", titulo="N", texto="nueva", despues_de="2")
    assert caps(h) == [("1", "Uno"), ("2", "Uno"), ("3", "Uno"), ("4", "Dos")]
    h = pedir(t, "anadir", escena="3", texto="edad P 2")
    assert [f["crudo"] for f in h["hechos"] if f["escena"] == "3"] == ["edad P 2"]
    # se cambia de capítulo, y el texto sigue al .ghost
    h = pedir(t, "organizar", escena="3", despues_de="2", capitulo="Dos")
    assert caps(h) == [("1", "Uno"), ("2", "Uno"), ("3", "Dos"), ("4", "Dos")]
    h = pedir(t, "capitulo", viejo="Dos", nuevo="Final")
    assert caps(h)[2:] == [("3", "Final"), ("4", "Final")]
    assert (tmp_path / "m.md").read_text(
        encoding="utf-8"
    ) == "# T\n\n## Uno\n\n**1.** uno\n\n**2.** dos\n\n## Final\n\n**3.** nueva\n\n**4.** tres\n"


def test_nuevo_capitulo(tmp_path):
    (tmp_path / "m.md").write_text(
        "# T\n\n## Uno\n\n**1.** uno\n\n**2.** dos\n\n**3.** tres\n\n## Dos\n\n**4.** cuatro\n", encoding="utf-8"
    )
    (tmp_path / "h.ghost").write_text(
        'manuscrito "m.md"\n\ncapitulo "Uno"\nescena 1 "A"\nescena 2 "B"\nescena 3 "C"\n\n'
        'capitulo "Dos"\nescena 4 "D"\n',
        encoding="utf-8",
    )
    t = Taller(tmp_path)
    h = pedir(t, "nuevo_capitulo", titulo="Medio", desde="2")
    assert [e["capitulo"] for e in h["escenas"]] == ["Uno", "Medio", "Medio", "Dos"]
    assert "## Medio\n\n**2.** dos" in (tmp_path / "m.md").read_text(encoding="utf-8")
    with pytest.raises(ErrorGhost, match="ya hay un capítulo"):
        pedir(t, "nuevo_capitulo", titulo="Dos", desde="1")


def test_ficha_nueva_con_capitulos(tmp_path):
    (tmp_path / "h.ghost").write_text('personaje A\n\n# --- escenas\ncapitulo "Uno"\nescena 1 "a"\n', encoding="utf-8")
    t = Taller(tmp_path)
    t.cambios.cambiar({"archivo": "h.ghost", "accion": "anadir", "escena": None, "texto": "personaje B"})
    assert (tmp_path / "h.ghost").read_text(encoding="utf-8").startswith("personaje A\npersonaje B\n\n# --- escenas")


def test_salta_paquetes_y_proyectos_de_ghost_novel_engine(tmp_path):
    (tmp_path / "h.ghost").write_text(GHOST, encoding="utf-8")
    (tmp_path / "h.md").write_text("Texto.", encoding="utf-8")
    entrega = tmp_path / "ENTREGA"
    proyecto = entrega / "NOVELA"
    (proyecto / "SOURCE").mkdir(parents=True)
    (proyecto / "manifest.json").write_text('{"format": "GHOST", "format_version": "1.0.0"}', encoding="utf-8")
    (proyecto / "SOURCE" / "MAIN.md").write_text("# Novela", encoding="utf-8")
    (proyecto / "SOURCE" / "otra.ghost").write_text(GHOST, encoding="utf-8")
    with zipfile.ZipFile(entrega / "NOVELA.ghost", "w") as z:
        z.writestr("manifest.json", "{}")
    # una carpeta con un manifest.json que no es de GHOST sí se recorre
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "manifest.json").write_text('{"name": "app"}', encoding="utf-8")
    (tmp_path / "web" / "notas.md").write_text("Notas.", encoding="utf-8")
    t = Taller(tmp_path)
    a = t.archivos()
    assert a["historias"] == ["h.ghost"]
    assert a["manuscritos"] == ["h.md", "web/notas.md"]
    with pytest.raises(ErrorGhost, match="paquete de GHOST Novel Engine"):
        t.carpeta.ruta("ENTREGA/NOVELA.ghost")
    with pytest.raises(ErrorGhost, match="no encuentro"):
        t.carpeta.ruta("../fuera.ghost")


@pytest.mark.skipif(repositorio.sin_git() is not None, reason="hace falta git")
def test_versiones_desde_la_app(tmp_path):
    t = Taller(tmp_path)
    t.historias.crear({"titulo": "Uno", "texto": "La casa estaba vacía.\n\n***\n\nNadie volvió."})
    nombre = "uno.ghost"
    e = t.versionado.lista(nombre)
    assert [v["automatica"] for v in e["versiones"]] == [True]  # crear deja la primera, automática
    t.versionado.guardar({"archivo": nombre, "titulo": "Primer borrador"})
    ed = t.editor.abrir(nombre)
    t.editor.guardar(
        {
            "archivo": nombre,
            "ghost": ed["ghost"]["texto"],
            "ghost_original": ed["ghost"]["texto"],
            "md": ed["md"]["texto"].replace("vacía", "llena"),
            "md_original": ed["md"]["texto"],
        }
    )
    assert t.historias.ver(nombre)["deshacer"] is True
    assert t.historias.ver(nombre)["versiones"] == {
        "borrador": None,
        "aviso": {"nivel": "sin", "texto": "Sin copia: tus versiones solo están en este equipo"},
    }
    viejo = t.versionado.lista(nombre)["versiones"][0]["id"]
    d = t.versionado.comparar(nombre, viejo)
    assert d["escenas"][0]["estado"] == "cambiada"
    t.versionado.volver({"archivo": nombre, "version": viejo})
    assert "vacía" in (tmp_path / "uno.md").read_text(encoding="utf-8")
    assert t.historias.ver(nombre)["deshacer"] is False  # Deshacer empieza de cero; lo de antes es una versión
    t.versionado.borrador({"archivo": nombre, "accion": "crear", "titulo": "Final triste"})
    assert t.historias.ver(nombre)["versiones"]["borrador"] == "Final triste"
    with pytest.raises(ErrorGhost, match="desconocida"):
        t.versionado.borrador({"archivo": nombre, "accion": "explotar"})
    with pytest.raises(ErrorGhost, match="no encuentro"):
        t.versionado.lista("../fuera.ghost")
    with pytest.raises(ErrorGhost, match="elegido"):
        t.versionado.copiar({"archivo": nombre})
    destino = tmp_path.parent / (tmp_path.name + "-copia")
    destino.mkdir()
    t.versionado.elegir_copia({"archivo": nombre, "carpeta": str(destino)})
    for _ in range(100):
        if nombre not in t.versiones.copias.copiando:
            break
        time.sleep(0.05)
    assert (destino / "Ghostwriter" / "uno.versiones.bundle").is_file()
    assert t.historias.ver(nombre)["versiones"]["aviso"] is None
    otro = Taller(tmp_path.parent / (tmp_path.name + "-otro"))
    otro.carpeta.raiz.mkdir()
    otro.versiones = Versiones(otro.carpeta.raiz)
    assert otro.versionado.recuperables({"origen": str(destino)})["historias"] == [
        {"historia": nombre, "existe": False}
    ]
    assert otro.versionado.recuperar({"origen": str(destino), "historia": nombre}) == nombre
    assert otro.archivos()["historias"] == [nombre]


@pytest.mark.skipif(repositorio.sin_git() is not None, reason="hace falta git")
def test_rutas_de_versiones(taller):
    s = Servidor(taller.carpeta.raiz, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    p = s.server_address[1]

    def pedir_(metodo, ruta, cuerpo=None):
        c = http.client.HTTPConnection("127.0.0.1", p, timeout=20)
        c.request(
            metodo,
            ruta,
            json.dumps(cuerpo) if cuerpo is not None else None,
            {"Content-Type": "application/json"} if cuerpo is not None else {},
        )
        r = c.getresponse()
        return r.status, json.loads(r.read())

    st, d = pedir_("POST", "/api/version", {"archivo": "h.ghost", "titulo": "Antes de nada"})
    assert st == 200 and d["versiones"][0]["titulo"] == "Antes de nada"
    st, d = pedir_("GET", "/api/versiones?archivo=h.ghost")
    assert st == 200 and d["cambios"] is False and d["copia"]["aviso"]["nivel"] == "sin"
    st, d = pedir_("GET", f"/api/comparar?archivo=h.ghost&viejo={d['versiones'][0]['id']}")
    assert st == 200 and d["resumen"] == "Sin cambios"
    st, d = pedir_("POST", "/api/borrador", {"archivo": "h.ghost", "accion": "crear", "titulo": "a/b"})
    assert st == 400 and "solo puede llevar" in d["error"]
    s.shutdown()


# Escenas del plan que aún no están escritas


@pytest.fixture
def a_medias(con_texto):
    """La 1 escrita, y la 2 y la 3 por escribir."""
    ruta = con_texto.carpeta.raiz / "mi-novela-uno.ghost"
    ruta.write_text(
        ruta.read_text(encoding="utf-8")
        + 'personaje Ana\n\ncapitulo "A"\nescena 1 "a"\nescena 2 "b"\n  debe presentes Ana\n\ncapitulo "B"\nescena 3 "c"\n',
        encoding="utf-8",
    )
    (ruta.parent / "mi-novela-uno.md").write_text("# Mi Novela: uno\n\n## A\n\n**1.** Uno.\n", encoding="utf-8")
    return con_texto


def _como_queda(t):
    leer = lambda ext: (t.carpeta.raiz / f"mi-novela-uno.{ext}").read_text(encoding="utf-8")
    historia = lectura.leer(leer("ghost"))
    return {ident: escena.titulo for ident, escena in historia.escenas.items()}, leer("md")


def test_el_plan_se_reordena_aunque_falte_texto(a_medias):
    hacer(a_medias, "organizar", escena="2", despues_de=None, titulo="b")
    escenas, md = _como_queda(a_medias)
    assert escenas == {"1": "b", "2": "a", "3": "c"} and md == "# Mi Novela: uno\n\n## A\n\n**2.** Uno.\n"
    hacer(a_medias, "borrar_escena", escena="1")
    escenas, md = _como_queda(a_medias)
    assert escenas == {"1": "a", "2": "c"} and md == "# Mi Novela: uno\n\n## A\n\n**1.** Uno.\n"


def test_una_escena_nueva_puede_ir_vacia(a_medias):
    hacer(a_medias, "escena", titulo="d", texto=" ", despues_de="1")
    escenas, md = _como_queda(a_medias)
    assert escenas == {"1": "a", "2": "d", "3": "b", "4": "c"} and "**1.** Uno.\n" in md
    hacer(a_medias, "escena", titulo="e", texto="Dos.", despues_de="4")
    assert _como_queda(a_medias)[1].endswith("**1.** Uno.\n\n## B\n\n**5.** Dos.\n")


def test_en_un_texto_sin_numeros_no_se_adivina_cual_falta(a_medias):
    ruta = a_medias.carpeta.raiz / "mi-novela-uno.md"
    ruta.write_text("# T\n\nUno.\n\n***\n\nOtro.\n", encoding="utf-8")
    with pytest.raises(ErrorGhost, match="no coinciden"):
        hacer(a_medias, "organizar", escena="2", despues_de=None, titulo="b")

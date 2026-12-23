"""Señales entre los libros de una saga: quién se entera de un cambio, quién no, y cuándo se retira el aviso."""

from __future__ import annotations

import json
import shutil

import pytest
from comun import RAIZ, docx

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.ia.asistente.asistente import Asistente
from ghostwriter.lenguaje import lectura
from ghostwriter.senales import decir_senales, senales
from ghostwriter.taller.taller import Taller

SAGA = "s/dos-caminos.saga"
LIBROS = {
    1: "s/1-patio.ghost",
    2: "s/2-urrutia.ghost",
    3: "s/3-muelle.ghost",
    4: "s/4-montealban.ghost",
    5: "s/5-fabian.ghost",
    6: "s/6-ausente.ghost",
    7: "s/7-tarde.ghost",
}


@pytest.fixture
def taller(tmp_path):
    shutil.copytree(RAIZ / "dos-caminos", tmp_path / "s", ignore=shutil.ignore_patterns(".*"))
    t = Taller(tmp_path)
    t.historias.ver(SAGA)  # el punto de partida
    return t


def cambia(t, archivo, antes, despues):
    """Un cambio hecho fuera de Ghostwriter, como con otro editor."""
    f = t.carpeta.raiz / "s" / archivo
    texto = f.read_text(encoding="utf-8")
    assert antes in texto, antes
    f.write_text(texto.replace(antes, despues, 1), encoding="utf-8")


def guarda(t, libro, antes, despues):
    """Lo mismo desde el editor de la app, y lo que la app le cuenta después."""
    e = t.editor.abrir(LIBROS[libro])
    assert antes in e["md"]["texto"]
    t.editor.guardar(
        {
            "archivo": LIBROS[libro],
            "ghost": e["ghost"]["texto"],
            "ghost_original": e["ghost"]["texto"],
            "md": e["md"]["texto"].replace(antes, despues, 1),
            "md_original": e["md"]["texto"],
        }
    )
    return t.historias.ver(LIBROS[libro])["senales"]


def recibidas(t):
    """{libro: [(tipo, de qué libros, frases)]} de toda la saga."""
    x = {
        n: [
            (s["tipo"], [b["numero"] for b in s["de"]], [c["texto"] for c in s["cosas"]])
            for s in t.senales.de_libro(f, False)["recibidas"]
        ]
        for n, f in LIBROS.items()
    }
    return {n: s for n, s in x.items() if s}


ABUELA = ("cuando 1902-09-14", "cuando 1905-09-14")


def test_al_guardar_se_entera_el_libro_que_choca_y_el_que_lo_provoco(taller):
    s = guarda(taller, 5, "[[descubre Narrador fabián]]", "")
    (x,) = s["provocadas"]
    assert s["nuevas"] == [x["id"]] and x["tipo"] == "choque" and [b["numero"] for b in x["para"]] == [6]
    assert "Narrador no sabe «Don Fabián ama a los hombres" in x["texto"]
    assert (x["va"]["archivo"], x["va"]["escena"]) == (LIBROS[6], "1") and x["va"]["linea"]
    assert list(recibidas(taller)) == [6] and recibidas(taller)[6][0][:2] == ("choque", [5])
    # el libro que lo rompió también lo dice entre sus avisos, y la saga dice dónde empezó
    (a,) = [a for a in taller.historias.ver(LIBROS[5])["avisos"] if a["clase"] == "saga"]
    assert a["motivo"].endswith("Empezó con un cambio en este libro") and a["va"]["numero"] == 6
    h = taller.historias.ver(SAGA)
    assert h["avisos"][0]["por"] == [5] and [b["senales"] for b in h["saga"]["libros"]] == [0, 0, 0, 0, 0, 1, 0]
    # solo es nuevo una vez
    assert taller.historias.ver(LIBROS[5])["senales"]["nuevas"] == []
    # al deshacerlo se retira solo, de todas partes
    taller.cambios.cambiar({"archivo": LIBROS[5], "accion": "deshacer"})
    assert recibidas(taller) == {} and taller.historias.ver(LIBROS[5])["senales"]["provocadas"] == []


def test_un_cambio_que_no_choca_llega_solo_a_quien_lo_usa(taller):
    s = guarda(taller, 4, *ABUELA)
    assert {x["tipo"] for x in s["provocadas"]} == {"cambio"} and len(s["nuevas"]) == 2
    r = recibidas(taller)
    assert set(r) == {5, 7}  # los libros 1, 2, 3 y 6 no usan nada que haya cambiado
    assert r[5] == [("cambio", [4], ["Refugio sigue con vida al llegar a este libro; antes ya había muerto"])]
    assert r[7][0][2] == [
        "La muerte de Refugio cambia de fecha: antes, el 14 de septiembre de 1902; ahora, el 14 de septiembre de 1905"
    ]
    assert taller.historias.ver(LIBROS[5])["avisos"] == []  # no es un error


def test_visto_quita_el_aviso_de_ese_libro_y_no_de_los_demas(taller):
    guarda(taller, 4, *ABUELA)
    (x,) = taller.senales.de_libro(LIBROS[5])["recibidas"]
    assert taller.senales.dar_por_visto({"archivo": LIBROS[5], "id": x["id"]})["recibidas"] == []
    assert list(recibidas(taller)) == [7]
    # si vuelve a cambiar, vuelve a avisar: también al devolverlo a como estaba, porque el libro ya contaba con lo nuevo
    guarda(taller, 4, ABUELA[1], ABUELA[0])
    assert list(recibidas(taller)) == [5] and "ya ha muerto" in recibidas(taller)[5][0][2][0]
    taller.senales.dar_por_visto({"archivo": LIBROS[5]})
    assert recibidas(taller) == {}


def test_un_choque_no_se_puede_dar_por_visto(taller):
    guarda(taller, 5, "[[descubre Narrador fabián]]", "")
    assert len(taller.senales.dar_por_visto({"archivo": LIBROS[6]})["recibidas"]) == 1


def test_no_avisa_de_lo_que_no_cambia_nada(taller):
    assert (
        guarda(taller, 4, "Había estudiado, con la paciencia", "Había aprendido, con la calma")["nuevas"] == []
    )  # la prosa
    cambia(taller, "1-patio.md", "[[presenta Refugio]]", "[[presenta Refugio]] ")
    assert recibidas(taller) == {}
    # el orden de los libros lo cambia el escritor en la pantalla de la saga: no es un cambio de ningún libro
    taller.pantalla_saga.cambiar({"archivo": SAGA, "accion": "orden", "orden": [2, 1, 3, 4, 5, 6, 7]})
    assert recibidas(taller) == {}


def test_meter_una_escena_renumera_y_no_avisa(taller):
    guarda(taller, 5, "[[descubre Narrador fabián]]", "")
    taller.senales.dar_por_visto({"archivo": LIBROS[6]})
    antes = recibidas(taller)
    for libro in (4, 5, 6):  # antes de la muerte, en el libro que choca y en el que lo sufre
        taller.cambios.cambiar(
            {
                "archivo": LIBROS[libro],
                "accion": "escena",
                "titulo": "Idea",
                "texto": "[Idea.]",
                "despues_de": "1",
                "cuando": "",
                "lugar": "",
                "presentes": [],
            }
        )
    assert {n: [x[:2] for x in s] for n, s in recibidas(taller).items()} == {
        n: [x[:2] for x in s] for n, s in antes.items()
    }
    assert taller.historias.ver(LIBROS[4])["senales"]["provocadas"] == []


def test_mover_escenas_no_parece_un_choque_nuevo(taller):
    guarda(taller, 5, "[[descubre Narrador fabián]]", "")
    antes = json.loads(taller.senales.cajon(SAGA).read_text(encoding="utf-8"))["principal"]["choques"]
    taller.pantalla_saga.cambiar({"archivo": SAGA, "accion": "orden", "orden": [2, 1, 3, 4, 5, 6, 7]})
    taller.historias.ver(SAGA)
    assert json.loads(taller.senales.cajon(SAGA).read_text(encoding="utf-8"))["principal"]["choques"] == antes


def test_vale_para_un_archivo_cambiado_fuera(taller):
    cambia(taller, "4-montealban.md", *ABUELA)
    assert list(recibidas(taller)) == [5, 7]
    cambia(taller, "4-montealban.md", ABUELA[1], ABUELA[0])
    assert recibidas(taller) == {}


def test_lo_que_cambia_el_propio_libro_no_es_un_aviso_para_el(taller):
    guarda(taller, 5, '[[emocion Narrador "dolor" 5]]', '[[emocion Narrador "dolor" 5]][[sufre Narrador "una herida"]]')
    r = recibidas(taller)
    assert 5 not in r and "Narrador llega con: una herida" in r[6][0][2]


def test_la_primera_vez_no_avisa_de_nada(tmp_path):
    shutil.copytree(RAIZ / "dos-caminos", tmp_path / "s", ignore=shutil.ignore_patterns(".*"))
    t = Taller(tmp_path)
    cambia(t, "5-fabian.md", "[[descubre Narrador fabián]]", "")
    h = t.historias.ver(SAGA)
    assert len(h["avisos"]) == 1 and h["avisos"][0]["por"] == [] and recibidas(t) == {}  # no se sabe quién fue
    # guardar sin haber abierto nada antes también tiene con qué comparar
    shutil.rmtree(tmp_path / ".ghostwriter")
    assert [b["numero"] for x in guarda(t, 4, *ABUELA)["provocadas"] for b in x["para"]] == [5, 7]


def test_un_estado_estropeado_se_empieza_de_cero(taller):
    for malo in ("{", "[]", '{"principal": {"libros": 3}}', '{"principal": []}'):
        taller.senales.cajon(SAGA).write_text(malo, encoding="utf-8")
        assert taller.historias.ver(LIBROS[5])["senales"] == {"recibidas": [], "provocadas": [], "nuevas": []}
    guarda(taller, 4, *ABUELA)
    assert list(recibidas(taller)) == [5, 7]


def test_un_libro_que_no_se_puede_leer_no_impide_guardar_ni_pierde_el_aviso(taller):
    e = taller.editor.abrir(LIBROS[4])
    roto = {
        "archivo": LIBROS[4],
        "ghost": e["ghost"]["texto"] + "personaje\n",
        "ghost_original": e["ghost"]["texto"],
        "md": e["md"]["texto"].replace(*ABUELA),
        "md_original": e["md"]["texto"],
    }
    taller.editor.guardar(roto)
    assert taller.senales.de_libro(LIBROS[5]) == {"recibidas": [], "provocadas": [], "nuevas": []}
    e = taller.editor.abrir(LIBROS[4])
    taller.editor.guardar(
        {
            "archivo": LIBROS[4],
            "ghost": e["ghost"]["texto"].removesuffix("personaje\n"),
            "ghost_original": e["ghost"]["texto"],
            "md": e["md"]["texto"],
            "md_original": e["md"]["texto"],
        }
    )
    assert list(recibidas(taller)) == [5, 7]


def test_los_libros_no_cambian_y_el_estado_se_queda_en_su_carpeta(taller):
    antes = {f: f.read_bytes() for f in (taller.carpeta.raiz / "s").iterdir()}
    guarda(taller, 4, *ABUELA)
    taller.senales.dar_por_visto({"archivo": LIBROS[5]})
    assert [f.name for f, x in antes.items() if f.read_bytes() != x] == ["4-montealban.md"]
    assert set((taller.carpeta.raiz / "s").iterdir()) == set(antes)
    assert taller.senales.cajon(SAGA).parent == taller.carpeta.raiz / ".ghostwriter"


def test_un_libro_sin_saga_no_tiene_senales(tmp_path):
    (tmp_path / "a.ghost").write_text('historia "A"\npersonaje Ana\nescena 1 "Uno"\n', encoding="utf-8")
    t = Taller(tmp_path)
    assert t.historias.ver("a.ghost")["senales"] == {"recibidas": [], "provocadas": [], "nuevas": []}
    assert not list(tmp_path.glob(".ghostwriter/*.senales.json"))


def test_el_arnes_y_el_asistente_las_cuentan(taller):
    a = Arnes(taller.carpeta.raiz / "s")
    a.comprobar("4-montealban")
    prosa = a.leer("4-montealban", "2", anotado=True)["texto"]
    r = a.escribir("4-montealban", "2", prosa.replace(*ABUELA))["otros_libros"]["afecta_a"]
    assert [(x["que"], x["a"], x["acaba_de_pasar"]) for x in r] == [
        ("cambio", ["libro 5, «Don Fabián»"], True),
        ("cambio", ["libro 7, «La última tarde»"], True),
    ]
    assert a.comprobar("5-fabian")["otros_libros"]["le_afecta"][0]["motivos"][0]["escenas"] == ["2"]
    dice = Asistente(Taller(taller.carpeta.raiz / "s"), "5-fabian.ghost").consultas.avisos()
    assert (
        "Ha cambiado algo en el libro 4, «La casa de los Montealbán», que este libro usa: Refugio sigue con vida al "
        "llegar a este libro; antes ya había muerto. Relee la escena 2." in dice
    )


@pytest.mark.parametrize(
    "clave, antes, ahora, frase",
    [
        (
            "vida|Ana",
            ["vive"],
            ["muere|1902-09-14"],
            "Ana ya ha muerto al llegar a este libro: muere el 14 de septiembre de 1902",
        ),
        ("heridas|Ana", [[]], [["cojera"]], "Ana llega con: cojera"),
        ("objeto|llave", [["Ana"]], [["Beto"]], "«llave»: antes lo llevaba Ana; ahora, Beto"),
        ("saber|s", [["Ana", "Beto"]], [["Beto"]], "Ana ya no sabe que «fue ella»"),
        ("saber|s", [["Beto"]], [["", "Ana", "Beto"]], "Ana y el lector ya saben que «fue ella»"),
        ("secreto|s", ["fue ella"], ["fue él"], "El secreto «s» es otro: antes, «fue ella»; ahora, «fue él»"),
        ("hilo|robo", [True], [False], "La pregunta «¿Quién robó?» ya no llega abierta a este libro"),
    ],
)
def test_cada_senal_se_dice_en_una_frase(clave, antes, ahora, frase):
    h = lectura.leer('historia "A"\nsecreto s "fue ella"\nhilo robo "¿Quién robó?"\n')
    assert decir_senales.decir(clave, antes, ahora, h) == frase


def pulso(antes, libros, leen, choques=()):
    return senales.pulso(antes, libros, choques, leen, "2026-01-01T10:00")


def test_el_pulso_solo_salta_si_cambia_el_valor():
    e, s = pulso(None, {"a": 1, "b": 1}, {"a": {}, "b": {"k": ["x"]}})
    assert s == []
    e2, s = pulso(e, {"a": 2, "b": 1}, {"a": {}, "b": {"k": ["x"]}})  # «a» cambia, pero no lo que lee «b»
    assert s == [] and e2["origen"] == {}
    e3, s = pulso(e2, {"a": 3, "b": 1}, {"a": {}, "b": {"k": ["y"]}})
    assert s == [{"tipo": "cambio", "para": "b", "por": ["a"], "clave": "k"}] and e3["visto"]["b"] == {"k": ["x"]}
    e4, s = pulso(e3, {"a": 3, "b": 2}, {"a": {}, "b": {"k": ["y"]}})  # «b» se edita: sigue pendiente hasta «Visto»
    assert s == [] and e4["origen"]["b"]["k"]["por"] == ["a"]
    e5, _ = pulso(e4, {"a": 4, "b": 2}, {"a": {}, "b": {"k": ["x"]}})  # vuelve a como estaba
    assert e5["origen"] == {}
    visto = senales.dar_por_visto(json.loads(json.dumps(e4)), "b", "a")
    assert visto["origen"] == {} and visto["visto"]["b"] == {"k": ["y"]}


def test_el_pulso_con_datos_que_aparecen_y_desaparecen():
    e, _ = pulso(None, {"a": 1, "b": 1}, {"b": {"k": ["x"]}})
    e2, s = pulso(e, {"a": 2, "b": 1}, {"b": {}})  # «a» quita algo que «b» leía
    assert [x["clave"] for x in s] == ["k"]
    assert senales.dar_por_visto(e2, "b")["visto"]["b"] == {}
    e3, s = pulso(e, {"a": 1, "b": 2}, {"b": {}})  # «b» deja de usarlo él mismo
    assert s == [] and e3["visto"]["b"] == {}
    e4, s = pulso(e, {"a": 1, "b": 1, "c": 1}, {"b": {"k": ["x"]}, "c": {"k": ["z"]}})  # un libro nuevo empieza al día
    assert s == [] and e4["visto"]["c"] == {"k": ["z"]}


def test_avisa_de_lo_que_se_quita_en_word(tmp_path):
    uno = [("Ttulo1", "Uno"), "Ana llegó al pueblo con una maleta y ninguna explicación para nadie."]
    dos = [("Ttulo1", "Dos"), "Aquella noche Ana murió en la fonda, sin que el médico llegara a tiempo de nada."]
    docx(tmp_path / "a.docx", uno + dos)
    t = Taller(tmp_path)
    t.historias.crear({"titulo": "A", "word": "a.docx"})
    f = tmp_path / "a.ghost"
    ghost = f.read_text(encoding="utf-8").replace("manuscrito", "personaje Ana\nmanuscrito", 1)
    f.write_text(
        ghost.replace('escena 1 "Uno"', 'escena 1 "Uno"\n  cuando 1900\n  presentes Ana').replace(
            'escena 2 "Dos"', 'escena 2 "Dos"\n  cuando 1901\n  presentes Ana\n  muere Ana'
        ),
        encoding="utf-8",
    )
    (tmp_path / "b.ghost").write_text(
        'historia "B"\npersonaje Ana\npersonaje Leo\nescena 1 "Luto"\n  cuando 1902\n  presentes Leo\n  presenta Ana\n',
        encoding="utf-8",
    )
    (tmp_path / "ab.saga").write_text('saga "AB"\nlibro "a.ghost"\nlibro "b.ghost"\n', encoding="utf-8")
    assert t.historias.ver("ab.saga")["saga"]["error"] is None and t.senales.de_libro("b.ghost")["recibidas"] == []
    docx(tmp_path / "a.docx", uno)
    s = t.historias.ver("a.ghost")["senales"]  # al abrirlo se lee el Word nuevo
    assert [x["texto"] for x in s["provocadas"]] == ["Ana sigue con vida al llegar a este libro; antes ya había muerto"]
    assert len(s["nuevas"]) == 1 and len(t.senales.de_libro("b.ghost")["recibidas"]) == 1

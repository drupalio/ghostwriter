from __future__ import annotations

import io
import re
import time

import pytest

from ghostwriter.ia import ollama
from ghostwriter.ia.lectura import (
    buscar_hilos,
    buscar_objetos,
    contexto,
    cuerpos,
    emociones,
    fichas,
    futuros,
    hechos,
    leer_escenas,
    propuesta,
    relaciones,
)
from ghostwriter.ia.lectura.buscar_hilos import RESPONDE
from ghostwriter.ia.lectura.cuerpos import CUERPOS, HERIDA, MUERTE
from ghostwriter.ia.lectura.fichas import FICHAS
from ghostwriter.ia.lectura.hechos import SUPONE
from ghostwriter.ia.ollama import RED, SinIA
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import partes


def respuesta(**k):
    return {"titulo": "T", "lugar": None, "presentes": [], "fecha": None, "edades": [], "saberes": [], **k}


def test_solo_pasan_citas_literales():
    r = respuesta(
        edades=[
            {"personaje": "Ana", "anios": 12, "cita": "«ana tenía doce»"},
            {"personaje": "Ana", "anios": 13, "cita": "Ana tenía trece"},
        ]
    )
    _, lineas, fuera = leer_escenas.a_lineas(r, "Ana tenía\ndoce años")
    assert lineas == ['edad Ana 12 | "Ana tenía doce"'] and len(fuera) == 1


def test_fecha_imposible_se_descarta():
    r = respuesta(fecha={"valor": "2026-02-30", "hora": None, "cita": "hoy"})
    assert leer_escenas.a_lineas(r, "hoy")[1] == []


def test_mes_sin_dia():
    r = respuesta(fecha={"valor": "2008-03-00", "hora": None, "cita": "marzo de 2008"})
    assert leer_escenas.a_lineas(r, "en marzo de 2008")[1] == ['cuando 2008-03 | "marzo de 2008"']


@pytest.mark.parametrize("texto", ["# T\n\n**1.** uno\n\n**2.** dos", "# T\nuno\n\n***\n\ndos", "## A\nuno\n## B\ndos"])
def test_partir(texto):
    assert partes.partir(texto) == [("1", "uno"), ("2", "dos")]


def test_proponer_y_aprobar(tmp_path, monkeypatch):
    (tmp_path / "m.md").write_text("Ana tenía doce años en casa.", encoding="utf-8")
    fichas = {"personajes": ["Ana María"], "lugares": [{"nombre": "Casa", "dentro_de": "Casa"}], "secretos": []}
    escena = respuesta(
        lugar={"nombre": "Casa", "cita": "en casa"},
        presentes=["Ana María"],
        edades=[{"personaje": "Ana María", "anios": 12, "cita": "Ana tenía doce"}],
    )
    turnos = iter([fichas, escena])
    monkeypatch.setattr(ollama, "pedir", lambda *a: next(turnos))
    texto, _ = propuesta.proponer(tmp_path / "m.md", None, "m", False)
    ruta = tmp_path / "p.ghost"
    ruta.write_text(texto, encoding="utf-8")
    # personaje sí, lugar sí, «en» no, presentes sí, edad corregida
    r = iter(["s", "s", "n", "s", "e", 'edad "Ana María" 13'])
    assert propuesta.aprobar(ruta, lambda _: next(r)) == 0
    e = lectura.leer(ruta.read_text(encoding="utf-8")).escenas["1"]
    assert e.lugar is None and e.edades[0][:2] == ("Ana María", 13)
    ruta.write_text(texto, encoding="utf-8")
    r = iter(["s", "q"])
    assert propuesta.aprobar(ruta, lambda _: next(r)) == 4


def test_relaciones_con_respaldo(monkeypatch):
    r = lambda c, a, t, b: {"cita": c, "personaje": a, "tipo": t, "con": b}
    monkeypatch.setattr(
        ollama,
        "pedir",
        lambda *a: {
            "relaciones": [
                r("su madre, ana", "Ana", "madre de", "Leo"),
                r("inventada", "Leo", "jefe de", "Ana"),
                r("su madre", "Ana", "madre de", "Ana"),
                r("Leo vio", "Leo", "enemigo de", "Ana"),
                r("la hija del capitán", "Ana", "hija de", "Leo"),
                r("su madre", "Ana", "madre", "Leo"),
            ]
        },
    )
    lineas, fuera = relaciones.buscar_relaciones(
        "Leo vio a su madre, Ana.\n\nAna, la hija del capitán.", ["Ana", "Leo"], "m"
    )
    assert lineas == ['relacion Ana "madre de" Leo | "su madre, Ana"'] and len(fuera) == 5


def test_emociones_con_respaldo(monkeypatch):
    e = lambda c, p, x, i: {"cita": c, "personaje": p, "emocion": x, "intensidad": i}
    monkeypatch.setattr(
        ollama,
        "pedir",
        lambda *a: {
            "emociones": [
                e("le temblaban", "Ana", "Miedo", 4),
                e("las manos", "Ana", "ira", 1),
                e("inventada", "Leo", "ira", 1),
            ]
        },
    )
    lineas, fuera = emociones.buscar_emociones("Le temblaban las manos.", ["Ana", "Leo"], "m")
    assert lineas == ['emocion Ana "miedo" 4 | "Le temblaban"'] and len(fuera) == 2


def test_heridas_de_verdad():
    si = ["se rompió la muñeca", "Resbaló y se abrió la ceja", "tosió sangre", "tenía fiebre", "le partió el brazo"]
    no = ["rompió el arco contra la rodilla", "limpió la sangre", "abrió la puerta", "oyó romperse contra las piedras"]
    assert all(re.search(HERIDA, t, re.I) for t in si) and not any(re.search(HERIDA, t, re.I) for t in no)
    assert re.search(MUERTE, "falleció el domingo", re.I) and not re.search(MUERTE, "llegó al café", re.I)


def test_cuerpos_no_molesta_a_la_ia_sin_motivo(monkeypatch):
    monkeypatch.setattr(ollama, "pedir", lambda *a: pytest.fail("no hacía falta"))
    assert cuerpos.buscar_cuerpos("Ana llegó al café.", ["Ana"], "m") == ([], [])


def test_objetos_repetidos(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "pedir",
        lambda i, t, e, m: {p: "objeto" if p in ("llaves", "sobre") else "otro" for p in e["properties"]},
    )
    escenas = [
        ("1", "Dejó las llaves sobre la mesa."),
        ("2", "Abrió con la llave. El sobre, un lápiz."),
        ("3", "Quemó el sobre."),
    ]
    assert buscar_objetos.buscar_objetos(escenas, ["Ana"], [], "m") == {"llaves": ["1", "2"], "sobre": ["2", "3"]}


def test_manos_con_respaldo(monkeypatch):
    f = lambda c, a, r=None: {"cita": c, "objeto": "llave", "accion": a, "personaje": "Ana", "receptor": r}
    texto = "Ana le entregó la llave a Leo. Antes había tirado la llave."
    caso = lambda *linea: (
        monkeypatch.setattr(ollama, "pedir", lambda *a: {"acciones": linea}),
        buscar_objetos.buscar_manos(texto, ["llave"], ["Ana", "Leo"], "m"),
    )[1]
    assert caso(f("Ana le entregó la llave a Leo.", "da", "Leo")) == [
        'da Ana llave a Leo | "Ana le entregó la llave a Leo."'
    ]
    se_ve = ['muestra llave | "Ana le entregó la llave a Leo."']
    assert caso(f("Ana le entregó la llave a Leo.", "destruye")) == se_ve  # la frase no dice eso
    assert caso(f("Antes había tirado la llave.", "deja")) == se_ve  # no ocurre ahora


def test_manos_quitar_y_con(monkeypatch):
    def caso(texto, accion):
        f = {"cita": texto, "objeto": "llave", "accion": accion, "personaje": "Leo", "receptor": None}
        monkeypatch.setattr(ollama, "pedir", lambda *a: {"acciones": [f]})
        return buscar_objetos.buscar_manos(texto, ["llave"], ["Ana", "Leo"], "m")[0].split(" | ")[0]

    assert caso("Leo le quitó la llave a Ana.", "coge") == 'coge Leo llave porque "se lo quita a otro"'
    assert caso("Leo abrió con la llave vieja.", "usa") == "usa Leo llave"
    assert caso("Leo, con el brazo roto, habló de la llave.", "usa") == "muestra llave"


def test_pesar_anula_la_posicion():
    # el modelo siempre prefiere la primera letra: sin rotar ganaría la primera opción
    vueltas = [[0, -5, -5], [-5, -5, 0], [-5, 0, -5]]
    assert ollama.pesar(vueltas, 1) == pytest.approx([1 / 3] * 3)
    gana = ollama.pesar([[0, -4], [0, -4]], 1)[0]
    assert gana > ollama.pesar([[0, -4], [0, -4]], 8)[0] > 0.5


HISTORIA = lectura.leer("""personaje Ana
personaje Leo
personaje Eva
escena 1 "a"
  muere Leo
escena 2 "b"
""")


def test_futuros_solo_lo_que_se_apoya_en_el_texto(monkeypatch):
    def pedir(instrucciones, texto, esquema, modelo):
        if instrucciones.startswith(CUERPOS):
            pytest.fail("la muerte de esa escena ya está anotada: preguntar solo sirve para matar a otro")
        quienes = next(iter(esquema["properties"].values()))["items"]["properties"]["quien"]["enum"]
        assert quienes == ["Ana", "Eva"]
        f = lambda que, cita="Leo murió solo.": {"cita": cita, "quien": "Ana", "porque": "", "que": que}
        lista = [
            f("Ana huye del pueblo"),
            f("Leo vuelve a casa"),
            f("Eva confiesa el robo", "no está en el texto"),
            f("Ana llama a Marcos"),
            f("Ana se queda mirando la nieve"),
            f("Eva quema la carta"),
        ]
        return {p: lista for p in esquema["properties"]}

    monkeypatch.setattr(ollama, "pedir", pedir)
    monkeypatch.setattr(futuros, "buscar_hechos", lambda *a: [])
    monkeypatch.setattr(ollama, "sondear", lambda p, c, ops, m: [[-8.0 * i for i in range(len(ops))][::-1]])
    r, fuera = futuros.buscar_futuros(HISTORIA, [("1", "Leo murió solo."), ("2", "Ana y Eva lloraron.")], "m")
    assert [o["que"] for o in r["corto"]] == ["Eva quema la carta", "Ana huye del pueblo"]
    assert sum(o["peso"] for o in r["corto"]) == pytest.approx(1) and r["corto"][0]["escena"] == "1"
    assert r["medio"] == [] and "Leo vuelve a casa" in fuera


def test_contexto_recorta_por_el_principio():
    c, muertos = contexto.contexto_hasta(HISTORIA, [("1", "x" * 6000), ("2", "y" * 6000)])
    assert "yyy" in c and "xxx" not in c and "ANTES: a" in c and muertos == ["Leo"] and len(c) < 9500


def test_hechos_de_una_idea(monkeypatch):
    h = lectura.leer("""personaje Ana
personaje Leo
secreto robo "Leo robó el collar"
secreto otro "Eva mintió en el juicio"
hilo collar "¿Quién robó el collar?"
objeto collar
suceso boda "Ana y Leo se casan"
""")

    def pedir(instrucciones, texto, esquema, modelo):
        if instrucciones in (SUPONE, RESPONDE):
            return {"veredicto": "sí"}
        return {
            "emocion": "Culpa.",
            "intensidad": "4",
            "acciones": [
                {"hecho": "da", "personaje": "Leo", "objeto": "collar", "a": "Ana"},
                {"hecho": "destruye", "personaje": "Leo", "objeto": "collar", "a": None},
            ],
        }

    monkeypatch.setattr(ollama, "pedir", pedir)
    r = hechos.buscar_hechos(
        "Leo confiesa que robó el collar y se lo devuelve a Ana", h, ["Ana", "Leo"], ["collar"], "m"
    )
    assert r == [
        "presentes Leo, Ana",
        "revela Leo robo a Ana",
        "cierra collar",
        "da Leo collar a Ana",
        'emocion Leo "culpa" 4',
    ]
    lectura.leer(
        'personaje Ana\npersonaje Leo\nsecreto robo "x"\nhilo collar "x"\nobjeto collar\nescena 1 "a"\n  '
        + "\n  ".join(r)
    )


ESCENAS_HILO = [
    ("1", "Alguien cavó junto al pozo de noche. Ana lleva un canesú azul."),
    ("2", "Ana duerme. " * 400),
    ("3", "Leo confesó que cavó junto al pozo él solo."),
    ("4", "Nadie habló del pozo." + " Llovía." * 500),
]


def test_hilos_solo_intrigas_y_cierre_lejos(monkeypatch):
    def pedir(instrucciones, texto, esquema, modelo):
        if RESPONDE in texto:
            return {"respuesta": "Leo cavó junto al pozo", "veredicto": "sí"}
        if "elegidas" in esquema["properties"]:
            assert "pozo?" not in texto  # lo que el libro responde no pasa la criba
            return {"elegidas": [{"numero": "2"}]}
        f = lambda p, c: {"cita": c, "pregunta": p}
        if "Nadie" in texto:
            return {
                "planes": [],
                "misterios": [
                    f("¿Por qué calla Eva?", "Nadie habló del pozo."),
                    f("¿Dónde vive Hugo?", "Nadie habló del pozo."),
                ],
            }
        return {
            "planes": [],
            "misterios": [
                f("¿Quién cavó junto al pozo?", "Alguien cavó junto al pozo, de noche"),  # no es literal
                f("¿Quién estuvo cavando junto al pozo?", "Alguien cavó junto al pozo de noche."),
                f("¿Qué significa el canesú de Ana?", "Ana lleva un canesú azul."),
                f("¿Quién es Marcos?", "Marcos vendrá mañana a caballo"),
            ]
            if "Alguien" in texto
            else [],
        }

    def sondear(pregunta, contexto, opciones, modelo, instrucciones=None):
        if len(opciones) == 2:
            return [[-20, 0] if "canesú" in contexto.split("PREGUNTA")[1] else [0, -20]]
        return [[0, -20, -20] if "Leo confesó" in contexto else [-20, -20, 0]]

    monkeypatch.setattr(ollama, "pedir", pedir)
    monkeypatch.setattr(ollama, "sondear", sondear)
    hilos, fuera = buscar_hilos.buscar_hilos(ESCENAS_HILO, "m")
    assert hilos[1:] == [("¿Dónde vive Hugo?", "4", "Nadie habló del pozo.", None, None)]
    assert hilos[:1] == [
        (
            "¿Quién cavó junto al pozo?",
            "1",
            "Alguien cavó junto al pozo de noche.",
            "3",
            "Leo confesó que cavó junto al pozo él solo.",
        )
    ]
    assert len(fuera) == 4


def test_un_hilo_ya_respondido_en_su_escena_no_cuenta(monkeypatch):
    monkeypatch.setattr(ollama, "sondear", lambda p, c, ops, m, i=None: [[0] + [-20] * (len(ops) - 1)])
    monkeypatch.setattr(
        ollama,
        "pedir",
        lambda i, t, *a: (
            {"respuesta": "Leo", "veredicto": "sí"}
            if RESPONDE in t
            else {"planes": [], "misterios": [{"cita": "Leo cavó junto al pozo.", "pregunta": "¿Quién cavó?"}]}
        ),
    )
    assert buscar_hilos.buscar_hilos([("1", "Leo cavó junto al pozo.")], "m")[0] == []


def test_fichas_de_un_libro_largo_por_trozos(tmp_path, monkeypatch):
    """Un libro entero no cabe de una vez: se leen trozos y se queda lo que vuelve a salir."""
    capitulos = [
        f"**{i}.** " + ("Ana habló con Beto en el Patio de la Casa. " * 60) + f"Pasó Zoe{i}." for i in range(1, 7)
    ]
    texto = "\n\n".join(capitulos)
    leidos = []

    def pedir(instrucciones, trozo, esquema, modelo, pensar=False):
        if instrucciones == FICHAS:
            assert len(trozo) < 9500
            leidos.append(trozo)
            zoe = re.search(r"Zoe\d", trozo)[0]
            return {
                "personajes": ["Ana", "Beto", zoe],
                "secretos": [],
                "lugares": [{"nombre": "Patio", "dentro_de": "Casa"}, {"nombre": "Casa", "dentro_de": None}],
            }
        return {"titulo": "t", "hechos": []}

    monkeypatch.setattr(ollama, "pedir", pedir)
    h = fichas.deducir_fichas(texto, "m")
    assert len(leidos) > 1
    assert list(h.personajes) == ["Ana", "Beto"]  # cada Zoe sale una sola vez
    assert list(h.lugares.items()) == [("Casa", None), ("Patio", "Casa")]

    md, base = tmp_path / "a.md", tmp_path / "a.ghost"
    md.write_text(texto, encoding="utf-8")
    base.write_text(
        'historia "A"\nmanuscrito "a.md"\n' + "".join(f'escena {i} "c{i}"\n' for i in range(1, 7)), encoding="utf-8"
    )
    monkeypatch.setattr(leer_escenas, "leer_escena", lambda i, e, h, m, p: (f"c{i}", [], []))
    final, _ = propuesta.proponer(md, base, "m", False)
    assert 'historia "A"' in final and "personaje Ana  #?" in final and "lugar Patio en Casa  #?" in final


def test_una_escena_que_falla_no_tira_la_lectura(tmp_path, monkeypatch):
    md = tmp_path / "a.md"
    md.write_text("**1.** Ana llegó.\n\n**2.** Ana se fue.\n", encoding="utf-8")
    base = tmp_path / "a.ghost"
    base.write_text('manuscrito "a.md"\npersonaje Ana\nescena 1 "x"\nescena 2 "y"\n', encoding="utf-8")

    def leer(ident, *a):
        if ident == "1":
            raise ErrorGhost("la respuesta de la IA quedó cortada")
        return "Se va", ["presentes Ana"], []

    monkeypatch.setattr(leer_escenas, "leer_escena", leer)
    final, fuera = propuesta.proponer(md, base, "m", False)
    assert 'escena 1 "Escena 1"' in final and "presentes Ana  #?" in final
    assert fuera == [
        "escena 1: no la pude leer (la respuesta de la IA quedó cortada); prueba «Buscar hechos con IA» en ella"
    ]


def test_una_respuesta_cortada_se_repite(monkeypatch):
    llamadas = []

    def llamar(instrucciones, texto, modelo, tope, temperatura=0, **mas):
        llamadas.append((tope, temperatura))
        if len(llamadas) == 1:
            return {"done_reason": "length", "message": {"content": '{"a": [1, 1, 1'}}
        return {"done_reason": "stop", "message": {"content": '{"a": [1]}'}}

    monkeypatch.setattr(ollama, "llamar", llamar)
    assert ollama.pedir("i", "t", {}, "m") == {"a": [1]}
    assert llamadas == [(3000, 0), (3000, 0.4)]


def test_sin_ollama_la_lectura_para(tmp_path, monkeypatch):
    md = tmp_path / "a.md"
    md.write_text("**1.** Ana llegó.\n\n**2.** Ana se fue.\n", encoding="utf-8")
    base = tmp_path / "a.ghost"
    base.write_text('manuscrito "a.md"\npersonaje Ana\nescena 1 "x"\nescena 2 "y"\n', encoding="utf-8")

    def leer(*a):
        raise SinIA("no puedo hablar con Ollama")

    monkeypatch.setattr(leer_escenas, "leer_escena", leer)
    with pytest.raises(SinIA):
        propuesta.proponer(md, base, "m", False)


def _siempre_cortada(*a, **k):
    return {"done_reason": "length", "message": {"content": "{"}}


def test_relaciones_y_trama_siguen_si_la_ia_se_corta(monkeypatch):
    monkeypatch.setattr(ollama, "llamar", _siempre_cortada)
    lineas, fuera = relaciones.buscar_relaciones(
        "**1.** Ana mira a Luis.\n\n**2.** Luis se va.\n", ["Ana", "Luis"], "m"
    )
    assert lineas == [] and fuera == ["parte 1 de 1: la IA no dio una respuesta completa"]
    lineas, fuera = emociones.buscar_emociones("Ana llora.", ["Ana"], "m")
    assert lineas == [] and fuera == ["emociones: la IA no dio una respuesta completa"]
    lineas, fuera = cuerpos.buscar_cuerpos("Ana murió en la cama.", ["Ana"], "m")
    assert lineas == [] and fuera == ["muertes y heridas: la IA no dio una respuesta completa"]
    monkeypatch.setattr(ollama, "sondear", lambda *a, **k: [[0, -9]])
    hilos, fuera = buscar_hilos.buscar_hilos([("1", "Ana llegó."), ("2", "Ana se fue.")], "m")
    assert hilos == [] and fuera[0] == "hilos de la escena 1: la IA no dio una respuesta completa"


def test_fichas_sin_repetidos_ni_inventos(monkeypatch):
    """«Sr. Utterson» y «Utterson» son uno; «Madrid» no sale en el libro; «Yo» no es un personaje."""
    capitulos = [
        f"**{i}.** " + ("El Sr. Utterson habló con Utterson y con Jekyll en la casa. " * 60) for i in range(1, 5)
    ]
    texto = "\n\n".join(capitulos)

    def pedir(instrucciones, trozo, esquema, modelo, pensar=False):
        return {
            "personajes": ["El Sr. Utterson", "Utterson", "Doctor Jekyll", "Jekyll", "Yo"],
            "secretos": [],
            "lugares": [
                {"nombre": "Madrid", "dentro_de": None},
                {"nombre": "casa", "dentro_de": None},
                {"nombre": "Casa", "dentro_de": None},
                {"nombre": "mi casa", "dentro_de": None},
            ],
        }

    monkeypatch.setattr(ollama, "pedir", pedir)
    h = fichas.deducir_fichas(texto, "m")
    assert sorted(h.personajes) == ["Jekyll", "Utterson"]
    assert list(h.lugares) == ["Casa"]


def test_un_apellido_compartido_no_une_a_dos():
    assert fichas.unir_nombres(["Jane Bennet", "Elizabeth Bennet", "Sr. Bennet"], lambda k: 1) == [
        "Jane Bennet",
        "Elizabeth Bennet",
        "Sr. Bennet",
    ]


def test_la_edad_tiene_que_estar_en_la_cita():
    assert leer_escenas.dice_numero("hombre de unos cincuenta años", 50)
    assert leer_escenas.dice_numero("cumplía treinta y cinco", 35) and leer_escenas.dice_numero("tenía 23 años", 23)
    assert not leer_escenas.dice_numero("un caballero de edad", 50)
    assert not leer_escenas.dice_numero("Nací en el año de 18**", 18)


def test_espera_a_que_ollama_vuelva(monkeypatch):
    """Ollama se reinicia al actualizarse: la lectura espera en vez de perderse."""
    intentos, esperas = [], []

    class Respuesta(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def urlopen(peticion, timeout):
        intentos.append(1)
        if len(intentos) < 3:
            raise ConnectionResetError("Remote end closed connection without response")
        return Respuesta(b'{"done_reason": "stop", "message": {"content": "{}"}}')

    monkeypatch.setattr(RED, "open", urlopen)
    monkeypatch.setattr(time, "sleep", esperas.append)
    assert ollama.pedir("i", "t", {}, "m") == {}
    assert esperas == [5, 10]
    intentos.clear()
    monkeypatch.setattr(RED, "open", lambda *a, **k: (_ for _ in ()).throw(ConnectionRefusedError()))
    with pytest.raises(SinIA):
        ollama.pedir("i", "t", {}, "m")

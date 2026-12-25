"""«Cuenta qué quieres»: de un encargo dicho con palabras corrientes a la clase de texto y lo que se pide. Con un modelo
de mentira."""

from __future__ import annotations

import pytest

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.aun_no import AUN_NO
from ghostwriter.ia import clasificar, ollama
from ghostwriter.ia.clasificar import Encargo
from ghostwriter.lenguaje import cantidades, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller import encargos
from ghostwriter.taller.taller import Taller
from ghostwriter.terminal import principal


@pytest.fixture
def dice(monkeypatch):
    """Pone lo que contesta el modelo: si se sabe qué quiere, la clase que elige, por dónde baja y lo que pide."""

    def poner(clase="novela", *, se_sabe=True, es_historia=False, baja=None, **dichos):
        def sondear(pregunta, contexto, opciones, *_):
            de_que = {clasificar.QUE_ES.format(trozo=trozo): que for que, trozo in dichos.items()}
            if pregunta == clasificar.QUE_DICE:
                elegida = 0 if se_sabe else 1
            elif pregunta == clasificar.QUE_HACE:
                elegida = 1 if es_historia else 0
            elif pregunta in de_que:
                dice = {**clasificar.DIMENSION, "nada": clasificar.NADA}[de_que[pregunta]]
                elegida = opciones.index(dice) if dice in opciones else len(opciones) - 1
            else:
                elegida = next(
                    (i for i, una in enumerate(opciones) if baja and una.startswith(baja)), len(opciones) - 1
                )
            return [[0 if i == elegida else -40 for i in range(len(opciones))]]

        def pedir(manda, texto, esquema, *_):
            if "clase" in esquema["properties"]:
                assert clase in esquema["properties"]["clase"]["enum"]
                return {"clase": clase}
            assert set(dichos.values()) <= set(esquema["properties"]["trozos"]["items"]["enum"])
            return {"trozos": list(dichos.values())}

        monkeypatch.setattr(ollama, "sondear", sondear)
        monkeypatch.setattr(ollama, "pedir", pedir)
        monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)

    return poner


def en(clase, **encargo):
    """Cómo queda un encargo en una clase: ({dimensión: valor}, avisos)."""
    suyo = encargos.proponer(Encargo(clase, **encargo))["segun"][clase]
    return {uno["dimension"]: uno["valor"] for uno in suyo["pide"]}, suyo["avisos"]


# Qué clase de texto es


def test_baja_por_el_arbol_desde_el_genero_de_la_que_elige(dice):
    dice("novela", baja="Misterio")
    assert clasificar.leer("aparece muerto el notario del pueblo").clase == "misterio"
    dice("terror", baja="Romántica")  # la primera elección solo decide el género
    assert clasificar.leer("un romance de fantasmas").clase == "romantica"
    dice("fabula")  # ninguna de esas
    assert clasificar.leer("un cuento").clase == "relato"


@pytest.mark.parametrize(
    "cuenta, clase",
    [
        ("una noticia de que abren la biblioteca", "noticia"),
        ("Nota de prensa del festival", "comunicado"),
        ("quiero escribir un discurso para la graduación", "discurso"),
        ("la letra de una canción de amor", "cancion"),
        ("una canción de cuna para mi sobrino", "nana"),
        ("mi TFM, sobre riego por goteo", "fin-de-carrera"),
        ("un tuit para avisar de que cerramos", "redes"),
        ("dos cuentos sobre una carta", "relato"),  # manda lo que va delante
        ("la vida de mi padre, que fue minero en León", "biografia"),
        ("el guion de un vídeo para enseñar a podar", "video"),
    ],
)
def test_si_el_autor_dice_que_quiere_no_se_lo_pregunta_al_modelo(dice, cuenta, clase):
    dice("terror")  # lo que elegiría el modelo
    assert clasificar.leer(cuenta).clase == clase


@pytest.mark.parametrize(
    "cuenta", ["una carta de mi abuelo aparece en un cajón", "una receta de la abuela esconde un crimen"]
)
def test_si_lo_que_nombra_sale_en_la_historia_no_es_lo_que_pide(dice, cuenta):
    dice("misterio", es_historia=True)
    assert clasificar.leer(cuenta).clase == "novela"


@pytest.mark.parametrize(
    "cuenta", ["una carta para mi abuelo", "un anuncio: vendo el coche", "un cuento de un faro que se apaga"]
)
def test_hay_encargos_que_no_dejan_duda(dice, cuenta):
    dice("novela", es_historia=True)  # el modelo diría que es una historia, pero no se le pregunta
    assert clasificar.leer(cuenta).clase in ("carta", "anuncio", "relato")


def test_si_es_una_historia_solo_se_elige_entre_las_que_cuentan_algo(dice, monkeypatch):
    dice("novela", es_historia=True)
    ofrecidas = []
    pedir = ollama.pedir
    monkeypatch.setattr(ollama, "pedir", lambda *a: ofrecidas.append(a[2]) or pedir(*a))
    clasificar.leer("una carta llega con cuarenta años de retraso")
    entre = ofrecidas[0]["properties"]["clase"]["enum"]
    assert {"novela", "relato", "misterio"} <= set(entre) and not {"carta", "poema", "contrato"} & set(entre)


def test_dos_clases_no_se_llaman_igual():
    de_quien = {}
    for nombre, clave in clasificar._como_se_llaman():
        otra = de_quien.setdefault(nombre, clave)  # «Carta o correo» y el correo sí: gana la hija
        madres = [clase.clave for clase in CATALOGO.linaje(clave)] if clave in CATALOGO.clases else []
        assert otra in [clave, *madres], nombre
        de_quien[nombre] = clave


def test_de_lo_que_aun_no_se_sabe_escribir_tambien_vale_su_nombre(dice):
    dice("carta")
    assert clasificar.leer("un documento legal para la comunidad").aun_no == "legal"


def test_en_un_poema_la_forma_va_aparte(dice):
    dice("soneto", baja="Elegía")
    leido = clasificar.leer("un soneto por mi abuela")
    assert (leido.clase, leido.forma) == ("elegia", "soneto")
    dice("elegia", baja="Elegía")  # si la nombra el autor, no hace falta que la elija el modelo
    assert clasificar.leer("una elegía, en décimas, por mi abuela").forma == "décima"


def test_si_no_se_sabe_que_quiere_no_se_inventa(dice):
    dice("ensayo", se_sabe=False, tono="triste")
    leido = clasificar.leer("algo triste sobre el mar")
    assert leido.clase is None and leido.dichos == {"tono": "triste"}
    assert encargos.proponer(leido)["clase"] is None


def test_lo_que_aun_no_se_escribe_se_dice(dice):
    dice("legal")
    assert encargos.proponer(clasificar.leer("los estatutos de mi asociación")) == {"aun_no": "un documento legal"}
    assert not set(AUN_NO) & set(CATALOGO.clases)  # al entrar en el árbol, se quita de la lista


# Lo que pide


@pytest.mark.parametrize(
    "cuenta, nombra",
    [
        ("un haiku de la lluvia", True),
        ("diez décimas a la milpa", True),
        ("Carta de renuncia", True),
        ("unos versos para mi abuelo", True),
        ("Reclamar al gimnasio que me siga cobrando", True),  # ni la nombra, pero ya dice para qué es
        ("quiero quejarme a la aerolínea", True),
        ("¿Cómo se poda un limonero?", True),
        ("algo sobre pedir perdón", False),
        ("algo sobre el mar", False),
        ("un texto sobre mi madre", False),
    ],
)
def test_si_el_autor_nombra_la_clase_no_se_le_pregunta_al_modelo(dice, cuenta, nombra):
    dice("poema", se_sabe=False)
    assert bool(clasificar.leer(cuenta).clase) == nombra


def test_lo_que_pide_se_queda_con_sus_palabras(dice):
    dice(tono="de broma", voz="contada por el perro", nada="un hueso")
    leido = clasificar.leer("Una historia de broma, contada por el perro, sobre un hueso")
    assert leido.dichos == {"tono": "de broma", "voz": "contada por el perro"}


@pytest.mark.parametrize(
    "senala, queda", [("un ensayo formal", "formal"), ("Un poema", ""), ("que sea tierno", "que sea tierno")]
)
def test_la_clase_de_texto_no_se_repite_como_tono(senala, queda):
    assert clasificar._pelar(senala) == queda


def test_solo_puede_senalar_lo_que_hay():
    assert set(clasificar._trozos("Algo triste, que rime")) == {
        "Algo",
        "Algo triste",
        "triste",
        "que",
        "que rime",
        "rime",
    }


@pytest.mark.parametrize(
    "dicho, medidas",
    [
        ("unas 200 palabras", {"palabras": (200, "200 palabras")}),
        ("en doce capítulos.", {"capítulos": (12, "doce capítulos")}),
        ("de media página, o dos páginas", {"páginas": (0.5, "media página")}),
        ("dos mil quinientas palabras", {"palabras": (2500, "dos mil quinientas palabras")}),
        ("mil palabras", {"palabras": (1000, "mil palabras")}),
        (
            "12.000 palabras en un par de capítulos",
            {"palabras": (12000, "12.000 palabras"), "capítulos": (2, "un par de capítulos")},
        ),
        ("treinta y cinco versos", {"versos": (35, "treinta y cinco versos")}),
        ("el sitio de Zaragoza de 1808, en páginas sueltas", {}),
        ("con pocas palabras y dos personajes", {}),
    ],
)
def test_lo_largo_se_lee_sin_ia(dicho, medidas):
    assert cantidades.leer(dicho) == medidas


@pytest.mark.parametrize(
    "clase, medidas, pide",
    [
        ("microrrelato", {"páginas": (0.5, "media página")}, {}),  # 150 palabras: es lo que lleva de serie
        ("microrrelato", {"palabras": (200, "200 palabras")}, {"palabras": 200}),
        ("relato", {"palabras": (2000, "2000 palabras")}, {"partes": 4, "palabras": 500}),
        ("novela", {"capítulos": (5, "cinco capítulos")}, {"partes": 15}),
        ("ensayo", {"capítulos": (5, "cinco capítulos")}, {"partes": 5}),
        ("poema", {"versos": (20, "veinte versos")}, {"versos": 20}),
        ("poema", {"poemas": (12, "doce poemas")}, {"partes": 12}),
        ("poema", {"páginas": (3, "tres páginas")}, {}),
    ],
)
def test_lo_largo_se_cuenta_como_en_su_clase(clase, medidas, pide):
    assert en(clase, medidas=medidas) == (pide, [])


def test_lo_que_no_se_puede_hacer_de_una_vez_se_avisa():
    pide, [aviso] = en("novela", medidas={"páginas": (200, "200 páginas")})
    assert "partes" not in pide and "40 de una vez" in aviso


def test_lo_que_no_cabe_se_avisa_antes_de_crear():
    pide, [aviso] = en("poema", forma="soneto", medidas={"versos": (20, "veinte versos")})
    assert pide == {"versos": 20} and "14" in aviso


def test_cada_clase_solo_pide_lo_suyo():
    segun = encargos.proponer(Encargo("relato", dichos={"tono": "seco"}, forma="soneto"))["segun"]
    assert set(segun) >= {"novela", "terror", "relato", "fabula", "ensayo", "poema", "elegia"}
    assert "soneto" not in segun  # la forma se elige aparte
    assert all([uno["dimension"] for uno in suyo["pide"]] == ["tono"] for suyo in segun.values())


# En la app y en la terminal


def test_la_app_propone_y_el_autor_crea(dice, tmp_path):
    dice("soneto", baja="Elegía", tono="triste")
    taller = Taller(tmp_path)
    propuesta = taller.encargos.proponer({"cuenta": " algo triste para mi abuelo,\n un soneto "})
    assert (propuesta["clase"], propuesta["es"], propuesta["forma"]) == ("elegia", "una elegía", "soneto")
    pide = {uno["dimension"]: uno["valor"] for uno in propuesta["segun"]["elegia"]["pide"]}
    creado = {"titulo": "El taller", "genero": "elegia", "forma": "soneto", "texto": "", "pide": pide}
    historia = lectura.leer((tmp_path / taller.historias.crear(creado)["archivo"]).read_text(encoding="utf-8"))
    assert historia.genero.clave == "elegia" and historia.genero.pedido == {"tono": "triste", "forma": "soneto"}


def test_hace_falta_contar_algo(dice, tmp_path):
    dice()
    with pytest.raises(ErrorGhost, match="cuenta"):
        Taller(tmp_path).encargos.proponer({"cuenta": " algo "})


def test_desde_la_terminal(dice, capsys):
    dice("fabula", baja="Fábula", tono="irónica")
    assert principal.main(["genero", "--para", "una fábula irónica sobre un burro"]) == 0
    dicho = capsys.readouterr().out
    assert "una fábula" in dicho and "Tono: irónica" in dicho and "genero fabula" in dicho
    dice("legal")
    assert principal.main(["genero", "--para", "los estatutos de mi asociación"]) == 1
    assert "Todavía no" in capsys.readouterr().out


@pytest.mark.parametrize(
    "cuenta, elige",
    [
        ("un cuento sobre un reloj", False),
        ("un microrrelato sobre un reloj", True),
        ("un cuento de media página sobre un reloj", True),
        ("un cuento de dos páginas sobre un reloj", False),
    ],
)
def test_un_microrrelato_lo_es_si_lo_dice_el_autor(dice, cuenta, elige):
    dice("relato", baja="Microrrelato")
    assert clasificar.leer(cuenta).clase == ("microrrelato" if elige else "relato")


def test_un_personaje_no_es_el_narrador(dice):
    dice(voz="su sobrina")
    assert clasificar.leer("Muere el notario y su sobrina investiga, novela").dichos == {}
    dice(voz="desde su sobrina")
    assert clasificar.leer("Una novela contada desde su sobrina").dichos == {"voz": "desde su sobrina"}


def test_lo_largo_no_se_repite_como_estilo(dice):
    dice(estilo="veinte versos")
    assert clasificar.leer("un poema de veinte versos").dichos == {}


@pytest.mark.parametrize(
    "clase, nombres",
    [("novela", ["Escenas", "Palabras por escena"]), ("ensayo", ["Secciones", "Palabras por sección"])],
)
def test_lo_largo_se_nombra_como_en_su_clase(clase, nombres):
    propuesta = encargos.proponer(Encargo(clase, medidas={"páginas": (30, "30 páginas")}))
    assert [uno["nombre"] for uno in propuesta["segun"][clase]["pide"]] == nombres


def test_una_palabra_suelta_no_es_un_proposito(dice):
    dice(proposito="irónico")
    assert clasificar.leer("un cuento irónico sobre un político").dichos == {}
    dice(proposito="que dude")
    assert clasificar.leer("un cuento, y que dude el lector").dichos == {"proposito": "que dude"}

"""Un poema en la app: su lenguaje, sus avisos, las rimas, cómo se publica y cómo lo escribe la IA. Los versos son de
autores de dominio público."""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import zipfile

import pytest
from comun import RAIZ
from test_por_pasos import Banco
from test_verso import MAYO, VIOLANTE

from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.escritor.poema import PLAN, Traduccion, asentar, poeta, taller_del_verso
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import importar
from ghostwriter.taller.taller import Taller
from ghostwriter.terminal import principal
from ghostwriter.verso import diccionario, formas

GHOST = 'genero poema\nhistoria "Violante"\nmanuscrito "v.md"\nescena 1 "Violante"\n  forma soneto\n'
SONETO = "\n\n".join("\n".join(VIOLANTE[desde:hasta]) for desde, hasta in ((0, 4), (4, 8), (8, 11), (11, 14)))


# El lenguaje


def test_la_forma_de_un_poema_y_las_del_autor():
    historia = lectura.leer(
        'genero poema\nhistoria "x"\nforma mia "7a 11B 7a" asonante repite\nescena 1 "a"\n  forma mia\n'
        'escena 2 "b"\n  forma decima\nescena 3 "c"\n  forma libre\n'
    )
    suyas = [escena.forma for escena in historia.escenas.values()]
    assert [forma and forma.clave for forma in suyas] == ["mia", "décima", None]
    assert (suyas[0].rima, suyas[0].sigue) == ("asonante", "estrofa")


@pytest.mark.parametrize(
    "linea, dice",
    [
        ("forma soneto", "forma NOMBRE"),
        ('forma soneto "7a 7a"', "soneto"),
        ('forma mia "7a 99B"', "no es un verso"),
        ('escena 1 "a"\n  forma sonetillo', "sonetillo"),
    ],
)
def test_formas_que_no_valen(linea, dice):
    with pytest.raises(ErrorGhost, match=dice):
        lectura.leer(f'genero poema\nhistoria "x"\n{linea}\n')


def test_un_poema_habla_en_masculino():
    assert generos.POEMA.decir("La escena nueva va detrás de la escena 2") == "El poema nuevo va detrás del poema 2"


def test_las_estrofas_que_se_repiten_estrenan_rima():
    pide = formas.para_escribir(formas.FORMAS["cuarteto"], 8)
    assert ["".join(uno.rima for uno in estrofa) for estrofa in pide] == ["abba", "cddc"]


# En la app


@pytest.fixture
def violante(tmp_path):
    (tmp_path / "v.ghost").write_text(GHOST, encoding="utf-8")
    (tmp_path / "v.md").write_text(f"# Violante\n\n**1.** {SONETO}\n", encoding="utf-8")
    return Taller(tmp_path)


def avisos(taller, md, ghost=GHOST):
    vista = taller.editor.comprobar({"archivo": "v.ghost", "ghost": ghost, "md": md})
    return [(uno["linea"], uno["nombre"], uno["texto"]) for uno in vista["diagnosticos"]]


def test_un_soneto_bien_hecho_no_tiene_avisos(violante):
    assert avisos(violante, f"**1.** {SONETO}\n") == []


def test_cada_aviso_en_su_verso(violante):
    roto = SONETO.replace("en tal aprieto;", "en un gran aprieto;").replace(
        "van los tres delante.", "van los tres llegando."
    )
    dichos = avisos(violante, f"**1.** {roto}\n")
    assert [(linea, clase) for linea, clase, _ in dichos] == [(2, "Medida"), (4, "Rima")]
    assert "le sobra 1 sílaba" in dichos[0][2] and "Violante" in dichos[1][2]


def test_una_licencia_calla_el_aviso(violante):
    roto = SONETO.replace("en tal aprieto;", 'en un gran aprieto; [[licencia "a propósito"]]')
    assert avisos(violante, f"**1.** {roto}\n") == []


def test_al_poema_a_medias_le_faltan_versos_pero_no_choca(violante):
    vista = violante.editor.comprobar(
        {"archivo": "v.ghost", "ghost": GHOST, "md": "**1.** " + "\n".join(VIOLANTE[:4]) + "\n"}
    )
    (uno,) = vista["diagnosticos"]
    assert uno["clase"] == "abierto" and uno["de_todo"] and "10 versos" in uno["texto"]


def test_en_verso_libre_no_se_comprueba_nada_pero_se_mide(violante):
    ghost = GHOST.replace("  forma soneto\n", "")
    vista = violante.editor.comprobar({"archivo": "v.ghost", "ghost": ghost, "md": f"**1.** {SONETO}\n"})
    assert vista["diagnosticos"] == []
    (poema,) = vista["poemas"]
    assert poema["parece"]["clave"] == "soneto"
    # el último, sin forma que cumplir, se dice seguido: «catorce‿y‿está»; con ella, se hace la pausa y mide 11
    assert [verso["silabas"] for verso in poema["versos"]] == [11] * 13 + [10]


def test_crear_un_poema_con_su_forma(tmp_path):
    taller = Taller(tmp_path)
    nombre = taller.historias.crear({"titulo": "Mar", "genero": "poema", "forma": "haiku", "texto": ""})["archivo"]
    historia = lectura.leer((tmp_path / nombre).read_text(encoding="utf-8"))
    assert [(escena.titulo, escena.forma.clave) for escena in historia.escenas.values()] == [("Mar", "haiku")]


def test_al_pegar_varios_poemas_ningun_verso_se_mueve():
    dos = importar.poemas("# Uno\n\nVerde que\nte quiero\n\nverde\n\n***\n\nEn el mar\nveinte barcos\n")
    assert dos == [("", "Uno", "Verde que\nte quiero\n\nverde"), ("", "En el mar", "En el mar\nveinte barcos")]


# Las rimas


def test_rimas_que_caben_en_el_verso(violante):
    pide = {
        "archivo": "v.ghost",
        "ghost": GHOST,
        "md": f"**1.** {SONETO}\n",
        "linea": 3,
        "antes": "catorce versos dicen que es",
    }
    dice = violante.analisis.rimas(pide)
    assert (dice["con"], dice["letra"], dice["mide"], dice["van"]) == ("aprieto", "B", 11, 8)
    assert dice["solo_las_que_caben"] and {grupo["silabas"] for grupo in dice["comunes"]} == {3}


def test_rimas_de_una_palabra_suelta(violante):
    pide = {"archivo": "v.ghost", "ghost": GHOST, "md": "", "palabra": "ventana"}
    comunes = [palabra for grupo in violante.analisis.rimas(pide)["comunes"] for palabra in grupo["palabras"]]
    assert {"mañana", "campana"} <= set(comunes) and "ventana" not in comunes


def test_el_diccionario_no_hace_plurales_de_plurales():
    comunes = diccionario.rimas("tarde", "asonante")[0]
    assert "sangre" in comunes and not {"rotases", "verdaderases", "compañerases"} & set(comunes)
    assert not any(map(diccionario.existe, ("verdaderases", "compañerases", "oscurases")))


# Publicar


def dentro(datos, archivo):
    with zipfile.ZipFile(io.BytesIO(datos)) as paquete:
        return "".join(paquete.read(uno).decode() for uno in paquete.namelist() if uno.endswith(archivo))


def test_cada_verso_sale_en_su_linea(violante, tmp_path):
    con_licencia = SONETO.replace("tal aprieto;", "tal aprieto; [[licencia]]")
    (tmp_path / "v.md").write_text(f"# Violante\n\n**1.** {con_licencia}\n", encoding="utf-8")
    texto = violante.historias.publicable({"archivo": "v.ghost"})[1]
    assert "me manda hacer Violante  \nque en mi vida" in texto and "licencia" not in texto
    word = dentro(violante.historias.a_word({"archivo": "v.ghost"}), "word/document.xml")
    assert word.count("<w:br/>") == 14 - 4  # un salto entre versos; entre estrofas, otro párrafo
    libro = dentro(violante.historias.a_epub({"archivo": "v.ghost", "autor": "Lope"})[0], ".xhtml")
    assert libro.count("<br/>") == 14 - 4 and 'class="versos"' in libro


# La IA


class Musa:
    """Hace de Ollama para un poema: da versos de uno en uno, y antes de cada uno bueno, otro que no mide. `entero`: lo que da
    si se lo piden de una vez."""

    def __init__(self, versos, forma="libre", cambios=(), otro="", poema="", entero=(), corrige=""):
        self.versos, self.forma, self.cambios, self.otro, self.poema = versos, forma, cambios, otro, poema
        self.entero, self.corrige = entero, corrige
        self.pedidos = []

    def __call__(self, mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1):
        pedido = mensajes[-1]["content"]
        self.pedidos.append(pedido)
        return {"message": {"content": self._contesta(pedido, formato)}, "done_reason": "stop"}

    def _contesta(self, pedido, formato):
        if formato is None:
            return self.poema
        campos = formato["properties"]
        if "poemas" in campos:
            de_que_va = "Quien habla está preso y no sabe cuándo es de día hasta que oye cantar una avecilla."
            uno = {"titulo": "Otro", "forma": self.forma, "de_que_va": de_que_va}
            if "estribillo" in campos["poemas"]["items"]["properties"]:
                uno["estribillo"] = "Canta, que ya viene el día"
            datos = {"titulo": "Otro", "poemas": [uno]}
        elif "palabras" in campos:
            datos = {"palabras": campos["palabras"]["items"]["enum"][:3]}
        elif "cambios" in campos:
            datos = {"cambios": [{"verso": n, "diria": "otra cosa"} for n in self.cambios]}
        elif "verso" in campos:
            van = pedido.split("Lo que llevas escrito:")[1]
            bueno = next((verso for verso in self.versos if verso not in van), self.versos[-1])
            bueno = self.otro if "Lo que ha pedido el autor" in pedido else bueno
            datos = {"verso": bueno if len(self.pedidos) % 2 else "la casa"}
        else:
            van = iter(self.entero if "con esta forma" in pedido else ())
            if self.corrige and "no cumplen su forma" in pedido:
                van = iter(["no mide", self.corrige])
            datos = {
                estrofa: [next(van, "algo") for _ in range(campo["minItems"])] for estrofa, campo in campos.items()
            }
        return json.dumps(datos, ensure_ascii=False)


@pytest.fixture
def poemas(tmp_path, monkeypatch):
    """El escritor por pasos con un poema recién creado, y un modelo al que todos los versos le parecen bien."""
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(Modelo, "bien_dicho", lambda self, verso: True)
    monkeypatch.setattr(Modelo, "cual", lambda self, *a: 0)
    monkeypatch.setattr("ghostwriter.revision.critico.criticar_poema", lambda *a: [])
    monkeypatch.setattr(taller_del_verso, "INTENTOS", 4)

    def crear(musa, forma="", genero="poema"):
        monkeypatch.setattr(ollama, "charlar", musa)
        banco = Banco(tmp_path, monkeypatch)
        crea = {"titulo": "Prisión", "genero": genero, "forma": forma, "texto": ""}
        banco.archivo = banco.taller.historias.crear(crea)["archivo"]
        return banco

    return crear


def test_un_romance_del_encargo_al_texto(poemas, tmp_path):
    banco = poemas(Musa(MAYO), "romance")
    assert banco.pasos.ver(banco.archivo)["partes"] == []  # con título y forma, pero sin encargo: hoja en blanco
    banco.pide("ajustar", versos=6)
    vista = banco.pide("empezar", idea="Un preso oye cantar a un pájaro", escenas=1)
    (plan,) = vista["plan"]["plan"]["poemas"]
    assert (plan["titulo"], plan["forma"], vista["plan"]["problemas"]) == ("Prisión", "romance", [])  # lo del autor

    vista = banco.pide("aprobar")
    (parte,) = vista["por_aprobar"]
    assert (parte["avisos"], parte["hallazgos"]) == ([], [])
    dichos = [verso.strip(" .,").lower() for verso in parte["texto"].split("\n")]
    assert dichos == [verso.strip(" .,").lower() for verso in MAYO]  # y ninguno de los que no miden
    banco.aprobar(vista)
    escrito = (tmp_path / banco.archivo).with_suffix(".md").read_text(encoding="utf-8")
    assert "cuando los trigos encañan" in escrito.lower()


@pytest.mark.parametrize(
    "n, malo", [(2, "catorce versos largos dicen que es soneto;"), (9, "Y parece que entré con pie izquierdo,")]
)
def test_de_un_poema_escrito_entero_solo_se_rehacen_los_versos_que_cojean(poemas, n, malo):
    """El nuevo toma la mayúscula y el final del que había."""
    escrito, bueno = [*VIOLANTE], VIOLANTE[n]
    escrito[n] = malo
    musa = Musa([bueno.strip(" ,;").lower()], entero=escrito)
    banco = poemas(musa, "soneto")
    banco.pide("empezar", idea="Violante pide un soneto", escenas=1)
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    quedan = [*VIOLANTE]
    quedan[n] = bueno[0].upper() + bueno[1:] if malo[0].isupper() else bueno
    assert parte["texto"].replace("\n\n", "\n").split("\n") == quedan
    esquema = next(pedido for pedido in musa.pedidos if "con esta forma" in pedido)
    assert "estrofa_1: 11A 11B 11B 11A\n" in esquema and "estrofa_4: 11D 11C 11D\n" in esquema


def test_se_le_devuelve_con_lo_que_le_pasa_a_cada_verso(poemas):
    musa = Musa(
        [], entero=[*VIOLANTE[:2], "catorce versos largos dicen que es soneto;", *VIOLANTE[3:]], corrige=VIOLANTE[2]
    )
    banco = poemas(musa, "soneto")
    banco.pide("empezar", idea="Violante pide un soneto", escenas=1)
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    assert parte["texto"].replace("\n\n", "\n").split("\n") == VIOLANTE
    (pedido,) = [pedido for pedido in musa.pedidos if "no cumplen su forma" in pedido]
    assert "- El 3, que va de 11 sílabas: Mide 13 y va de 11: le sobran 2 sílabas." in pedido


def test_acabar_dos_versos_igual_es_cojear():
    """Aunque los dos rimen con el primero, que es lo único que mira la forma."""
    suyo = poeta.Poeta.__new__(poeta.Poeta)
    suyo.encargo, suyo.forma = "", formas.FORMAS["romance"]
    dichos = [
        "camina el hombre en el monte",
        "con el bastón de madera",
        "la nieve cae despacio",
        "y el agua moja la piedra",
    ]
    assert suyo._los_que_cojean(dichos) == {}
    otros = [*dichos, "mira el rastro que se borra", "sobre la nieve y la piedra"]
    assert suyo._los_que_cojean(otros) == {5: "Otro verso acaba en «piedra»"}


def test_si_no_sabe_escribirlo_entero_se_hace_verso_a_verso(poemas):
    musa = Musa(MAYO, "romance")
    banco = poemas(musa, "romance")
    banco.pide("ajustar", versos=6)
    banco.pide("empezar", idea="Un preso oye cantar a un pájaro", escenas=1)
    banco.pide("aprobar")
    assert sum("con esta forma" in pedido for pedido in musa.pedidos) == poeta.DE_PRUEBA


def test_un_cambio_solo_toca_los_versos_que_hacen_falta(poemas):
    otro = "y cada mañana canta"
    banco = poemas(Musa(MAYO, cambios=[5], otro=otro), "romance")
    banco.pide("ajustar", versos=6)
    banco.pide("empezar", idea="Un preso oye cantar a un pájaro", escenas=1)
    antes = banco.pide("aprobar")["por_aprobar"][0]["texto"].lower().split("\n")
    despues = banco.pide("cambiar", escena="1", peticion="que cante por la mañana")["por_aprobar"][0]["texto"].lower()
    distintos = [n for n, (a, b) in enumerate(zip(antes, despues.split("\n")), 1) if a.strip(" .,") != b.strip(" .,")]
    assert distintos == [5] and otro in despues


def test_en_verso_libre_se_quita_lo_que_no_es_del_poema(poemas):
    banco = poemas(Musa([], poema="# Prisión\n\nAquí tienes el poema:\n\nEn el mar\n**veinte** barcos\n\n\n\ny nadie."))
    banco.pide("empezar", idea="Un preso mira el mar", escenas=1)
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    assert parte["texto"] == "En el mar\nveinte barcos\n\ny nadie."


@pytest.mark.parametrize(
    "idea, peticiones, desde, forma",
    [
        ("una mujer cose", (), None, "libre"),  # nadie ha hablado de formas: no la elige el modelo
        ("un haiku de la nieve", (), None, "haiku"),
        ("una mujer cose", ("que hable del mar",), {"poemas": [{"forma": "copla"}]}, "copla"),  # la que ya tenía
        ("una mujer cose", ("mejor un haiku",), {"poemas": [{"forma": "copla"}]}, "haiku"),
    ],
)
def test_la_forma_la_decide_el_autor(idea, peticiones, desde, forma):
    plan = {"titulo": "x", "poemas": [{"titulo": "x", "forma": "haiku", "de_que_va": ""}]}
    assert asentar(plan, Idea(idea, 1, "x", peticiones), desde)["poemas"][0]["forma"] == forma


def test_un_plan_con_problemas_los_dice():
    poema = {"titulo": "Mar", "forma": "sonetillo", "de_que_va": "del mar"}
    errores = " ".join(Traduccion({"titulo": "x", "poemas": [poema, poema]}, Idea("x", 3), "m", 3).errores)
    for dice in ("tienen que ser 3", "se titula «Mar»", "no dice de qué va", "sonetillo"):
        assert dice in errores
    assert set(PLAN["properties"]) == {"titulo", "poemas"}


@pytest.mark.parametrize("peticion, por", [("más corto, por favor", 0.6), ("alárgalo un poco", 1.5), ("más alegre", 1)])
def test_mas_corto_o_mas_largo(peticion, por):
    suyo = poeta.Poeta.__new__(poeta.Poeta)
    suyo.peticion = peticion
    assert suyo._cuanto_cambia() == por


def test_la_gramatica_solo_deja_acabar_en_la_rima():
    patron = re.compile(taller_del_verso._gramatica(8, ["la", "cuando"], "flor"))
    assert patron.match("cuando los campos dan flor") and not patron.match("cuando los campos dan flores")
    assert not patron.match("los campos ya están en flor")


def test_acortar_un_poema_en_verso_libre_da_los_versos_justos(poemas):
    banco = poemas(Musa([], poema="\n".join(f"verso número {n} del mar" for n in range(10))))
    banco.pide("empezar", idea="Un preso mira el mar", escenas=1)
    banco.pide("aprobar")
    (parte,) = banco.pide("cambiar", escena="1", peticion="más corto")["por_aprobar"]
    assert [len(estrofa.split("\n")) for estrofa in parte["texto"].split("\n\n")] == [4, 2]


def test_un_haiku_es_uno_aunque_se_pidan_dieciseis_versos(poemas):
    banco = poemas(Musa(["Un viejo estanque", "se zambulle una rana", "ruido del agua"]), "haiku")
    banco.pide("empezar", idea="Una rana salta al agua", escenas=1)
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    assert len(parte["texto"].split("\n")) == 3 and parte["avisos"] == []


def hueco(**mas):
    return taller_del_verso.Hueco(11, "va de una plaza", "", ["Las palomas se acercan en silencio"], **mas)


def test_una_rima_se_abre_con_una_palabra_que_tiene_companeras(monkeypatch):
    taller = taller_del_verso.TallerDelVerso(Modelo(), 1, "Eres un poeta.")
    monkeypatch.setattr(ollama, "charlar", Musa([]))
    for final in taller._con_que_acabar(hueco(por_rimar=3), "pedido"):
        assert len(diccionario.rimas(final)[0]) >= 14  # «silencio» acababa en «providencio»
    assert "silencio" not in diccionario.con_muchas_rimas(9) and "soñar" not in diccionario.con_muchas_rimas(9)


def test_al_rimar_no_se_repite_palabra_ni_se_buscan_raras_si_hay_corrientes(monkeypatch):
    monkeypatch.setattr(ollama, "charlar", lambda *a, **k: pytest.fail("con tan pocas no hace falta elegir"))
    taller = taller_del_verso.TallerDelVerso(Modelo(), 1, "Eres un poeta.")
    acaban = taller._con_que_acabar(hueco(con="puente", despues=["y nadie mira al otro lado de la fuente"]), "pedido")
    assert set(acaban) <= set(diccionario.rimas("puente")[0]) and "fuente" not in acaban and "puente" not in acaban


# Desde la terminal


def test_la_ia_escribe_un_poema_desde_la_terminal(poemas, tmp_path, capsys):
    banco = poemas(Musa(MAYO), "romance")
    orden = ["escribir", str(tmp_path), banco.archivo.removesuffix(".ghost"), "--versos", "6", "--escenas", "1"]
    assert principal.main(orden) == 2  # con título y forma, pero nadie ha dicho de qué va
    assert principal.main([*orden, "--idea", "Un preso oye cantar a un pájaro"]) == 0
    dicho = capsys.readouterr().out
    assert "Poema 1 (1/1)" in dicho and "6 de 6" in dicho
    assert principal.main(orden) == 0  # ya está escrito: no lo toca


def test_en_la_terminal(violante, tmp_path):
    def revisar():
        orden = [sys.executable, "-m", "ghostwriter", "revisar", str(tmp_path / "v.ghost")]
        return subprocess.run(orden, capture_output=True, text=True, cwd=RAIZ, check=False)

    bien = revisar()
    assert bien.returncode == 0 and "Cada verso cumple su forma" in bien.stdout
    (tmp_path / "v.md").write_text(f"**1.** {SONETO.replace('tal aprieto', 'un gran aprieto')}\n", encoding="utf-8")
    mal = revisar()
    assert mal.returncode != 0 and "le sobra 1 sílaba" in mal.stdout


@pytest.mark.parametrize(
    "verso, bien",
    [
        ("las manos se aferran a la ruinas", False),
        ("las manos se aferran a las ruinas", True),
        ("el lunes empezó la crisis", True),  # acaban en «s» y son una sola cosa
        ("un paraguas para dos", True),
    ],
)
def test_el_articulo_concuerda(verso, bien):
    assert taller_del_verso._concuerda(verso) is bien


def test_una_palabra_y_su_plural_no_hacen_dos_rimas():
    hueco = taller_del_verso.Hueco(11, "", "", ["se aferran a las ruinas"])
    assert hueco.ya_acaba("ruina") and hueco.ya_acaba("ruinas") and not hueco.ya_acaba("cortinas")

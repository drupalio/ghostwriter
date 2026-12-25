"""La letra de una canción: el estribillo se escribe una vez y sale en todas partes, y no cuenta como un verso de más."""

from __future__ import annotations

import json

import pytest
from test_poemas import Musa, dentro, poemas  # noqa: F401  (es el decorado)

from ghostwriter.escritor.cancion.letrista import Letrista
from ghostwriter.escritor.oficio import Parte
from ghostwriter.escritor.poema.traduccion import _habla_de_la_forma
from ghostwriter.ia import clasificar
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.versos import nombrada
from ghostwriter.manuscrito import estribillo, versos
from ghostwriter.taller.taller import Taller
from ghostwriter.textos import avisos

# De la lírica popular, en coplas: 8- 8a 8- 8a
UNA = "En el café de Chinitas\ndijo Paquiro a su hermano:\nsoy más valiente que tú,\nmás torero y más gitano."
SU_ESTRIBILLO = "Anda, jaleo, jaleo:\nya se acabó el alboroto\ny vamos al tiroteo."
OTRA = "Sacó Paquiro el reló\ny dijo de esta manera:\neste toro ha de morir\nantes de las cuatro y media."
CANCION = f"{UNA}\n\n[Estribillo]\n{SU_ESTRIBILLO}\n\n{OTRA}\n\n[Estribillo]"


# La etiqueta


def test_el_estribillo_sale_entero_cada_vez_y_sin_etiquetas():
    leida = estribillo.desplegar(CANCION)
    assert leida.count("ya se acabó el alboroto") == 2 and "[" not in leida
    assert leida.startswith(UNA) and "*Anda, jaleo, jaleo:*\n*ya se acabó" in leida


def test_vale_con_un_renglon_en_blanco_debajo_de_la_etiqueta():
    leida = estribillo.desplegar(CANCION.replace("[Estribillo]\nAnda", "[Estribillo]\n\nAnda"))
    assert leida == estribillo.desplegar(CANCION)


def test_lo_que_no_es_una_cancion_se_queda_igual():
    poema = "En el mar\n\n\nnadie [sic]\n[otra cosa]"
    assert estribillo.desplegar(poema) == poema


def test_las_otras_etiquetas_no_las_ve_quien_lee():
    leida = estribillo.desplegar(f"[Estrofa 1]\n{UNA}\n\n[Puente]\n{OTRA}")
    assert leida == f"{UNA}\n\n{OTRA}"


def test_se_pone_donde_toca_y_no_se_repite_lo_que_ya_repite_la_ia():
    escrita = f"{UNA}\n\n{SU_ESTRIBILLO}\n\n{OTRA}\n\n{SU_ESTRIBILLO.replace('.', '')}"
    assert estribillo.poner(escrita, 1) == CANCION
    assert estribillo.cual(CANCION) == 1 and estribillo.cual(UNA) is None
    assert estribillo.poner(UNA, 1) == UNA  # con una sola estrofa no hay dónde


def test_las_etiquetas_no_son_versos():
    lineas = versos.de_un_poema(CANCION, 0, len(CANCION))
    assert len(lineas) == 11 and {linea.estrofa for linea in lineas} == {0, 1, 2}


# En la app


@pytest.fixture
def cancion(tmp_path):
    taller = Taller(tmp_path)
    taller.historias.crear({"titulo": "Chinitas", "genero": "cancion", "texto": ""})
    (tmp_path / "chinitas.md").write_text(f"# Chinitas\n\n**1.** {CANCION}\n", encoding="utf-8")
    return taller


def test_nadie_le_pone_una_forma_que_no_ha_pedido_el_autor(cancion, tmp_path):
    historia = lectura.leer((tmp_path / "chinitas.ghost").read_text(encoding="utf-8"))
    assert historia.escenas["1"].forma is None
    assert historia.genero.decir("La escena nueva") == "La canción nueva"


def test_se_publica_con_el_estribillo_repetido(cancion):
    assert cancion.historias.publicable({"archivo": "chinitas.ghost"})[1].count("jaleo, jaleo") == 2
    word = dentro(cancion.historias.a_word({"archivo": "chinitas.ghost"}), "word/document.xml")
    assert word.count("Anda, jaleo, jaleo:") == 2 and "[Estribillo]" not in word and "<w:i/>" in word
    libro = dentro(cancion.historias.a_epub({"archivo": "chinitas.ghost"})[0], ".xhtml")
    assert libro.count("<em>Anda, jaleo, jaleo:</em>") == 2


def test_si_dice_donde_va_y_no_esta_se_avisa():
    historia = lectura.leer('genero cancion\nhistoria "T"\nescena 1 "T"\n  forma libre\n')
    [aviso] = avisos.comprobar(historia, f"# T\n\n**1.** {UNA}\n\n[Estribillo]\n", None)
    assert aviso.clase == "no lleva" and "debajo de [Estribillo]" in aviso.motivo
    assert avisos.comprobar(historia, f"# T\n\n**1.** {CANCION}\n", None) == []


# La IA

LETRA = {
    "estrofa_1": ["va el tren por la mañana,", "sin mí", "*lleno*", "y se va"],
    "estribillo": ["Que vuelva", "Que vuelva", "que yo espero"],
    "estrofa_2": ["Ya nadie", "lo espera", "en el andén", "de abajo"],
    "estrofa_3": ["Me quedo", "en casa", "con la maleta", "hecha"],
}


class DaLetras(Musa):
    """El modelo que planea de la otra manera y da la letra entera, estrofa a estrofa."""

    letra = LETRA

    def _contesta(self, pedido, formato):
        if formato and "estrofa_1" in formato["properties"]:
            return json.dumps({clave: self.letra.get(clave, LETRA["estrofa_3"]) for clave in formato["properties"]})
        return super()._contesta(pedido, formato)


def test_la_letra_se_pide_entera_y_el_estribillo_vuelve_detras_de_cada_estrofa(poemas):  # noqa: F811
    musa = DaLetras([])
    banco = poemas(musa, "", "cancion")
    vista = banco.pide("empezar", idea="Alguien ve pasar el tren en el que no se fue", escenas=1)
    assert vista["plan"]["plan"]["poemas"][0]["estribillo"] == "Canta, que ya viene el día"
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    assert parte["texto"].split("\n\n") == [
        "Va el tren por la mañana\nSin mí\nLleno\nY se va",
        "[Estribillo]\nQue vuelva\nQue yo espero",  # el verso repetido, una vez
        "Ya nadie\nLo espera\nEn el andén\nDe abajo",
        "[Estribillo]",
        "Me quedo\nEn casa\nCon la maleta\nHecha",
        "[Estribillo]",
    ]
    assert (
        "3 estrofas y el estribillo" in musa.pedidos[-1] and "Dice esto: Canta, que ya viene el día" in musa.pedidos[-1]
    )
    assert "# estribillo: Canta, que ya viene el día" in next(banco.carpeta.glob("prisi*.ghost")).read_text("utf-8")

    musa.poema = estribillo.desplegar(f"{UNA}\n\nQue espere, que espere\n\n{OTRA}")
    (parte,) = banco.pide("cambiar", escena="1", peticion="que el tren espere")["por_aprobar"]
    assert parte["texto"] == f"{UNA}\n\n[Estribillo]\nQue espere, que espere\n\n{OTRA}\n\n[Estribillo]"


class DaBorradores:
    """Un modelo que piensa siempre lo mismo y puntúa con comas."""

    def datos(self, mensajes, esquema, *_, **__):
        self.claves = list(esquema["properties"])
        return {clave: ["otra cosa"] * campo["minItems"] for clave, campo in esquema["properties"].items()}

    def cual(self, *_):
        return 1


def letrista(genero="cancion"):
    ghost = f'genero {genero}\nhistoria "T"\nescena 1 "T"\n  # estribillo: Que me espere el tren de las seis\n  forma copla\n'
    parte = Parte(lectura.leer(ghost), ghost, "1", versos=8)
    return Letrista(DaBorradores(), parte, lambda _: None, 1)


def test_el_estribillo_dice_lo_que_se_aprobo_en_el_plan():
    suyo = letrista()
    assert suyo._por_estrofas([4, 4], 8) == [["otra cosa"] * 4, ["Que me", "espere el", "tren de", "las seis"]]
    assert suyo.modelo.claves == ["estrofa_1", "estribillo"]


def test_cada_estrofa_acaba_su_frase_porque_detras_va_el_estribillo():
    suyo = letrista()
    suyo.finales = {1, 3}
    assert suyo._puntuar(["uno", "dos", "tres", "cuatro"]) == ["Uno,", "dos.", "Tres,", "cuatro."]
    assert "la frase acaba en él" in suyo._cual_es(1, 4) and suyo._cual_es(3, 4).endswith("cierra la canción")


def test_de_varias_letras_se_queda_con_la_que_menos_repite(poemas):  # noqa: F811
    musa = DaLetras([])
    repite = {**LETRA, "estrofa_2": LETRA["estrofa_1"], "estrofa_3": LETRA["estrofa_1"]}
    letras = iter([repite, LETRA])
    musa.letra = None
    contesta = musa._contesta

    def otra_cada_vez(pedido, formato):
        if formato and "estrofa_1" in formato["properties"]:
            musa.letra = next(letras)
        return contesta(pedido, formato)

    musa._contesta = otra_cada_vez
    banco = poemas(musa, "", "cancion")
    banco.pide("empezar", idea="Alguien ve pasar el tren en el que no se fue", escenas=1)
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    assert parte["texto"].count("Sin mí") == 1 and "Lo espera" in parte["texto"]
    assert next(letras, None) is None  # con la segunda le bastaba


@pytest.mark.parametrize(
    "dicho",
    [
        "El barquero cruzó siete veces. A la octava no volvió.",
        "Fue octava en la carrera, y su hermana llegó décima",
        "Una décima de segundo antes de caer",
        "Unos zapatos blancos en la décima planta",
        "Un romance de verano que acaba mal",
        "Tuvo un romance con su jefa",
        "Un cuarteto de jazz que toca en el metro",
        "Un hombre toca la lira y debe cien liras",
        "Mi abuela cantaba coplas mientras tendía",
        "Que esté en forma y, de todas formas, pierda",
        "De otra forma no habría vuelto",
        "La forma de sus manos",
    ],
)
def test_una_palabra_que_se_dice_igual_no_es_una_forma(dicho):
    assert nombrada(dicho) is None and not _habla_de_la_forma([dicho])


@pytest.mark.parametrize(
    "dicho, forma",
    [
        ("Un romance de dos hermanos", "romance"),
        ("Tres décimas para mi abuelo", "décima"),
        ("Quiero una décima sobre el mar", "décima"),
        ("Una canción en coplas", "copla"),
        ("Es mejor un romance", "romance"),
        ("Que sea una lira", "lira"),
        ("Cámbialo por un cuarteto", "cuarteto"),
        ("Un poema en octavas reales", "octava"),
        ("Haikus del otoño", "haiku"),
        ("Un soneto a mi madre", "soneto"),
        ("En endecasílabos blancos", "blancos"),
        ("En verso libre", "libre"),
        ("Un poema sin rima", "libre"),
    ],
)
def test_si_el_autor_pide_una_forma_es_esa(dicho, forma):
    assert nombrada(dicho) == forma and _habla_de_la_forma([dicho])
    assert _habla_de_la_forma(["La lluvia en mi calle", dicho])  # también si lo pide después


@pytest.mark.parametrize(
    "dicho", ["Que rime", "Con estrofas de cuatro versos", "Elige tú la forma", "Cámbiale la forma"]
)
def test_puede_hablar_de_la_forma_sin_nombrar_ninguna(dicho):
    assert nombrada(dicho) is None and _habla_de_la_forma([dicho])


def test_a_un_corrido_no_le_pone_forma_el_modelo(poemas):  # noqa: F811
    banco = poemas(DaLetras([], forma="copla"), "", "corrido")
    vista = banco.pide("empezar", idea="El barquero cruzó siete veces, y a la octava no volvió", escenas=1)
    assert vista["plan"]["plan"]["poemas"][0]["forma"] == "libre"


def test_un_corrido_no_lleva_estribillo(poemas):  # noqa: F811
    musa = DaLetras([])
    banco = poemas(musa, "", "corrido")
    vista = banco.pide("empezar", idea="El tren que se llevó a Juan en mil novecientos diez", escenas=1)
    assert vista["plan"]["problemas"] == [] and "estribillo" not in vista["plan"]["plan"]["poemas"][0]
    (parte,) = banco.pide("aprobar")["por_aprobar"]
    assert "[" not in parte["texto"] and len(parte["texto"].split("\n\n")) == 6
    assert "estribillo" not in musa.pedidos[-1]


def test_la_forma_la_puede_decir_el_autor(monkeypatch):
    monkeypatch.setattr(
        clasificar.ollama, "pedir", lambda manda, cuenta, esquema, modelo: {"clase": "cancion", "trozos": []}
    )
    monkeypatch.setattr(clasificar, "_cual", lambda pregunta, cuenta, opciones, modelo: len(opciones) - 1)
    monkeypatch.setattr(clasificar.ollama, "sondear", lambda *_: [[0.0, -9.0]])  # sí: pide una canción
    leido = clasificar.leer("una canción en cuartetas para mi pueblo")
    assert (leido.clase, leido.forma) == ("cancion", "cuarteta")
    assert generos.GENEROS["cancion"].versifica

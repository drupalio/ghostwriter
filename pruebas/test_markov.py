"""El motor predictivo: la cadena, lo que aprende de los textos y las diez operaciones."""

from __future__ import annotations

import math
import random
from pathlib import Path

import pytest
from comun import RAIZ

from ghostwriter.almacen.base import Almacen
from ghostwriter.contratos import contratos
from ghostwriter.lenguaje import lectura
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.markov import contexto, discurso, fichas, gramatica, oraciones, patrones, perfil, prediccion, voces
from ghostwriter.markov.cadena import FIN, Cadena, sin_haber_leido
from ghostwriter.markov.corpus import Corpus, Seleccion, seleccion
from ghostwriter.markov.director import OPERACIONES, Director, Encargo
from ghostwriter.nucleo.nucleo import Nucleo


def leer(archivo):
    """(texto con las anotaciones, historia, {escena: prosa})"""
    ruta = Path(RAIZ / archivo)
    ghost = ruta.read_text(encoding="utf-8")
    md = (ruta.parent / lectura.leer(ghost).manuscrito[0]).read_text(encoding="utf-8")
    texto, _ = anotaciones.combinar(ghost, md)
    return texto, lectura.leer(texto), dict(partes.partir(anotaciones.limpiar(md)))


VALDEMORA, TRIACA = "valdemora.ghost", "novela/triaca.ghost"
MIA = ["obra:valdemora.ghost"]


@pytest.fixture(scope="module")
def director(tmp_path_factory):
    director = Director(Almacen(tmp_path_factory.mktemp("corpus")))
    for archivo in (VALDEMORA, TRIACA):
        _, historia, prosas = leer(archivo)
        director.corpus.aprender_historia(Path(archivo).name, historia, prosas)
    return director


def pedir(director, operacion, **mas):
    return director.pedir(
        {"contract": "peticion-prediccion", "version": "1.0", "engine": "markov", "operation": operacion, **mas}
    )


# La cadena


def cadena(*secuencias, orden=3, base=None):
    una = Cadena(orden, "prueba", base)
    for secuencia in secuencias:
        una.aprender(secuencia.split())
    return una


def test_las_probabilidades_suman_uno_tambien_con_otra_debajo():
    general = cadena("el gato duerme", "el perro ladra", "un gato come")
    propia = cadena("el gato maúlla", base=general)
    for contexto_ in (["el"], ["un", "gato"], ["nunca", "visto"], []):
        suma = sum(propia.probabilidad(contexto_, estado) for estado in propia.vocabulario())
        assert math.isclose(suma + propia.probabilidad(contexto_, "?"), 1)


def test_lo_visto_en_un_contexto_largo_pesa_mas():
    una = cadena("el gato duerme", "el gato duerme", "el perro ladra", "un gato come")
    assert una.distribucion(["el", "gato"])[0][0] == "duerme"
    assert una.distribucion(["un", "gato"])[0][0] == "come"
    factores = una.factores(["el", "gato"], "duerme")
    assert factores[0]["context"] == "el gato" and factores[0]["seen"] == 2
    assert math.isclose(sum(factor["share"] for factor in factores), 1, abs_tol=0.02)


def test_lo_no_visto_tiene_una_probabilidad_pequena_no_cero():
    una = cadena("el gato duerme")
    assert 0 < una.probabilidad(["el"], "dragón") < una.probabilidad(["el"], "gato")


def test_la_propia_se_apoya_en_la_general():
    general = cadena("la torre cae", "la torre cae")
    propia = cadena("la casa arde", base=general)
    assert propia.probabilidad(["la"], "casa") > propia.probabilidad(["la"], "torre") > 0.01


def test_se_puede_mirar_como_si_no_hubiera_leido_algo():
    general = cadena("a b c", "a b d")
    propia = cadena("a b c", base=general)
    antes = propia.distribucion(["a", "b"])
    with sin_haber_leido(propia, [["a", "b", "c"], ["x", "y"]]):
        assert propia.distribucion(["a", "b"])[0][0] == "d"
    assert propia.distribucion(["a", "b"]) == antes and general.vistos == 8


# Fichas, clases, voces y formas


def test_las_fichas_vuelven_a_ser_el_mismo_texto():
    for frase in (
        "—Claro que es Clara —dijo él, despacio—. ¿Y qué hace aquí?",
        "Leyó «Relojería Ibarra» y cerró (sin ruido) la puerta…",
    ):
        assert fichas.unir(fichas.de_frase(frase, {"Clara", "Relojería", "Ibarra"})) == frase


def test_los_nombres_propios_no_se_confunden_con_el_principio_de_frase():
    assert fichas.propios("Abrió la puerta. Entonces Clara abrió. —Mira, Tomás.") == {"Clara", "Tomás"}


def test_la_clase_de_cada_palabra():
    assert gramatica.etiquetar("la miró sin ver la mesa".split()) == ["CLIT", "VPAS", "PREP", "INF", "ART", "NOM"]
    assert gramatica.etiquetar(["Clara", "subía", "lentamente", "."]) == ["PROP", "VIMP", "ADV", "."]
    assert gramatica.registro("Usted dirá , señor".split()) == "formal"
    assert gramatica.registro("vale tío mira".split()) == "coloquial"


def test_solo_se_atribuye_una_replica_si_el_texto_lo_dice():
    de = lambda parrafo: voces.de_parrafo(parrafo, ["Clara Ibarra", "Tomás"], "Tomás")
    assert de("—Sube —dijo Clara—. No muerde.") == [
        ("dice:Clara Ibarra", "Sube"),
        ("dice:Clara Ibarra", ". No muerde."),
    ]
    assert de("—Sube.") == [("dice", "Sube.")]
    assert de("Clara subió.") == [("narra:Tomás", "Clara subió.")]


def test_la_forma_de_cada_frase():
    forma = lambda frase: discurso.forma(fichas.de_frase(frase))
    assert forma("Abrió la puerta.") == "acción corta"
    assert forma("La casa era grande y olía a cera.") == "descripción corta"
    assert forma("—Vete.") == "diálogo corto"
    assert forma("Al día siguiente volvió a la torre con su padre y con la llave.") == "salto de tiempo medio"


# Aprender


def test_solo_se_vuelve_a_aprender_lo_que_cambia(tmp_path):
    corpus = Corpus(Almacen(tmp_path))
    _, historia, prosas = leer(VALDEMORA)
    assert corpus.aprender_historia("v.ghost", historia, prosas) == (len(prosas) + 1, 0)
    assert corpus.aprender_historia("v.ghost", historia, prosas) == (0, 0)
    antes = corpus.cadena([seleccion("obra:v.ghost")], "lexica").vistos
    prosas["1"] += "\n\nY nada más."
    assert corpus.aprender_historia("v.ghost", historia, prosas) == (2, 2)  # la escena y la cadena entre escenas
    assert corpus.cadena([seleccion("obra:v.ghost")], "lexica").vistos == antes + 5
    corpus.olvidar("v.ghost")
    assert not corpus.textos()


def test_un_libro_de_referencia_se_aprende_en_trozos(tmp_path):
    corpus = Corpus(Almacen(tmp_path))
    texto = "\n\n".join(f"El hombre número {n} abrió la puerta y miró la calle." for n in range(400))
    assert corpus.aprender_texto("clasico", texto, {"autor": "Anónimo"})[0] == 3
    assert corpus.cadena([seleccion("autor:Anónimo")], "lexica").vistos
    assert not corpus.cadena([seleccion("autor:Otro")], "lexica").vistos


def test_el_nombre_de_un_modelo_dice_que_textos_y_que_voz():
    assert seleccion("obra:a.ghost/dice:Clara") == Seleccion((("obra", "a.ghost"),), "dice:Clara")
    assert seleccion("obra:saga/1.ghost").donde == (("obra", "saga/1.ghost"),)
    assert seleccion("todo") == Seleccion() and Seleccion().nombre == "todo"


# Las diez operaciones


CONTEXTO = {"text": "Clara subió a la torre. Tomás la", "models": MIA}


def peticiones():
    texto, historia, prosas = leer(VALDEMORA)
    fragmento = prosas["5"]
    return {
        "predict_continuation": CONTEXTO,
        "predict_paragraph": {"text": prosas["4"], "models": MIA, "count": 2},
        "predict_scene": {"models": MIA, "context": contexto.detras_de(Nucleo(historia), texto, "8")},
        "reword": {"models": MIA, "text": "Clara miró la llave y guardó silencio."},
        "structure_probability": {"models": MIA, "text": fragmento},
        "frequent_sequences": {"models": MIA},
        "repetition": {"models": MIA},
        "compare_styles": {"models": MIA, "against": ["obra:triaca.ghost"]},
        "compare_corpus": {"models": MIA, "against": ["obra:triaca.ghost"]},
        "style_deviation": {"models": MIA, "text": fragmento},
    }


@pytest.mark.parametrize("operacion", list(OPERACIONES))
def test_cada_operacion_contesta_segun_el_contrato_y_siempre_igual(director, operacion):
    pide = peticiones()[operacion]
    una, otra = pedir(director, operacion, **pide), pedir(director, operacion, **pide)
    assert una == otra == contratos.comprobar("prediccion", una)
    assert una["status"] == "ok" and una["models_used"]
    assert una["candidates"] or una["patterns"] or una["differences"] or una["readings"]


def test_otra_semilla_da_otras_frases(director):
    frases = lambda semilla: [
        uno["text"]
        for uno in pedir(director, "predict_continuation", models=MIA, text="", seed=semilla)["candidates"]
        if uno["form"] == "sentence"
    ]
    assert frases(1) != frases(2)


def test_una_frase_entera_tiene_sus_verbos_y_concuerda():
    def bien(frase):
        una = fichas.de_frase(frase, {"Clara", "Tomás"})
        clases = gramatica.etiquetar(una)
        return gramatica.completa(una, clases) and gramatica.concuerda(una, clases)

    assert bien("La estación estaba llena.") and bien("El agua estaba fría.") and bien("Era más alto que Tomás.")
    assert bien("Clara dijo que la puerta estaba cerrada.")
    assert not bien("La estación estaba lleno.")
    assert not bien("Llegó a la calle, y que su madre.")
    assert not bien("En la puerta de la venta.")


def test_cada_palabra_se_ha_leido_detras_de_las_de_antes(director):
    """En las que van palabra a palabra, cada tres seguidas ya estaban juntas en algún sitio."""
    leidas = [frase for _, texto in director.corpus.fichas(Seleccion()) for p in texto for frase in p]
    trios = {tuple(frase[i : i + 3]) for frase in leidas for i in range(len(frase) - 2)}
    pide = {"operation": "predict_continuation", "models": MIA, "text": ""}
    encargo = Encargo(director.corpus, pide)
    cadenas = {nivel: director.corpus.cadena(encargo.modelos, nivel) for nivel in ("lexica", "sintactica")}
    generador = prediccion._generador(encargo, cadenas)
    salen = [frase for frase in (generador.frase() for _ in range(400)) if frase]
    assert len(salen) > 4
    for frase in salen:
        assert all(tuple(frase[i : i + 3]) in trios for i in range(len(frase) - 2)), frase


def acciones(*frases):
    return [
        ("*" if una.solo_suya else "") + fichas.unir(una.dice, empieza=False)
        for frase in frases
        for una in oraciones.acciones(fichas.de_frase(frase, {"Clara", "Tomás", "Inés"}))
    ]


def test_lo_que_hace_cada_uno():
    """Una acción entera, o nada: lo que apunta a algo dicho antes no se entiende en otro sitio."""
    assert acciones("Clara dobló la carta y no miró atrás.") == ["dobló la carta", "no miró atrás"]
    assert acciones("Me levanté sin ruido.", "Se levantó sin ruido.") == ["me levanté sin ruido"]
    assert acciones("Clara se quedó quieta.", "Clara miró a su padre.") == ["*se quedó quieta", "*miró a su padre"]
    assert not acciones("Clara la dobló.", "Clara volvió para verlo.", "Clara subió detrás de él.", "Tomás murió.")
    assert not acciones("Tomás tenía setenta años.", "La carta cayó al suelo.", "Clara dijo que.")


def test_las_acciones_se_reparten_sin_cambiar_lo_que_es_de_cada_uno():
    leidas = ["Clara dobló la carta.", "Clara se quedó quieta.", "Clara apagó la luz.", "Tomás cerró el agua."]
    leidas += ["Tomás asintió.", "Tomás esperaba en la puerta.", "Clara miró a Inés.", "Inés sonrió."]
    propios = {"Clara", "Tomás", "Inés"}
    hechas = oraciones.Oraciones([[[fichas.de_frase(una, propios) for una in leidas]]], random.Random(3))
    salen = {fichas.unir(hechas.frase()) for _ in range(300)}
    assert "Tomás dobló la carta." in salen and len(salen) > 60
    assert not any("Tomás se quedó quieta" in una or "Inés miró a Inés" in una for una in salen)
    assert not any("esperaba" in una and ("dobló" in una or "cerró" in una) for una in salen)
    solo_tomas = {fichas.unir(hechas.frase(["Tomás"])).split()[0] for _ in range(50)}
    assert solo_tomas == {"Tomás"}
    assert not oraciones.Oraciones([[[fichas.de_frase(leidas[0], propios)]]], random.Random(3)).frase()


def test_un_parrafo_no_repite_lo_que_acaba_de_decir(director):
    for semilla in range(5):
        for uno in pedir(director, "predict_paragraph", models=MIA, text="", seed=semilla)["candidates"]:
            frases = [set(frase.split()) for frase in uno["text"].split(". ")]
            largas = [palabra for frase in frases for palabra in frase if len(palabra) > 4 and palabra.islower()]
            assert len(largas) == len(set(largas)), uno["text"]


def test_no_copia_siete_palabras_seguidas_de_lo_leido(director):
    texto = " ".join(" ".join(leer(VALDEMORA)[2].values()).lower().split())
    for semilla in range(6):
        for uno in pedir(director, "predict_paragraph", models=MIA, text="", seed=semilla)["candidates"]:
            palabras = uno["text"].lower().split()
            assert not any(" ".join(palabras[i : i + 8]) in texto for i in range(len(palabras) - 7))


def test_una_escena_nueva_solo_propone_lo_que_cabe_en_la_historia(director):
    texto, historia, _ = leer(VALDEMORA)
    donde = contexto.detras_de(Nucleo(historia), texto, "8", presentes=["Tomás", "Inés"])
    salen = pedir(director, "predict_scene", models=MIA, context=donde, count=30)["candidates"]
    hechos = [uno["notation"].split() for uno in salen if uno.get("notation")]
    assert hechos
    for verbo, *args in hechos:
        if verbo == "revela":
            quien, secreto, _, oyente = args
            assert secreto in donde["knows"][quien] and secreto not in donde["knows"].get(oyente, [])
        if verbo in ("avanza", "cierra"):
            assert args[0] in donde["open_threads"]
        if verbo == "abre":
            assert args[0] in donde["unopened_threads"]


def test_con_poco_texto_lo_dice(tmp_path):
    vacio = Director(Almacen(tmp_path))
    respuesta = pedir(vacio, "predict_continuation", text="Clara")
    assert respuesta["status"] == "insufficient_data" and "muy poco" in respuesta["reason"]


def test_un_texto_ajeno_se_sale_mas_del_perfil_que_uno_propio(director):
    def se_salen(archivo):
        medidas = [pedir(director, "style_deviation", models=MIA, text=texto) for texto in leer(archivo)[2].values()]
        return [una["percentile"] for una in medidas if una["status"] == "ok"]

    media = lambda unas: sum(unas) / len(unas)
    assert media(se_salen(TRIACA)) > media(se_salen(VALDEMORA)) + 0.15


def test_un_perfil_no_se_diferencia_de_si_mismo():
    frases = [f for p in fichas.de_texto(leer(VALDEMORA)[2]["1"]) for f in p]
    assert perfil.distancia(perfil.medir(frases), perfil.medir(frases)) == 0
    assert perfil.distancia(perfil.medir(frases), perfil.medir([["no"]])) > 0.5


def test_las_repeticiones_son_lo_que_sale_mas_de_lo_esperado():
    formula = "bajo la luz de la luna".split()
    secuencias = [(str(n), [f"a{n}", *formula, f"b{n}"]) for n in range(4)]
    (una,) = patrones.repetidos(secuencias)
    assert una["pattern"] == formula and una["seen"] == 4 and una["places"] == ["0", "1", "2", "3"]


def test_el_final_de_la_frase_no_sale_como_palabra(director):
    for uno in pedir(director, "predict_continuation", **CONTEXTO)["candidates"]:
        assert FIN not in uno["text"] and "<s>" not in uno["text"]

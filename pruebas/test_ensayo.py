"""Cómo planea, escribe y revisa la IA un ensayo: solo con lo que hay en los documentos. Con un modelo de mentira."""

from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import pytest
from test_por_pasos import Banco, como

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.arnes.plan import con_lo_del_autor
from ghostwriter.escritor import subrayado as leer_documentos
from ghostwriter.escritor.adversario.textos import TESIS_NUEVA, UNA_REPLICA
from ghostwriter.escritor.ensayo import comillas, marcas, pedido, testigos
from ghostwriter.escritor.ensayo.traduccion import Traduccion
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.modelo import FRASES, Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.escritor.subrayado import ELEGIDAS
from ghostwriter.fuentes import notas
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.revision import auditor_de_fuentes, critico, segunda_opinion
from ghostwriter.revision.cuaderno import Cuaderno

INFORME = """Informe de la red de agua. 2023.

El 31 % del agua suministrada se pierde por fugas. La red tiene 1.240 kilómetros de tubería.

Renovar un kilómetro de tubería cuesta 180.000 euros, según el art. 5 del pliego municipal.
"""
ACTA = """Acta del pleno municipal de marzo. El trasvase costaría 95 millones de euros. El técnico explicó que el trasvase no reduce las pérdidas de la red.
"""
TEMA = "Arreglar las fugas antes de pagar un trasvase"
GHOST = (
    'genero ensayo\nhistoria "Agua"\nmanuscrito "agua.md"\n'
    'fuente informe "fuentes/informe.txt" "Informe de la red, 2023"\nfuente acta "fuentes/acta.txt" "Acta del pleno"\n'
)
PLAN = {
    "titulo": "Agua",
    "tesis": "Hay que arreglar las fugas antes de pagar un trasvase",
    "secciones": [
        {
            "titulo": "Lo que se pierde",
            "que_cuenta": "Cuánta agua se va por las tuberías.",
            "ideas": [{"idea": "Casi un tercio del agua no llega a las casas", "notas": [1, 3]}],
        },
        {
            "titulo": "Lo que cuesta",
            "que_cuenta": "Compara los dos gastos.",
            "ideas": [
                {"idea": "El trasvase no arregla las tuberías rotas", "notas": [2, 4]},
                {"idea": "Conviene empezar por los barrios más viejos", "notas": []},
            ],
        },
    ],
}
UNA = (
    "De cada cien litros que salen de la planta, muchos no llegan a ningún grifo. El 31 % se pierde por fugas [1]. "
    "La red es larga y vieja, y nadie la mira hasta que revienta. Parece razonable empezar por ahí, porque el agua "
    "perdida ya está pagada, tratada y bombeada cuando se escapa."
)
DOS = (
    "Según el técnico, traer agua nueva no cierra ningún agujero: el trasvase no reduce las pérdidas [2]. Costaría 95 millones de euros "
    "[1]. Cabe pensar que ese dinero luciría más en los barrios de tuberías viejas, donde las averías se repiten cada "
    "invierno y los vecinos ya saben de memoria el teléfono del servicio."
)


class Ensayista:
    """Hace de Ollama: subraya las frases que se le digan, da planes de una cola y prosas de otra, y objeta lo que se le
    diga: [{contra, por_donde, objecion, pruebas}]."""

    def __init__(self, planes, prosas, subraya=(2, 3), objeciones=(), tesis="", replica=None, quien=""):
        self.planes, self.prosas, self.subraya, self.recibidos = list(planes), list(prosas), list(subraya), []
        self.objeciones, self.tesis, self.replica = list(objeciones), tesis, replica or {}
        self.quien = quien  # el que dice lo que un documento cuenta que dijo alguien

    def __call__(self, mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1):
        self.recibidos.append({"mensajes": copy.deepcopy(mensajes), "formato": formato, "temperatura": temperatura})
        if formato is ELEGIDAS:
            datos = {"frases": self.subraya}
        elif formato is FRASES:
            datos = {"frases": []}
        elif formato is testigos.ESQUEMA:
            datos = {"quien": self.quien}
        elif "objeciones" in (formato or {}).get("properties", {}):
            datos = {"objeciones": self.objeciones}
        elif formato is UNA_REPLICA:
            datos = self.replica
        elif formato is TESIS_NUEVA:
            datos = {"tesis": self.tesis, "que_cambia": "Reconoce el plazo"}
        elif formato is None:
            return {"message": {"content": self.prosas.pop(0) if self.prosas else ""}, "done_reason": "stop"}
        else:
            datos = self.planes.pop(0)
        return {"message": {"content": json.dumps(datos, ensure_ascii=False)}, "done_reason": "stop"}


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *a: 1.0)
    monkeypatch.setattr(segunda_opinion, "hace_dano", lambda *a: 0.9)
    monkeypatch.setattr(segunda_opinion, "cita_bien", lambda *a: 1.0)
    monkeypatch.setattr(segunda_opinion, "lleva_la_contraria", lambda *a: 1.0)
    monkeypatch.setattr(segunda_opinion, "ya_contesta", lambda *a: 0.0)
    monkeypatch.setattr(segunda_opinion, "del_mismo_lado", lambda *a: 1.0)
    monkeypatch.setattr("ghostwriter.revision.auditor_de_fuentes.auditar", lambda *a: [])
    monkeypatch.setattr("ghostwriter.revision.critico.criticar", lambda *a: [])
    (tmp_path / "fuentes").mkdir()
    (tmp_path / "fuentes" / "informe.txt").write_text(INFORME, encoding="utf-8")
    (tmp_path / "fuentes" / "acta.txt").write_text(ACTA, encoding="utf-8")
    b = Banco(tmp_path, monkeypatch)
    b.archivo = "agua.ghost"
    (tmp_path / "agua.ghost").write_text(GHOST, encoding="utf-8")
    (tmp_path / "agua.md").write_text("# Agua\n", encoding="utf-8")
    return b


def ensayista(banco, *planes, prosas=(UNA, DOS), **mas):
    falso = Ensayista(planes or [PLAN], prosas, **mas)
    banco.monkeypatch.setattr(ollama, "charlar", falso)
    return falso


def cambiado(cambio):
    otro = copy.deepcopy(PLAN)
    cambio(otro["secciones"])
    return otro


def texto(banco, extension):
    return (banco.carpeta / f"agua.{extension}").read_text(encoding="utf-8")


# Leer los documentos


def test_parte_un_documento_en_frases_que_se_pueden_citar_solas():
    frases = leer_documentos.en_frases(INFORME)
    assert frases[1] == "El 31 % del agua suministrada se pierde por fugas."
    assert frases[-1] == "Renovar un kilómetro de tubería cuesta 180.000 euros, según el art. 5 del pliego municipal."
    assert leer_documentos.en_frases("Corta.\n\n" + "larguísima " * 80) == []


def test_una_frase_que_no_se_entiende_sola_va_con_la_de_antes():
    """«En dos de ellas las pérdidas aumentaron»: nadie sabía quiénes eran ellas."""
    ciudades = "Ninguna de las tres ciudades redujo sus pérdidas. En dos de ellas, incluso aumentaron por la presión."
    assert leer_documentos.en_frases(ciudades) == ["Ninguna de las tres ciudades redujo sus pérdidas.", ciudades]
    larga = "Las ciudades " + "muy " * 65 + "grandes gastan más. "
    assert (
        leer_documentos.en_frases(larga + "En dos de ellas aumentó el gasto.")[1] == "En dos de ellas aumentó el gasto."
    )
    dice = SimpleNamespace(datos=lambda *_: {"frases": [1, 2]})
    trozo = leer_documentos.Trozo("estudio", leer_documentos.en_frases(ciudades))
    elegidas = leer_documentos.subrayar("ciudades", [trozo], dice, lambda _: None, "{cuantas}", 10)
    assert elegidas == [{"fuente": "estudio", "texto": ciudades}]  # la primera ya va dentro


def test_el_modelo_elige_las_frases_por_su_numero_y_no_puede_cambiarlas(banco):
    f = ensayista(banco, subraya=[2, 99, 2, 0, 1])
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert "2. El 31 % del agua" in f.recibidos[0]["mensajes"][1]["content"]
    assert [nota["texto"] for nota in vista["material"]["notas"]] == [
        "El 31 % del agua suministrada se pierde por fugas.",
        "El trasvase costaría 95 millones de euros.",
        "Informe de la red de agua.",
        "Acta del pleno municipal de marzo.",
    ]


def test_de_un_documento_muy_largo_lee_lo_que_tiene_que_ver():
    trozos = [leer_documentos.Trozo("a", [f"Habla de la cosecha número {n}."]) for n in range(40)]
    trozos[30] = leer_documentos.Trozo("a", ["El trasvase no arregla las fugas."])
    trozos.append(leer_documentos.Trozo("b", ["Otra cosa distinta."]))
    leidos = leer_documentos.los_que_mas_tienen_que_ver("el trasvase y las fugas", trozos)
    assert len(leidos) == leer_documentos.TROZOS and trozos[30] in leidos and trozos[-1] in leidos


# El plan


@pytest.fixture
def idea():
    notas = [
        {"fuente": "informe", "texto": "El 31 % del agua suministrada se pierde por fugas."},
        {"fuente": "acta", "texto": "El trasvase costaría 95 millones de euros."},
        {"fuente": "informe", "texto": "La red tiene 1.240 kilómetros de tubería."},
        {"fuente": "acta", "texto": "El técnico explicó que el trasvase no reduce las pérdidas de la red."},
    ]
    return Idea(TEMA, 2, "Agua", ghost=GHOST, material={"de": [], "notas": notas})


def leida(traduccion, idea):
    """El plan ya traducido, con el género que le pone el planificador."""
    return lectura.leer(con_lo_del_autor(traduccion.ghost, idea.ghost))


def test_el_plan_se_escribe_en_el_lenguaje_del_ensayo(idea):
    t = Traduccion(PLAN, idea, "m", 2)
    assert t.errores == []
    h = leida(t, idea)
    assert h.genero.clave == "ensayo" and h.tesis == PLAN["tesis"]
    assert h.notas["acta-1"].texto == "El trasvase costaría 95 millones de euros."
    assert h.ideas["conviene-empezar"].propia and h.ideas["trasvase-arregla"].notas == ["acta-1", "acta-2"]
    assert [[p for p, _ in s.debe] for s in h.escenas.values()][1] == [
        ("sostiene", "trasvase-arregla"),
        ("sostiene", "conviene-empezar"),
    ]


@pytest.mark.parametrize(
    "cambio, dice",
    [
        (lambda s: s[0]["ideas"][0].update(notas=[1, 9]), "La nota 9, de la sección «Lo que se pierde», no existe"),
        (lambda s: s[0]["ideas"][0].update(idea="Se pierde el 45 % del agua"), "dice «45 %», y no está en sus notas"),
        (lambda s: s[0].update(que_cuenta="Las cifras de 1987."), "dice «1987»"),
        (lambda s: s[0]["ideas"][0].update(idea="Las fugas"), "es un tema, no una afirmación"),
        (lambda s: s[0].update(ideas=[]), "no tiene ninguna idea"),
        (lambda s: s[1]["ideas"].append(s[0]["ideas"][0]), "está en dos secciones"),
        (lambda s: s[0]["ideas"][0].update(notas=[]), "no tiene ninguna nota"),
        (lambda s: s.pop(), "tiene 1 secciones y tienen que ser 2"),
    ],
)
def test_lo_que_esta_mal_en_el_plan_se_le_dice_al_modelo(idea, cambio, dice):
    assert any(dice in error for error in Traduccion(cambiado(cambio), idea, "m", 2).errores)


def test_una_seccion_con_una_sola_nota_sale_corta_pero_no_para_el_plan(idea):
    traduccion = Traduccion(cambiado(lambda s: s[0]["ideas"][0].update(notas=[1])), idea, "m", 2)
    assert traduccion.errores == [] and "«Lo que se pierde» solo tiene una nota" in traduccion.dudas[0]


def test_repetir_notas_en_dos_secciones_es_una_duda_y_no_tumba_el_plan(idea):
    """Un modelo pequeño no sale de ahí: devolvía el mismo plan cinco veces, y el autor se quedaba sin ninguno."""
    repite = cambiado(
        lambda s: s[1]["ideas"].append({"idea": "Hay muchas fugas en la red", "notas": s[0]["ideas"][0]["notas"][:1]})
    )
    t = Traduccion(repite, idea, "m", 2)
    assert t.errores == [] and ["se apoya en lo mismo que" in duda for duda in t.dudas] == [True]


def test_la_tesis_las_notas_y_las_ideas_del_autor_se_respetan(idea):
    idea.ghost += (
        'nota mia de informe "El 31 % del agua suministrada se pierde por fugas."\ntesis "Primero las fugas y luego ya '
        'veremos"\nidea vieja "Las tuberías son demasiado viejas" con mia\n'
    )
    t = Traduccion(PLAN, idea, "m", 2)
    assert any("Falta una idea del autor" in error and "demasiado viejas" in error for error in t.errores)
    bien = cambiado(lambda s: s[0]["ideas"].append({"idea": "Las tuberías son demasiado viejas", "notas": [1]}))
    t = Traduccion(bien, idea, "m", 2)
    h = leida(t, idea)
    assert t.errores == [] and h.tesis == "Primero las fugas y luego ya veremos"
    assert h.ideas["casi-tercio"].notas[0] == "mia"  # la frase ya estaba copiada: no se copia otra vez
    assert t.ghost.count("idea vieja") == 1


# Las citas: [1] para quien lee, [[cita nota]] en el manuscrito


@pytest.fixture
def historia(idea):
    return leida(Traduccion(PLAN, idea, "m", 2), idea)


def test_las_marcas_van_y_vuelven(historia):
    escrito = "No reduce las pérdidas [2]. Cuesta mucho [1, 2]. Eso creo [propio]."
    anotado = marcas.a_citas(historia, "2", escrito, del_autor=True)
    assert anotado == ("No reduce las pérdidas[[cita acta-2]]. Cuesta mucho[[cita acta-1 acta-2]]. Eso creo[[propio]].")
    assert marcas.a_marcas(historia, "2", anotado + "\n\n:: sostiene trasvase-arregla") == (
        "No reduce las pérdidas [2]. Cuesta mucho [1, 2]. Eso creo [propio]."
    )


def test_al_modelo_se_le_arregla_y_al_autor_se_le_dice(historia):
    assert marcas.a_citas(historia, "2", "Un invento [7]. Otra cosa [7, 1].") == (
        "Un invento. Otra cosa[[cita acta-1]]."
    )
    with pytest.raises(ErrorGhost, match=r"no hay ninguna prueba \[7\]: van de la 1 a la 2"):
        marcas.a_citas(historia, "2", "Un invento [7].", del_autor=True)


def test_un_dato_sin_marca_que_solo_esta_en_una_prueba_sale_de_ella(historia):
    assert marcas.a_citas(historia, "2", "Son 95 millones de euros. Es mucho.") == (
        "Son 95 millones de euros[[cita acta-1]]. Es mucho."
    )
    assert "cita" not in marcas.a_citas(historia, "2", "Son 96 millones de euros.")  # ese no está: lo dirá el respaldo
    assert marcas.a_citas(historia, "2", "Se pierde el 31 %.") == "Se pierde el 31 %[[cita informe-1]]."  # de la 1


@pytest.mark.parametrize(
    "escribe, queda",
    [
        ("El trasvase no arregla nada [2].", "Según «Acta del pleno», el trasvase no arregla nada[[cita acta-2]]."),
        ("El trasvase no arregla nada. [2]", "Según «Acta del pleno», el trasvase no arregla nada[[cita acta-2]]."),
        (
            "Sin embargo, el trasvase no arregla nada [2].",
            "Sin embargo, según «Acta del pleno», el trasvase no arregla nada[[cita acta-2]].",
        ),
        ("Marta lo niega [2].", "Según «Acta del pleno», Marta lo niega[[cita acta-2]]."),
        ("El técnico explicó que no [2].", "El técnico explicó que no[[cita acta-2]]."),
        ("El trasvase cuesta 95 millones [1].", "El trasvase cuesta 95 millones[[cita acta-1]]."),
        ("Es caro y no arregla nada [1, 2].", "Es caro y no arregla nada[[cita acta-1 acta-2]]."),
        (
            "Cuesta 95 millones [1] y no arregla nada [2].",
            "Cuesta 95 millones[[cita acta-1]] y no arregla nada, según «Acta del pleno»[[cita acta-2]].",
        ),
        # del técnico no se sabe qué parte es: antes, los sesenta años del informe los decía él
        (
            "Tardaría sesenta años y no arregla nada [2] [1].",
            "Tardaría sesenta años y no arregla nada[[cita acta-2 acta-1]].",
        ),
        ("Cabe pensar que no arregla nada [2].", "Cabe pensar que no arregla nada[[cita acta-2]]."),
        # lo que piensa quien escribe es suyo, pero la razón que da la dijo el técnico
        (
            "Queda demostrado que sobra, porque no arregla nada [2].",
            "Queda demostrado que sobra, porque no arregla nada, según «Acta del pleno»[[cita acta-2]].",
        ),
        (
            "Aunque no arregle nada [2], la rapidez podría pesar más, y no arreglar nada [2] sería lo de menos.",
            "Aunque no arregle nada, según «Acta del pleno»[[cita acta-2]], la rapidez podría pesar más, y no arreglar "
            "nada[[cita acta-2]] sería lo de menos.",
        ),
        (
            "Esta estrategia aprovecha el agua que hay, evitando que se pierda en las mismas tuberías [2].",
            "Esta estrategia aprovecha el agua que hay, evitando que se pierda en las mismas tuberías, según «Acta del "
            "pleno»[[cita acta-2]].",
        ),
        (
            "Ante eso, el trasvase no arregla nada [2].",
            "Según «Acta del pleno», ante eso, el trasvase no arregla nada[[cita acta-2]].",
        ),
    ],
)
def test_lo_que_solo_dice_alguien_sale_con_quien_lo_dice(historia, escribe, queda):
    assert marcas.a_citas(historia, "2", escribe) == queda


def test_cada_cifra_lleva_la_cita_de_quien_la_da(historia):
    """Los 6 kilómetros que se renuevan iban con la nota que recomienda renovar 25."""
    escrito = marcas.a_citas(
        historia,
        "2",
        "Los 95 millones de euros [1] no salen de renovar 180.000 euros de tubería, ni del 31 % que se pierde [1].",
    )
    assert "31 %[[cita informe-1]] que se pierde[[cita acta-1]]." in escrito
    assert "180.000 euros de tubería" in escrito  # no lo dice ninguna nota: de eso ya se avisa


def test_unas_comillas_llevan_la_cita_de_quien_las_dice(historia):
    """Copiaba bien la frase del estudio, y la citaba con el número de otra."""
    dicho = historia.notas["acta-1"].texto.rstrip(".")
    assert marcas.a_citas(historia, "2", f"El acta dice que «{dicho}» [2].").endswith("»[[cita acta-1]].")
    assert marcas.a_citas(historia, "2", f"El acta dice que «{dicho}» [1].").endswith("»[[cita acta-1]].")
    assert "acta-2" in marcas.a_citas(historia, "2", "El acta dice que «esto no lo dice ninguna nota» [2].")


@pytest.mark.parametrize(
    "escribe, queda",
    [
        ("Dado que el portavoz, don Luis Rey, «Señala que el agua perdida supera la del trasvase» [1], sobra la obra.",
         "Dado que el portavoz, don Luis Rey, señala que «el agua perdida supera la del trasvase» [1], sobra la obra."),
        ("La petición de los vecinos de «Pide que se empiece por los barrios más antiguos» [1].",
         "La petición de los vecinos de que «se empiece por los barrios más antiguos» [1]."),
        ("El técnico explica que «Explica que el agua nueva también se perdería» [1].",
         "El técnico explica que «el agua nueva también se perdería» [1]."),
        ("Según el técnico, «Añade que ambas medidas no son incompatibles» [1].",
         "Según el técnico, «ambas medidas no son incompatibles» [1]."),
        ("El técnico afirma: «Explica que el agua nueva también se perdería» [1].",
         "El técnico afirma: «El agua nueva también se perdería» [1]."),
        ('Es grave, pues "El 31 % del agua se perdió por fugas" [1].', "Es grave, pues «el 31 % del agua se perdió por fugas» [1]."),
        ("Es grave [1]. «El 31 % del agua se perdió por fugas» [2].", "Es grave [1]. «El 31 % del agua se perdió por fugas» [2]."),
        ("Es grave, pues «Valdeumbría perdió por fugas el 31 %» [1].", "Es grave, pues «Valdeumbría perdió por fugas el 31 %» [1]."),
        ('Lo llaman "La gran fuga" en broma.', 'Lo llaman "La gran fuga" en broma.'),
    ],
)  # fmt: skip
def test_las_comillas_encajan_en_su_frase(escribe, queda):
    """El verbo del acta sale fuera de las comillas, y la mayúscula del principio solo se queda si abre la frase."""
    assert comillas.encajar(escribe) == queda


def test_si_se_sabe_quien_lo_dice_sale_su_nombre(historia):
    historia.notas["acta-2"] = historia.notas["acta-2"]._replace(quien="el técnico municipal")
    escrito = marcas.a_citas(historia, "2", "Aunque se pague, el trasvase no arregla nada [2].")
    assert escrito == "Según el técnico municipal, aunque se pague, el trasvase no arregla nada[[cita acta-2]]."


@pytest.mark.parametrize(
    "dicho, nota",
    [
        ("El técnico", '" segun "el técnico"\n'),
        ("don Luis Rey", '"\n'),  # no está en el documento: se lo ha inventado
        ("", '"\n'),
    ],
)
def test_al_leer_se_busca_quien_lo_dice(banco, dicho, nota):
    f = ensayista(banco, subraya=[2, 3], quien=dicho)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("aprobar")
    linea = next(linea for linea in texto(banco, "ghost").splitlines(True) if "no reduce las pérdidas" in linea)
    assert linea.startswith("nota acta-") and linea.endswith(f"de la red.{nota}")
    assert sum(pedido["formato"] is testigos.ESQUEMA for pedido in f.recibidos) == 1  # lo demás no lo dice nadie


def test_en_un_ensayo_no_se_gastan_rondas_en_el_ritmo():
    quien = lambda clave: Escritor(None, "p", Modelo("m"), genero=generos.GENEROS[clave])
    ritmo, repite = {"tipo": "ritmo"}, {"tipo": "repetición"}
    assert not quien("ensayo")._sabe_arreglarlo(ritmo) and quien("ensayo")._sabe_arreglarlo(repite)
    assert quien("novela")._sabe_arreglarlo(ritmo)


def test_la_idea_se_le_da_al_modelo_con_quien_la_dice(historia):
    historia.ideas["trasvase-arregla"].notas[:] = ["acta-2"]
    pide = pedido(historia, "", "2", {}, 400)
    assert "- Según «Acta del pleno», " in pide


def test_al_pulir_no_se_puede_perder_una_prueba(banco):
    """La frase con la recomendación principal no gustaba al crítico, y desapareció con su cita."""
    ensayista(banco)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.aprobar(banco.pide("aprobar"))
    escritor = Escritor(Arnes(banco.carpeta), "agua", Modelo(), decir=lambda dicho: None, genero=generos.ENSAYO)
    borrador = escritor._borrador("1", escritor.prosas()["1"])
    sin_ella = UNA.replace("El 31 % se pierde por fugas [1]. ", "")
    assert escritor._estropea(borrador, sin_ella)
    assert not escritor._estropea(borrador, UNA.replace("vieja", "antigua"))


def test_lo_que_ya_dice_otra_seccion_se_quita_si_el_modelo_no_lo_cambia(banco):
    repite = "Parece razonable empezar por ahí, porque el agua perdida ya está pagada, tratada y bombeada."
    ensayista(banco, prosas=(UNA, f"{DOS} {repite}"))
    banco.pide("empezar", idea=TEMA, escenas=2)
    vista = banco.pide("aprobar")
    vista = banco.aprobar(vista)
    assert repite not in vista["por_aprobar"][0]["texto"] and "95 millones" in vista["por_aprobar"][0]["texto"]


def test_no_se_piden_mas_palabras_que_las_que_dan_las_pruebas(historia):
    def pide(palabras):
        return pedido(historia, "", next(iter(historia.escenas)), {}, palabras)

    cuantas = len(marcas.pruebas(historia, next(iter(historia.escenas))))
    assert f"de unas {max(150, 80 * cuantas)} palabras" in pide(1500)
    assert "de unas 150 palabras" in pide(150)


def test_fuera_el_titulo_repetido_y_la_lista_de_fuentes(historia):
    escrito = "Lo que cuesta\n\nCuesta mucho [1].\n\n**Fuentes:**\n[1] Acta del pleno"
    assert marcas.a_citas(historia, "2", escrito) == "Cuesta mucho[[cita acta-1]]."


# El camino entero


def test_del_encargo_al_ensayo_aprobando_cada_paso(banco):
    f = ensayista(banco)
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert vista["plan"]["problemas"] == [] and vista["plan"]["dudas"] == []
    assert texto(banco, "ghost") == GHOST  # nada hasta que se aprueba

    vista = banco.pide("aprobar")
    assert vista["error"] is None and not any("scena" in dicho for dicho in vista["diario"])
    parte = vista["por_aprobar"][0]
    assert "El 31 % se pierde por fugas [1]." in parte["texto"] and "[[" not in parte["texto"]
    assert parte["avisos"] == []  # el borrador encuentra los documentos aunque viva en otra carpeta
    assert [(p["n"], p["referencia"], p["citada"]) for p in parte["pruebas"]] == [
        (1, "Informe de la red, 2023", True),
        (2, "Informe de la red, 2023", False),
    ]
    pedido = f.recibidos[-1]["mensajes"][1]["content"]
    assert "[1] «El 31 % del agua suministrada se pierde por fugas.» (Informe de la red, 2023)" in pedido
    assert f.recibidos[-1]["temperatura"] == 0.6

    vista = banco.aprobar(vista)
    assert como(vista) == ["escrita", "por aprobar"]
    vista = banco.aprobar(vista)
    assert como(vista) == ["escrita", "escrita"]
    assert "[[cita informe-1]]" in texto(banco, "md") and "[1]" not in texto(banco, "md")
    ensayo = banco.taller.historias.ver("agua.ghost")
    assert [aviso["motivo"] for aviso in ensayo["avisos"] if aviso["clase"] != "abierto"] == []


def test_sin_documentos_no_escribe(banco):
    (banco.carpeta / "agua.ghost").write_text('genero ensayo\nhistoria "Agua"\nmanuscrito "agua.md"\n', "utf-8")
    ensayista(banco)
    assert "Añade antes tus documentos" in banco.pasos.ver("agua.ghost")["no_puede"]
    with pytest.raises(ErrorGhost, match="solo escribe con lo que hay en ellos"):
        banco.pide("empezar", idea=TEMA, escenas=2)


def test_el_autor_corrige_con_las_mismas_marcas(banco):
    ensayista(banco)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("aprobar")
    with pytest.raises(ErrorGhost, match=r"no hay ninguna prueba \[5\]"):
        banco.pide("corregir", textos={"1": "Me lo invento [5]."})
    vista = banco.pide("corregir", textos={"1": "El 40 % se pierde por fugas [1]."})
    assert vista["por_aprobar"][0]["texto"] == "El 40 % se pierde por fugas [1]."
    assert "«40 %» no sale en lo que citas" in vista["por_aprobar"][0]["avisos"][0]


def test_los_avisos_hablan_con_los_numeros_que_se_ven(banco):
    ensayista(banco)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("aprobar")
    avisos = banco.pide("corregir", textos={"1": "Se pierde mucha agua."})["por_aprobar"][0]["avisos"]
    assert avisos == [
        "La sección 1 sostiene «Casi un tercio del agua no llega a las casas» sin citar ninguna de sus pruebas ([1] y "
        "[2])"
    ]


def test_un_dato_inventado_vuelve_al_modelo_y_no_entra_solo(banco):
    mala = UNA.replace("El 31 %", "El 58 %")
    f = ensayista(banco, prosas=[mala] * 8)
    banco.pide("empezar", idea=TEMA, escenas=2, parar="duda")
    vista = banco.pide("aprobar")
    assert como(vista) == ["por aprobar", "falta"]
    assert any("«58 %» no sale en lo que citas" in r["mensajes"][-1]["content"] for r in f.recibidos)


def test_si_una_idea_dice_mas_que_sus_notas_se_pide_otro_plan(banco):
    banco.monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda frase, *_: 0.0 if "tercio" in frase else 1.0)
    otro = cambiado(lambda s: s[0]["ideas"][0].update(idea="Mucha agua se pierde por fugas"))
    f = ensayista(banco, PLAN, otro)
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert vista["plan"]["plan"]["secciones"][0]["ideas"][0]["idea"] == "Mucha agua se pierde por fugas"
    assert any("dice más que sus notas" in recibido["mensajes"][-1]["content"] for recibido in f.recibidos)

    ensayista(banco, *[PLAN] * 5)  # no sabe hacerlo mejor: el plan se enseña, con la duda
    vista = banco.pide("rehacer")
    assert vista["plan"]["problemas"] == [] and "Casi un tercio" in vista["plan"]["dudas"][0]


def test_si_cambian_los_documentos_se_leen_otra_vez(banco):
    f = ensayista(banco, *[PLAN] * 4)
    leidas = lambda: sum(r["formato"] is ELEGIDAS for r in f.recibidos)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.pide("cambiar", peticion="más corto")
    assert leidas() == 4  # uno por documento, y una sola vez: a favor de la tesis y en contra
    (banco.carpeta / "fuentes" / "otro.txt").write_text(
        "Carta de la asociación de San Telmo. Los vecinos sufrieron 23 días de cortes.", "utf-8"
    )
    ruta = banco.carpeta / "agua.ghost"
    ruta.write_text(texto(banco, "ghost") + 'fuente otro "fuentes/otro.txt"\n', encoding="utf-8")
    vista = banco.pide("cambiar", peticion="habla de los vecinos")
    assert leidas() == 10
    assert {nota["fuente"] for nota in vista["material"]["notas"]} == {"informe", "acta", "otro"}


# El auditor: si la prueba dice eso, y si falta alguna


def test_el_auditor_avisa_de_lo_que_la_fuente_no_dice(historia, monkeypatch):
    escrito = (
        "El trasvase arruinaría a la ciudad[[cita acta-1]]. Los vecinos llevan años protestando en la plaza cada "
        "domingo. Yo empezaría por los barrios viejos, la verdad[[propio]]."
    )
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *a: 0.1)
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *a: 0.9)
    hallados = list(auditor_de_fuentes.auditar(escrito, historia))
    assert [(h["tipo"], h["cita"]) for h in hallados] == [
        ("no lo apoya", "El trasvase arruinaría a la ciudad"),
        ("sin fuente", "Los vecinos llevan años protestando en la plaza cada domingo."),
    ]
    assert all(h["cita"] in anotaciones.limpiar(escrito) for h in hallados)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *a: 0.9)
    assert list(auditor_de_fuentes.auditar(escrito, historia)) == []
    sin_citas = escrito.replace("[[cita acta-1]]", "")
    motivos = {h["motivo"] for h in auditor_de_fuentes.auditar(sin_citas, historia)}
    assert len(motivos) == 1 and "Esto sale de tu nota «" in motivos.pop()
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *a: 0.2)
    assert list(auditor_de_fuentes.auditar(sin_citas, historia)) == []


def test_una_cita_responde_de_lo_que_tiene_delante(historia, monkeypatch):
    """«Es caro, pero el trasvase no reduce las pérdidas [2]»: la prueba solo tiene que decir lo segundo."""
    preguntado = []

    def lo_apoya(trozo, pruebas, _modelo):
        preguntado.append(trozo)
        return 0.9 if trozo == "el trasvase no reduce las pérdidas de la red" else 0.1

    monkeypatch.setattr(segunda_opinion, "lo_apoya", lo_apoya)
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *a: 0.1)
    escrito = "La obra parece cara, pero el trasvase no reduce las pérdidas de la red[[cita acta-2]]."
    assert auditor_de_fuentes.auditar(escrito, historia) == [] and len(preguntado) == 2
    dos = "La red pierde mucha agua cada año[[cita informe-1]] y el trasvase no reduce las pérdidas de la red[[cita acta-2]]."
    (hallazgo,) = auditor_de_fuentes.auditar(dos, historia)
    assert hallazgo["cita"] == "La red pierde mucha agua cada año"


def test_dice_que_prueba_habria_que_citar(historia, monkeypatch):
    dice = {historia.notas["acta-2"].texto: "el trasvase no reduce las pérdidas"}
    monkeypatch.setattr(
        segunda_opinion, "lo_apoya", lambda trozo, de, _: 0.9 if dice.get(de[0], "\n") in trozo else 0.1
    )
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda trozo, _: 0.9 if "vecinos" in trozo else 0.1)

    def en_su_lugar(escrito):
        (hallazgo,) = [uno for uno in auditor_de_fuentes.auditar(escrito, historia) if uno["tipo"] == "no lo apoya"]
        return hallazgo.get("en_su_lugar", "no se sabe")

    assert en_su_lugar("Según el técnico, el trasvase no reduce las pérdidas[[cita acta-1]].") == ["acta-2"]
    assert en_su_lugar("Parece razonable empezar por lo más viejo de todo[[cita acta-1]].") == []
    assert en_su_lugar("Los vecinos llevan años protestando en la plaza[[cita acta-1]].") == "no se sabe"
    assert en_su_lugar("Parece razonable gastar 40 millones en los barrios[[cita acta-1]].") == "no se sabe"
    assert en_su_lugar("El acta admite que «es mejor empezar por lo viejo»[[cita acta-1]].") == "no se sabe"


def test_lo_que_se_pone_en_boca_de_alguien_no_se_arregla_quitando_la_cita(historia, monkeypatch):
    """«El técnico municipal afirma que el trasvase es imprescindible» no lo había dicho: se quitó la cita, y ahí seguía, ya sin aviso."""
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda *_: 0.1)
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda *_: 0.1)
    dicha = historia.notas["acta-1"]._replace(quien="el técnico municipal, don Andrés Quiroga")
    monkeypatch.setitem(historia.notas, "acta-1", dicha)
    for quien, se_quita in (("El técnico municipal", False), ("Quiroga, don Andrés,", False), ("Mucha gente", True)):
        escrito = f"{quien} cree que la obra es imprescindible[[cita acta-1]]."
        (hallazgo,) = auditor_de_fuentes.auditar(escrito, historia)
        assert ("en_su_lugar" in hallazgo) == se_quita


def test_lo_que_alguien_pide_lo_dice_alguien():
    """«Pide que se dé prioridad a esos barrios», de los vecinos, salía como «la recomendación técnica»."""
    dichos = ("Pide que se dé prioridad a los barrios.", "Propone que se publique.", "Exigieron que se arregle.")
    assert all(map(notas.solo_lo_dice_alguien, dichos))
    assert not notas.solo_lo_dice_alguien("El servicio recomienda renovar 25 kilómetros.")


def test_la_cita_se_cambia_o_se_quita(historia):
    escrito = "No reduce las pérdidas [1]. Cuesta mucho [1], y eso no cambia [2]."
    cambia = lambda detras_de, *nombres: marcas.con_otras_pruebas(historia, "2", escrito, detras_de, nombres)
    assert cambia("No reduce las pérdidas", "acta-2").startswith("No reduce las pérdidas [2]. Cuesta mucho [1], y")
    assert cambia("Cuesta mucho, y eso no cambia") == "No reduce las pérdidas [1]. Cuesta mucho [1], y eso no cambia."
    assert cambia("Cuesta mucho", "informe-1") == escrito.replace("mucho [1]", "mucho[[cita informe-1]]")
    assert cambia("Esto no está", "acta-1") == escrito
    sin_cita = "La red pierde agua. Y nadie la arregla."
    puesta = marcas.con_otras_pruebas(historia, "2", sin_cita, "La red pierde agua.", ["acta-2"])
    assert puesta == "La red pierde agua [2]. Y nadie la arregla."


def test_las_citas_se_ponen_bien_sin_volver_a_escribir(banco):
    f = ensayista(banco)
    banco.pide("empezar", idea=TEMA, escenas=2)
    banco.aprobar(banco.aprobar(banco.pide("aprobar")))
    escritor = Escritor(Arnes(banco.carpeta), "agua", Modelo(), decir=lambda dicho: None, genero=generos.ENSAYO)
    borrador, pedidas = escritor._borrador("2", escritor.prosas()["2"]), len(f.recibidos)
    mal = {"tipo": "no lo apoya", "motivo": "m", "cita": "Costaría 95 millones de euros", "en_su_lugar": []}
    banco.monkeypatch.setattr(escritor, "_que_puede_arreglar", lambda *a, **k: ["lo que quede"])
    assert escritor._poner_bien_las_citas(borrador, [mal]) == [mal]  # sin ella, el dato se queda sin respaldo
    assert "euros[[cita acta-1]]" in escritor.prosas()["2"]
    traer = "Según el técnico, traer agua nueva no cierra ningún agujero: el trasvase no reduce las pérdidas"
    otra = {**mal, "cita": traer, "en_su_lugar": ["acta-1", "acta-2"]}
    assert escritor._poner_bien_las_citas(borrador, [otra]) == ["lo que quede"]
    assert "pérdidas[[cita acta-1 acta-2]]" in escritor.prosas()["2"] and len(f.recibidos) == pedidas
    assert escritor._poner_bien_las_citas(borrador, None) is None


# Un informe no defiende nada


def test_la_conclusion_acaba_del_mismo_lado(historia, tmp_path, monkeypatch):
    preguntado = []
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(critico, "criticar", lambda *a: [])
    monkeypatch.setattr(auditor_de_fuentes, "auditar", lambda *a: [])
    monkeypatch.setattr(
        segunda_opinion,
        "del_mismo_lado",
        lambda frase, tesis, _modelo: preguntado.append(tesis) or (0.1 if "igual de válidas" in frase else 0.9),
    )
    cede = "Al final, las dos opciones son igual de válidas para todos."
    primera, *_, ultima = historia.escenas
    cuaderno = Cuaderno(
        tmp_path, "x", historia, {primera: cede, ultima: f"Arreglar la red es lo primero de todo. {cede}"}
    )
    assert cuaderno.revisar(primera, Nucleo(historia), {}) == [] and not preguntado  # solo se mira la última
    assert cuaderno.revisar(ultima, Nucleo(historia), {}) == [] and set(preguntado) == {historia.tesis}
    [hallazgo] = [uno for uno in cuaderno.abiertos(ultima)[0] if uno["tipo"] == "cambia de lado"]
    assert hallazgo["cita"] == cede and historia.tesis in hallazgo["motivo"]


def test_un_informe_se_escribe_igual_y_sin_tesis(banco):
    (banco.carpeta / "agua.ghost").write_text(GHOST.replace("genero ensayo", "genero informe"), encoding="utf-8")
    sin_tesis = {clave: valor for clave, valor in PLAN.items() if clave != "tesis"}
    f = ensayista(banco, sin_tesis)
    vista = banco.pide("empezar", idea=TEMA, escenas=2)
    assert vista["plan"]["problemas"] == [] and vista["plan"]["dudas"] == []
    del_plan = next(uno for uno in f.recibidos if uno["formato"] and "secciones" in uno["formato"]["properties"])
    assert "tesis" not in del_plan["formato"]["properties"] and "analista" in del_plan["mensajes"][0]["content"]
    vista = banco.aprobar(banco.aprobar(banco.pide("aprobar")))
    assert como(vista) == ["escrita", "escrita"] and "tesis" not in texto(banco, "ghost")
    informe = banco.taller.historias.ver("agua.ghost")
    assert not [aviso for aviso in informe["avisos"] if "tesis" in aviso["motivo"]]


def test_un_informe_no_admite_tesis():
    with pytest.raises(ErrorGhost, match="«tesis» no se usa en este género"):
        lectura.leer(GHOST.replace("genero ensayo", "genero informe") + 'tesis "Hay que arreglar las fugas"\n')

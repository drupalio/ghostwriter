"""El evaluador: qué entiende de una idea, qué señala, cómo decide y qué hace cuando los motores no coinciden."""

from __future__ import annotations

import re

import pytest

from ghostwriter.almacen import sesiones
from ghostwriter.almacen.base import Almacen
from ghostwriter.contratos import contratos
from ghostwriter.evaluador import caso, contraste, informe, predictivo, suposiciones, veredicto
from ghostwriter.evaluador.evaluador import ETAPAS, Evaluador
from ghostwriter.formal import lean
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.markov.director import Director
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.revision import segunda_opinion

HISTORIA = """historia "La vuelta"
personaje María nace 1980
personaje Luis nace 1978
personaje Eva
lugar Pueblo
lugar "Casa de Luis" en Pueblo
lugar Madrid
viaje Pueblo Madrid 5h
relacion Luis "hermano de" María
psique María deseo "que la perdonen"
secreto carta "Luis escondió la carta de su madre"
hilo perdon "¿Perdonará Luis a María?"
escena 1 "La marcha"
  cuando 2024-03-01 10:00
  en "Casa de Luis"
  presentes María, Luis
  abre perdon
escena 2 "La ciudad"
  cuando 2024-03-10 10:00
  en Madrid
  presentes María, Eva
"""
MUERTE = """escena 3 "El entierro"
  cuando 2024-03-12 10:00
  en Pueblo
  presentes María
  muere Luis
"""
IDEA = "En el siguiente capítulo, María regresa a la casa de su hermano."
PROSAS = {"1": "María cerró la puerta y no miró atrás.", "2": "Eva le preguntó por el pueblo."}
con_lean = pytest.mark.skipif(not lean.programa(), reason="el validador de Lean no está compilado")


@pytest.fixture
def almacen(tmp_path):
    return Almacen(tmp_path)


def preparar(almacen, texto=HISTORIA, formal=lean.validar, prediccion=None, modelo=None, **propuesta):
    nucleo = Nucleo(lectura.leer(texto))
    motores = caso.Motores(formal, prediccion or Director(almacen).pedir, modelo)
    return caso.preparar("vuelta.ghost", propuesta, texto, nucleo, PROSAS, motores)


def evaluar(almacen, idea=IDEA, **mas):
    dicho = Evaluador(almacen).evaluar(preparar(almacen, text=idea, **mas))
    return contratos.comprobar("evaluacion", dicho)


def de(evaluacion, categoria, naturaleza=None):
    return [
        uno
        for uno in evaluacion["findings"]
        if uno["category"] == categoria and (naturaleza is None or uno["nature"] == naturaleza)
    ]


# Qué entiende


def test_entiende_quien_es_su_hermano_y_a_donde_vuelve(almacen):
    dicho = evaluar(almacen)
    assert dicho["proposal"]["understood"] == [
        "«su hermano» es Luis",
        "pasa en Casa de Luis",
        "va detrás de la escena 2 («La ciudad»)",
    ]
    assert dicho["proposal"]["facts"] == ['en "Casa de Luis" #?', "presentes María #?"]
    assert dicho["proposal"]["certainty"] == "INFERRED"
    parentesco, *estancias = dicho["proposal"]["earlier"]
    assert parentesco["text"] == 'relacion Luis "hermano de" María' and parentesco["certainty"] == "CONFIRMED"
    assert {uno["scene"] for uno in estancias if uno["about"] == "María"} == {"1", "2"}
    assert dicho["status"] == "ACCEPTED_WITH_WARNINGS" and dicho["verdict"] == "ALIVE"


@pytest.mark.parametrize(
    "cambia, por, falta",
    [
        ('relacion Luis "hermano de" María\n', "", "falta la relación de María"),
        (
            'relacion Luis "hermano de" María\n',
            'relacion Luis "hermano de" María\nrelacion Eva "hermana de" María\n',
            "más de uno",
        ),
        ('"Casa de Luis"', '"Casa vieja"', "no hay ningún lugar que sea de Luis"),
    ],
)
def test_si_no_se_sabe_a_que_se_refiere_faltan_datos(almacen, cambia, por, falta):
    dicho = evaluar(almacen, texto=HISTORIA.replace(cambia, por))
    assert dicho["status"] == dicho["verdict"] == "INSUFFICIENT_DATA"
    assert falta in dicho["reasons"][0]
    assert de(dicho, "information")[0]["certainty"] == "UNRESOLVED"


def test_un_parentesco_sin_confirmar_se_avisa(almacen):
    texto = HISTORIA.replace('"hermano de" María', '"hermano de" María #?')
    (aviso,) = de(evaluar(almacen, texto=texto), "information")
    assert "no has confirmado" in aviso["description"] and aviso["certainty"] == "INFERRED"


def test_volver_a_donde_no_consta_que_estuviera(almacen):
    (aviso,) = de(evaluar(almacen, "Eva vuelve a la Casa de Luis"), "continuity")
    assert "Eva ya ha estado en Casa de Luis" in aviso["description"]
    assert not de(evaluar(almacen, "María vuelve a la Casa de Luis"), "continuity")


def test_una_idea_en_la_que_no_se_reconoce_nada(almacen):
    assert evaluar(almacen, "Algo pasa")["status"] == "INSUFFICIENT_DATA"


def test_quien_confiesa_es_el_ultimo_que_se_nombra(almacen):
    dicho = evaluar(almacen, "María llega y Luis le confiesa lo de la carta")
    assert "revela Luis carta a María #?" in dicho["proposal"]["facts"]


# Cómo decide


def test_lo_que_no_cabe_en_ningun_sitio_se_rechaza(almacen):
    dicho = evaluar(almacen, "Luis muere", texto=HISTORIA + MUERTE, facts=["muere Luis"])
    assert (dicho["status"], dicho["verdict"]) == ("REJECTED", "DEAD")
    assert "ningún otro punto" in dicho["reasons"][0]


def test_si_los_hechos_solo_se_han_leido_no_se_rechaza(almacen):
    dicho = evaluar(almacen, "Luis muere", texto=HISTORIA + MUERTE)
    assert dicho["status"] == "REQUIRES_REVISION" and "si la he leído bien" in dicho["reasons"][0]


def test_detras_de_una_fecha_sin_ano_sigue_siendo_despues_de_lo_anterior(almacen):
    """«03-14» no dice de qué año es: sin la escena de antes, la nueva podría pasar cuando Luis aún vivía."""
    sin_ano = 'escena 4 "La lluvia"\n  cuando 03-14\n  en Madrid\n  presentes Eva\n'
    dicho = evaluar(almacen, "Luis habla con Eva", texto=HISTORIA + MUERTE + sin_ano, scene="4")
    assert any("ya ha muerto" in uno["description"] for uno in de(dicho, "contradiction"))


def test_si_cabe_en_otro_sitio_se_dice_cual(almacen):
    dicho = evaluar(almacen, "Luis llama", texto=HISTORIA + MUERTE, facts=["presentes Luis"])
    assert dicho["status"] == "REQUIRES_REVISION"
    sitios = [uno for uno in dicho["alternatives"] if uno["origin"] == "nucleus"]
    assert "detrás de la escena 2" in sitios[0]["text"]


def test_matar_a_quien_sale_despues(almacen):
    """La escena nueva va entre dos: lo que pasa en ella ya ha pasado en la siguiente."""
    dicho = evaluar(almacen, "Muere María", facts=["muere María"], scene="1")
    choque = de(dicho, "contradiction")[0]
    assert "María está en la escena 2" in choque["description"]
    assert choque["certainty"] == "INFERRED"  # que la 2 pase después se supone


def test_las_pruebas_llevan_la_linea_de_la_novela(almacen):
    dicho = evaluar(almacen, "Luis muere", texto=MUERTE.join([HISTORIA, ""]), facts=["muere Luis"], scene="1")
    renglones = (HISTORIA + MUERTE).split("\n")
    pruebas = [p for uno in dicho["findings"] for p in uno["evidence"] if p["kind"] == "fact" and p["line"]]
    assert pruebas and all(renglones[p["line"] - 1].strip().startswith(p["text"]) for p in pruebas)


HALLAZGOS = {
    "contradicción": ("contradiction", "demonstrable", "blocking"),
    "dato": ("information", "demonstrable", "major"),
    "plan": ("purpose", "demonstrable", "major"),
    "editorial": ("style", "editorial", "major"),
    "riesgo": ("risk", "creative_risk", "minor"),
    "nota": ("pattern", "creative_risk", "note"),
}


@pytest.mark.parametrize(
    "hay, estado",
    [
        ([], "ACCEPTED"),
        (["nota"], "ACCEPTED"),
        (["riesgo"], "ACCEPTED_WITH_WARNINGS"),
        (["editorial", "riesgo"], "ACCEPTED_WITH_WARNINGS"),
        (["plan"], "REQUIRES_REVISION"),
        (["dato", "editorial"], "INSUFFICIENT_DATA"),
        (["contradicción", "dato", "nota"], "REQUIRES_REVISION"),
    ],
)
def test_la_tabla_del_veredicto(almacen, hay, estado):
    hallazgos = [caso.hallazgo(*HALLAZGOS[cual][:3], "nucleus", cual) for cual in hay]
    antes = {"predictive": {"all": hallazgos}, "analysis": {"resolves": []}}
    assert veredicto.juzgar(preparar(almacen, scene="1", kind="scene"), antes)["status"] == estado


# Los otros dos motores


@con_lean
def test_lo_que_ven_el_nucleo_y_lean_es_un_solo_hallazgo_con_las_dos_pruebas(almacen):
    dicho = evaluar(almacen, "Luis muere", texto=HISTORIA + MUERTE, facts=["muere Luis"])
    choques = [uno for uno in dicho["findings"] if uno["severity"] == "blocking"]
    assert len(choques) == 1 and {p["kind"] for p in choques[0]["evidence"]} == {"fact", "proof"}
    assert dicho["disagreements"] == []


def test_sin_lean_se_dice_y_lo_demas_sigue(almacen, monkeypatch):
    monkeypatch.setattr(lean, "programa", lambda: None)
    dicho = evaluar(almacen, "Luis muere", texto=HISTORIA + MUERTE, facts=["muere Luis"])
    (etapa,) = [uno for uno in dicho["stages"] if uno["name"] == "formal"]
    assert etapa["status"] == "skipped" and etapa["note"]
    assert dicho["status"] == "REJECTED"  # lo ha visto el núcleo


def lean_que_ve(descripcion, hechos):
    def formal(nucleo, contexto=None, antes=None):
        dictamen = lean.validar(nucleo, contexto, antes)
        fuentes = [{"id": f"x{i}", "line": 1, "text": t, "scene": e} for i, (e, t) in enumerate(hechos)]
        falta = {
            "rule": "life.after_death", "kind": "hard", "entity": None, "description": descripcion, "certified": True,
            "certainty": "CONFIRMED", "scenes": [], "sources": fuentes, "introduced": True,
        }  # fmt: skip
        return {**dictamen, "status": "failed", "violations": [falta]}

    return formal


def test_si_solo_lo_ve_uno_se_cuenta_y_no_se_esconde(almacen):
    dicho = evaluar(almacen, facts=["presentes María"], formal=lean_que_ve("No puede ser", [("1", "presentes María")]))
    assert dicho["status"] == "REJECTED" or dicho["status"] == "REQUIRES_REVISION"
    assert any(uno["between"] == ["lean", "nucleus"] for uno in dicho["disagreements"])


def markov_que_dice(*candidatos):
    def prediccion(peticion):
        dicho = {
            "engine": "markov", "operation": peticion["operation"], "context_id": None, "seed": 0, "status": "ok",
            "models_used": ["semantic"], "features": {}, "candidates": [
                {"text": linea, "notation": linea, "probability": p, "status": "unverified"} for linea, p in candidatos
            ],
        }  # fmt: skip
        return dicho

    return prediccion


def test_una_prediccion_favorable_no_tapa_una_contradiccion(almacen):
    markov = markov_que_dice(("muere Luis", 0.9), ("cierra perdon", 0.05))
    dicho = evaluar(almacen, "Luis muere", texto=HISTORIA + MUERTE, facts=["muere Luis"], prediccion=markov)
    assert dicho["status"] == "REJECTED"
    assert any("Manda lo comprobado" in uno["resolution"] for uno in dicho["disagreements"])
    propuestas = [uno["notation"] for uno in dicho["alternatives"] if uno["origin"] == "markov"]
    assert "muere Luis" not in propuestas and "cierra perdon" in propuestas  # solo se propone lo que cabe


def test_que_sea_raro_no_es_un_error(almacen):
    dicho = evaluar(almacen, "Muere Eva", facts=["muere Eva"], prediccion=markov_que_dice(("cierra perdon", 0.9)))
    (raro,) = de(dicho, "pattern")
    assert raro["nature"] == "creative_risk" and raro["severity"] == "note"
    assert dicho["status"] == "ACCEPTED"


# La IA local


@pytest.fixture
def ia(monkeypatch):
    """Un modelo de mentira: qué lee, qué critica, cuánto se cree la segunda vez y a quién ve en la escena o muerto."""

    def poner(leido=None, problemas=(), seguro=0.9, estan=None, mueren=None, pasa=1.0):
        lectura_ = {
            "afirmaciones": [], "lugar": None, "mueren": [], "saberes": [], "dudas": [], **(leido or {})
        }  # fmt: skip
        monkeypatch.setattr(
            ollama,
            "pedir",
            lambda instrucciones, *a: {"problemas": list(problemas)} if "editor" in instrucciones else lectura_,
        )
        monkeypatch.setattr(segunda_opinion, "es_un_problema", lambda *a: seguro)
        monkeypatch.setattr(segunda_opinion, "esta_en_la_escena", lambda _, quien, m: (estan or {}).get(quien, 0))
        monkeypatch.setattr(segunda_opinion, "pasa_en", lambda *a: pasa)
        monkeypatch.setattr(segunda_opinion, "muere_en_la_escena", lambda _, quien, m: (mueren or {}).get(quien, 0))

    return poner


def problema(tipo, cita, por_que="No se entiende."):
    return {"tipo": tipo, "cita": cita, "por_que": por_que, "arreglo": "¿Por qué ahora?"}


def test_lo_que_lee_la_ia_lleva_su_cita_o_se_descarta(almacen, ia):
    ia({"afirmaciones": [{"cita": "María regresa", "dice": "María vuelve."}, {"cita": "llueve", "dice": "Llueve."}]})
    antes = Evaluador(almacen)
    dicho = antes.evaluar(preparar(almacen, text=IDEA, modelo="m"))
    leido = antes.abrir(dicho["session"])["etapas"]["decomposition"]
    assert [uno["quote"] for uno in leido["claims"]] == ["María regresa"]
    assert any("Llueve" in uno for uno in leido["discarded"])
    assert "presentes María #?" in leido["lines"]  # las reglas completan lo que ella no dice


def test_si_la_frase_dice_quien_habla_manda_la_frase(almacen, ia):
    """El modelo pone a hablar a quien sale en el secreto y se deja al que empieza la frase."""
    ia(
        {
            "saberes": [
                {"personaje": "Luis", "accion": "revela", "secreto": "carta", "oyentes": ["María"]},
                {"personaje": "María", "accion": "descubre", "secreto": "carta", "oyentes": []},
            ],
        },
        estan={"María": 0.9},
    )
    dicho = evaluar(almacen, "Eva llega y le confiesa a María que Luis escondió la carta", modelo="m")
    assert dicho["proposal"]["facts"] == ["presentes Eva, María #?", "revela Eva carta a María #?"]


def test_a_quien_le_confiesan_no_lo_descubre(almacen, ia):
    descubre = lambda quien: {"personaje": quien, "accion": "descubre", "secreto": "carta", "oyentes": []}
    ia({"saberes": [descubre("María"), descubre("Eva")]}, estan={"María": 0.9})
    dicho = evaluar(almacen, "Eva le confiesa a María que Luis la escondió", modelo="m")
    assert dicho["proposal"]["facts"] == ["presentes Eva, María #?", "revela Eva carta a María #?"]


def test_quien_solo_se_nombra_no_esta_y_si_no_queda_claro_se_pregunta(almacen, ia):
    ia({"mueren": ["Luis"]}, estan={"Luis": 0.1, "Eva": 0.6}, mueren={"Luis": 0.2})
    dicho = evaluar(almacen, "María recibe una llamada de Luis y Eva teme que se muera", modelo="m")
    assert dicho["proposal"]["facts"] == ["presentes María, Eva #?"]
    dudas = [uno["description"] for uno in de(dicho, "information")]
    assert "¿Está Eva en la escena?" in dudas and "¿Está Luis en la escena?" not in dudas


@pytest.mark.parametrize(
    "idea, pasa",
    [
        ("Luis habla de la gente de Madrid", False),
        ("María vuelve a Madrid", True),
        ("María sube a las afueras de Madrid", True),
    ],
)
def test_un_lugar_que_solo_da_nombre_no_es_donde_pasa(almacen, ia, idea, pasa):
    ia({"lugar": "Madrid"})
    assert ("en Madrid #?" in evaluar(almacen, idea, modelo="m")["proposal"]["facts"]) is pasa


@pytest.mark.parametrize(
    "idea, queda",
    [
        ("Eva teme que Luis muera en Madrid.", "Eva teme."),
        ("Luis le jura a Eva que María no murió, pero Eva no lo cree.", "Luis le jura a Eva, pero Eva no lo cree."),
        ("En vez de ir a Madrid, Luis se queda.", ", Luis se queda."),
        ("Luis quema la carta antes de que Eva la vea.", "Luis quema la carta."),
        ("¿Y si Luis muere en Madrid?", "Luis muere en Madrid?"),
        ("Si Luis muriera, Eva volvería a Madrid. María llora.", "María llora."),
        ("Clara entra en la librería y pregunta por Eva.", "Clara entra en la librería y pregunta."),
        ("Mira si está Clara en la librería.", "Mira si está Clara en la librería."),
    ],
)
def test_lo_que_se_teme_se_promete_o_se_supone_no_pasa(idea, queda):
    assert re.sub(r" +(?=[,.])", "", " ".join(suposiciones.lo_que_pasa(idea).split())) == queda


@pytest.mark.parametrize("con_ia", [True, False])
def test_de_una_suposicion_no_se_saca_ningun_hecho(almacen, ia, con_ia):
    ia({"lugar": "Madrid", "mueren": ["Luis"]}, estan={"Eva": 0.9, "Luis": 0.9}, mueren={"Luis": 0.9})
    dicho = evaluar(almacen, "Si Luis muriera, Eva volvería a Madrid", modelo="m" if con_ia else None)
    assert dicho["proposal"]["facts"] == []
    assert dicho["status"] == "INSUFFICIENT_DATA" and "es una suposición" in dicho["reasons"][0]
    dicho = evaluar(almacen, "Si Luis muriera, Eva volvería a Madrid. María llora", modelo="m" if con_ia else None)
    assert dicho["proposal"]["facts"] == ["presentes María #?"] and dicho["status"] != "INSUFFICIENT_DATA"
    dicho = evaluar(almacen, "Si Luis muriera, Eva volvería a Madrid", facts=["muere Luis"])  # ya ha dicho qué pasa
    assert dicho["status"] != "INSUFFICIENT_DATA"


def test_lo_que_solo_se_teme_no_llega_a_los_hechos(almacen, ia):
    ia({"lugar": "Madrid", "mueren": ["Luis"]}, estan={"Luis": 0.9}, mueren={"Luis": 0.9})
    dicho = evaluar(almacen, "Eva teme que Luis muera en Madrid", modelo="m")
    assert dicho["proposal"]["facts"] == ["presentes Eva #?"]


def test_si_no_queda_claro_donde_pasa_se_pregunta(almacen, ia):
    ia({"lugar": "Madrid"}, pasa=0.4)
    dicho = evaluar(almacen, "Eva y Luis cruzan Madrid", modelo="m")
    assert "en Madrid #?" not in dicho["proposal"]["facts"]
    assert "¿Pasa en Madrid?" in [uno["description"] for uno in de(dicho, "information")]
    ia({"lugar": "Madrid"}, pasa=0.1)  # pero quien llama desde un sitio está en él
    assert "en Madrid #?" in evaluar(almacen, "Eva llama a Luis desde Madrid", modelo="m")["proposal"]["facts"]
    assert "en Madrid #?" in evaluar(almacen, "Eva vuelve a Madrid", modelo="m")["proposal"]["facts"]


def test_lo_que_se_cuenta_por_carta_aun_no_se_sabe(almacen, ia):
    saber = {"personaje": "Eva", "accion": "revela", "secreto": "carta", "oyentes": ["Luis"]}
    ia({"saberes": [saber]}, estan={"Luis": 0.9})
    dicho = evaluar(almacen, "Eva escribe a Luis y le cuenta lo de la carta", modelo="m")
    assert not [linea for linea in dicho["proposal"]["facts"] if linea.startswith("revela")]


def test_la_ia_no_mete_a_quien_la_idea_no_nombra(almacen, ia):
    saberes = [
        {"personaje": "Luis", "accion": "descubre", "secreto": "carta", "oyentes": []},
        {"personaje": "María", "accion": "revela", "secreto": "carta", "oyentes": ["Eva", "Luis"]},
    ]
    leido = {"lugar": "Madrid", "mueren": ["Luis"], "saberes": saberes}
    ia(leido, estan={"Eva": 0.9, "Luis": 0.9}, mueren={"Luis": 0.9})
    dicho = evaluar(almacen, "María le habla a Eva de la carta delante de todos", modelo="m")
    assert dicho["proposal"]["facts"] == ["presentes María, Eva #?", "revela María carta a Eva #?"]


def test_si_puede_contestar_a_un_hilo_se_pregunta(almacen):
    (suyo,) = de(evaluar(almacen, "Luis perdona a María"), "purpose")
    assert "¿Perdonará Luis a María?" in suyo["description"] and "cierra perdon" in suyo["recommendation"]
    (otro,) = de(evaluar(almacen, "Luis habla con Eva"), "purpose")
    assert "No veo qué cambia" in otro["description"]


def test_un_aviso_que_dan_el_nucleo_y_lean_sale_una_vez(almacen):
    dicho = evaluar(almacen, "Luis habla con Eva", texto=HISTORIA.replace("escena 1", "narra María\nescena 1", 1))
    assert len([uno for uno in dicho["findings"] if "no está en ella" in uno["description"]]) == 1


def test_una_critica_con_la_cita_inventada_no_sale(almacen, ia):
    ia(problemas=[problema("falta el porqué", "palabras que no están en ningún sitio")])
    assert not de(evaluar(almacen, modelo="m"), "gap", "editorial")


@pytest.mark.parametrize("seguro, sale, comprobado", [(0.9, 1, True), (0.5, 1, False), (0.1, 0, None)])
def test_lo_que_critica_la_ia_se_mira_dos_veces(almacen, ia, seguro, sale, comprobado):
    ia(problemas=[problema("falta el porqué", "María regresa")], seguro=seguro)
    dicho = evaluar(almacen, modelo="m")
    suyos = de(dicho, "gap", "editorial")
    assert len(suyos) == sale and len(dicho["disagreements"]) == 1 - sale
    assert not suyos or suyos[0]["verified"] is comprobado


def test_una_contradiccion_que_solo_ve_la_ia_queda_en_riesgo(almacen, ia):
    ia(problemas=[problema("no encaja", "María regresa", "María juró no volver")])
    dicho = evaluar(almacen, modelo="m")
    assert not de(dicho, "contradiction")
    (riesgo,) = de(dicho, "risk")
    assert riesgo["nature"] == "creative_risk" and riesgo["certainty"] == "UNCERTAIN"
    assert dicho["status"] == "ACCEPTED_WITH_WARNINGS"


def test_las_preguntas_de_la_ia_no_suspenden(almacen, ia):
    ia({"dudas": ["¿Vuelve sola?"]})
    dicho = evaluar(almacen, modelo="m")
    assert "¿Vuelve sola?" in [uno["description"] for uno in de(dicho, "information")]
    assert dicho["status"] != "INSUFFICIENT_DATA"


# Escenas y obra


def test_una_escena_escrita_se_mide_con_su_plan(almacen):
    texto = HISTORIA + "  debe cierra perdon\n"
    dicho = evaluar(almacen, "", texto=texto, scene="2")
    assert dicho["proposal"]["kind"] == "scene" and dicho["status"] == "REQUIRES_REVISION"
    assert any("cierra perdon" in uno["description"] for uno in de(dicho, "purpose"))


def test_la_obra_entera(almacen):
    dicho = evaluar(almacen, "")
    assert dicho["proposal"]["kind"] == "story"
    assert any(uno["scenes"] == ["2"] for uno in de(dicho, "purpose"))


@pytest.mark.parametrize(
    "propuesta, motivo",
    [
        ({"text": "x", "scene": "9"}, "ninguna escena 9"),
        ({"kind": "idea"}, "cuenta la idea"),
        ({"kind": "scene"}, "qué escena"),
    ],
)
def test_lo_que_no_se_puede_evaluar_se_dice(almacen, propuesta, motivo):
    with pytest.raises(ErrorGhost, match=motivo):
        preparar(almacen, **propuesta)


# Sesiones


def test_una_evaluacion_cortada_se_sigue_donde_estaba(almacen, monkeypatch):
    evaluador, llamadas = Evaluador(almacen), []
    monkeypatch.setitem(ETAPAS, "formal", ("", lambda *a: (_ for _ in ()).throw(ollama.SinIA("se ha cerrado"))))
    uno = preparar(almacen, text=IDEA)
    sesion = evaluador.empezar(uno)
    with pytest.raises(ollama.SinIA):
        evaluador.seguir(sesion, uno)
    assert list(evaluador.abrir(sesion)["etapas"]) == ["intake", "decomposition", "analysis", "cross_check"]
    with pytest.raises(ErrorGhost, match="a medias"):
        evaluador.informe(sesion)
    monkeypatch.undo()
    dicho = evaluador.seguir(sesion, uno, llamadas.append)
    assert len(llamadas) == 4 and dicho["status"] == "ACCEPTED_WITH_WARNINGS"
    assert sesiones.lista(almacen, "vuelta.ghost")[0]["estado"] == dicho["status"]


def test_si_la_novela_ha_cambiado_empieza_otra_vez(almacen):
    evaluador, avisos = Evaluador(almacen), []
    sesion = evaluador.empezar(preparar(almacen, text=IDEA))
    evaluador.seguir(sesion, preparar(almacen, text=IDEA))
    evaluador.seguir(sesion, preparar(almacen, text=IDEA), avisos.append)
    assert avisos == []
    evaluador.seguir(sesion, preparar(almacen, HISTORIA + MUERTE, text=IDEA), avisos.append)
    assert len(avisos) == len(ETAPAS)


def test_comparar_dos_versiones_de_una_idea(almacen):
    evaluador, texto = Evaluador(almacen), HISTORIA + MUERTE
    una = evaluador.evaluar(preparar(almacen, texto, text="Llama Luis", facts=["presentes Luis"]))
    otra = evaluador.evaluar(preparar(almacen, texto, text="Llama Eva", facts=["presentes Eva"]))
    cambio = evaluador.comparar(una["session"], otra["session"])
    assert (cambio["from"], cambio["to"]) == ("REQUIRES_REVISION", "ACCEPTED_WITH_WARNINGS")
    assert any("ya ha muerto" in uno for uno in cambio["solved"])


def test_la_ultima_palabra_es_del_escritor(almacen):
    evaluador = Evaluador(almacen)
    dicho = evaluador.evaluar(preparar(almacen, HISTORIA + MUERTE, text="Muere Luis", facts=["muere Luis"]))
    sesiones.decidir(almacen, dicho["session"], "accepted")
    guardado = contratos.comprobar("evaluacion", evaluador.informe(dicho["session"]))
    assert guardado["decision"] == "accepted" and guardado["status"] == "REJECTED"


def test_con_los_mismos_hallazgos_sale_siempre_lo_mismo(almacen):
    una, otra = (evaluar(almacen) for _ in range(2))
    assert {**una, "session": ""} == {**otra, "session": ""}


def test_el_informe_separa_lo_comprobable_del_criterio(almacen):
    texto = informe.como_texto(evaluar(almacen, "Eva vuelve a la Casa de Luis"))
    assert texto.index("Lo que se puede comprobar") < texto.index("Criterio de editor")
    assert contraste.SEGURA > contraste.NEGADA and predictivo.RARO < 1

"""El escritor local: el plan del modelo pasa por el núcleo antes de escribir, las escenas llevan las anotaciones del
plan y lo que el núcleo señala vuelve al modelo. Con un modelo de mentira: no hace falta Ollama.
"""

from __future__ import annotations

import copy
import json
import types
from dataclasses import replace

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.arnes.libro import Libro
from ghostwriter.escritor import encargo, nombres_enteros, retoques, vecinas
from ghostwriter.escritor.corrector import Corrector, Problema
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.modelo import FRASES, Modelo
from ghostwriter.escritor.novela import NOVELISTA, a_su_tiempo, nombres, nombres_propios, repaso
from ghostwriter.escritor.novela.pedido import pedido as pedido_de_novela
from ghostwriter.escritor.novela.textos import ACCION, EJEMPLO, ESCENA, ESCRIBE, PLAN
from ghostwriter.escritor.novela.traduccion import Traduccion
from ghostwriter.escritor.planificador import Idea
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.vocabulario import DE_OBJETO
from ghostwriter.manuscrito import prosa as leida
from ghostwriter.revision import segunda_opinion
from ghostwriter.terminal import principal


class Falso:
    """Hace de Ollama: planes de una cola y prosa según la escena (o de otra cola). Guarda lo que recibe."""

    def __init__(self, planes=(), prosas=None, frases=None):
        self.planes, self.prosas, self.frases, self.recibidos = list(planes), prosas, frases, []

    def __call__(self, mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1, sin_bucles=False):
        if mensajes[0]["content"] == nombres_propios.ESCRIBE:  # cómo se escribe un nombre: no gasta un plan
            return {"message": {"content": "{}"}, "done_reason": "stop"}
        self.recibidos.append({"mensajes": copy.deepcopy(mensajes), "formato": formato, "modelo": modelo})
        if formato is FRASES:
            frases = self.frases.pop(0) if self.frases else []
            return {"message": {"content": json.dumps({"frases": frases}, ensure_ascii=False)}, "done_reason": "stop"}
        if formato is not None:
            return {"message": {"content": json.dumps(self.planes.pop(0), ensure_ascii=False)}, "done_reason": "stop"}
        if self.prosas is not None:
            return {"message": {"content": self.prosas.pop(0) if self.prosas else ""}, "done_reason": "stop"}
        pedido = mensajes[1]["content"]
        if "Marcos" in pedido.split("En la escena están:")[1].split("\n")[0]:
            t = (
                "Marcos abrió la puerta antes de que Elena llamara. Sobre el aparador esperaba un sobre del notario, y "
                "Elena lo cogió sin pedir permiso.\n\n—Vendí la casa en mayo —dijo Marcos.\n\n—¿Y la carta? —preguntó "
                "ella.\n\n—La escribí yo —contestó él, sin mirarla."
            )
        else:
            t = (
                "El tren dejó a Elena en la estación cuando ya anochecía. En el bolso llevaba la carta sin firma que la "
                "había hecho volver después de nueve años, y no sabía quién la había escrito."
            )
        return {"message": {"content": t}, "done_reason": "stop"}


@pytest.fixture
def falso(monkeypatch):
    def poner(*a, **k):
        f = Falso(*a, **k)
        monkeypatch.setattr(ollama, "charlar", f)
        return f

    return poner


def escritor(tmp_path, **kw):
    kw.setdefault("revisar", False)
    return Escritor(Arnes(tmp_path), "carta", Modelo(), decir=lambda t: None, **kw)


def plan(cambio=None):
    p = copy.deepcopy(EJEMPLO)
    if cambio:
        cambio(p)
    return p


def test_traduce_el_plan_al_lenguaje_ghost():
    t = Traduccion(plan(), "Una carta sin firma", "qwen3:8b", 2)
    assert t.errores == []
    h = lectura.leer(t.ghost)
    assert list(h.escenas) == ["1", "2"]
    assert h.lugares["Estación"] == "Pueblo"
    assert h.secretos["venta"] == "Marcos ha vendido la casa"
    debe = [" ".join(p) for p, _ in h.escenas["2"].debe]
    assert debe == [
        "en Casa",
        "presentes Elena Marcos",
        "cierra firma",
        "revela Marcos venta a Elena",
        "coge Elena sobre",
    ]
    assert encargo.bloque(t.ghost, "2")["cuando"] == "2024-11-02 19:00"
    assert encargo.comentarios(t.ghost)["Elena"].startswith("traductora")
    assert encargo.comentarios(t.ghost)["idea"] == "Una carta sin firma"


@pytest.mark.parametrize("pedidas, escenas, vale", [(20, 18, True), (20, 17, False), (6, 5, True), (6, 4, False), (40, 45, True), (4, 7, False)])  # fmt: skip
def test_en_un_libro_largo_unas_escenas_de_menos_dan_igual(pedidas, escenas, vale):
    una = plan()["capitulos"][0]["escenas"][0]
    largo = Traduccion({**plan(), "capitulos": [{"titulo": "I", "escenas": [una] * escenas}]}, "", "m", pedidas)
    assert (f"Se pidieron {pedidas} escenas y el plan tiene {escenas}." in largo.errores) is not vale


def test_el_plan_no_puede_cambiar_lo_que_ha_contado_el_autor(monkeypatch):
    """El alcalde salió padre de una huérfana, y la viuda de 1951, con once años."""
    idea = "En 1974, la farera, que heredó el faro de su padre, busca a la viuda del naufragio de 1951."
    cambiado = plan(lambda p: p["personajes"][0].update(nace=1940))
    t = Traduccion(cambiado, idea, "m", 2)
    h, preguntado = lectura.leer(t.ghost), []
    pasan = {escena["que_pasa"] for escena in cambiado["capitulos"][0]["escenas"]}

    def cabe_en(dicho, suya, modelo):
        assert suya.startswith(idea) and modelo == "uno que sabe"
        assert ("También sale gente que no nombra: Elena es " in suya) is (dicho in pasan)
        return 0.1 if dicho == "Marcos es padre de Elena" else 0.9

    def ya_era_adulto(quien, ano, *_):
        preguntado.append((quien, ano))
        return 0.9 if ano == 1951 else 0.0

    monkeypatch.setattr(ollama, "el_que_sabe", lambda: "uno que sabe")
    monkeypatch.setattr(segunda_opinion, "cabe_en", cabe_en)
    monkeypatch.setattr(segunda_opinion, "ya_era_adulto", ya_era_adulto)
    assert NOVELISTA.dudar(h, t.ghost, Idea(idea), Modelo("m")) == [
        "«Marcos es padre de Elena» contradice la idea de la que sale este plan: respétala",
        "En 1951, Elena tendría 11 años, y en la idea ya era una persona adulta: cambia el año en que nace",
        "En 1951, Marcos tendría -7 años, y en la idea ya era una persona adulta: cambia el año en que nace",
    ]
    assert ("Elena", 1974) not in preguntado  # entonces ya tenía 34: no hay nada que preguntar
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: None)
    assert NOVELISTA.dudar(h, t.ghost, Idea(idea), Modelo("m")) == []


def test_a_quien_no_habia_nacido_no_le_robaron_el_piano(monkeypatch):
    """La idea decía «en la guerra», sin el año, y el plan puso el libro en 2024 y a la madre en 1950."""
    robo = {"clave": "robo", "que": "Le roban el piano a Marcos", "fecha": "1939-05-12"}
    boda = {"clave": "boda", "que": "Se casa la abuela de Elena", "fecha": "1939-06-01"}
    con_guerra = plan(lambda p: p.update(antes_del_libro=[robo, boda, {**robo, "clave": "otro", "fecha": "2001"}]))
    t = Traduccion(con_guerra, "Una idea.", "m", 2)
    monkeypatch.setattr(ollama, "el_que_sabe", lambda: "uno que sabe")
    monkeypatch.setattr(segunda_opinion, "cabe_en", lambda *_: 1.0)
    monkeypatch.setattr(segunda_opinion, "le_pasa", lambda _quien, que, *_: 0.9 if que == robo["que"] else 0.4)
    (una,) = NOVELISTA.dudar(lectura.leer(t.ghost), t.ghost, Idea("Una idea."), Modelo("m"))
    assert una.startswith(
        "En 1939 no había nacido Marcos, que en este plan nace en 1958, y es cuando «Le roban el piano a Marcos»"
    )


class Sabe:
    """Hace del modelo que repasa un plan: qué contradice la idea, quién era ya mayor, qué cuenta un secreto y lo que contesta."""

    def __init__(self, chocan=(), mayores=(), contesta=(), delatan=(), contradicen=()):
        self.chocan, self.mayores, self.contesta, self.delatan = chocan, mayores, list(contesta), delatan
        self.pedido, self.contradicen = [], contradicen

    def delata(self, texto, _secreto):
        return any(delata in texto for delata in self.delatan)

    def cabe_en(self, dicho, idea):
        return dicho not in self.chocan

    def ya_era_adulto(self, quien, ano, idea):
        return (quien, ano) in self.mayores

    def se_contradice(self, escena):
        return escena in self.contradicen

    def misterios(self, _texto):
        return []

    def datos(self, mensajes, *_):
        self.pedido.append(mensajes[1]["content"])
        return self.contesta.pop(0)


def test_lo_que_solo_es_un_detalle_se_arregla_sin_pedir_otro_plan():
    def con_descuidos(p):
        primera, segunda = p["capitulos"][0]["escenas"]
        p["objetos"] = []  # la segunda usa un sobre que nadie ha declarado
        segunda.update(presentes=["Elena"], responde=[])  # y Marcos confiesa sin estar
        p["secretos"].append({"clave": "autor", "que": "Marcos escribió la carta", "lo_saben_al_empezar": ["Marcos"]})
        p["capitulos"][0]["escenas"] = [primera, segunda, {**primera, "titulo": "La vuelta", "hora": "23:00"}]

    descuidado, idea = plan(con_descuidos), Idea("Una carta sin firma", 3)
    antes = Traduccion(copy.deepcopy(descuidado), "", "m")
    assert len(antes.errores) == 2
    modelo = Sabe(contesta=[{"escena": "2"}, {}])
    bueno = NOVELISTA.repasar(NOVELISTA.asentar(descuidado, idea, None), idea, modelo)
    assert Traduccion(bueno, "", "m").errores == []
    primera, segunda, tercera = bueno["capitulos"][0]["escenas"]
    assert [ficha["clave"] for ficha in bueno["objetos"]] == ["sobre"] and segunda["presentes"] == ["Elena", "Marcos"]
    assert [primera["plantea"], segunda["responde"], tercera["plantea"]] == [["firma"], ["firma"], []]
    assert "¿Quién escribió la carta sin firma?" in modelo.pedido[0] and "Marcos escribió la carta" in modelo.pedido[1]
    assert tercera["descubrimientos"] == [{"quien": "Elena", "secreto": "autor"}]  # si no contesta, en la última
    assert bueno["objetos"][0]["esta_en"] == "Casa"


def test_un_lugar_o_un_pariente_mal_puestos_no_tiran_un_plan():
    """Costaba otros seis minutos: «padre de Nieves» no estaba entre los personajes."""

    def con_descuidos(p):
        p["relaciones"].append({"de": "padre de Elena", "es": "padre de", "de_quien": "Elena"})
        p["lugares"] += [{"nombre": "Casa", "dentro_de": ""}, {"nombre": "Molino", "dentro_de": "Valle"}]
        p["capitulos"][0]["escenas"][0]["lugar"] = "Apeadero"

    t = Traduccion(NOVELISTA.asentar(plan(con_descuidos), None, None), "", "m")
    assert t.errores == [] and len(lectura.leer(t.ghost).relaciones) == 1
    assert list(lectura.leer(t.ghost).lugares) == ["Pueblo", "Molino", "Apeadero", "Estación", "Casa"]


def test_lo_que_contradice_la_idea_se_quita_o_se_vuelve_a_contar():
    idea = Idea("Elena, huérfana, busca a Marcos, el patrón del naufragio de 1961", 2, peticiones=("sin muertes",))
    marcos = "Marcos abre antes de que llame. Elena coge el sobre del notario y él confiesa la venta."
    modelo = Sabe(["Marcos es padre de Elena", marcos], [("Marcos", 1961)], [{"que_pasa": "Elena llama a la puerta."}])
    cambiado = NOVELISTA.repasar(plan(), idea, modelo)
    assert cambiado["relaciones"] == [] and [uno["nace"] for uno in cambiado["personajes"]] == [1990, 1931]
    assert cambiado["capitulos"][0]["escenas"][1]["que_pasa"] == "Elena llama a la puerta."
    assert "naufragio de 1961 Y pide, además: sin muertes" in modelo.pedido[0] and marcos in modelo.pedido[0]
    igual = NOVELISTA.repasar(plan(), idea, Sabe([marcos, "Sigue mal."], contesta=[{"que_pasa": "Sigue mal."}]))
    assert igual["capitulos"][0]["escenas"][1]["que_pasa"] == marcos  # tampoco cabe: que lo vea el autor


def test_los_detalles_del_plan_quedan_fijados_en_el_ghost():
    def con_descuidos(p):
        p["no_cambia"] += [p["no_cambia"][0], {"de": "Nadie", "que": "el pelo", "es": "rojo"}]
        p["antes_del_libro"] += [
            p["antes_del_libro"][0],
            {"clave": "riada", "que": "Una riada", "fecha": "hace mucho"},
            {"clave": "nevada", "que": "Una nevada", "fecha": "1951-02-30"},
        ]

    t = Traduccion(plan(con_descuidos), "x", "m")
    assert t.errores == []  # lo que está mal dicho se queda fuera: no vale otro plan
    h = lectura.leer(t.ghost)
    assert [(de, que) for verbo, de, que, *_ in h.datos if verbo == "dato"] == [
        ("Marcos", "la mano izquierda"),
        ("sobre", "la fecha del matasellos"),
    ]
    assert list(h.trasfondos) == ["entierro"]
    assert encargo.bloque(t.ghost, "2")["mientras"].startswith("Marcos vacía el agua")
    estado = {"gastadas": ["«hoja» y «mesa»"], "de_siempre": ["dedos", "cubo", "madera"]}
    pide = pedido_de_novela(h, t.ghost, "2", estado, 600)
    assert "Todo el libro pasa aquí: un pueblo de la sierra de Albacete" in pide  # si no, la carta va a Mendoza
    assert "Palabras que salen en todas las escenas. En esta, ni una: dedos, madera." in pide  # el cubo hace falta
    assert "- 8 de marzo de 2015: Entierran a Julia" in pide
    assert "- Marcos, la mano izquierda: le faltan dos dedos, de la serrería." in pide
    assert "Mientras tanto: Marcos vacía el agua" in pide and "- «hoja» y «mesa»" in pide


def test_quien_escribe_sabe_que_edad_tienen_y_que_lleva_cada_uno():
    """A una jefa de cuarenta y dos años, el encargo la llamaba «edad desconocida»; y el cuaderno que le habían quitado lo sacaba ella."""
    ghost = Traduccion(plan(), "", "m").ghost
    gente = [
        {"personaje": "Elena", "edad": "edad desconocida", "lleva": []},
        {"personaje": "Marcos", "edad": "murió en la escena 1", "lleva": ["sobre"]},
    ]
    estado = {"gente": gente, "objetos": {"sobre": ("persona", "Marcos")}}
    solo_elena = ghost.replace("debe presentes Elena, Marcos", "debe presentes Elena")
    pide = pedido_de_novela(lectura.leer(solo_elena), solo_elena, "2", estado, 600)
    assert "- Elena (34 años" in pide and "- Marcos (murió en la escena 1" in pide
    assert "Esto no está aquí, y no puede salir:\n- sobre: lo lleva Marcos, que no está en la escena" in pide
    estado["objetos"] = {"sobre": ("lugar", "Estación")}
    assert "- sobre: se quedó en Estación" in pedido_de_novela(lectura.leer(ghost), ghost, "2", estado, 600)


def test_una_frase_cambiada_no_pisa_a_las_de_al_lado():
    """Al cambiarlas de una en una, contaba dos veces lo mismo o decía otra vez quién lo hacía."""

    def cambia(prosa, indice, nueva):
        return retoques.sustituir(prosa, vecinas.sin_pisar(prosa, {indice: nueva}))

    de_pie = "Ezequiel se puso de pie con dificultad."
    assert (
        cambia(f"{de_pie} El bastón dio en el suelo.", 1, f"{de_pie[:-1]} y apoyó el bastón.")
        == f"{de_pie} Apoyó el bastón."
    )
    abre = "Mateo caminó hacia la puerta y la abrió de par en par. El frío entró de golpe."
    assert cambia(abre, 1, "Mateo abrió la puerta de par en par y el frío entró.") == abre
    sentado = "—Vale —dijo Mateo.\n\nMateo estaba sentado. Sus nudillos estaban blancos. Miró la puerta."
    assert cambia(sentado, 3, "Mateo se volvió hacia el marco.").endswith("blancos. Se volvió hacia el marco.")
    for otra in ("Mateo y Julia se sentaron.", "Julia se sentó."):  # aquí hay que decir quién
        prosa = f"—Vale —dijo Mateo.\n\n{otra} Miró la puerta."
        assert cambia(prosa, 2, "Mateo miró el marco.").endswith("Mateo miró el marco.")
    assert cambia("Nadie habló. Miraron al suelo.", 1, "Nadie se movió.") == "Nadie habló. Nadie se movió."
    junta = "Llegó tarde. Traía la libreta de turnos. Se sentó."
    assert retoques.sustituir(
        junta, vecinas.sin_pisar(junta, {0: "Llegó tarde, con la libreta de turnos.", 1: ""})
    ) == ("Llegó tarde, con la libreta de turnos. Se sentó.")


def test_una_frase_cambiada_no_repite_la_de_antes_ni_pierde_a_quien_lo_hace():
    def cambia(prosa, nueva):
        return retoques.sustituir(prosa, vecinas.sin_pisar(prosa, {1: nueva}))

    pide = "—Buenos días. Una barra —pidió el hombre."
    assert cambia(pide, "—Buenos días. Una barra —dijo el hombre.") == "—Buenos días. Una barra —dijo el hombre."
    paga = "Remedios le dio el pan. El hombre dejó unas monedas y salió."
    assert cambia(paga, "Dejó unas monedas y salió.") == paga
    assert cambia(paga, "El hombre pagó y salió.").endswith("pan. El hombre pagó y salió.")
    suyo = "El hombre tomó el pan. El hombre dejó unas monedas y salió."
    assert cambia(suyo, "Dejó unas monedas y salió.").endswith("pan. Dejó unas monedas y salió.")  # aquí sobraba


def test_si_una_replica_pasa_a_contarla_el_narrador_va_sin_raya():
    """«—Inés cerró el bolso.»: la escena acababa con Inés diciendo lo que hacía Inés."""
    tren = "Inés guardó el acta. El tren chirrió.\n\n—Usted les dio las casas."
    for nueva in ("Inés cerró el bolso.", "—Inés cerró el bolso."):
        assert retoques.sustituir(tren, {2: nueva}).endswith("chirrió.\n\nInés cerró el bolso.")
    for dicho in ("Eulogio les dio las casas.", "Las casas fueron un pago."):  # Eulogio no está: se habla de él
        assert retoques.sustituir(tren, {2: dicho}).endswith(f"\n\n—{dicho}")


def test_un_nombre_lleva_todas_sus_letras():
    bien = lambda prosa: nombres_enteros.con_todas_sus_letras(prosa, ["Remedios", "Tomás", "Inés", "Julia", "Ana"])
    assert bien("Remedio se dio la vuelta. —Ya —dijo Ines.") == "Remedios se dio la vuelta. —Ya —dijo Inés."
    for igual in (
        "Tomas la carta y te vas.",
        "Remedio no hay.",
        "El remedio era caro.",
        "Julio pasó sin lluvia.",
        "An se fue.",
    ):
        assert bien(igual) == igual


def test_no_se_quita_la_frase_que_dice_de_quien_hablan_las_demas():
    """Sin «Fermín caminaba detrás», quien se detenía era Inés."""

    def quita(prosa, indice):
        return retoques.sustituir(prosa, vecinas.sin_pisar(prosa, {indice: ""}))

    detras = "Al pozo llegaron Inés y Fermín.\n\nFermín caminaba detrás. {} Inés se agachó."
    for sigue in ("Se detuvo en el borde.", "El viento soplaba. No se movió.", "Sus botas crujían."):
        assert quita(detras.format(sigue), 1) == detras.format(sigue)
    for sigue in ("El viento soplaba.", "Inés lo miró. Se detuvo.", "—Aquí —dijo Fermín."):  # aquí no hace falta
        assert "caminaba" not in quita(detras.format(sigue), 1)
    ya_dicho = "Inés vio a Fermín.\n\nFermín dejó la pala. Fermín suspiró. Se sentó."
    assert quita(ya_dicho, 2).endswith("Fermín dejó la pala. Se sentó.")


def test_la_raya_de_una_replica_ni_se_dobla_ni_sobra():
    apoyado = "—Es tarde —dijo Julia. Se apoyó en el marco—. Vendrán."
    assert (
        retoques.sustituir(apoyado, {1: "Se apoyó en la puerta—"})
        == "—Es tarde —dijo Julia. Se apoyó en la puerta—. Vendrán."
    )
    assert (
        retoques.sustituir("—No me busques, Julia. Quiero paz.", {1: "—Yo quiero paz."})
        == "—No me busques, Julia. Yo quiero paz."
    )


def test_quien_estrena_nombre_sin_estar_en_el_plan():
    """En la tercera escena, el que faltaba en la lápida se llamaba Santiago; en la décima, por su plan, Ricardo."""
    prosa = "El último era un hombre llamado Santiago Rivas. El nombre de Gregorio estaba ahí. Se llamaba Ana."
    assert encargo.sin_presentar(prosa, "# Gregorio: el abuelo\n# Ana Ruiz: su hija") == ["Santiago Rivas"]


def test_lo_que_se_le_escapa_al_modelo_no_llega_al_plan(monkeypatch):
    """«…en el muelle de carga.}} <i>(O una opción más corta:)*», en lo que ocurría alrededor de una escena."""
    dichas = ["En el muelle.}} <i>(O una opción más corta:)*", "Un camión descarga en el muelle."]
    semillas = []

    def charlar(_mensajes, _modelo, _tope, **opciones):
        semillas.append(opciones["semilla"])
        return {"message": {"content": json.dumps({"mientras": dichas[len(semillas) - 1]})}}

    monkeypatch.setattr(ollama, "charlar", charlar)
    assert Modelo("m").datos([], {}, 80, 0.8, 7) == {"mientras": dichas[1]}
    assert len(set(semillas)) == 2


def test_la_respuesta_de_una_pregunta_solo_la_sabe_la_escena_que_la_responde():
    """«Queda respondida la intriga», y la escena no decía quién faltaba en la mina: nadie lo había decidido."""
    con_respuesta = plan(lambda p: p["preguntas"][0].update(respuesta="La escribió Marcos."))
    ghost = Traduccion(con_respuesta, "", "m").ghost
    assert "# respuesta a firma: La escribió Marcos." in ghost
    historia = lectura.leer(ghost)
    pide = {escena: pedido_de_novela(historia, ghost, escena, {}, 300) for escena in historia.escenas}
    assert "Lo que se sabe es esto: La escribió Marcos." in pide["2"] and "La escribió Marcos" not in pide["1"]


def test_lo_que_la_escena_necesita_no_se_prohibe():
    """La escena iba de abrir el cuaderno, y el encargo decía que el cuaderno no podía salir."""
    ghost = Traduccion(plan(), "", "m").ghost.replace("sobre", "carpeta").replace("el carpeta", "la carpeta")
    estado = {"objetos": {"carpeta": ("lugar", "Estación")}}
    pide = pedido_de_novela(lectura.leer(ghost), ghost, "2", estado, 600)  # «Elena coge la carpeta del notario»
    hace_falta = (
        "Esto estaba en otra parte, y aquí hace falta. Di, de pasada, cómo ha llegado:\n- carpeta: se quedó en Estación"
    )
    assert hace_falta in pide and "no puede salir" not in pide
    sin_el = ghost.replace("Elena coge la carpeta del notario y él", "Él")
    assert "no puede salir:\n- carpeta" in pedido_de_novela(lectura.leer(sin_el), sin_el, "2", estado, 600)


def test_como_es_una_cosa_se_dice_una_vez():
    """La maleta era «de cuero marrón» en las veinte escenas, y luego se marcaba como repetición."""
    ghost = Traduccion(plan(), "", "m").ghost.replace("sobre", "carpeta").replace("el carpeta", "la carpeta")
    assert "El lector ya sabe cómo son" not in pedido_de_novela(lectura.leer(ghost), ghost, "2", {}, 600)
    ya_salio = ghost.replace("El jefe de estación reconoce", "Lleva también la carpeta. El jefe de estación reconoce")
    pide = pedido_de_novela(lectura.leer(ya_salio), ya_salio, "2", {}, 600)
    assert "El lector ya sabe cómo son estas cosas. Llámalas por su nombre, sin describirlas otra vez: carpeta." in pide


def test_una_fecha_que_ya_esta_en_el_encargo_no_se_repite():
    ghost = Traduccion(plan(), "", "m").ghost
    cifras = ["La carta era de 2024.", "Tardó 40 minutos."]
    pide = pedido_de_novela(lectura.leer(ghost), ghost, "2", {"cifras": cifras}, 600)
    assert "Fechas y cantidades que ya han salido, y que no cambian:\n- Tardó 40 minutos." in pide
    assert "La carta era de 2024." not in pide
    dichas = ["Salió a las 10. Llovía. Volvió a las 10. Eran 3.", "Los 3 callaron."]
    assert leida.con_cifras(dichas) == ["Salió a las 10.", "Eran 3."]


def test_al_reescribir_una_escena_cuenta_todo_el_libro(tmp_path):
    """Solo se miraban las de antes: al escribir otra vez la primera, no había ninguna, y volvían la mesa y la hoja."""
    escenas = "".join(f'escena {n} "e{n}"\n' for n in range(1, 6))
    (tmp_path / "x.ghost").write_text(f'historia "X"\nmanuscrito "x.md"\n{escenas}', encoding="utf-8")
    texto = "\n\n".join(f"**{n}.** Dejó la hoja en la mesa. Fin {n}." for n in range(1, 6))
    (tmp_path / "x.md").write_text(texto, encoding="utf-8")
    libro = Arnes(tmp_path).libro("x")
    escenas = {frozenset(imagen.palabras): list(imagen.escenas) for imagen in libro.gastadas("1").values()}
    assert escenas[frozenset({"hoja", "mesa"})] == ["5", "4", "3", "2"]


def test_de_las_imagenes_gastadas_se_cambian_unas_pocas(monkeypatch):
    prosa = " ".join(f"La hoja {n} temblaba en la mesa." for n in range(1, 9))
    gastadas = [Problema(f"motivo {n}", f"La hoja {n} temblaba en la mesa.", imagen=True) for n in range(1, 9)]
    pedidas = []
    monkeypatch.setattr(
        ollama, "charlar", lambda mensajes, *_, **__: pedidas.append(mensajes[-1]["content"]) or _cortada("{}", "stop")
    )
    corrector = Corrector(Modelo(), 300, NOVELISTA, generos.NOVELA)
    _, como = corrector.arreglar([], prosa, [*gastadas, Problema("otra cosa", "La hoja 8 temblaba en la mesa.")], 1)
    assert como == "Pulida" and pedidas[0].count("Problema: motivo") == 4 and "Problema: otra cosa" in pedidas[0]


def test_nombrar_a_quien_no_esta_no_obliga_a_reescribir(tmp_path, falso):
    """«Irene se acordó de Lucía» era un fallo de la escena entera, y se escribía otra vez para nada."""
    falso([plan()])
    e = escritor(tmp_path)
    e.planificador.planear(Idea("x", 2))
    borrador = e._borrador("1")
    _, problemas = e.poner(borrador, "Elena pensó en Marcos. Marcos la esperaba. Marcos siempre esperaba en casa.")
    assert not [problema for problema in problemas if "Marcos" in problema.motivo and problema.cita is None]
    _, problemas = e.poner(borrador, "El andén estaba vacío, y no venía nadie.")
    assert any("el texto no lo nombra" in problema.motivo for problema in problemas)


def test_quien_no_estaba_en_la_escena_de_antes_no_viene_de_ella():
    """Hugo encontraba una carta en el desván, y en la escena siguiente bajaba del desván con ella Irene, que no había subido."""
    ghost = Traduccion(plan(), "", "m").ghost
    estado = {"anterior": {"escena": "1", "titulo": "La estación", "final": "Elena bajó del tren."}}
    pide = pedido_de_novela(lectura.leer(ghost), ghost, "2", estado, 600)
    assert "(«La estación»), en la que no estaba Marcos, que ni viene de allí ni lo sabe:\nElena bajó" in pide
    assert (
        "Cuándo: 2 de noviembre de 2024, a las 19:00, al caer la tarde. La ropa, la luz y el tiempo, de noviembre."
        in pide
    )
    assert "Aquello fue en Estación, y ya ha terminado. Esta pasa después y en otro sitio, en " in pide


def test_quien_escribe_sabe_cuantos_dias_lleva_el_libro():
    """«Tenía que entregarlo en diez días», decía la primera escena, y también la 17, casi una semana después."""
    ghost = 'historia "x"\npersonaje Ana\nescena 1 "a"\n  # cuando: 1996-11-01 10:00\nescena 2 "b"\n  # cuando: {}\n'
    for cuando, dice in (
        ("1996-11-06 09:00", "Han pasado 5 días"),
        ("1996-11-01 12:00", ""),
        ("al alba", ""),
        ("1999-11-01", ""),
    ):
        suyo = ghost.format(cuando)
        pide = pedido_de_novela(lectura.leer(suyo), suyo, "2", {}, 600)
        assert (dice or "desde la primera escena") in pide if dice else "desde la primera escena" not in pide


def test_los_detalles_no_cuentan_un_secreto_ni_contradicen_la_idea():
    mano = "Marcos la mano izquierda le faltan dos dedos, de la serrería"
    bueno = NOVELISTA.repasar(plan(), Idea("idea", 2), Sabe([mano], delatan=["matasellos"]))
    assert bueno["no_cambia"] == [] and len(bueno["antes_del_libro"]) == 1


def test_cada_escena_empieza_y_acaba_de_una_manera():
    una = plan()["capitulos"][0]["escenas"][0]
    largo = Traduccion({**plan(), "capitulos": [{"titulo": "I", "escenas": [una] * 9}]}, "", "m")
    h = lectura.leer(largo.ghost)
    finales = [pedido_de_novela(h, largo.ghost, escena, {}, 600).splitlines()[-3] for escena in h.escenas]
    assert len(set(finales)) == 9 and all(final.startswith("Empieza la escena ") for final in finales)
    assert "acábala" in finales[0] and "acábala cerrando el libro" in finales[-1]


def test_una_escena_vuelta_a_contar_no_deshace_lo_que_ya_ha_pasado():
    segunda = plan()["capitulos"][0]["escenas"][1]["que_pasa"]

    class Deshace(Sabe):
        def cabe_en(self, dicho, contexto):
            return dicho != segunda if contexto == "idea" else "Elena baja del último tren" not in contexto

    modelo = Deshace(contesta=[{"que_pasa": "Elena no ha venido."}])
    assert NOVELISTA.repasar(plan(), Idea("idea", 2), modelo)["capitulos"][0]["escenas"][1]["que_pasa"] == segunda


def test_una_escena_que_se_contradice_se_vuelve_a_contar():
    segunda = plan()["capitulos"][0]["escenas"][1]["que_pasa"]
    modelo = Sabe(contradicen=[segunda], contesta=[{"que_pasa": "Marcos lo confiesa."}])
    nuevo = NOVELISTA.repasar(plan(), Idea("idea", 2), modelo)
    assert nuevo["capitulos"][0]["escenas"][1]["que_pasa"] == "Marcos lo confiesa."
    modelo = Sabe(contradicen=[segunda, "Igual."], contesta=[{"que_pasa": "Igual."}])  # tampoco sirve
    assert NOVELISTA.repasar(plan(), Idea("idea", 2), modelo)["capitulos"][0]["escenas"][1]["que_pasa"] == segunda


def test_de_un_plan_largo_las_dudas_son_para_el_autor(tmp_path, falso, monkeypatch):
    """Otro plan de veinte escenas son cuatro minutos, y puede traer otras."""
    monkeypatch.setattr(Modelo, "cabe_en", lambda *_: False)
    monkeypatch.setattr(repaso, "_recontar", lambda *_: None)
    una = plan()["capitulos"][0]["escenas"]
    for escenas, veces in ((2, 2), (12, 1)):
        largo = plan()
        largo["capitulos"][0]["escenas"] = [
            {**una[0], "titulo": f"Día {n}", "fecha": f"2024-10-{n:02}", "plantea": []} for n in range(1, escenas - 1)
        ] + una
        (tmp_path / str(escenas)).mkdir()
        f, e = falso([largo] * 3), escritor(tmp_path / str(escenas))
        e.planificador.oficio = replace(NOVELISTA, a_lo_largo=None)
        propuesta = e.planificador.planear(Idea("x", escenas))
        assert propuesta.dudas and not propuesta.problemas and len(f.recibidos) == veces


def test_nombres_de_una_palabra_y_sin_palabras_reservadas():
    assert nombres.identificador("Don Tomás Ruiz", "personaje") == "Tomás"
    assert nombres.identificador("plaza del pueblo", "lugar") == "Plaza_del_pueblo"
    assert nombres.identificador("La Llave Vieja", "objeto") == "la_llave_vieja"
    assert nombres.identificador("muere", "secreto") == "muere_"
    p = plan(lambda p: p["personajes"][0].update(nombre="Elena Ruiz"))
    t = Traduccion(p, "", "m", 2)  # las escenas dicen «Elena» y la ficha «Elena Ruiz»: es la misma
    assert t.errores == []


def test_una_pregunta_se_plantea_una_vez_y_se_responde_una_vez():
    def cambio(p):
        e1, e2 = p["capitulos"][0]["escenas"]
        e3 = copy.deepcopy(e2)
        e3.update(titulo="Después", hora="20:00", revelaciones=[], objetos=[], responde=["firma"])
        e2["plantea"] = ["firma"]
        p["capitulos"][0]["escenas"].append(e3)

    t = Traduccion(plan(cambio), "", "m")
    debe = {
        e: [" ".join(x) for x, _ in lectura.leer(t.ghost).escenas[e].debe if x[0] in ("abre", "avanza", "cierra")]
        for e in ("1", "2", "3")
    }
    assert debe == {"1": ["abre firma"], "2": ["avanza firma", "cierra firma"], "3": []}
    assert any("ya se respondió en la escena 2" in x for x in t.errores)
    t = Traduccion(plan(lambda p: p["capitulos"][0]["escenas"][0].update(responde=["firma"])), "", "m")
    assert any("se plantea y se responde" in x for x in t.errores)


@pytest.mark.parametrize(
    "cambio, texto",
    [
        (lambda p: p["capitulos"][0]["escenas"][0].update(presentes=["Elena", "Luis"]), "«Luis» no está entre"),
        (lambda p: p["capitulos"][0]["escenas"][1].update(fecha="2024-13-40"), "AAAA-MM-DD"),
        (lambda p: p["capitulos"][0]["escenas"][1].update(lugar="Iglesia"), "«Iglesia» no está entre los lugares"),
        (
            lambda p: p["capitulos"][0]["escenas"][0]["revelaciones"].append(
                {"quien": "Marcos", "secreto": "venta", "a": "Elena"}
            ),
            "Marcos revela algo pero no está entre los presentes",
        ),
        (lambda p: p["personajes"][0].update(nace="noventa"), "tiene que ser un año"),
        (lambda p: p["capitulos"][0].update(escenas=[]), "no tiene escenas"),
    ],
)
def test_errores_que_se_ven_sin_el_nucleo(cambio, texto):
    t = Traduccion(plan(cambio), "", "m")
    assert any(texto in x for x in t.errores), t.errores


@pytest.mark.parametrize(
    "cambio, texto",
    [
        (
            lambda p: p["capitulos"][0]["escenas"][1].update(
                revelaciones=[{"quien": "Elena", "secreto": "venta", "a": "Marcos"}]
            ),
            "no consta cómo lo supo",
        ),
        (lambda p: p["capitulos"][0]["escenas"][1].update(responde=[]), "sigue abierto"),
        (lambda p: p["capitulos"][0]["escenas"][1].update(revelaciones=[]), "El lector nunca se entera"),
        (lambda p: p["capitulos"][0]["escenas"][0].update(muertes=["Marcos"]), "ya ha muerto"),
        (
            lambda p: p["personajes"][1].update(nace=1985),
            "Marcos nace en 1985 y Elena en 1990, y Marcos tiene que nacer al menos 10 años antes que Elena",
        ),
        (
            lambda p: p["capitulos"][0]["escenas"][1].update(
                objetos=[{"quien": "Elena", "accion": "usa", "objeto": "sobre", "a": ""}]
            ),
            "primera vez que sale",
        ),
    ],
)
def test_el_nucleo_comprueba_el_plan_entero_antes_de_escribir(tmp_path, cambio, texto):
    t = Traduccion(plan(cambio), "", "m")
    assert t.errores == []
    problemas = escritor(tmp_path).planificador.comprobar(t.ghost)
    assert any(texto in x for x in problemas), problemas


def test_lo_que_falla_vuelve_al_modelo_hasta_que_cuadra(tmp_path, falso):
    malo = plan(
        lambda p: p["capitulos"][0]["escenas"][1].update(
            revelaciones=[{"quien": "Elena", "secreto": "venta", "a": "Marcos"}]
        )
    )
    f = falso([malo, plan()])
    e = escritor(tmp_path)
    assert not e.planificador.planear(Idea("Una carta sin firma", 2)).problemas
    assert len(f.recibidos) == 2 and f.recibidos[0]["formato"] == PLAN
    correccion = f.recibidos[1]["mensajes"]
    assert correccion[2]["role"] == "assistant" and json.loads(correccion[2]["content"]) == malo
    assert "no consta cómo lo supo" in correccion[3]["content"]
    assert "Las horas" not in (tmp_path / "carta.ghost").read_text(encoding="utf-8")
    assert lectura.leer((tmp_path / "carta.ghost").read_text(encoding="utf-8")).titulo == "La última carta"


def test_se_rinde_si_el_plan_no_cuadra(tmp_path, falso):
    nadie_se_lo_ha_dicho = [{"quien": "Elena", "secreto": "venta", "a": "Marcos"}]
    malo = plan(lambda p: p["capitulos"][0]["escenas"][1].update(revelaciones=nadie_se_lo_ha_dicho))
    falso([malo] * 3)
    e = escritor(tmp_path)
    assert e.planificador.planear(Idea("x", 2), intentos=3).problemas
    assert not (tmp_path / "carta.ghost").exists()  # nada a medias


def test_escribe_cada_escena_con_las_anotaciones_del_plan(tmp_path, falso):
    f = falso([plan()])
    e = escritor(tmp_path)
    assert not e.planificador.planear(Idea("Una carta sin firma", 2)).problemas
    e.escribir_todo()
    c = e.arnes.comprobar("carta")
    assert c["compila"] and c["completa"] and c["escritas"] == 2
    md = (tmp_path / "carta.md").read_text(encoding="utf-8")
    assert ":: cuando 2024-11-02 19:00" in md and ":: revela Marcos venta a Elena" in md
    pedido = [r for r in f.recibidos if r["formato"] is None][-1]["mensajes"][1]["content"]
    assert "En la escena están: Elena, Marcos. Nadie más aparece ni habla." in pedido
    assert "Marcos le cuenta a Elena, con sus palabras, esto: «Marcos ha vendido la casa»." in pedido
    assert "Elena coge sobre (un sobre del notario a nombre de Elena)." in pedido
    assert "- Marcos: «Marcos ha vendido la casa»" in pedido  # lo que sabe cada uno, del estado
    assert "Así acaba la escena anterior («La estación»)" in pedido
    assert "Lo que ha pasado hasta ahora" in pedido and "- Elena baja del último tren con la carta" in pedido
    assert e.resumen() == 0


def test_el_plan_de_un_libro_largo_cabe_y_se_espera(tmp_path, falso, monkeypatch):
    """Al cambiarlo se devuelve entero: con el tope de siempre, el de veintitantas escenas se quedaba a medias."""
    topes, charlar = [], falso([plan(), plan()])
    monkeypatch.setattr(ollama, "charlar", lambda m, n, tope, **mas: topes.append(tope) or charlar(m, n, tope, **mas))
    for escenas in (2, 40):
        idea = Idea("Una carta sin firma", escenas, peticiones=("que llueva",))
        escritor(tmp_path).planificador.planear(idea, intentos=1, desde=plan())
    assert topes == [6000, 15000]


def test_de_lo_que_paso_hace_mucho_basta_una_frase():
    escenas = "".join(f'escena {n} "E{n}"\n  # qué pasa: Pasa {n}. Y luego más cosas.\n' for n in range(1, 10))
    ghost = f'genero novela\nhistoria "Larga"\nmanuscrito "l.md"\n{escenas}'
    dicho = pedido_de_novela(lectura.leer(ghost), ghost, "9", {}, 400)
    assert "- Pasa 2.\n- Pasa 3. Y luego más cosas." in dicho and "Pasa 9. Y luego" in dicho.split("Escena 9 de 9")[1]


def test_limpia_lo_que_no_es_prosa():
    sucio = (
        "# Escena 2: La casa\n**2.** Capítulo I\n<think>pienso</think>Marcos abrió[[muere Marcos]] la puerta.\n"
        ":: muere Elena\n\n***\n\n— **Vendí** la casa —dijo.\n---"
    )
    assert retoques.limpiar_prosa(sucio) == "Marcos abrió la puerta.\n\n—Vendí la casa —dijo."


def test_localiza_las_frases_de_cada_cita_y_las_sustituye():
    prosa = (
        "Lina entró. El sonido era suave, casi inaudible. Se quedó en silencio.\n\n—¿Quién es? —dijo, "
        "lentamente. Él calló finalmente."
    )
    assert retoques.en_frases(prosa)[1] == (0, "El sonido era suave, casi inaudible.")
    assert retoques.localizar(prosa, "…l sonido era suave, casi inaudible. Se quedó en sil…") == [1, 2]
    assert retoques.localizar(prosa, "lentamente, finalmente") == [3, 4]
    assert retoques.localizar(prosa, "…dó en silencio. —¿Quién es? —dijo, lentam…", "«dijo» sale mucho") == [3]
    assert retoques.localizar(prosa, "…ina entró. El sonido era suave, casi inaudible. Se q…", "«sonido»…") == [1]
    assert retoques.localizar(prosa, "algo que no está") == []
    nueva = retoques.sustituir(prosa, {1: "El sonido apenas se oía.", 4: ""})
    assert nueva == "Lina entró. El sonido apenas se oía. Se quedó en silencio.\n\n—¿Quién es? —dijo, lentamente."


def test_arregla_frase_a_frase_lo_que_tiene_cita(tmp_path, falso):
    texto = (
        "Elena bajó del tren. El andén estaba vacío y el andén olía a hierro. Llevaba la carta sin firma en el "
        "bolso y se preguntaba quién la había escrito."
    )
    f = falso(
        [
            plan(
                lambda p: (
                    p["capitulos"][0].update(escenas=p["capitulos"][0]["escenas"][:1])
                    or p["capitulos"][0]["escenas"][0].update(responde=[], plantea=[])
                    or p.update(secretos=[], objetos=[], preguntas=[])
                )
            )
        ],
        prosas=[texto],
        frases=[[{"n": 1, "nueva": "El andén estaba vacío y olía a hierro."}, {"n": 0, "nueva": "Esto no se pidió."}]],
    )
    e = escritor(tmp_path)
    assert not e.planificador.planear(Idea("x", 1)).problemas
    borrador = e._borrador("1")
    _, problemas = e.poner(borrador, texto)
    assert any("andén" in p.motivo for p in problemas) and all(p.cita for p in problemas)
    nueva, como = borrador.corrector.arreglar([{"role": "system", "content": ESCRIBE}], texto, problemas, 1)
    assert como == "Pulida"
    assert nueva == texto.replace(
        "El andén estaba vacío y el andén olía a hierro.", "El andén estaba vacío y olía a hierro."
    )  # la frase 0 no estaba marcada
    pedido = f.recibidos[-1]["mensajes"][-1]["content"]
    assert "1. «El andén estaba vacío y el andén olía a hierro.»" in pedido and "Problema:" in pedido
    nueva, como = borrador.corrector.arreglar(
        [{"role": "system", "content": ESCRIBE}],
        texto,
        [Problema("Choca con el resto del libro: x")],
        1,
    )
    assert como == "Reescrita"


def test_lo_que_se_repite_en_la_misma_seccion_se_quita_si_su_cita_esta_en_otra_frase():
    una = "La muestra no abarca ciudades con escasez, donde una nueva captación puede ser imprescindible [2]."
    otra = "No sirve en ciudades con escasez, donde una nueva captación puede ser imprescindible {}."
    assert retoques.repetidas(f"{una} {otra.format('[2]')}") == [otra.format("[2]")]
    assert retoques.sin_repetidas(f"{una} {otra.format('[2]')}", [otra.format("[2]")]) == una
    con_la_suya = f"{una} {otra.format('[3]')}"
    assert retoques.sin_repetidas(con_la_suya, [otra.format("[3]")]) == con_la_suya
    assert retoques.repetidas("Cuesta mucho. Tarda siete años. Cuesta mucho.") == []


def test_frases_copiadas_de_otra_escena():
    antes = {"2": "Rafael se alejó. —Porque ella se fue y porque no quería que nadie la buscara —dijo."}
    prosa = "Lina lo miró. —Porque ella se fue y porque no quería que nadie la buscara —repitió Rafael. Fuera nevaba."
    assert retoques.copiadas(prosa, antes) == [
        ("—Porque ella se fue y porque no quería que nadie la buscara —repitió Rafael.", "2")
    ]
    assert retoques.copiadas("Fuera nevaba sobre el balneario cerrado.", antes) == []


def test_de_dos_frases_seguidas_casi_iguales_se_queda_la_que_dice_mas():
    una = "Mi madre tiene 81 años y ha dejado de salir sola a comprar el pan porque le pasó uno rozando."
    otra = "Mi madre tiene 81 años y ya no sale sola a comprar el pan porque le pasó uno rozando."
    assert retoques.sin_ecos(f"Es un problema. {una} {otra} Da miedo.") == f"Es un problema. {una} Da miedo."
    lejos = f"{una} Da miedo. {otra}"
    assert retoques.sin_ecos(lejos) == lejos  # si vuelve sobre ello más abajo, lo dice `copiadas`
    habla = f"—{una}\n\n—{otra}"
    assert retoques.sin_ecos(habla) == habla
    toma = "Bruno tomó uno de los planos y lo extendió sobre la mesa"  # al cambiar la tercera, puso delante la primera
    assert retoques.sin_ecos(f"{toma}. Miró el sector norte. {toma}; suspiró y dejó caer los hombros.") == (
        f"{toma}. Miró el sector norte. Suspiró y dejó caer los hombros."
    )
    de_antes = f"{una} {una.replace('81', '79').replace('Mi madre', 'Mi padre')}"
    assert retoques.sin_ecos(de_antes) == de_antes


def test_citar_dos_veces_el_mismo_documento_no_es_repetirse():
    acta = "«Acta del pleno municipal de Valdeumbría, 14 de marzo de 2024»"
    antes = {"1": f"El {acta} señala que «el agua que se pierde cada año supera la que traería el trasvase» [1]."}
    assert retoques.copiadas(f"Según el {acta}, no hay dinero para todo.", antes) == []
    otra = "El acta explica que con el presupuesto de este año no se pueden hacer las dos cosas [2]."
    assert retoques.copiadas(otra.replace("[2]", "[4]"), {"1": otra}) == [(otra.replace("[2]", "[4]"), "1")]


def test_una_frase_con_su_cita_tambien_se_encuentra():
    """Si no, por una frase repetida se reescribía la sección entera."""
    prosa = "Hay fugas [1]. El acta explica que no hay dinero para todo [2, 3]. Tarda siete años."
    assert retoques.localizar(prosa, "El acta explica que no hay dinero para todo [2, 3].") == [1]


def test_la_revision_le_llega_al_modelo_sin_anotaciones():
    h = lectura.leer(Traduccion(plan(), "", "m").ghost)
    sin = retoques.para_el_modelo(
        {
            "tipo": "sin anotar",
            "cita": "Fue de tu madre",
            "motivo": "El texto parece contar «revela Marcos venta a Elena» (…) y no está anotado",
        },
        h,
    )
    assert sin["cita"] == "Fue de tu madre" and "revela Marcos venta" not in sin["motivo"]
    assert "Marcos ha vendido la casa" in sin["motivo"] and "devuélvela vacía" in sin["motivo"]
    aud = retoques.para_el_modelo(
        {"tipo": "auditor", "cita": "x", "motivo": "La anotación «coge Elena sobre» (…): el texto no lo cuenta"}, h
    )
    assert aud["cita"] is None and "coge Elena sobre" not in aud["motivo"] and "sobre" in aud["motivo"]


def test_la_reescritura_solo_se_queda_si_mejora(tmp_path, falso, monkeypatch):
    monkeypatch.setattr(retoques, "localizar", lambda prosa, cita, motivo="": [])  # todo, de la escena entera
    buena = (
        "Elena bajó del tren en la estación cuando anochecía. Llevaba en el bolso una carta sin firma y se "
        "preguntaba quién la había escrito."
    )
    peor = "Elena, Elena, Elena. De repente, de repente, de repente un escalofrío le recorrió la espalda. " * 3
    f = falso(
        [
            plan(
                lambda p: (
                    p["capitulos"][0].update(escenas=p["capitulos"][0]["escenas"][:1])
                    or p["capitulos"][0]["escenas"][0].update(responde=[], plantea=[])
                    or p.update(secretos=[], objetos=[], preguntas=[])
                )
            )
        ],
        prosas=[peor, "", "", "", buena],  # da vueltas, y ni otra vez ni otra versión salen: la reescritura, sí
    )
    e = escritor(tmp_path)
    assert not e.planificador.planear(Idea("x", 1)).problemas
    e.escribir_todo()
    assert "Llevaba en el bolso" in (tmp_path / "carta.md").read_text(encoding="utf-8")
    f.prosas = [peor]  # una reescritura peor no sustituye a la buena
    texto = retoques.limpiar_prosa(buena)
    borrador = e._borrador("1")
    _, antes = e.poner(borrador, texto)
    nueva = borrador.corrector.reescribir(
        [{"role": "system", "content": ESCRIBE}, {"role": "user", "content": "x"}],
        texto,
        [Problema("algo")],
        1,
    )
    assert f.recibidos[-1]["mensajes"][-2] == {"role": "assistant", "content": texto}
    assert "Reescribe la escena entera" in f.recibidos[-1]["mensajes"][-1]["content"]
    _, despues = e.poner(borrador, nueva)
    assert len(despues) > len(antes)


def test_la_revision_vuelve_al_modelo_y_se_deshace_si_empeora(tmp_path, falso, monkeypatch):
    falso([plan()])
    e = escritor(tmp_path, revisar=True, rondas=1)
    assert not e.planificador.planear(Idea("x", 2)).problemas
    llamadas = []

    def revisar(proyecto, escena, ia=True, repaso=False):
        llamadas.append(escena)
        texto = e.prosas()[escena]
        if "TERCERA" in texto:
            return {"abiertos": [{"id": "a", "tipo": "crítico", "motivo": "m", "cita": "c"}] * 3, "sin_revisar": []}
        return {
            "abiertos": [{"id": "b", "tipo": "auditor", "motivo": "no cuenta la venta", "cita": "x"}],
            "sin_revisar": [],
        }

    monkeypatch.setattr(e.arnes, "revisar", revisar)
    e.modelo.lo_cuenta = lambda texto, que: True
    e.modelo.prosa = lambda mensajes, palabras, semilla=1: (
        "TERCERA versión, peor. Marcos no dijo nada de la casa y Elena se marchó sin preguntar por la carta."
        if "no cuenta la venta" in mensajes[-1]["content"]
        else "Marcos abrió la puerta. Elena cogió el sobre. —Vendí la casa —dijo Marcos. —La carta es mía."
    )
    e.escribir_todo()
    assert llamadas.count("2") == 3  # revisa, revisa la reescritura, y vuelve a revisar la buena
    assert "TERCERA" not in (tmp_path / "carta.md").read_text(encoding="utf-8")
    assert any("hallazgo(s) abiertos" in p for p in e.problemas)


def test_lo_que_se_adelanta_y_no_se_arregla_se_quita(tmp_path, falso, monkeypatch):
    """Nicanor decía «el dinero se repartió» en la cuarta escena, y tocaba en la doce. Pulirlo no servía: lo decía de otra manera."""
    falso([plan()])
    e = escritor(tmp_path, revisar=True, rondas=1)
    assert not e.planificador.planear(Idea("x", 2)).problemas
    adelanta = "—El dinero se repartió, Elena."
    buena = (
        "Marcos abrió la puerta y Elena cogió el sobre que había en la mesa de la entrada. Afuera llovía sobre las vías desde el "
        f"mediodía.\n\n{adelanta}\n\nElena guardó la carta en el bolso y miró a Marcos, que no se movió del umbral de la cocina."
    )

    def revisar(proyecto, escena, ia=True, repaso=False):
        hay = [{"id": "a", "tipo": "se adelanta", "motivo": "ya cuenta «la venta»", "cita": adelanta}]
        return {"abiertos": hay if adelanta in e.prosas()[escena] else [], "sin_revisar": []}

    monkeypatch.setattr(e.arnes, "revisar", revisar)
    e.modelo.lo_cuenta = lambda texto, que: True
    e.modelo.prosa = lambda mensajes, palabras, semilla=1: buena
    e.modelo.frases = lambda mensajes, semilla=1: []
    e.escribir_todo()
    escrito = (tmp_path / "carta.md").read_text(encoding="utf-8")
    assert "se repartió" not in escrito and "Elena guardó la carta" in escrito


def test_borrar_lo_que_no_gusta_no_es_corregirlo(tmp_path, falso, monkeypatch):
    """Sin explicaciones no queda nada que criticar, y la sección se quedaba en dos frases copiadas."""
    falso([plan()])
    e = escritor(tmp_path, revisar=True, rondas=1)
    assert not e.planificador.planear(Idea("x", 2)).problemas
    entera = "Marcos abrió la puerta. Elena cogió el sobre. —Vendí la casa —dijo Marcos. —La carta es mía."

    def revisar(proyecto, escena, ia=True, repaso=False):
        abierto = {"id": "b", "tipo": "crítico", "motivo": "no se entiende", "cita": "x"}
        return {"abiertos": [abierto] if entera in e.prosas()[escena] else [], "sin_revisar": []}

    monkeypatch.setattr(e.arnes, "revisar", revisar)
    e.modelo.prosa = lambda mensajes, palabras, semilla=1: (
        "Marcos abrió." if "no se entiende" in mensajes[-1]["content"] else entera
    )
    e.escribir_todo()
    assert e.prosas()["2"].count("Elena cogió el sobre") == 1


def test_en_una_historia_lo_que_repite_otra_escena_se_dice_de_otra_manera(tmp_path, falso):
    """Se iba «sacó la hoja arrancada», y la escena seguía con «La puso sobre el plano»."""
    falso([plan()])
    e = escritor(tmp_path)
    e.planificador.planear(Idea("Una carta sin firma", 2))
    repetida = "Elena metió la mano en el bolso y sacó la carta sin firma de su padre."
    e.arnes.escribir("carta", "1", f"Llovía en la estación. {repetida}")
    borrador = e._borrador("2")
    _, problemas = e.poner(borrador, f"Marcos abrió la puerta. {repetida} La puso sobre la mesa.")
    (eco,) = [uno for uno in problemas if "repite casi igual otra de la escena 1" in uno.motivo]
    assert eco.cita == repetida and eco.se_queda and "vacía" not in eco.motivo


def test_un_arreglo_no_se_lleva_lo_que_la_escena_tenia_que_contar(tmp_path, falso, monkeypatch):
    """Nieves encontraba el diario de su padre, y al pulirlo ya no ponía nada."""
    falso([plan()])
    e = escritor(tmp_path)
    e.planificador.planear(Idea("Una carta sin firma", 2))
    contada = "Marcos abrió la puerta y dejó que Elena entrara. —He vendido la casa —dijo Marcos sin mirarla."
    callada = "Marcos abrió la puerta y dejó que Elena entrara. —Hace frío aquí —dijo Marcos sin mirarla."
    monkeypatch.setattr(segunda_opinion, "lo_cuenta", lambda texto, *_: float("vendido la casa" in texto))
    borrador = e._borrador("2")
    borrador.prosa = contada
    assert ":: revela Marcos venta a Elena" in borrador.anotaciones
    assert e._estropea(borrador, callada) and not e._estropea(borrador, contada.replace("sin mirarla", "al fin"))
    borrador.prosa = callada
    assert not e._calla(borrador, callada)  # si no lo contaba antes, no es culpa del arreglo


def test_sigue_donde_lo_dejo(tmp_path, falso):
    f = falso([plan()])
    e = escritor(tmp_path)
    assert not e.planificador.planear(Idea("x", 2)).problemas
    e.escribir_escena("1")
    n = len(f.recibidos)
    e2 = escritor(tmp_path)
    assert e2.tiene_plan()
    e2.escribir_todo()  # solo la 2
    pedidos = [r["mensajes"][1]["content"] for r in f.recibidos[n:] if r["formato"] is None]
    assert pedidos and all("Escena 2 de 2" in p for p in pedidos)
    assert e2.arnes.comprobar("carta")["escritas"] == 2


def test_la_orden_pide_idea_y_no_sale_del_equipo(tmp_path, falso, monkeypatch, capsys):
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    assert principal.main(["escribir", str(tmp_path), "carta", "--sin-revision"]) == 2
    assert "--idea" in capsys.readouterr().err
    falso([plan()])
    assert (
        principal.main(["escribir", str(tmp_path), "carta", "--idea", "Una carta", "--escenas", "2", "--sin-revision"])
        == 0
    )
    salida = capsys.readouterr().out
    assert "Plan aceptado" in salida and "Compila: sí · completa: sí" in salida
    assert principal.main(["escribir", str(tmp_path / "no-existe"), "carta"]) == 2


def test_el_modelo_en_bucle_no_llena_la_escena():
    bucle = "No era suficiente. " + "La riada la destruyó. Solo quedaba el recuerdo. " * 4 + "Clara salió."
    assert retoques.sin_ecos(bucle) == "No era suficiente. La riada la destruyó. Solo quedaba el recuerdo. Clara salió."
    larga = "Clara cerró el libro y lo sostuvo contra su pecho."
    lejos = f"{larga} Uno llegó. Dos se fueron. Tres miraron. Cuatro callaron. Cinco rieron.\n\n{larga}\n\nFin."
    assert retoques.sin_ecos(lejos).count(larga) == 1 and "\n\n\n" not in retoques.sin_ecos(lejos)
    reposa = "Deja reposar la masa una hora en un sitio templado."
    assert (
        retoques.sin_ecos(f"1. Amasa.\n2. {reposa}\n3. {reposa}\n4. Hornea.") == f"1. Amasa.\n2. {reposa}\n3. Hornea."
    )
    pan = f"1. Amasa.\n2. {reposa}\n3. Amasa.\n4. {reposa}"
    assert retoques.sin_ecos(pan) == pan  # en una receta, un paso se puede hacer dos veces


def test_repetirse_hablando_o_de_lejos_no_es_un_eco():
    for prosa in (
        "—No lo sé.\n\n—No lo sé.",
        "Nadie dijo nada. Uno llegó. Dos se fueron. Tres miraron. Cuatro callaron. Cinco rieron. Nadie dijo nada.",
        "No. No. No.",
    ):
        assert retoques.sin_ecos(prosa) == prosa


def test_quitar_una_frase_no_deja_huecos():
    assert retoques.sustituir("Uno. Dos. Tres.\n\nCuatro.\n\nCinco.", {1: "", 3: ""}) == "Uno. Tres.\n\nCinco."
    assert retoques.limpiar_prosa("La casa no resistió. Luis*.\n\nDijo *nunca*.") == (
        "La casa no resistió. Luis.\n\nDijo *nunca*."
    )


def test_al_cambiar_una_frase_de_un_dialogo_no_se_repite_la_replica_ni_se_pierde_la_raya():
    prosa = "—¿Mantenimiento? —Nieves se cruzó de brazos—. El barco llevaba carga."
    repetida = retoques.sustituir(prosa, {1: "—¿Mantenimiento? —Nieves apretó los labios."})
    assert repetida == "—¿Mantenimiento? —Nieves apretó los labios—. El barco llevaba carga."
    prosa = "—No lo sé —dijo Ana—. Pregunta en la fonda."
    assert retoques.sustituir(prosa, {0: "—Ni idea —dijo Ana."}) == "—Ni idea —dijo Ana—. Pregunta en la fonda."
    assert retoques.sustituir(prosa, {0: "—No lo sé."}) == "—No lo sé. Pregunta en la fonda."
    assert retoques.limpiar_prosa("Entró.\n\n— Mire esto —dijo.") == "Entró.\n\n—Mire esto —dijo."


@pytest.mark.parametrize(
    "antes, cambios, queda",
    [
        (  # la réplica de antes, otra vez y con más
            "—Firma el acta —dijo Tomás. Se acercó y le tendió unos papeles—. Si no, no podré irme.",
            {1: "—Firma el acta —dijo Tomás mientras le tendía unas hojas."},
            "—Firma el acta —dijo Tomás mientras le tendía unas hojas—. Si no, no podré irme.",
        ),
        (  # quién habla ya lo dice la frase siguiente
            "—No es papel viejo, Tomás. Es la historia de este lugar —replicó Nieves.",
            {0: "—Es más que papel, Tomás —replicó Nieves."},
            "—Es más que papel, Tomás. Es la historia de este lugar —replicó Nieves.",
        ),
        (  # la raya la cerraba la frase que se va
            "—Pon aquí las facturas —dijo Nieves. Sacó unos papeles—. Quiero que lo vean.",
            {1: ""},
            "—Pon aquí las facturas —dijo Nieves—. Quiero que lo vean.",
        ),
        ("—Me voy —dijo Luis—. Adiós.", {0: ""}, "—Adiós."),
        (  # se va la que abría, y la raya la cerraba otra
            "—Fue aquel octubre —dijo Damián. Miró la tela—. Se perdieron sacos. Nunca supe más.",
            {0: ""},
            "Miró la tela.\n\n—Se perdieron sacos. Nunca supe más.",
        ),
        ("—Fue aquel octubre —dijo Damián. Miró la tela—.", {0: ""}, "Miró la tela."),
        ("—Que la abran —dijo Mateo—. Allá ellos.", {1: ""}, "—Que la abran —dijo Mateo."),
        ("—Fui a la casa —la de siempre—. No había nadie.", {1: ""}, "—Fui a la casa —la de siempre—."),
        (
            "Llovía. El perro —un galgo—, viejo, dormía. Nadie habló.",
            {0: ""},
            "El perro —un galgo—, viejo, dormía. Nadie habló.",
        ),
        ("Leyó: «No me obligues. Haz lo que te dije».", {1: ""}, "Leyó: «No me obligues»."),
        ("Leyó: «No me obligues. Haz lo que te dije».", {1: "Hazlo hoy."}, "Leyó: «No me obligues. Hazlo hoy»."),
    ],
)
def test_una_frase_cambiada_se_cose_a_las_de_al_lado(antes, cambios, queda):
    assert retoques.sustituir(antes, cambios) == queda


def test_al_pulir_no_se_quita_la_primera_frase_ni_se_pone_una_que_ya_esta():
    """«La superficie estaba cubierta de polvo», empezaba una escena: la mesa se había ido con la frase de antes."""
    prosa = "Nieves puso el libro en la mesa. Aquí es donde empieza todo. Tomás asintió. Esta es la prueba."
    frases = [{"n": 0, "nueva": ""}, {"n": 2, "nueva": ""}, {"n": 3, "nueva": "Aquí es donde empieza todo."}]
    modelo = types.SimpleNamespace(frases=lambda mensajes, semilla: frases)
    corrector = Corrector(modelo, 300, NOVELISTA, generos.NOVELA)
    nueva = corrector.pulir([], prosa, [Problema("eco", "x")] * 3, [[0], [2], [3]], 1)
    assert nueva == "Nieves puso el libro en la mesa. Aquí es donde empieza todo. Esta es la prueba."


def test_al_pulir_no_entra_una_frase_con_una_palabra_que_ahi_no_se_dice():
    """«Observó al hombre» pasaba a «observó el lomo del hombre». Si la de antes ya sonaba igual de rara, el cambio vale."""
    prosa = "Julia observó al hombre. Llovía mucho. El lomo del viejo temblaba."
    cambios = ("Julia observó el lomo del hombre.", "Caía agua.", "El lomo del viejo se movía.")
    modelo = types.SimpleNamespace(
        frases=lambda *_: [{"n": n, "nueva": nueva} for n, nueva in enumerate(cambios)],
        suena_raro=lambda frase: "lomo" in frase,
    )
    corrector = Corrector(modelo, 300, NOVELISTA, generos.NOVELA)
    nueva = corrector.pulir([], prosa, [Problema("gastada", "x")] * 3, [[0], [1], [2]], 1)
    assert nueva == "Julia observó al hombre. Caía agua. El lomo del viejo se movía."


def test_al_pulir_las_cosas_no_cambian_de_nombre():
    """El papel de la venta era luego «el recibo», «el contrato» y «el título de propiedad»: el lector creía que había varios."""
    historia = lectura.leer('historia "El rollo"\nobjeto papel\n')
    prosa = "Nicanor miró el papel. Llovía mucho. Nicanor dobló el papel en dos."
    cambios = ("Nicanor miró el recibo.", "Caía agua.", "Nicanor lo dobló en dos.")
    modelo = types.SimpleNamespace(
        frases=lambda *_: [{"n": n, "nueva": nueva} for n, nueva in enumerate(cambios)],
        suena_raro=lambda _: False,
        habla_de=None,
    )
    corrector = Corrector(modelo, 300, NOVELISTA, generos.NOVELA, historia)
    nueva = corrector.pulir([], prosa, [Problema("gastada", "x")] * 3, [[0], [1], [2]], 1)
    assert nueva == "Nicanor miró el papel. Caía agua. Nicanor lo dobló en dos."


def test_la_palabra_que_se_queda_doble_al_cambiar_una_frase():
    assert retoques.limpiar_prosa("Tengo que que esto llegue a la la capital.") == "Tengo que esto llegue a la capital."


AMPARO = """historia "El rollo"
# idea: Amparo hereda un cine en la costa. En un rollo se ve que la lancha llegó. Cuéntalo con humor.
personaje Amparo
personaje Chucho
secreto lancha "La lancha llegó"
secreto filme "Hilario lo filmó"
escena 1 "Uno"
  debe presentes Amparo, Chucho
escena 2 "Dos"
  debe presentes Amparo
  debe descubre Amparo lancha
escena 3 "Tres"
  debe presentes Amparo, Chucho
  debe revela Amparo filme a Chucho
"""


def test_se_le_dice_lo_que_cada_uno_todavia_no_ha_averiguado():
    """Amparo encontraba el rollo en la primera escena, veía la película en la octava, y en la tercera ya la recordaba."""
    historia = lectura.leer(AMPARO)
    dichos = {escena: pedido_de_novela(historia, AMPARO, escena, {}, 300) for escena in historia.escenas}
    assert "Amparo todavía no sabe esto: «La lancha llegó»." in dichos["1"]
    assert "Chucho todavía no sabe esto: «Hilario lo filmó»." in dichos["1"]
    assert "todavía no sabe esto" not in dichos["2"] + dichos["3"]


def test_la_idea_se_le_da_sin_lo_que_aun_no_se_sabe():
    """Se le contaba en cada escena lo que se ve en la película, y a la vez se le pedía que no lo dijera."""
    historia = lectura.leer(AMPARO)
    modelo = types.SimpleNamespace(delata=lambda frase, secreto: "lancha" in frase and "lancha" in secreto)
    entera = "Amparo hereda un cine en la costa. En un rollo se ve que la lancha llegó. Cuéntalo con humor."
    callada = "Amparo hereda un cine en la costa. Cuéntalo con humor."
    assert [a_su_tiempo.la_idea(historia, AMPARO, escena, modelo) for escena in historia.escenas] == [
        callada,
        entera,
        entera,
    ]
    pedido = pedido_de_novela(historia, AMPARO, "1", {"idea": callada}, 300)
    assert pedido.startswith(f"Una novela: «El rollo». {callada}\n")


def test_una_idea_de_una_frase_que_lo_cuenta_todo_se_cuenta_hasta_donde_se_sabe():
    ghost = AMPARO.replace(encargo.comentarios(AMPARO)["idea"], "Con humor: Amparo descubre que la lancha llegó.")
    empieza = {"tono": "con humor", "descubre": "que la lancha llegó", "empieza": "Amparo hereda un cine."}
    modelo = types.SimpleNamespace(delata=lambda dicho, _: "lancha" in dicho, datos=lambda *_: empieza)
    idea = lambda: a_su_tiempo.la_idea(lectura.leer(ghost), ghost, "1", modelo)
    assert idea() == "con humor. Amparo hereda un cine."
    # si tampoco así se calla, mejor la idea entera que dejar a la IA a ciegas
    empieza["empieza"] = "Amparo busca la lancha."
    assert idea() == "Con humor: Amparo descubre que la lancha llegó."


def test_cada_replica_va_en_su_parrafo():
    """Con un solo salto de línea, al exportarla se pegaba a la frase de antes."""
    assert retoques.dialogo_aparte("Amparo no miró.\n—Lo guardó él.\nChucho calló.\n\nLlovía.") == (
        "Amparo no miró.\n\n—Lo guardó él.\n\nChucho calló.\n\nLlovía."
    )


def test_una_frase_cambiada_no_repite_tres_palabras_seguidas_de_la_de_al_lado():
    antes = "Amparo quería estar sola. Había buscado un rincón apartado, lejos de la calle."
    assert vecinas.sin_pisar(antes, {0: "La curiosidad la llevó a buscar un rincón apartado."}) == {}


def test_al_pulir_no_se_abre_otra_raya_en_lo_que_dice_el_mismo():
    """Salía «—dijo Fermín, y miró las vías—. —Se quedó en el andén —murmuró el hombre—»."""
    prosa = "—No subió —dijo Fermín—. Ella se quedó. Llovía."
    assert (
        retoques.sustituir(prosa, {1: "—Se quedó en el andén."})
        == "—No subió —dijo Fermín—. Se quedó en el andén. Llovía."
    )
    assert retoques.sustituir("Llovía. Fermín calló.", {1: "—No subió."}) == "Llovía. —No subió."


@pytest.mark.parametrize(
    "antes, cambios, queda",
    [
        (
            "—No es solo eso, Mateo. He visto la marca.",
            {0: "Eso es una parte, Mateo."},
            "—Eso es una parte, Mateo. He visto la marca.",
        ),
        ("—Es cierto. He visto la marca.", {0: ""}, "—He visto la marca."),
        ("—No —dijo Ana. Se fue.", {0: ""}, "Se fue."),  # lo que queda es del narrador
        ("—No —dijo Ana.", {0: "Ana dijo que no."}, "Ana dijo que no."),
        (
            "—Lo tuve yo —dijo Mateo—. Había hambre. Tenía deudas.",
            {2: "—Yo debía dinero."},
            "—Lo tuve yo —dijo Mateo—. Había hambre. Yo debía dinero.",
        ),
    ],
)
def test_quien_estaba_hablando_sigue_con_su_raya(antes, cambios, queda):
    assert retoques.sustituir(antes, cambios) == queda


def test_un_parrafo_empieza_con_mayuscula():
    assert retoques.limpiar_prosa("ampliar la red no basta.\n\nél lo sabía.\n- harina") == (
        "Ampliar la red no basta.\n\nÉl lo sabía.\n- harina"
    )


def test_un_inciso_del_narrador_no_corta_lo_que_dice_alguien():
    dicho = "—Usted conoce cada nota. —Julián puso la foto delante—. Dígame si lo vendió."
    assert retoques.limpiar_prosa(dicho) == dicho
    assert retoques.limpiar_prosa("Se paró. —Ven —dijo.") == "Se paró.\n\n—Ven —dijo."


def test_lo_que_alguien_cuenta_y_el_lector_ya_sabe_se_anota_y_no_se_quita(tmp_path, falso, monkeypatch):
    """Nieves se lo contaba a Amparo, no estaba anotado, y al pulir se iban las siete frases en que se lo contaba."""
    falso([plan()])
    e = escritor(tmp_path)
    e.planificador.planear(Idea("Una carta sin firma", 2))
    e.arnes.escribir(
        "carta",
        "1",
        "Marcos lo dijo por fin. —He vendido la casa.\n\n:: presentes Elena Marcos\n:: revela Marcos venta a Elena",
    )
    borrador = e._borrador("2")
    borrador.prosa = "—Has vendido la casa —dijo Elena. Marcos no contestó."
    e.poner(borrador, borrador.prosa)
    hallazgos = [
        {"tipo": "sin anotar", "cita": "Has vendido la casa", "motivo": f"El texto parece contar «{hecho}» (…)"}
        for hecho in ("menciona Elena venta", "revela Elena venta a Clara", "descubre Elena otra")
    ]
    monkeypatch.setattr(Libro, "hallazgos", lambda *_: (hallazgos, []))
    monkeypatch.setattr(e.arnes, "revisar", lambda *_, **__: {"abiertos": hallazgos, "sin_revisar": []})
    assert e._anotar_lo_que_cuenta(borrador) and not e._anotar_lo_que_cuenta(borrador)
    assert e.prosas()["2"].count(":: menciona Elena venta") == 1 and "a Clara" not in e.prosas()["2"]
    assert e._que_puede_arreglar("2") == hallazgos[2:]  # lo que ya se sabe no se le da a quitar
    hallazgos[:] = [
        {"tipo": "objeto que no está", "objeto": cual, "cita": "", "motivo": "lo lleva otro"}
        for cual in ("sobre", "carta")
    ]
    assert e._que_puede_arreglar("2") == hallazgos[1:]  # el sobre lo coge en esta escena, y es de lo que trata


def test_las_fechas_de_antes_se_recuerdan_al_escribir_otra_escena(tmp_path, falso):
    """En una escena el naufragio era en marzo, y en la siguiente, en noviembre."""
    falso([plan()])
    e = escritor(tmp_path)
    e.planificador.planear(Idea("Una carta sin firma", 2))
    e.arnes.escribir("carta", "1", "Elena bajó del tren. La carta era del 12 de marzo de 1951. No llovía.")
    estado = e.arnes.estado("carta", "2")
    assert estado["cifras"] == ["La carta era del 12 de marzo de 1951."]
    pide = pedido_de_novela(lectura.leer(e.arnes.abrir("carta").ghost), "", "2", estado, 300)
    assert "que no cambian:\n- La carta era del 12 de marzo de 1951.\n" in pide


def test_una_letra_de_otro_alfabeto_pegada_a_una_palabra_se_quita():
    assert retoques.limpiar_prosa("Hundió el barco y\u0d4a mató a nueve.") == "Hundió el barco y mató a nueve."
    assert retoques.limpiar_prosa("La palabra λόγος es griega.") == "La palabra λόγος es griega."


def test_una_copia_repartida_en_frases_cortas_tambien_se_ve():
    copia = retoques.copiadas(
        "María calló. No pasó lo que creíamos. La casa no resistió.",
        {"2": "Decía: No pasó lo que creíamos. La casa no resistió. Luis."},
    )
    assert copia == [("No pasó lo que creíamos.", "2"), ("La casa no resistió.", "2")]


# Lo que falló escribiendo de verdad con el modelo local


def _cortada(texto, como="length"):
    return {"message": {"content": texto}, "done_reason": como}


def test_si_la_prosa_se_queda_en_bucle_se_pide_otra_vez(monkeypatch):
    bucle, buena = "La cigarra canta. La hormiga trabaja. La", "La cigarra llamó.\n\nQuien no guarda, no abre."
    respuestas, semillas = [_cortada(bucle), _cortada(buena, "stop")], []

    def charlar(*_, semilla, sin_bucles=False, **__):
        semillas.append((semilla, sin_bucles))
        return respuestas.pop(0)

    monkeypatch.setattr(ollama, "charlar", charlar)
    assert Modelo().prosa([], 300, 3) == buena
    (una, _), (otra, sin_bucles) = semillas
    assert una != otra and sin_bucles  # con la misma saldría lo mismo


def test_si_se_corta_dos_veces_no_queda_una_frase_a_medias(monkeypatch):
    monkeypatch.setattr(ollama, "charlar", lambda *_, **__: _cortada("La cigarra canta. —¿Ya? —dijo.\n\nLa hormiga"))
    assert Modelo().prosa([], 300) == "La cigarra canta.\n\n—¿Ya? —dijo."


@pytest.mark.parametrize(
    "prosa, queda",
    [
        ("Acaba bien.", "Acaba bien."),
        ("—¿Acaba bien?", "—¿Acaba bien?"),
        ("Dijo «basta.»", "Dijo «basta.»"),
        ("Una. Dos. Y la", "Una. Dos."),
        ("ni una frase entera", ""),
    ],
)
def test_sin_cabo(prosa, queda):
    assert retoques.sin_cabo(prosa) == queda


@pytest.mark.parametrize(
    "del_modelo, queda",
    [
        # La voz que irrumpe en la narración, en su línea y con la raya en su sitio
        ("Se paró. —Ven conmigo— dijo, sin mirar.", "Se paró.\n\n—Ven conmigo —dijo, sin mirar."),
        ("Una voz lo llamó. —¿Luis?—. Su madre.", "Una voz lo llamó.\n\n—¿Luis? Su madre."),
        # El que ya hablaba puede seguir en la misma línea
        ("—No —dijo Juan. —Vete ya.", "—No —dijo Juan. —Vete ya."),
        # Y lo que está bien no se toca
        ("—Voy —dijo Juan— y no vuelvo.", "—Voy —dijo Juan— y no vuelvo."),
        ("Volvió —tarde— a casa. Llovía.", "Volvió —tarde— a casa. Llovía."),
    ],
)
def test_cada_voz_en_su_linea(del_modelo, queda):
    assert retoques.limpiar_prosa(del_modelo) == queda


def test_una_accion_no_puede_dejarse_fuera_a_quien_la_hace():
    formas = {accion: forma for forma in ACCION["anyOf"] for accion in forma["properties"]["accion"]["enum"]}
    assert set(formas) == set(DE_OBJETO)
    for accion, cuantos in DE_OBJETO.items():
        assert ("quien" in formas[accion]["required"]) == (cuantos == 1)
    assert "a" in formas["da"]["required"]


def _de_una_escena(**datos):
    def cambio(p):
        p["capitulos"][0]["escenas"] = [{**p["capitulos"][0]["escenas"][1], "revelaciones": [], **datos}]
        p["secretos"] = []

    return Traduccion(plan(cambio), "", "m", 1)


def test_en_una_sola_escena_la_pregunta_se_queda_en_el_aire():
    t = _de_una_escena(plantea=["firma"], responde=[])
    assert not t.errores
    assert 'hilo firma "¿Quién escribió la carta sin firma?" abierto' in t.ghost
    assert ("hilo", "firma") in lectura.leer(t.ghost).abiertos


def test_en_una_sola_escena_tambien_se_puede_responder():
    t = _de_una_escena(plantea=["firma"], responde=["firma"])
    assert not t.errores and "abierto" not in t.ghost


def test_con_mas_escenas_una_pregunta_sin_responder_sigue_siendo_un_descuido():
    t = Traduccion(plan(lambda p: p["capitulos"][0]["escenas"][1].update(responde=[])), "", "m", 2)
    assert "abierto" not in t.ghost


def test_dos_que_hablan_en_el_mismo_parrafo_se_separan():
    junto = "—¿Tienes algo? —pregunta la cigarra. —No —responde la hormiga. —El invierno viene pronto."
    assert retoques.limpiar_prosa(junto) == (
        "—¿Tienes algo? —pregunta la cigarra.\n\n—No —responde la hormiga. —El invierno viene pronto."
    )


def test_un_bucle_largo_se_queda_en_una_vuelta():
    vuelta = "La cigarra no come. La hormiga no canta. La cigarra no duerme. La hormiga no sale. Llueve en el campo. Todo sigue."
    assert retoques.sin_ecos(" ".join([vuelta] * 9)) == vuelta


@pytest.mark.parametrize(
    "del_modelo",
    ["Quien no guarda, no abre.", "**Quien no guarda, no abre.**\n"],
)
def test_lo_que_falta_se_anade_sin_tocar_lo_demas(monkeypatch, del_modelo):
    monkeypatch.setattr(ollama, "charlar", lambda *_, **__: _cortada(del_modelo, "stop"))
    corrector = Corrector(Modelo(), 300, None, None)
    problemas = [Problema("Esta frase cojea", "La cigarra llamó."), Problema("Falta la moraleja", al_final=True)]
    entera = "La cigarra llamó.\n\nQuien no guarda, no abre."
    assert corrector.arreglar([], "La cigarra llamó.", problemas, 1) == (entera, "Completada")
    pegada = "La cigarra llamó. Quien no guarda, no abre."  # ya la había escrito, pero sin separarla
    assert corrector.arreglar([], pegada, problemas, 1) == (entera, "Completada")


def test_un_dialogo_en_bucle_tambien_se_corta():
    vuelta = "—Tengo que cerrar —dice, en un susurro.\n\n—No me dejes —dice, en un susurro.\n\n"
    assert retoques.sin_ecos(vuelta * 4).strip() == vuelta.strip()
    assert retoques.sin_ecos("—¿Qué?\n\n—Nada.\n\n—¿Qué?\n\n—Nada.") == "—¿Qué?\n\n—Nada.\n\n—¿Qué?\n\n—Nada."


def test_si_acaba_pero_daba_vueltas_se_escribe_otra_vez(monkeypatch):
    vuelta = "—Tengo que cerrar —dice, en un susurro.\n\n—No me dejes —dice, en un susurro.\n\n"
    respuestas = [_cortada(vuelta * 4, "stop"), _cortada("Luis apagó la pantalla. Carlos se levantó.", "stop")]
    monkeypatch.setattr(ollama, "charlar", lambda *_, **__: respuestas.pop(0))
    assert Modelo().prosa([], 300) == "Luis apagó la pantalla. Carlos se levantó."


@pytest.mark.parametrize(
    "frase, a_medias",
    [
        ("—Yo también trabajo —dice la horm ya no es más que sombra.", True),
        ("La cigar ya no canta.", True),
        ("La hormiga ya no canta.", False),
        ("El mar no canta.", False),
    ],
)
def test_una_palabra_a_medias_no_entra_al_pulir(frase, a_medias):
    assert retoques.palabra_a_medias(frase, "La hormiga abrió. La cigarra entró con la marea.") == a_medias


def test_de_lo_que_falta_solo_vale_la_ultima_frase(monkeypatch):
    dicho = "La cigarra se fue y la hormiga quedó sola. Quien no guarda, no abre."
    monkeypatch.setattr(ollama, "charlar", lambda *_, **__: _cortada(dicho, "stop"))
    corrector = Corrector(Modelo(), 300, None, None)
    entera, _ = corrector.arreglar([], "La cigarra llamó.", [Problema("Falta la moraleja", al_final=True)], 1)
    assert entera == "La cigarra llamó.\n\nQuien no guarda, no abre."


def test_una_palabra_cortada_se_ve_en_el_primer_borrador():
    assert retoques.cortadas("La hormiga abrió. —No —dice la horm ya no es más que sombra. El reloj calló.") == [
        "—No —dice la horm ya no es más que sombra."
    ]
    assert retoques.cortadas("Mirar la flor. Las flores. Mirarla hablando, y hablan. El papel y los papeles.") == []


def test_los_descuidos_de_un_plan_se_arreglan_sin_preguntar():
    """Cuatro así tiraron un plan de seis minutos: el billete estaba «en» la maleta."""

    def con_descuidos(p):
        p["objetos"] += [
            {"clave": "billete", "que_es": "un billete", "lo_tiene": "", "esta_en": "sobre"},
            {"clave": "llave", "que_es": "una llave", "lo_tiene": "el sereno", "esta_en": ""},
        ]
        primera, segunda = p["capitulos"][0]["escenas"]
        p["capitulos"][0]["escenas"] = [
            primera,
            segunda,
            {**segunda, "hora": "20:00", "plantea": ["firma"], "objetos": []},
        ]

    t = Traduccion(NOVELISTA.asentar(plan(con_descuidos), None, None), "", "m")
    assert t.errores == []
    assert "objeto billete en Casa" in t.ghost and "objeto llave\n" in t.ghost
    escena = lectura.leer(t.ghost).escenas["3"]
    assert not [piezas for piezas, _ in escena.debe if piezas[0] in ("abre", "avanza", "cierra")]  # ya se respondió


def test_la_pregunta_que_se_responde_segun_se_plantea_se_queda_abierta():
    una = plan(lambda p: p["capitulos"][0]["escenas"][0].update(responde=["firma"]))
    primera, segunda = NOVELISTA.asentar(una, None, None)["capitulos"][0]["escenas"]
    assert (primera["plantea"], primera["responde"], segunda["responde"]) == (["firma"], [], ["firma"])


def test_lo_que_alguien_coge_al_salir_por_primera_vez_estaba_alli():
    """Un cuaderno que su ficha dejaba en la estación y alguien cogía en otra parte costó otro plan: seis minutos."""
    otro = plan(lambda p: p["objetos"][0].update(lo_tiene="", esta_en="Estación"))
    assert NOVELISTA.asentar(otro, None, None)["objetos"][0]["esta_en"] == "Casa"  # la de la escena 2


def largo(escenas=10):
    """Un plan largo, que falla en la escena 2: Marcos cuenta lo que no sabe."""
    p = plan()
    primera, segunda = p["capitulos"][0]["escenas"]
    suelta = {**primera, "plantea": [], "responde": [], "revelaciones": [], "descubrimientos": [], "objetos": []}
    dias = [{**suelta, "titulo": f"Día {n}", "fecha": f"2025-04-{n + 10:02}"} for n in range(escenas - 2)]
    p["capitulos"][0]["escenas"] = [primera, {**segunda, "fecha": "2025-05-01"}, *dias]
    return p


class Corrige:
    """El modelo que solo sabe devolver una escena."""

    def __init__(self, nueva):
        self.nueva, self.pedidos = nueva, []

    def datos(self, mensajes, _esquema, _tope):
        self.pedidos.append(mensajes[1]["content"])
        return self.nueva


def test_se_corrige_solo_la_escena_que_falla():
    p = largo()
    buena = {**p["capitulos"][0]["escenas"][1], "que_pasa": "Lo mismo, pero cuadra."}
    modelo = Corrige(buena)
    otro = NOVELISTA.corregir(p, ["En la escena 2, no consta cómo lo supo (escenas 1, 2)"], modelo)
    antes, despues = (x["capitulos"][0]["escenas"] for x in (p, otro))
    assert despues[1]["que_pasa"] == "Lo mismo, pero cuadra." and despues[2:] == antes[2:]
    assert antes[1]["que_pasa"] != despues[1]["que_pasa"]  # el de antes no se toca
    assert len(modelo.pedidos) == 1 and "no consta cómo lo supo" in modelo.pedidos[0]


@pytest.mark.parametrize(
    "problemas", [["la pregunta «firma» no se responde"], [f"falla algo (escena {n})" for n in range(1, 7)]]
)
def test_si_falla_medio_plan_se_pide_otro(problemas):
    modelo = Corrige({})
    assert NOVELISTA.corregir(largo(), problemas, modelo) is None and not modelo.pedidos


def test_un_plan_largo_no_se_rehace_por_una_escena(tmp_path, falso):
    malo = largo()
    segunda = malo["capitulos"][0]["escenas"][1]
    bien = copy.deepcopy(segunda)
    segunda["revelaciones"] = [{"quien": "Elena", "secreto": "venta", "a": "Marcos"}]  # Elena no lo sabía
    f = falso([malo, bien])
    e = escritor(tmp_path)
    e.planificador.oficio = replace(NOVELISTA, a_lo_largo=None, repasar=lambda plan, *_: plan, dudar=lambda *_: [])
    assert not e.planificador.planear(Idea("Una carta sin firma", 10)).problemas
    assert len(f.recibidos) == 2 and f.recibidos[1]["formato"] == ESCENA
    assert "LA ESCENA 2, QUE ES LA QUE CORRIGES" in f.recibidos[1]["mensajes"][1]["content"]

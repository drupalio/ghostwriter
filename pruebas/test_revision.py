"""Estilo (sin IA), auditor y crítico (con una IA de mentira) y cómo se cierran en el arnés."""

from __future__ import annotations

import json

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor import retoques
from ghostwriter.ia import ollama
from ghostwriter.ia.lectura import leer_escenas
from ghostwriter.lenguaje import instrucciones, lectura
from ghostwriter.lenguaje.generos import NOVELA
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.revision import auditor, critico, estilo, segunda_opinion
from ghostwriter.revision.cuaderno import Cuaderno, _lo_que_no_esta

MALA = """Elena estaba muy triste. Un escalofrío le recorrió la espalda cuando entró en la cocina y vio la carta. Sintió una mezcla de miedo y alivio.

—Como ya sabes, Marcos, mamá murió hace diez años —susurró Elena.

—Lo sé —murmuró él.

—Entonces quédate —espetó ella. Elena caminó hacia la puerta. Elena abrió la puerta. Elena miró el pasillo."""


def test_estilo_encuentra_lo_que_delata_la_prosa_en_serie():
    hallados, medida = estilo.revisar(MALA, ["Elena", "Marcos"])
    tipos = {h["tipo"] for h in hallados}
    assert {"frase hecha", "diálogo", "repetición", "ritmo"} <= tipos
    assert any("«un escalofrío le recorrió»" in h["motivo"] for h in hallados)
    assert any("como ya sabes" in h["motivo"] for h in hallados)
    assert any("verbos de habla rebuscados" in h["motivo"] for h in hallados)
    assert all(h["cita"] for h in hallados)
    assert 0 < medida["dialogo"] < 1


def test_estilo_no_marca_prosa_limpia_ni_nombres_ni_dialogo():
    limpia = (
        "Pilar dejó la llave en el mostrador. Irene la miró sin tocarla.\n\n"
        "—Es tuya —dijo Pilar—. Tuya, tuya, tuya.\n\nFuera seguía nevando sobre Cerrolobo."
    )
    hallados, _ = estilo.revisar(limpia, ["Pilar", "Irene", "Cerrolobo"])
    assert hallados == []


def test_del_ritmo_dice_por_donde_empezar():
    """«Alterna cortas y largas», sin decir dónde, no lo arreglaba ni el modelo ni nadie."""
    una = (
        "La red de tuberías pierde agua cada día {} y nadie sabe todavía dónde están los tramos que habría que cambiar"
    )
    frases = [f"{una.format(cuando)}." for cuando in ("en verano", "en marzo", "de lluvia", "de feria") * 2]
    larga = una.format("del año, también en los barrios nuevos,") + "."
    hallados = estilo.revisar(" ".join([*frases, larga]), [])[0]
    assert [uno["cita"] for uno in hallados if uno["motivo"].startswith("Las frases miden casi lo mismo")] == [larga]


def test_barrio_a_barrio_no_es_repetirse():
    una = "Habrá que medirlo {} y anotar en un cuaderno cada fuga que aparezca."
    assert estilo.revisar(una.format("barrio a barrio"), [])[0] == []
    [repetida] = estilo.revisar(una.format("en el barrio que da a otro barrio"), [])[0]
    assert "«barrio» sale dos veces" in repetida["motivo"]


def test_ecos_entre_escenas():
    escenas = {str(i): f"Llegó con el abrigo puesto y se sentó. Escena {i}." for i in range(1, 4)}
    ecos = estilo.ecos(escenas)
    assert len(ecos) == 1 and "con el abrigo puesto" in ecos[0]["motivo"] and ecos[0]["escenas"] == ["1", "2", "3"]
    assert estilo.ecos({"1": escenas["1"], "2": escenas["2"]}) == []


@pytest.fixture
def ia(monkeypatch):
    """Una IA de mentira: devuelve lo que la prueba le diga según las instrucciones que reciba."""
    respuestas = {}

    def pedir(instrucciones, texto, esquema, modelo, pensar=False):
        for clave, r in respuestas.items():
            if clave in instrucciones:
                return r(texto) if callable(r) else r
        raise AssertionError("instrucciones inesperadas")

    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(ollama, "pedir", pedir)
    monkeypatch.setattr(
        ollama,
        "sondear",
        lambda *a, **k: [[0.0, -5.0], [0.0, -5.0]] if respuestas.get("_si") else [[-5.0, 0.0], [-5.0, 0.0]],
    )
    return respuestas


TEXTO = "Andrés subió al coche y se marchó de Cerrolobo sin despedirse.[[muere Andrés]] Teresa lo vio irse."


def test_auditor_entiende_los_nombres_de_varias_palabras(monkeypatch):
    """Con «Don Juan» se creía que faltaba anotar lo que ya estaba anotado."""
    h = lectura.leer('personaje "Don Juan"\npersonaje "Doña Inés"\nsecreto carta "La carta es falsa"\nescena 1 "Uno"\n')
    propuesto = 'revela "Don Juan" carta a "Doña Inés"'
    monkeypatch.setattr(leer_escenas, "leer_escena", lambda *a, **k: (None, [propuesto + ' | "se lo dijo"'], None))
    monkeypatch.setattr(segunda_opinion, "lo_cuenta", lambda *a, **k: 1.0)
    prosa = "Don Juan se lo dijo a Doña Inés."
    assert len(auditor.auditar_omisiones("1", prosa, h, [])) == 1
    assert not auditor.auditar_omisiones("1", prosa, h, [(propuesto, 5)])
    assert not auditor.auditar_omisiones("1", prosa, h, [], sabian={("Doña Inés", "carta"), ("Don Juan", "carta")})


def test_el_auditor_ve_lo_que_se_cuenta_antes_de_tiempo(monkeypatch):
    """Quien escribe conoce el libro entero: en la segunda escena ya decía que alguien apagó el faro, y se descubre en la séptima."""
    h = lectura.leer(
        'historia "X"\npersonaje Ana\nsecreto apagado "el faro estuvo apagado"\nsecreto orden "lo mandó el alcalde"\nescena 1 "Una"\n'
    )
    preguntado = []

    def lo_cuenta(texto, que, _modelo):
        preguntado.append(texto)
        return 1.0 if "apagó" in texto and que == "el faro estuvo apagado" else 0.0

    monkeypatch.setattr(segunda_opinion, "lo_cuenta", lo_cuenta)
    prosa = "Ana cerró el libro. Aquella noche, el faro se apagó. Nadie dijo nada."
    [uno] = auditor.auditar_adelantos(prosa, h, [], [])
    assert uno["tipo"] == "se adelanta" and uno["cita"] == "Aquella noche, el faro se apagó."
    assert "Nadie dijo nada." not in preguntado  # no comparte ni una palabra con el secreto
    pide = retoques.para_el_modelo(uno, h)
    assert "no toca en esta escena (el faro estuvo apagado)" in pide["motivo"] and pide["cita"] == uno["cita"]
    # si ya lo sabe el lector, si está anotado o si ya se ha dicho, no hay nada que señalar
    dicho = {"tipo": "sin anotar", "motivo": "El texto parece contar «descubre Ana apagado» (…)"}
    assert not auditor.auditar_adelantos(prosa, h, [], ["apagado"])
    assert not auditor.auditar_adelantos(prosa, h, [("descubre Ana apagado", 4)], [])
    assert not auditor.auditar_adelantos(prosa, h, [], [], [dicho])
    # ni si se deduce de otro que ya se sabe
    h.secretos["orden"] = "el alcalde apagó el faro"
    monkeypatch.setattr(segunda_opinion, "se_deduce", lambda que, de, _: float(de == "el alcalde apagó el faro"))
    assert auditor.auditar_adelantos(prosa, h, [], []) and not auditor.auditar_adelantos(prosa, h, [], ["orden"])


def test_auditor_marca_la_anotacion_que_el_texto_no_cuenta(ia):
    ia["auditor"] = {"hechos": [{"n": 1, "veredicto": "no lo cuenta", "cita": ""}]}
    hallados = auditor.auditar_anotaciones(TEXTO, [("muere Andrés", 3), ("cuando 2020", 1)])
    assert len(hallados) == 1 and "«muere Andrés»" in hallados[0]["motivo"] and hallados[0]["linea"] == 3
    ia["auditor"] = {"hechos": [{"n": 1, "veredicto": "lo contradice", "cita": "una frase que no está"}]}
    assert auditor.auditar_anotaciones(TEXTO, [("muere Andrés", 3)]) == []  # acusar sin cita, no
    ia["auditor"] = {"hechos": [{"n": 1, "veredicto": "lo cuenta", "cita": "se marchó"}]}
    assert auditor.auditar_anotaciones(TEXTO, [("muere Andrés", 3)]) == []


def test_critico_exige_cita_literal_y_segunda_opinion(ia):
    texto = " ".join(["Elena estaba muy triste aquella mañana de invierno."] * 12)
    ia["editor"] = {
        "problemas": [
            {
                "tipo": "dice en vez de mostrar",
                "cita": "Elena estaba muy triste",
                "por_que": "Nombra la emoción.",
            },
            {"tipo": "relleno", "cita": "algo que no está en el texto", "por_que": "x"},
        ],
        "propuesta": "Un gesto.",
    }
    assert critico.criticar(texto, NOVELA) == []  # la segunda opinión dice que no
    ia["_si"] = True
    hallados = critico.criticar(texto, NOVELA)
    assert [h["cita"] for h in hallados] == ["Elena estaba muy triste"]
    assert hallados[0]["motivo"] == "Dice en vez de mostrar: Nombra la emoción. Propuesta: Un gesto."


def proyecto(tmp_path):
    a = Arnes(tmp_path)
    a.nuevo("p", "Prueba")
    assert a.declarar(
        "p",
        """personaje Ana
personaje Luis
lugar Casa
escena 1 "Uno"
  cuando 2020-01-01
  en Casa
  presentes Ana, Luis
""",
    )["aceptada"]
    return a


def test_revision_en_el_arnes_se_cierra_reescribiendo_o_descartando(tmp_path, ia):
    a = proyecto(tmp_path)
    r = a.escribir("p", "1", "Un escalofrío le recorrió la espalda a Ana. Luis no dijo nada.")
    assert r["compila"] and r["estilo"] and r["estilo"][0]["tipo"] == "frase hecha"
    c = a.comprobar("p")
    assert c["completa"] and not c["terminado"] and c["revision"]["sin_revisar"] == ["1"]

    ia["auditor"] = {"hechos": []}
    ia["Lees UNA escena de una novela y anotas"] = {
        "lugar": None,
        "presentes": ["Ana", "Luis"],
        "fecha": None,
        "edades": [],
        "saberes": [],
        "titulo": "Uno",
    }
    ia["editor"] = {"problemas": []}
    r = a.revisar("p", "1")
    assert r["sin_revisar"] == [] and [x["tipo"] for x in r["abiertos"]] == ["frase hecha"]
    ident = r["abiertos"][0]["id"]
    with pytest.raises(ErrorGhost, match="por qué"):
        a.descartar("p", ident, "no")
    a.descartar("p", ident, "Es la voz de Ana: la narradora habla así a propósito.")
    assert a.comprobar("p")["terminado"]
    guardado = json.loads((tmp_path / ".ghostwriter" / "p.revision.json").read_text(encoding="utf-8"))
    assert guardado["descartadas"][ident]["motivo"].startswith("Es la voz de Ana")

    # Reescribir la escena deja sin valor la revisión con IA: hay que volver a pasarla.
    a.escribir("p", "1", "Ana se frotó los brazos. Luis no dijo nada.")
    c = a.comprobar("p")
    assert c["revision"]["sin_revisar"] == ["1"] and not c["terminado"]


def test_al_repasar_el_critico_no_busca_faltas_nuevas(monkeypatch):
    """En cada lectura encuentra algo distinto, y así ningún arreglo parecía bueno."""
    antes = "La casa era vieja. Elena abrió la puerta. Le dolía todo el cuerpo. Marcos no estaba."
    suyos = [
        {"tipo": "relleno", "motivo": "Relleno: sobra. Propuesta: quítalo", "cita": "La casa era vieja"},
        {"tipo": "explica de más", "motivo": "Explica de más: se nota. Propuesta: quítalo", "cita": "Le dolía todo"},
        {"tipo": "auditor", "motivo": "no lo cuenta", "cita": "Marcos no estaba"},
    ]
    monkeypatch.setattr(instrucciones, "faltas", lambda genero: {"relleno": "", "explica de más": ""})
    preguntado = []

    def es_un_problema(texto, cita, problema, modelo, decir=str):
        preguntado.append((cita, problema))
        return 0.9 if "molida" in cita else 0.1

    monkeypatch.setattr(segunda_opinion, "es_un_problema", es_un_problema)
    lectura = {"texto": antes, "hallazgos": suyos}
    ahora = antes.replace("Le dolía todo el cuerpo.", "Se sentó en el suelo.")
    assert critico.repasar(lectura, ahora, NOVELA) == suyos[:1]  # lo que sigue tal cual, sigue mal
    assert preguntado == [("Se sentó en el suelo.", "Explica de más: se nota.")]  # solo por la frase nueva
    peor = antes.replace("Le dolía todo el cuerpo.", "Estaba molida.")
    assert [uno["cita"] for uno in critico.repasar(lectura, peor, NOVELA)] == ["La casa era vieja", "Estaba molida."]
    assert critico.es_casi_el_mismo(antes, ahora) and not critico.es_casi_el_mismo(antes, "Otra cosa. Y otra.")


def test_lo_que_marca_uno_lo_juzga_otro(monkeypatch):
    """Si juzga el mismo que lo ha marcado, se da la razón."""
    marcado = {"tipo": "relleno", "cita": "La casa era vieja", "por_que": "sobra"}
    monkeypatch.setattr(ollama, "pedir", lambda *a: {"problemas": [marcado], "propuesta": "quítalo"})
    monkeypatch.setattr(segunda_opinion, "es_un_problema", lambda *a: jueces.append(a[3]) or 0.9)
    escena, jueces = "La casa era vieja. " + "Elena abrió la puerta y no vio a nadie. " * 10, []
    for sabe in ("el que sabe", None):
        monkeypatch.setattr(ollama, "el_que_sabe", lambda sabe=sabe: sabe)
        assert len(critico.criticar(escena, NOVELA, "el que revisa")) == 1
    assert jueces == ["el que sabe", "el que revisa"]


def test_al_repasar_no_se_vuelve_a_leer_la_escena_entera():
    suyos = [
        {"tipo": "sin anotar", "motivo": "parece contar «descubre Clara venta»", "cita": "Clara supo lo de la venta"},
        {"tipo": "sin anotar", "motivo": "parece contar «edad Clara 30»", "cita": "Cumplía treinta años"},
        {"tipo": "relleno", "motivo": "m", "cita": "Clara supo"},
    ]
    ahora = "Clara supo lo de la venta, y no dijo nada.\n\n:: en Botica"
    assert auditor.repasar_omisiones({"hallazgos": suyos}, "1", ahora, None, []) == suyos[:1]
    ya_puesta = [("descubre Clara venta", 3)]
    assert auditor.repasar_omisiones({"hallazgos": suyos}, "1", ahora, None, ya_puesta) == []


def test_a_la_misma_pregunta_no_se_le_pregunta_dos_veces(monkeypatch):
    veces = []

    def llamar(instrucciones, texto, modelo, tope, **mas):
        veces.append(texto)
        return {"logprobs": [{"top_logprobs": [{"token": "A", "logprob": -0.1}, {"token": "B", "logprob": -3}]}]}

    monkeypatch.setattr(ollama, "llamar", llamar)
    una = segunda_opinion.da_un_hecho("El agua hierve a cien grados.", "m")
    assert segunda_opinion.da_un_hecho("El agua hierve a cien grados.", "m") == una and len(veces) == 2
    segunda_opinion.da_un_hecho("El agua hierve a cien grados.", "otro")
    assert len(veces) == 4  # otro modelo puede contestar otra cosa


def test_al_volver_a_la_version_anterior_vale_lo_que_ya_se_dijo(tmp_path, monkeypatch):
    historia = lectura.leer('historia "X"\npersonaje Ana\nescena 1 "Una"\n')
    buena = "Ana abrió la puerta y no vio a nadie. " * 3
    lecturas = []
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr(auditor, "auditar_anotaciones", lambda *a: [])
    monkeypatch.setattr(auditor, "auditar_omisiones", lambda *a: lecturas.append(1) or [])
    monkeypatch.setattr(critico, "criticar", lambda *a: [{"tipo": "relleno", "motivo": "m", "cita": "Ana abrió"}])
    nucleo = Nucleo(historia)
    for prosa in (buena, "Otra cosa distinta.", buena):
        cuaderno = Cuaderno(tmp_path, "x", historia, {"1": prosa})
        assert cuaderno.revisar("1", nucleo, {}, repaso=True) == []
    assert len(lecturas) == 2 and [uno["tipo"] for uno in cuaderno.abiertos("1")[0]].count("relleno") == 1
    Cuaderno(tmp_path, "x", historia, {"1": buena}).revisar("1", nucleo, {})
    assert len(lecturas) == 3  # si lo pide el autor, se vuelve a leer


def test_un_detalle_que_cambia_se_senala(monkeypatch):
    """Solo se pregunta por las frases que hablan de él, y solo si hay un modelo que sepa."""
    historia = lectura.leer(
        'historia "x"\npersonaje Celso\ndato Celso "la mano derecha" "le faltan dos dedos"\nescena 1 "a"\n'
    )
    preguntado = []

    def dice_otra_cosa(frase, detalle, modelo):
        preguntado.append((frase, detalle, modelo))
        return 0.9 if "entera" in frase else 0.1

    monkeypatch.setattr(segunda_opinion, "dice_otra_cosa", dice_otra_cosa)
    texto = "Celso llegó tarde. Levantó la mano derecha, entera. Dejó la mano en la barra."
    (uno,) = auditor.auditar_detalles(texto, historia, "el que sabe")
    assert (uno["tipo"], uno["cita"]) == ("detalle", "Levantó la mano derecha, entera.")
    assert "«Celso, la mano derecha: le faltan dos dedos»" in uno["motivo"]
    assert [frase for frase, *_ in preguntado] == ["Levantó la mano derecha, entera.", "Dejó la mano en la barra."]
    assert auditor.auditar_detalles(texto, historia, None) == []


def test_lo_que_lleva_otro_no_puede_salir(monkeypatch):
    """Hugo dejaba en la mesa de la harinera el cuaderno que llevaba Irene, que no estaba. Hablar de él, sí puede."""
    historia = lectura.leer(
        'historia "x"\npersonaje Irene\npersonaje Hugo\nlugar Casa\nobjeto cuaderno en Casa\n'
        'escena 1 "a"\n  cuando 1989-07-15 10:00\n  en Casa\n  presentes Irene, Hugo\n  coge Irene cuaderno\n'
        'escena 2 "b"\n  cuando 1989-07-15 12:00\n  en Casa\n  presentes Hugo\n'
        'escena 3 "c"\n  cuando 1989-07-15 13:00\n  en Casa\n  presentes Hugo, Irene\n'
    )
    nucleo = Nucleo(historia)
    assert _lo_que_no_esta(nucleo, "2") == {"cuaderno": "lo lleva Irene, que no está en la escena"}
    assert not _lo_que_no_esta(nucleo, "3")
    preguntado = []

    def esta_delante(objeto, frase, modelo):
        preguntado.append(frase)
        return 0.1 if "Pensó" in frase else 0.9

    monkeypatch.setattr(segunda_opinion, "esta_delante", esta_delante)
    texto = "Pensó en el cuaderno.\n\n—Dame el cuaderno —dijo.\n\nHugo dejó el cuaderno en la mesa. Llovía."
    no_esta = {"cuaderno": "lo lleva Irene, que no está en la escena"}
    (uno,) = auditor.auditar_objetos(texto, no_esta, "el que sabe")
    assert (uno["tipo"], uno["objeto"]) == ("objeto que no está", "cuaderno") and "dejó" in uno["cita"]
    assert "lo lleva Irene, que no está" in uno["motivo"] and not any("Dame" in frase for frase in preguntado)
    assert auditor.auditar_objetos(texto, no_esta, None) == []


def test_los_gestos_que_sobran_se_senalan_y_se_pueden_quitar():
    """En los libros escritos por la IA, una de cada tres frases del narrador hablaba de dedos, ojos o mandíbulas."""
    gestos = (
        "Lázaro levantó la cabeza. Amparo apretó los labios. Sus nudillos estaban blancos. Nicanor bajó la mirada. "
    )
    texto = (
        f"{gestos}Le temblaban los dedos al abrir el cajón donde había guardado la carta de su tío. "
        "—No —dijo ella con la voz ronca. El camión del hielo paró delante del cine y nadie salió a descargarlo."
    )
    suyos = [uno for uno in estilo.revisar(texto)[0] if uno["tipo"] == "gestos"]
    assert {uno["cita"] for uno in suyos} == {
        "Nicanor bajó la mirada.",
        "Amparo apretó los labios.",
        "Lázaro levantó la cabeza.",
    }
    assert suyos[0]["motivo"].startswith("6 frases de esta escena")
    assert not retoques.para_el_modelo(suyos[0], None)["se_queda"]
    unos_pocos = "Lázaro levantó la cabeza. Amparo apretó los labios. " + "Paró el camión del hielo. " * 10
    assert not [uno for uno in estilo.revisar(unos_pocos)[0] if uno["tipo"] == "gestos"]


def test_en_un_guion_los_gestos_son_lo_que_se_ve(tmp_path):
    texto = "Lázaro levanta la cabeza. Amparo aprieta los labios. Sus nudillos están blancos. Nicanor baja la mirada. Mueve los dedos."
    for genero, hay in (("novela", True), ("guion", False)):
        historia = lectura.leer(f'genero {genero}\nhistoria "X"\npersonaje Lázaro\nescena 1 "Una"\n')
        abiertos, _ = Cuaderno(tmp_path, "x", historia, {"1": texto}).abiertos("1")
        assert ("gestos" in [uno["tipo"] for uno in abiertos]) is hay

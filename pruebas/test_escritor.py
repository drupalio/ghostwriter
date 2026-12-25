"""El escritor local: el plan del modelo pasa por el núcleo antes de escribir, las escenas llevan las anotaciones del
plan y lo que el núcleo señala vuelve al modelo. Con un modelo de mentira: no hace falta Ollama.
"""

from __future__ import annotations

import copy
import json

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor import encargo, retoques
from ghostwriter.escritor.corrector import Corrector, Problema
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.modelo import FRASES, Modelo
from ghostwriter.escritor.novela import nombres
from ghostwriter.escritor.novela.textos import ACCION, EJEMPLO, ESCRIBE, PLAN
from ghostwriter.escritor.novela.traduccion import Traduccion
from ghostwriter.escritor.planificador import Idea
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.vocabulario import DE_OBJETO
from ghostwriter.terminal import principal


class Falso:
    """Hace de Ollama: planes de una cola y prosa según la escena (o de otra cola). Guarda lo que recibe."""

    def __init__(self, planes=(), prosas=None, frases=None):
        self.planes, self.prosas, self.frases, self.recibidos = list(planes), prosas, frases, []

    def __call__(self, mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1, sin_bucles=False):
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
    malo = plan(lambda p: p["capitulos"][0]["escenas"][1].update(responde=[]))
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
    assert e.resumen() == 0


def test_limpia_lo_que_no_es_prosa():
    sucio = (
        "# Escena 2: La casa\n**2.** Capítulo I\n<think>pienso</think>Marcos abrió[[muere Marcos]] la puerta.\n"
        ":: muere Elena\n\n***\n\n— **Vendí** la casa —dijo.\n---"
    )
    assert retoques.limpiar_prosa(sucio) == "Marcos abrió la puerta.\n\n— Vendí la casa —dijo."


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

    def revisar(proyecto, escena, ia=True):
        llamadas.append(escena)
        texto = e.prosas()[escena]
        if "TERCERA" in texto:
            return {"abiertos": [{"id": "a", "tipo": "crítico", "motivo": "m", "cita": "c"}] * 3, "sin_revisar": []}
        return {
            "abiertos": [{"id": "b", "tipo": "auditor", "motivo": "no cuenta la venta", "cita": "x"}],
            "sin_revisar": [],
        }

    monkeypatch.setattr(e.arnes, "revisar", revisar)
    e.modelo.prosa = lambda mensajes, palabras, semilla=1: (
        "TERCERA versión, peor. Marcos no dijo nada de la casa y Elena se marchó sin preguntar por la carta."
        if "no cuenta la venta" in mensajes[-1]["content"]
        else "Marcos abrió la puerta. Elena cogió el sobre. —Vendí la casa —dijo Marcos. —La carta es mía."
    )
    e.escribir_todo()
    assert llamadas.count("2") == 3  # revisa, revisa la reescritura, y vuelve a revisar la buena
    assert "TERCERA" not in (tmp_path / "carta.md").read_text(encoding="utf-8")
    assert any("hallazgo(s) abiertos" in p for p in e.problemas)


def test_borrar_lo_que_no_gusta_no_es_corregirlo(tmp_path, falso, monkeypatch):
    """Sin explicaciones no queda nada que criticar, y la sección se quedaba en dos frases copiadas."""
    falso([plan()])
    e = escritor(tmp_path, revisar=True, rondas=1)
    assert not e.planificador.planear(Idea("x", 2)).problemas
    entera = "Marcos abrió la puerta. Elena cogió el sobre. —Vendí la casa —dijo Marcos. —La carta es mía."

    def revisar(proyecto, escena, ia=True):
        abierto = {"id": "b", "tipo": "crítico", "motivo": "no se entiende", "cita": "x"}
        return {"abiertos": [abierto] if entera in e.prosas()[escena] else [], "sin_revisar": []}

    monkeypatch.setattr(e.arnes, "revisar", revisar)
    e.modelo.prosa = lambda mensajes, palabras, semilla=1: (
        "Marcos abrió." if "no se entiende" in mensajes[-1]["content"] else entera
    )
    e.escribir_todo()
    assert e.prosas()["2"].count("Elena cogió el sobre") == 1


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

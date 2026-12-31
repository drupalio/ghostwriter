"""Un libro largo se planea por pasos. El modelo de aquí contesta al azar, siempre dentro de lo que se le deja elegir: si
aun así el plan cuadra, es porque no se le ha dejado elegir nada que no cuadre."""

from __future__ import annotations

import copy
import json
import random
import re
from collections import Counter
from types import SimpleNamespace

import pytest

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.guion import GUIONISTA
from ghostwriter.escritor.modelo import Modelo
from ghostwriter.escritor.novela import CUENTISTA, NOVELISTA, armazon, epoca
from ghostwriter.escritor.novela.a_su_tiempo import poner_a_su_tiempo
from ghostwriter.escritor.novela.asiento import asentar
from ghostwriter.escritor.novela.bien_escrito import escribir_bien
from ghostwriter.escritor.novela.capitulos import (
    _con_su_nombre,
    _donde_puede_ser,
    contar_lo_que_toca,
    lo_que_toca,
)
from ghostwriter.escritor.novela.cosas import AQUI, IGUAL, ROTO, Cosas
from ghostwriter.escritor.novela.en_su_sitio import Sitios
from ghostwriter.escritor.novela.entonces import que_edad
from ghostwriter.escritor.novela.escaleta import Escaleta, _los_que_actuan
from ghostwriter.escritor.novela.nombres import escenas_de
from ghostwriter.escritor.novela.nombres_propios import suena
from ghostwriter.escritor.novela.repaso import _con_edad, _con_edad_de_ser_padres, _sin_saberlo_ya
from ghostwriter.escritor.novela.repetidos import ya_hechos
from ghostwriter.escritor.novela.situaciones import SIN_REPETIR, SITUACIONES
from ghostwriter.escritor.planificador import Idea
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import lectura
from ghostwriter.textos.hace_anos import con_su_ano

IDEA = Idea("En 1962 una maestra desapareció. En 1989 la jefa de estación abre su maleta.", 20)


class AlAzar:
    """Hace de Ollama: contesta cualquier cosa que quepa en la forma que se le pide."""

    def __init__(self, semilla=1):
        self.azar, self.pedidos, self.van = random.Random(semilla), [], 0

    def __call__(self, mensajes, _modelo, _tope, formato=None, **_mas):
        self.pedidos.append((mensajes, formato))
        return {"message": {"content": json.dumps(self.algo(formato))}, "done_reason": "stop"}

    def algo(self, forma, campo=""):
        if "anyOf" in forma:
            return self.algo(self.azar.choice(forma["anyOf"]))
        if "enum" in forma:
            return self.azar.choice(forma["enum"])
        if forma["type"] == "object":
            return {clave: self.algo(dentro, clave) for clave, dentro in forma["properties"].items()}
        if forma["type"] == "array":
            return [self.algo(forma["items"], campo) for _ in range(forma.get("minItems", 0))]
        self.van += 1
        unas = {
            "nace": 1900 + self.van % 60,
            "edad": 20 + self.van % 60,
            "empieza": "1989-07-01",
            "sale": self.van % 5 > 0,
            "desde": "1989-07-01",
            "fecha": "1989-07-01",
        }
        unas |= {"hora": "10:00", "dentro_de": "", "lo_tiene": "", "esta_en": ""}
        unas |= dict.fromkeys(("que", "que_pasa"), _una_palabra(self.van))  # cada paso, distinto de los demás
        return unas.get(campo, f"{campo.capitalize()}{'abcdefghij'[self.van % 10]}{self.van}")


def _una_palabra(n):
    return "".join(chr(ord("a") + n // 26**lugar % 26) for lugar in range(5)).capitalize()


@pytest.fixture
def planea(tmp_path, monkeypatch):
    def con(oficio, idea=IDEA, semilla=1, genero="", es_lo_mismo=lambda *_: False):
        monkeypatch.setattr(ollama, "charlar", modelo := AlAzar(semilla))
        monkeypatch.setattr(Modelo, "cabe_en", lambda *_: True)
        monkeypatch.setattr(Modelo, "delata", lambda *_: False)
        monkeypatch.setattr(Modelo, "deja_dicho", lambda *_: True)
        monkeypatch.setattr(Modelo, "sabe_lo_que_no_vio", lambda *_: False)
        monkeypatch.setattr(Modelo, "hace_lo_pedido", lambda *_: True)
        monkeypatch.setattr(Modelo, "cada_uno_con_lo_suyo", lambda *_: True)
        monkeypatch.setattr(Modelo, "pasa_en", lambda *_: True)
        monkeypatch.setattr(Modelo, "es_lo_mismo", es_lo_mismo)
        monkeypatch.setattr(Modelo, "cual", lambda *_: 0)
        carpeta = tmp_path / f"{semilla}{genero}"
        carpeta.mkdir()
        (carpeta / "libro.ghost").write_text(f'{genero}\nhistoria "x"\nmanuscrito "libro.md"\n', encoding="utf-8")
        (carpeta / "libro.md").write_text("", encoding="utf-8")
        suyo = lectura.leer((carpeta / "libro.ghost").read_text(encoding="utf-8")).genero
        planificador = Escritor(Arnes(carpeta), "libro", Modelo(), decir=lambda _: None, genero=suyo).planificador
        assert planificador.oficio is oficio
        return planificador.planear(idea, intentos=1), modelo

    return con


@pytest.mark.parametrize("semilla", range(8))
def test_conteste_lo_que_conteste_el_plan_cuadra(planea, semilla):
    propuesta, _ = planea(NOVELISTA, semilla=semilla)
    assert propuesta.problemas == []
    assert [len(capitulo["escenas"]) for capitulo in propuesta.plan["capitulos"]] == [4] * 5


@pytest.mark.parametrize("semilla", range(8))
def test_y_las_escenas_no_se_parecen(planea, semilla):
    escenas = escenas_de(planea(NOVELISTA, semilla=semilla)[0].plan)
    lugares = [escena["lugar"] for escena in escenas]
    assert all(uno != otro for uno, otro in zip(lugares, lugares[1:]))
    assert max(Counter(lugares).values()) <= 4 and len(set(lugares)) >= 6


def _lo_que_se_le_dejo_elegir(modelo):
    """[[los campos de cada situación que valía]], por escena."""
    suyas = [forma["anyOf"] for _, forma in modelo.pedidos if "situacion" in str(forma)[:200]]
    return [[una["properties"] for una in valen] for valen in suyas]


def test_cada_situacion_pide_su_gente_y_tarda_en_volver(planea):
    """Dieciséis de veinte escenas eran el protagonista y otro."""
    propuesta, modelo = planea(NOVELISTA)
    el = propuesta.plan["personajes"][0]["nombre"]
    escenas = _lo_que_se_le_dejo_elegir(modelo)
    for valen in escenas:
        for campos in valen:
            cual = SITUACIONES[campos["situacion"]["enum"][0]]
            otros = campos.get("ademas", {"minItems": 0, "maxItems": 0, "items": {"enum": []}})
            assert (otros["minItems"] + 1, otros["maxItems"] + 1) == (
                cual.menos,
                cual.mas,
            )  # con quien hace lo que pasa
            assert not (cual.sin_el and el in otros["items"]["enum"])
            assert "lugar" not in campos  # el sitio lo ha decidido el capítulo: en «Casa» había una biblioteca
    assert all(len(valen) <= len(SITUACIONES) - SIN_REPETIR for valen in escenas[SIN_REPETIR * 3 :])


def test_en_un_capitulo_no_se_vuelve_al_mismo_sitio(planea):
    escenas = [escena["lugar"] for escena in escenas_de(planea(NOVELISTA)[0].plan)]
    assert all(len(set(escenas[desde : desde + 4])) == 4 for desde in range(0, 20, 4))


def test_en_cada_capitulo_hay_una_escena_sin_el_protagonista(planea):
    """Irene estaba en dieciocho de veinte."""
    propuesta, modelo = planea(NOVELISTA)
    el = propuesta.plan["personajes"][0]["nombre"]
    assert sum(el not in escena["presentes"] for escena in escenas_de(propuesta.plan)) >= 5
    capitulos = [
        mensajes[1]["content"] for mensajes, forma in modelo.pedidos if "paso_1" in forma.get("properties", {})
    ]
    sin_el = [pide.split("En el paso ")[1][0] for pide in capitulos if f"no está {el}, ni se entera" in pide]
    assert sin_el == ["2", "1", "2", "1", "2"]


def test_si_lo_cuenta_el_protagonista_esta_en_todas(planea):
    propuesta, modelo = planea(NOVELISTA, Idea("Lo cuenta Irene, en primera persona, muchos años después.", 20))
    el = propuesta.plan["personajes"][0]["nombre"]
    assert all(el in escena["presentes"] for escena in escenas_de(propuesta.plan))
    assert "ni se entera" not in str(modelo.pedidos)


def test_las_escenas_van_en_orden_y_el_ultimo_secreto_sale_antes_del_final(planea):
    propuesta, modelo = planea(NOVELISTA)
    cuando = [(escena["fecha"], escena["hora"]) for escena in escenas_de(propuesta.plan)]
    assert cuando == sorted(cuando) and len(set(cuando)) == 20  # el modelo decía siempre la misma hora
    salen = [
        n for n, escena in enumerate(escenas_de(propuesta.plan)) if escena["revelaciones"] or escena["descubrimientos"]
    ]
    assert salen[0] >= 4 and 12 <= salen[-1] < 16
    assert len(modelo.pedidos) == pytest.approx(
        50, abs=8
    )  # el armazón, los capítulos, dos por escena y alguna que repite


def test_de_quien_acaba_con_cada_cosa_sale_lo_que_ha_pasado_con_ella():
    """La maleta se cogía y se enseñaba en las veinte escenas; y Hugo pedía el cuaderno que ya había quitado."""
    cosas = Cosas({"objetos": [{"clave": "maleta", "lo_tiene": "", "esta_en": "Taller"}]})

    def pasa(lugar, acaba, que_pasa="", presentes=("Irene", "Fermín")):
        escena = {"lugar": lugar, "presentes": presentes, "que_pasa": que_pasa, "al_acabar": {"maleta": acaba}}
        return cosas.mover(escena)

    assert pasa("Plaza", "Irene") == []  # está en otro sitio
    assert pasa("Taller", "Rosario") == []  # no está en la escena
    assert pasa("Taller", IGUAL, "Irene ve la maleta.") == [{"accion": "muestra", "objeto": "maleta"}]
    assert pasa("Taller", "Irene") == [{"accion": "coge", "quien": "Irene", "objeto": "maleta"}]
    assert pasa("Plaza", "Irene", "Irene lleva la maleta.") == []
    assert pasa("Plaza", "Fermín") == [{"accion": "da", "quien": "Irene", "objeto": "maleta", "a": "Fermín"}]
    assert pasa("Tren", ROTO, "Fermín la mira.") == []  # el modelo la destruía al sacarla del arcón
    assert pasa("Tren", AQUI) == [{"accion": "deja", "quien": "Fermín", "objeto": "maleta"}]
    assert pasa("Tren", ROTO, "Irene quema la maleta.") == [{"accion": "destruye", "objeto": "maleta"}]
    assert cosas.donde() == ["«maleta» ya no existe: se destruyó."]


def test_solo_se_pregunta_por_las_cosas_que_salen():
    """Con cuatro objetos, cuarenta palabras por escena para decir que seguían donde estaban."""
    acta, libreta = {"clave": "acta", "lo_tiene": "Damián"}, {"clave": "libreta", "lo_tiene": "", "esta_en": "Caseta"}
    cosas = Cosas({"objetos": [acta, libreta]})

    def puede(que_pasa, *presentes):
        forma = cosas.forma({"lugar": "Plaza", "presentes": presentes, "que_pasa": que_pasa})
        return {objeto: dentro["enum"] for objeto, dentro in forma.items()}

    assert puede("Irene da una respuesta exacta y nombra la libreta.", "Irene", "Damián") == {}
    assert puede("Irene lee el acta.", "Irene", "Damián") == {"acta": [IGUAL, AQUI, "Irene"]}
    assert puede("Irene coge el acta.", "Irene", "Damián") == {"acta": [IGUAL, AQUI, "Irene", "Damián"]}
    assert puede("Damián echa el acta a la hoguera.", "Damián") == {"acta": [IGUAL, AQUI, "Damián", ROTO]}


def test_si_alguien_la_ha_podido_traer_se_apunta_cuando():
    """La libreta estaba en la caseta, y en el camino Julia la sacaba del maletín: se pedía otra escena, tres veces."""
    cosas = Cosas({"objetos": [{"clave": "libreta", "lo_tiene": "", "esta_en": "Caseta"}]})
    en_la_caseta = {"lugar": "Caseta", "presentes": ["Julia", "Mateo"], "que_pasa": "Entran.", "objetos": []}
    en_la_plaza = {"lugar": "Plaza", "presentes": ["Bruno", "Julia"], "que_pasa": "Bruno llama.", "objetos": []}
    escenas = [en_la_caseta, en_la_plaza]
    camino = {"lugar": "Camino", "presentes": ["Julia"], "que_pasa": "Julia abre la libreta."}
    de_otro = {**camino, "presentes": ["Ofelia"]}
    assert [objeto for objeto, *_ in cosas.sospechosas(camino)] == ["libreta"]
    assert cosas.quien_la_trajo("libreta", de_otro, escenas) is None
    cosas.traer("libreta", camino, escenas)
    assert en_la_caseta["objetos"] == [{"accion": "coge", "quien": "Julia", "objeto": "libreta"}]
    assert [*cosas.sospechosas(camino)] == [] and cosas.donde() == ["«libreta» lo lleva Julia."]
    cosas.traer("libreta", {**camino, "presentes": ["Bruno"]}, escenas)  # estuvo con Julia en la plaza
    assert en_la_plaza["objetos"] == [{"accion": "da", "quien": "Julia", "objeto": "libreta", "a": "Bruno"}]


def test_lo_que_se_ha_quemado_no_vuelve_a_salir():
    """Mateo quemaba la libreta en el taller, y cuatro escenas después «el viejo» la guardaba en el bolsillo."""
    cosas = Cosas({"objetos": [{"clave": "libreta", "lo_tiene": "Mateo"}]})
    quema = {"lugar": "Taller", "presentes": ["Mateo"], "que_pasa": "Mateo echa la libreta a la fogata."}
    assert cosas.mover({**quema, "al_acabar": {"libreta": ROTO}}) == [{"accion": "destruye", "objeto": "libreta"}]
    [(objeto, donde, pero)] = cosas.sospechosas({**quema, "que_pasa": "Mateo guarda la libreta."})
    assert objeto == "libreta" and "ya no existe" in donde and pero.endswith("ni sale ni se usa.")


def test_se_le_dice_donde_esta_cada_cosa_y_cual_cansa():
    cosas = Cosas({"objetos": [{"clave": "maleta", "lo_tiene": "Fermín", "esta_en": ""}]})
    escenas = [{"que_pasa": "Irene abre la maleta."}, {"que_pasa": "Fermín esconde la Maleta."}]
    assert cosas.contar(escenas) == [
        "«maleta» lo lleva Fermín.",
        "En esta escena no sale «maleta», que ya ha salido en las dos últimas.",
    ]


def test_nadie_se_llama_testigo():
    class Bautiza:
        def datos(self, _mensajes, esquema, _tope):
            assert list(esquema["properties"]) == ["Testigo", "Niño"]
            return {"Niño": "Mateo", "Testigo": "Irene"}  # Irene ya hay una

    plan = {
        "personajes": [{"nombre": "Irene"}, {"nombre": "Testigo", "quien_es": "vio al Niño"}],
        "ausentes": [{"nombre": "Niño", "quien_es": "un niño"}],
        "secretos": [{"que": "La ropa es del Niño, y el Niño vive"}],
    }
    con_nombre = armazon.bautizar(plan, Bautiza())
    assert con_nombre["ausentes"] == [{"nombre": "Mateo", "quien_es": "un niño"}]
    assert con_nombre["secretos"][0]["que"] == "La ropa es de Mateo, y Mateo vive"
    assert con_nombre["personajes"][1] == {"nombre": "Testigo", "quien_es": "vio a Mateo"}


@pytest.mark.parametrize("oficio, genero", [(CUENTISTA, "genero relato"), (GUIONISTA, "genero guion")])
def test_lo_que_no_se_parte_va_todo_junto(planea, oficio, genero):
    propuesta, _ = planea(oficio, Idea(IDEA.texto, 12), genero=genero)
    assert [len(capitulo["escenas"]) for capitulo in propuesta.plan["capitulos"]] == [12]
    if oficio is GUIONISTA:
        assert {escena["donde_es"] for escena in escenas_de(propuesta.plan)} == {"interior", "exterior"}


def test_uno_corto_se_pide_de_una_vez():
    forma = armazon.esquema(NOVELISTA.esquema, IDEA)["properties"]
    assert (forma["personajes"]["minItems"], forma["lugares"]["minItems"]) == (6, 8)
    assert "El libro tendrá 5 capítulos de 4 escenas cada uno." in NOVELISTA.encargar(IDEA)
    assert "El libro tendrá 6 escenas en 2 capítulos." in NOVELISTA.encargar(Idea("x", escenas=6))


def test_nadie_ve_lo_que_paso_antes_de_nacer(planea):
    """Rosario, de 1965, «vio a la maestra» en 1962."""
    _, modelo = planea(NOVELISTA)
    pedido = next(p[0][1]["content"] for p in modelo.pedidos if "TODO PASA AQUÍ" in str(p))
    assert "TODO PASA AQUÍ: Mundo" in pedido and "en 1962 tenía " in pedido and "Todavía no se puede saber: " in pedido
    assert "no había nacido y no pudo ver nada" in que_edad(1965, [1962]) and que_edad(0, [1962]) == ""


def test_quien_falta_no_cuenta_y_se_anade_gente():
    """De seis, dos eran la muerta y su hijo: quedaban cuatro para veinte escenas."""

    class Anade:
        def datos(self, mensajes, _esquema, _tope):
            assert mensajes[1]["content"].endswith("Añade 5.")
            otros = [{"nombre": nombre, "edad": 30} for nombre in ("Lucía", "Tomás", "Alba")]
            return {"personajes": otros}

    irene, lucia = {"nombre": "Irene", "edad": 42}, {"nombre": "Lucía", "edad": 24}
    antes = {"empieza": "1989-07-01", "personajes": [irene, lucia], "ausentes": [{"nombre": "Lucía", "nace": 1938}]}
    despues = armazon.cerrar(antes, IDEA, Anade())
    assert [(uno["nombre"], uno["nace"]) for uno in despues["personajes"]] == [
        ("Irene", 1947),
        ("Tomás", 1959),
        ("Alba", 1959),
    ]
    assert despues["ausentes"] == antes["ausentes"]


class Terco(AlAzar):
    """Contesta lo que se le diga, por orden, y luego al azar. De cada escena, primero lo que pasa, y después lo demás."""

    def __init__(self, *dichas):
        super().__init__()
        self.dichas, self.dicha = list(dichas), {}

    def datos(self, mensajes, forma, *_):
        self.pedidos.append((mensajes, forma))
        if "fecha" not in forma.get("properties", ()):  # lo demás es de la misma escena
            self.dicha = self.dichas.pop(0) if self.dichas else {}
        campos = forma.get("properties", ("ademas", "que_pasa"))  # sin ellos, elige entre situaciones
        return {**self.algo(forma), **{campo: que for campo, que in self.dicha.items() if campo in campos}}

    def es_lo_mismo(self, _antes, _ahora):
        return False

    def sabe_lo_que_no_vio(self, _quien, _escena, _sin_estar):
        return False

    def acaba_como_se_decidio(self, _escena, _decidido):
        return True

    def hace_lo_pedido(self, _escena, _paso):
        return True

    def se_contradice(self, escena):
        return "rechaza el billete, guarda el dinero" in escena

    def cada_uno_con_lo_suyo(self, _escena, _donde):
        return True

    def pasa_en(self, *_):
        return True


NIEGA = "Irene visita a Damián para pedirle el nombre de quien detuvo a Lucía. Damián se niega a hablar y mira el acta."


def _escaleta(modelo):
    gente = [{"nombre": nombre} for nombre in ("Irene", "Damián", "Rosario", "Fermín")]
    plan = {"personajes": gente, "objetos": [{"clave": "acta", "lo_tiene": "Damián"}]}
    toca = [{"secretos": [], "plantea": [], "responde": []}] * 4
    return Escaleta(plan, toca, NOVELISTA.esquema, "", "", modelo, 1)


PEROS = "Aquí alguien hacía|Esto ya ha pasado|En este lugar ya|En algo decía|Así pasaría|Aquí no está|Que lo enseñe|Irene no está"


def _que_se_le_dijo(modelo):
    """Lo último de cada vez que se le pide lo que pasa en una escena, si es un reproche."""
    ultimas = [mensajes[1]["content"].split("\n")[-1] for mensajes, forma in modelo.pedidos if "anyOf" in forma]
    return [ultima if re.search(PEROS, ultima) else "" for ultima in ultimas]


def _capitulo(*pasos):
    pasos = [
        {"donde": lugar, "quien": quien[0] if quien else "Irene", "que": que, "sin_el": False}
        for lugar, que, *quien in pasos
    ]
    return {"titulo": "x", "desde": "1989-07-01", "pasos": pasos, "acaba": "Así."}


def test_si_cuenta_lo_que_ya_ha_pasado_se_le_pide_otra_cosa():
    """Dos escenas seguidas de «se niega a hablar y se limita a mirar el acta»."""
    otra_vez = NIEGA.replace("visita a Damián", "busca a Damián en la plaza")
    dichas = [
        {"que_pasa": NIEGA, "ademas": ["Damián"]},
        {"que_pasa": otra_vez, "ademas": ["Damián"]},
        {"que_pasa": "Irene quema el acta.", "ademas": ["Rosario"]},
    ]
    modelo = Terco(*dichas)
    escenas = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno."), ("Plaza", "Otro.")))
    assert [escena["que_pasa"] for escena in escenas] == [NIEGA, "Irene quema el acta."]
    assert _que_se_le_dijo(modelo) == ["", "", f"Esto ya ha pasado, y ahora pasa otra cosa: {NIEGA}"]


def test_una_escena_que_se_contradice_se_pide_otra_vez():
    """Tal cual salió: Mateo rechazaba el billete y se lo guardaba, y así quedó escrito en el libro."""
    mala = "Irene le ofrece cien pesos a Fermín. Fermín rechaza el billete, guarda el dinero y le da la llave."
    buena = "Irene le ofrece cien pesos a Fermín. Fermín los rechaza y le da la llave."
    modelo = Terco({"que_pasa": mala, "ademas": ["Fermín"]}, {"que_pasa": buena, "ademas": ["Fermín"]})
    [escena] = _escaleta(modelo).las_de(_capitulo(("Casa", "Irene consigue la llave.")))
    assert escena["que_pasa"] == buena
    assert _que_se_le_dijo(modelo)[1].startswith("Aquí alguien hacía una cosa y también la contraria")


def test_lo_que_hace_uno_no_lo_hace_otro():
    """El paso decía «se cuela en el aula», sin decir que era Hugo, y la escena se lo daba siempre a la protagonista."""
    assert _con_su_nombre({"quien": "Hugo", "que": "Se cuela en el aula."})["que"] == "Hugo se cuela en el aula."
    assert _con_su_nombre({"quien": "Hugo", "que": "En el aula, Hugo busca."})["que"] == "En el aula, Hugo busca."
    cuela = "Irene entra en el aula, y ve a Damián."
    modelo = Terco({"que_pasa": cuela}, {"que_pasa": "Damián quema los papeles.", "ademas": []})
    capitulo = _capitulo(("Casa", "Damián quema los papeles.", "Damián"))
    capitulo["pasos"][0]["sin_el"] = True
    [escena] = _escaleta(modelo).las_de(capitulo)
    assert modelo.pedidos[1][0][1]["content"].endswith("Irene no está en esta escena, ni se entera: lo hace Damián.")
    assert escena["presentes"] == ["Damián"]


def test_si_dice_lo_contrario_de_su_paso_se_le_repite():
    """El paso decía que la maleta era del colegio, y la escena, que era de la familia."""
    al_reves = {"que_pasa": "El papel dice que es de la familia.", "ademas": ["Rosario"]}
    modelo = Terco(al_reves, {**al_reves, "que_pasa": "El papel dice que es del colegio."})
    modelo.hace_lo_pedido = lambda escena, paso: "colegio" in escena
    [escena] = _escaleta(modelo).las_de(_capitulo(("Casa", "La maleta es del colegio.")))
    assert escena["que_pasa"] == "El papel dice que es del colegio."
    assert "que es esto: La maleta es del colegio." in modelo.pedidos[1][0][1]["content"]


def test_lo_que_no_pasa_en_su_sitio_se_le_repite():
    """Irene entraba «en la oficina de Damián», que está en la harinera, y la escena decía que en la estación."""
    en_la_oficina = {"que_pasa": "Irene entra en la oficina de Damián.", "ademas": ["Damián"]}
    modelo, preguntado = Terco(en_la_oficina, {**en_la_oficina, "que_pasa": "Irene espera a Damián en el andén."}), []
    modelo.pasa_en = lambda *que: preguntado.append(que) or "andén" in que[0]
    [escena] = _escaleta(modelo).las_de(_capitulo(("Estación", "Uno.")))
    assert escena["que_pasa"] == "Irene espera a Damián en el andén." and preguntado[0][1] == "Estación"
    assert "Así pasaría en otro sitio, y pasa en Estación" in modelo.pedidos[1][0][1]["content"]


def _pedidos(modelo):
    return [mensajes[-1]["content"] for mensajes, _ in modelo.pedidos]


def test_la_misma_frase_no_hace_falta_preguntarla():
    """Bruno recibía el sobre en la quince y en la dieciocho, con las mismas palabras, y el modelo decía que no era lo mismo."""
    recibe = "Bruno recibe de Tomás el sobre con las copias de las coordenadas y lo guarda en su saco."
    antes, ahora = f"{recibe} Bruno le paga en efectivo.", f"{recibe} Bruno quema los planos en un barril."
    modelo = SimpleNamespace(es_lo_mismo=lambda *_: False)
    assert ya_hechos([{"que": ahora}], [antes], modelo) == [antes]
    assert ya_hechos([{"que": "Bruno lo guarda. Quema los planos en un barril."}], [antes], modelo) == []


def test_en_dos_capitulos_no_se_hace_lo_mismo(planea):
    """Damián quemaba unas facturas, y un capítulo después, un acta, con el mismo mechero."""
    comparados = []

    def es_lo_mismo(_modelo, antes, ahora):
        comparados.append((antes, ahora))
        return len(comparados) == 7  # el primer capítulo se compara consigo mismo seis veces; esta es del segundo

    pedidos = _pedidos(planea(NOVELISTA, es_lo_mismo=es_lo_mismo)[1])
    (otra_vez,) = [pide for pide in pedidos if "no puede volver a pasar" in pide]
    assert "EL CAPÍTULO 2 DE 5" in otra_vez and otra_vez.endswith(comparados[6][0])


def test_solo_se_comparan_los_pasos_que_se_parecen():
    """Por todas las parejas de un libro eran diez minutos de preguntas."""
    hechos = [
        "Damián quema las facturas con un mechero",
        "Hugo salta la tapia",
        "Irene pesa el trigo",
        "Rosario pinta el aula",
    ]
    comparados = []
    modelo = SimpleNamespace(es_lo_mismo=lambda antes, _: comparados.append(antes) or "quema" in antes)
    pasos = [{"que": "Damián saca el acta y la quema con su mechero"}]
    assert ya_hechos(pasos, hechos, modelo) == [hechos[0]] == comparados  # con los demás no comparte casi nada


def test_si_todas_repiten_se_queda_la_que_menos(planea):
    propuesta, modelo = planea(NOVELISTA, es_lo_mismo=lambda *_: True)
    capitulos = [pide for pide in _pedidos(modelo) if "AHORA, EL CAPÍTULO 2 DE 5" in pide]
    assert len(capitulos) == 3 and propuesta.problemas == []


def test_un_capitulo_no_vuelve_a_los_sitios_del_anterior():
    """Estación, harinera, plaza y casa, en ese orden, en los tres primeros capítulos."""
    plan = {"lugares": [{"nombre": lugar} for lugar in "ABCDEFGH"]}
    capitulos = []
    for _ in range(3):
        elige = [suyos[0] for suyos in _donde_puede_ser(plan, capitulos, 5, 4)]
        capitulos.append({"pasos": [{"donde": lugar} for lugar in elige]})
    primero, segundo, tercero = [[paso["donde"] for paso in uno["pasos"]] for uno in capitulos]
    assert not set(primero) & set(segundo) and not set(segundo) & set(tercero) and primero != tercero


def test_los_parientes_de_quien_falta_se_declaran():
    relacion = {"de": "Rosario", "es": "hija de", "de_quien": "Lucía"}
    plan = {
        "personajes": [{"nombre": "Rosario"}],
        "ausentes": [{"nombre": "Lucía"}],
        "relaciones": [relacion, {**relacion, "de_quien": "Nadie"}],
    }
    assert asentar(plan, IDEA)["relaciones"] == [relacion]


def test_nadie_tiene_un_hijo_a_los_trece():
    plan = {
        "personajes": [
            {"nombre": "Irene", "nace": 1947},
            {"nombre": "Rosario", "nace": 1951},
            {"nombre": "Marta", "nace": 1960},
        ],
        "ausentes": [{"nombre": "Lucía", "nace": 1938}],
        "relaciones": [
            {"de": "Rosario", "es": "hija de", "de_quien": "Lucía"},
            {"de": "Irene", "es": "madre", "de_quien": "Marta"},
        ],
    }
    _con_edad_de_ser_padres(plan)
    assert plan["ausentes"][0]["nace"] == 1931
    assert [ficha["nace"] for ficha in plan["personajes"]] == [1947, 1951, 1967]


def test_la_ultima_escena_cierra_el_libro(planea):
    """Acababa con otra confesión, y sin saber qué hacía Irene con la maleta."""
    propuesta, modelo = planea(NOVELISTA)
    ultima, de_antes = escenas_de(propuesta.plan)[-1], escenas_de(propuesta.plan)[-2]
    assert not ultima["responde"] and not ultima["revelaciones"] and de_antes["responde"]
    finales = [pide for pide in _pedidos(modelo) if "Con esto acaba el libro" in pide]
    assert len(finales) == 2 and "EL CAPÍTULO 5 DE 5" in finales[0] and "LA ESCENA 20 DE 20" in finales[1]


def test_lo_que_ocurre_alrededor_no_se_repite():
    """En siete de veinte escenas, el viento golpeaba algo."""
    dichas = [
        {"que_pasa": "Irene abre el acta.", "ademas": ["Damián"], "mientras": "El viento golpea los cristales"},
        {"que_pasa": "Irene cose un botón.", "ademas": ["Rosario"], "mientras": "el viento mueve unas láminas"},
        {"mientras": "Un gato persigue una lagartija"},
    ]
    modelo = Terco(*dichas)
    escenas = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno."), ("Plaza", "Otro.")))
    assert [escena["mientras"] for escena in escenas] == [dichas[0]["mientras"], "Un gato persigue una lagartija"]
    assert any("ya ha ocurrido esto" in pide for pide in _pedidos(modelo))


@pytest.mark.parametrize(
    "que_pasa, quienes",
    [
        ("Irene entrega la maleta, el billete y la llave a Rosario.", ["Irene", "Rosario"]),
        ("Irene saca la carta y se la muestra a Damián.", ["Irene", "Damián"]),
        ("Irene intercepta a Damián en la calle y le arrebata la mochila.", ["Irene", "Damián"]),
        ("Damián teme a Irene. Quema la carta que ella iba a dar a Rosario.", ["Damián"]),
        ("Irene confiesa que vio a Rosario, y pregunta quién siguió a Damián.", ["Irene"]),
        ("Irene cuenta los billetes; se los quedará a cambio de nada.", ["Irene"]),
    ],
)
def test_quien_recibe_algo_tambien_esta(que_pasa, quienes):
    assert _los_que_actuan(que_pasa, ["Irene", "Rosario", "Damián"]) == quienes


def test_un_adorno_a_medias_no_tira_el_plan():
    """Se pasó de largo contando lo que ocurría alrededor, y se perdieron quince minutos de plan."""
    viento = {"ademas": ["Damián", "Rosario"], "mientras": "El viento golpea los cristales"}
    modelo = Terco({**viento, "que_pasa": "Irene abre el acta."}, {**viento, "que_pasa": "Irene cose un botón."})
    entero = modelo.datos
    modelo.datos = lambda mensajes, forma, *_: (
        {} if set(forma.get("properties", ())) == {"mientras"} else entero(mensajes, forma)
    )
    escenas = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno."), ("Plaza", "Otro.")))
    assert [escena["mientras"] for escena in escenas] == [viento["mientras"], ""]


def test_si_cuenta_la_escena_de_otro_se_le_dice_de_quien_era():
    """Ezequiel se sentaba en la iglesia, y contaba la que venía después: Julia y Bruno, en la oficina."""
    de_otros = {"que_pasa": "Rosario le da a Fermín el registro.", "ademas": ["Rosario", "Fermín"]}
    modelo = Terco(de_otros, {"que_pasa": "Irene se sienta en el banco.", "ademas": []})
    [escena] = _escaleta(modelo).las_de(_capitulo(("Casa", "Irene se sienta.")))
    assert escena["que_pasa"] == "Irene se sienta en el banco."
    primera, segunda, *_ = [mensajes[1]["content"] for mensajes, _ in modelo.pedidos]
    assert primera.endswith("Esta escena es en Casa, y es de Irene. Lo que pasa en ella: Irene se sienta.")
    assert segunda.endswith("Esa no es la escena que se pedía. Es de Irene, que ni sale: Irene se sienta.")


def test_si_no_hace_caso_no_se_le_insiste_mas():
    """La tercera vez salió bien una de ocho."""
    modelo = Terco(*[{"que_pasa": f"Irene cava {uno}.", "ademas": ["Damián"]} for uno in ("más", "aún", "ya")])
    modelo.hace_lo_pedido = lambda *_: False
    _escaleta(modelo).las_de(_capitulo(("Casa", "Uno.")))
    assert len([forma for _, forma in modelo.pedidos if "anyOf" in forma]) == 2


def test_cada_cosa_se_sabe_en_su_paso_ni_antes_ni_sin_decirla():
    """En la tercera escena ya se veía quién no estaba en la mina, y en la que lo respondía nadie decía nada."""
    plan = {
        "secretos": [{"clave": "aviso", "que": "la galería estaba marcada"}],
        "preguntas": [{"clave": "quien", "pregunta": "¿Quién fue?", "respuesta": "Bruno."}],
    }
    nada = {"secretos": [], "responde": []}
    toca = [nada, {**nada, "secretos": ["aviso"]}, {**nada, "responde": ["quien"]}]
    pasos = [
        {"quien": "Julia", "donde": "Mina", "que": "Julia ve que la galería estaba marcada."},
        {"quien": "Julia", "donde": "Casa", "que": "Julia lee la hoja."},
        {"quien": "Julia", "donde": "Plaza", "que": "Julia se entera: ¿Quién fue? Bruno."},
    ]
    modelo = SimpleNamespace(
        delata=lambda que, dicho: dicho in que,
        deja_dicho=lambda que, dicho: dicho in que,
        datos=lambda *_: {"que": "Julia baja a la mina con una linterna."},
    )
    poner_a_su_tiempo(plan, pasos, toca, modelo)
    assert [paso["que"] for paso in pasos] == [
        "Julia baja a la mina con una linterna.",
        "Julia lee la hoja. Y aquí se sabe esto: la galería estaba marcada",
        "Julia se entera: ¿Quién fue? Bruno.",
    ]


def test_el_libro_lo_cierra_el_protagonista(planea):
    """Acababa con el gerente delante de la lápida, y Julia ni salía."""
    propuesta, _ = planea(NOVELISTA)
    assert propuesta.plan["personajes"][0]["nombre"] == escenas_de(propuesta.plan)[-1]["presentes"][0]


def test_si_el_paso_no_cuadra_con_quien_lleva_la_cosa_se_le_avisa():
    """Mateo dejaba en el banco la libreta que llevaba Julia."""
    cosas = Cosas({"objetos": [{"clave": "libreta", "lo_tiene": "Julia"}]})
    deja = {"donde": "Taller", "quien": "Mateo", "que": "Mateo deja la libreta en el banco."}
    assert cosas.no_cuadran(deja) == ["Pero ahora «libreta» lo lleva Julia. Cuéntalo de forma que cuadre con eso."]
    assert cosas.no_cuadran({**deja, "quien": "Julia"}) == cosas.no_cuadran({**deja, "que": "Mateo cava."}) == []


def test_quien_hace_algo_en_la_escena_esta_en_ella():
    modelo = Terco(*[{"que_pasa": "Irene lee. Rosario entra en la plaza.", "ademas": ["Damián"]}] * 3)
    [escena] = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno.")))
    assert _que_se_le_dijo(modelo) == [""] and escena["presentes"] == ["Irene", "Damián", "Rosario"]


def test_nadie_ensena_lo_que_lleva_otro():
    """Hugo le había quitado el cuaderno, y tres escenas después lo enseñaba ella."""
    ensena = {"que_pasa": "Irene enseña el acta.", "ademas": ["Rosario"]}
    modelo, preguntado = Terco(ensena, {**ensena, "que_pasa": "Irene jura que la vio."}), []
    modelo.cada_uno_con_lo_suyo = lambda *que: preguntado.append(que)
    [escena] = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno.")))
    assert preguntado == [
        ("Irene enseña el acta.", "«acta» lo lleva Damián.")
    ]  # la otra no nombra nada que lleve alguien
    assert _que_se_le_dijo(modelo) == ["", "«acta» lo lleva Damián. Aquí no está: que hablen de ello, o que no salga."]
    assert escena["que_pasa"] == "Irene jura que la vio."


def test_la_escena_dice_lo_que_se_tiene_que_saber_en_ella():
    """Se respondía quién faltaba en la mina, y lo que pasaba era que Mateo se negaba a soltar la libreta."""
    calla, cuenta = "Irene pide el acta, y no se la dan.", "Damián confiesa a Irene que escribió el acta él."
    modelo = Terco({"que_pasa": calla, "ademas": ["Damián"]}, {"que_pasa": cuenta, "ademas": ["Damián"]})
    modelo.deja_dicho = lambda escena, dicho: dicho == "¿Quién? La escribió Damián." and "escribió" in escena
    escaleta = _escaleta(modelo)
    escaleta.plan["preguntas"] = [{"clave": "autor", "pregunta": "¿Quién?", "respuesta": "La escribió Damián."}]
    escaleta.toca = [{"secretos": [], "plantea": [], "responde": ["autor"]}]
    [escena] = escaleta.las_de(_capitulo(("Casa", "Uno.")))
    assert escena["que_pasa"] == cuenta
    assert "se tiene que saber esto, y cómo se sabe: ¿Quién? La escribió Damián." in modelo.pedidos[1][0][1]["content"]


def test_cada_uno_se_llama_por_su_nombre_de_pila():
    """De «Don Julián» se quedaba con «Don», y de «Mateo 'El Mudo'» no se sabía que estaba en la escena."""
    plan = {
        "personajes": [{"nombre": "Amparo"}, {"nombre": "Mateo 'El Mudo'"}, {"nombre": "Don Hilario"}],
        "ausentes": [{"nombre": "Ana Ruiz"}, {"nombre": "Ana Soler"}],
        "objetos": [{"clave": "libreta", "lo_tiene": "Mateo 'El Mudo'"}],
    }
    nuevo = armazon.con_nombre_de_pila(plan)
    assert [uno["nombre"] for uno in nuevo["personajes"]] == ["Amparo", "Mateo", "Hilario"]
    assert [uno["nombre"] for uno in nuevo["ausentes"]] == ["Ana Ruiz", "Ana Soler"]  # si no, serían la misma
    assert nuevo["objetos"][0]["lo_tiene"] == "Mateo"
    papel = {"personajes": [{"nombre": "Patrón", "nace": 1890}], "ausentes": []}
    con = lambda dicho: armazon.bautizar(papel, SimpleNamespace(datos=lambda *_: {"Patrón": dicho}))
    assert (
        con("Don Julián")["personajes"][0]["nombre"] == "Julián" and con("Don")["personajes"][0]["nombre"] == "Patrón"
    )


def test_lo_que_se_ha_visto_en_una_escena_no_cambio_de_manos_antes():
    """Nicanor se llevaba el papel en la 18, y para que Mateo lo tuviera en la 20 se apuntaba que se lo había dado en la 15."""
    cosas = Cosas({"objetos": [{"clave": "papel", "lo_tiene": "Nicanor"}]})
    escenas = [
        {"lugar": "Puerto", "presentes": ["Nicanor", "Mateo"], "que_pasa": "Nicanor paga a Mateo.", "objetos": []},
        {"lugar": "Cabina", "presentes": ["Nicanor"], "que_pasa": "Nicanor guarda el papel.", "objetos": []},
    ]
    quema = {"lugar": "Casa", "presentes": ["Mateo"], "que_pasa": "Mateo quema el papel."}
    assert cosas.quien_la_trajo("papel", quema, escenas) == (0, "Mateo")
    cosas.mover({**escenas[1], "al_acabar": {"papel": IGUAL}}, 1)
    assert cosas.quien_la_trajo("papel", quema, escenas) is None


def test_si_nadie_la_da_ni_la_coge_la_cosa_sigue_donde_estaba():
    """Amparo ponía el papel en la mesa, y al acabar lo tenía uno que solo miraba desde la pared."""
    cosas = Cosas({"objetos": [{"clave": "papel", "lo_tiene": "Amparo"}]})
    escena = {
        "lugar": "Cabina",
        "presentes": ["Amparo", "Mateo"],
        "que_pasa": "Amparo pone el papel en la mesa. Mateo mira.",
    }
    assert cosas.forma(escena)["papel"]["enum"] == [IGUAL, AQUI, "Amparo"]
    se_lo_da = {**escena, "que_pasa": "Amparo saca el papel. Mateo se lo guarda."}
    assert cosas.forma(se_lo_da)["papel"]["enum"] == [IGUAL, AQUI, "Amparo", "Mateo"]


def test_la_oficina_de_la_cooperativa_no_es_la_del_cine():
    preguntado = []
    modelo = SimpleNamespace(
        pasa_en=lambda *_: True, esta_en=lambda dicho, *_: preguntado.append(dicho) or "cooperativa" not in dicho
    )
    sitios = Sitios({"lugares": [{"nombre": "Variedades"}, {"nombre": "Oficina", "dentro_de": "Variedades"}]}, modelo)
    assert not sitios.cabe("Amparo entra en la oficina de la cooperativa.", "Oficina")
    assert sitios.cabe("Amparo entra en la oficina de su tío.", "Oficina") and sitios.cabe("Amparo entra.", "Oficina")
    assert preguntado == ["la oficina de la cooperativa", "la oficina de su tio"]


def test_nadie_coge_lo_que_tiene_quien_no_esta():
    """El modelo daba por bueno que Nicanor se guardara la copia que llevaba Amparo."""
    cosas = Cosas({"objetos": [{"clave": "copia", "lo_tiene": "Amparo"}]})
    solo = {"lugar": "Casa", "presentes": ["Nicanor"], "que_pasa": "Nicanor guarda la copia en su saco."}
    assert cosas.la_coge_sin_estar("copia", solo)
    assert not cosas.la_coge_sin_estar(
        "copia", {**solo, "que_pasa": "Nicanor habla de la copia con el guardia del saco."}
    )
    assert not cosas.la_coge_sin_estar(
        "copia", {**solo, "que_pasa": "Nicanor encuentra el sobre roto, pero la copia no está."}
    )
    assert not cosas.la_coge_sin_estar("copia", {**solo, "presentes": ["Nicanor", "Amparo"]})


def test_lo_que_ensena_su_dueno_no_se_pregunta():
    cosas = Cosas({"objetos": [{"clave": "cuaderno", "lo_tiene": "Amparo"}]})
    escena = {"lugar": "Cabina", "presentes": ["Amparo", "Nicanor"], "que_pasa": "Amparo pone en la mesa el cuaderno."}
    assert not [*cosas.sospechosas(escena)]
    assert [*cosas.sospechosas({**escena, "que_pasa": "Nicanor pone en la mesa el cuaderno."})]


def test_quien_ya_ha_muerto_no_sale():
    """Don Hilario había muerto antes del libro, y en la quinta escena cobraba en el muelle."""
    gente = [{"nombre": nombre, "quien_es": "x"} for nombre in ("Hilario", "Amparo", "Chucho")]
    modelo = SimpleNamespace(ya_habia_muerto=lambda quien, _es, _idea: quien == "Hilario")
    queda = armazon._sin_los_muertos({"personajes": [gente[1], gente[0], gente[2]], "ausentes": []}, "idea", modelo)
    assert [uno["nombre"] for uno in queda["personajes"]] == ["Amparo", "Chucho"]
    assert [uno["nombre"] for uno in queda["ausentes"]] == ["Hilario"]


def test_el_protagonista_no_empieza_sabiendo_lo_que_va_a_averiguar():
    """Si la idea dice que lo esconde él, sí."""
    for lo_esconde, saben in ((False, ["Nicanor"]), (True, ["Amparo", "Nicanor"])):
        plan = {
            "personajes": [{"nombre": "Amparo"}, {"nombre": "Nicanor"}],
            "secretos": [{"clave": "lancha", "que": "llegó a puerto", "lo_saben_al_empezar": ["Amparo", "Nicanor"]}],
        }
        _sin_saberlo_ya(plan, "idea", SimpleNamespace(ya_lo_sabia=lambda *_, lo=lo_esconde: lo))
        assert plan["secretos"][0]["lo_saben_al_empezar"] == saben


def test_el_libro_no_acaba_al_reves_de_lo_decidido():
    """Amparo decidía denunciar el robo, y en la última escena firmaba la venta del cine."""
    firma, cuelga = "Irene firma la venta y se va.", "Irene cuelga el cartel de la función."
    modelo = Terco({"que_pasa": firma, "ademas": []}, {"que_pasa": cuelga, "ademas": []})
    modelo.deja_dicho = lambda *_: True
    modelo.acaba_como_se_decidio = lambda escena, decidido: decidido == "¿Venderá? No vende." and escena != firma
    escaleta = _escaleta(modelo)
    escaleta.plan["preguntas"] = [{"clave": "venta", "pregunta": "¿Venderá?", "respuesta": "No vende."}]
    escaleta.toca = [{"secretos": [], "plantea": [], "responde": []}]
    [escena] = escaleta.las_de(_capitulo(("Casa", "Uno.")))
    assert escena["que_pasa"] == cuelga
    assert "Lo que ha decidido, y no hace lo contrario: ¿Venderá? No vende." in modelo.pedidos[0][0][1]["content"]
    assert "acaba al revés de lo que se había decidido, que es esto: ¿Venderá?" in modelo.pedidos[1][0][1]["content"]


def test_lo_que_cambia_de_manos_se_sigue_aunque_no_este_en_el_plan():
    """Nicanor se llevaba la libreta del telegrafista, y seis escenas después la abría el telegrafista."""
    cosas = Cosas({"objetos": [{"clave": "rollo", "lo_tiene": "Amparo"}]})
    se_la_da = {
        "que_pasa": "Lázaro saca una vieja libreta y se la entrega a Nicanor.",
        "presentes": ["Lázaro", "Nicanor"],
    }
    assert cosas.dudan(se_la_da) and not cosas.dudan({**se_la_da, "que_pasa": "Lázaro abre una libreta."})
    dichas = [
        {"que": "una vieja libreta desgastada", "de": "Lázaro", "a": "Nicanor"},
        {"que": "sobre", "de": "Lázaro", "a": "Nicanor"},  # «sobre la mesa»
        {"que": "maletín", "de": "Lázaro", "a": "Nicanor"},  # ni sale
        {"que": "rollo", "de": "Lázaro", "a": "Nicanor"},  # ese ya se sigue
    ]
    assert cosas.apuntar(dichas, se_la_da, 2) == [
        {"accion": "da", "quien": "Lázaro", "objeto": "libreta", "a": "Nicanor"}
    ]
    assert cosas.nuevas == [{"clave": "libreta", "que_es": "", "lo_tiene": "Lázaro", "esta_en": ""}]
    despues = {"que_pasa": "Lázaro abre la libreta.", "presentes": ["Lázaro"], "lugar": "Telégrafo"}
    assert [objeto for objeto, *_ in cosas.sospechosas(despues)] == ["libreta"]


def test_el_plan_no_lleva_palabras_que_no_existen():
    """«Atracaje» salía en el secreto, y de ahí en todo el libro. A un sitio solo se le pone la tilde: puede ser un nombre inventado."""
    plan = {
        "titulo": "El atracaje",
        "lugares": [{"nombre": "Telegrafo"}, {"nombre": "Valdemora"}],
        "secretos": [{"clave": "filme", "que": "Hilario grabó el atracaje"}],
        "objetos": [{"clave": "rollo", "esta_en": "Telegrafo"}],
    }
    buenas = {"atraque", "telégrafo", "vaguada"}
    modelo = SimpleNamespace(
        esta_bien_escrita=lambda palabra, _frase: palabra in {*buenas, "grabó"},
        suena_raro=lambda _frase: False,
        datos=lambda mensajes, *_: next(
            {"palabra": buena}
            for mala, buena in (("atracaje", "atraque"), ("telegrafo", "telégrafo"), ("valdemora", "vaguada"))
            if f"NO EXISTE: {mala}\n" in mensajes[1]["content"]
        ),
    )
    nuevo = escribir_bien(plan, Idea("Un cine de pueblo."), modelo)
    assert nuevo["secretos"][0]["que"] == "Hilario grabó el atraque"
    assert nuevo["lugares"] == [{"nombre": "Telégrafo"}, {"nombre": "Valdemora"}]
    assert nuevo["objetos"][0]["esta_en"] == "Telégrafo" and nuevo["titulo"] == "El atraque"


def test_los_nombres_que_inventa_la_ia_van_bien_escritos():
    """«Eustakio» salía en todo el libro. El autor puede llamar a los suyos como quiera, y otro nombre no es el mismo mejor escrito."""
    plan = {
        "personajes": [{"nombre": "Don Eustakio Ruiz"}, {"nombre": "Tomas"}, {"nombre": "Elbira"}, {"nombre": "Ana"}],
        "lugares": [],
        "secretos": [{"clave": "agua", "que": "Eustakio mintió en las tomas de agua"}],
    }
    dice = {"Eustakio": "Eustaquio", "Tomas": "Tomás", "Elbira": "Elvira", "Ruiz": "Ramírez", "Ana": "Anna"}
    modelo = SimpleNamespace(
        esta_bien_escrita=lambda *_: True,
        datos=lambda mensajes, *_: {"nombre": dice[mensajes[1]["content"].removeprefix("NOMBRE: ")]},
    )
    nuevo = escribir_bien(plan, Idea("Elbira vuelve al pueblo con Ana."), modelo)
    assert [uno["nombre"] for uno in nuevo["personajes"]] == ["Don Eustaquio Ruiz", "Tomás", "Elbira", "Ana"]
    assert nuevo["secretos"][0]["que"] == "Eustaquio mintió en las tomas de agua"


@pytest.mark.parametrize(
    ("uno", "otro", "igual"),
    [
        ("Balentina", "Valentina", True),
        ("Sesilia", "Cecilia", True),
        ("Hermenejildo", "Hermenegildo", True),
        ("Yerena", "Llerena", True),
        ("Nuño", "Nuno", False),
        ("Chelo", "Celo", False),
        ("Julia", "Julián", False),
    ],
)
def test_dos_nombres_que_suenan_igual(uno, otro, igual):
    assert (suena(uno) == suena(otro)) is igual


def test_el_protagonista_no_sabe_lo_que_no_ha_visto():
    """Julia escribía sobre las facturas que Bruno había quemado a solas. A los demás no se les pregunta: vivieron parte de la historia."""
    quema, sabe, no_sabe = "Damián quema el acta.", "Irene escribe que Damián quemó el acta.", "Irene cava en el patio."
    modelo = Terco(
        {"que_pasa": quema, "ademas": ["Rosario"]},
        {"que_pasa": sabe, "ademas": []},
        {"que_pasa": no_sabe, "ademas": []},
    )
    preguntas = []
    modelo.sabe_lo_que_no_vio = lambda *que: preguntas.append(que) or que[1] == sabe
    escenas = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno.", "Damián"), ("Patio", "Dos.")))
    assert [escena["que_pasa"] for escena in escenas] == [quema, no_sabe]
    assert preguntas == [("Irene", sabe, [quema]), ("Irene", no_sabe, [quema])]
    assert any(
        f"Irene no estaba cuando pasó esto, y no cuenta con ello como si lo supiera: {quema}" in str(p)
        for p in modelo.pedidos
    )


def test_lo_que_se_descubre_lo_descubre_el_protagonista(planea):
    """A la galería iba el ayudante del gerente, a solas, y era él quien descubría que alguien había borrado el aviso."""
    propuesta, modelo = planea(NOVELISTA)
    el = propuesta.plan["personajes"][0]["nombre"]
    con_algo = [escena for escena in escenas_de(propuesta.plan) if escena["descubrimientos"] or escena["revelaciones"]]
    assert con_algo and all(el in escena["presentes"] for escena in con_algo)


def test_si_ninguna_vale_se_queda_la_que_menos_falla():
    """A la tercera se quedaba la última, que podía ser la peor de las tres."""
    dichas = [{"que_pasa": que, "ademas": ["Rosario"]} for que in ("Irene cava.", "Irene cose.", "Irene canta.")]
    modelo = Terco(*dichas)
    modelo.hace_lo_pedido = lambda escena, _paso: "cose" in escena
    modelo.pasa_en = lambda *_: False
    [escena] = _escaleta(modelo).las_de(_capitulo(("Casa", "Irene hace algo.")))
    assert escena["que_pasa"] == "Irene cose."


def test_donde_ya_ha_estado_solo_no_se_le_ofrece_estar_solo():
    """Se le pedía tres veces, y las tres volvía a dejar a Julia sola en su casa."""
    modelo = Terco({"que_pasa": "Irene cava.", "ademas": []})
    _escaleta(modelo).las_de(_capitulo(("Casa", "Uno."), ("Plaza", "Otro."), ("Casa", "Más.")))
    [primera, _, tercera] = [forma["anyOf"] for _, forma in modelo.pedidos if "anyOf" in forma][:3]
    assert any("ademas" not in una["properties"] for una in primera)
    assert all(una["properties"]["ademas"]["minItems"] for una in tercera)


def test_dos_escenas_no_se_llaman_igual():
    """«La confesión del capataz», la once y la doce."""
    una = {"titulo": "La confesión", "ademas": ["Damián"]}
    modelo = Terco({**una, "que_pasa": "Irene cava."}, {**una, "que_pasa": "Irene cose."}, {"titulo": "El dobladillo"})
    escenas = _escaleta(modelo).las_de(_capitulo(("Casa", "Uno."), ("Plaza", "Otro.")))
    assert [escena["titulo"] for escena in escenas] == ["La confesión", "El dobladillo"]


def test_cada_paso_en_un_sitio_donde_pueda_pasar():
    """«En la plaza, Julia entra en la caseta»: no hay escena que cumpla las dos cosas."""
    plan = {"lugares": [{"nombre": uno} for uno in ("Plaza", "Caseta", "Taller", "Mina")], "personajes": []}
    en_la_caseta = {"donde": "Plaza", "quien": "Julia", "que": "Julia entra en la caseta."}
    en_el_taller = {"donde": "Mina", "quien": "Julia", "que": "Julia entra en el taller."}

    class Colocada:
        def pasa_en(self, que, donde, *_):
            return donde.lower() in que

        def datos(self, *_):
            return {"que": "Julia para a Ezequiel en la mina."}

    pasos = Sitios(plan, Colocada()).colocar([en_la_caseta, en_el_taller], {"Taller"})
    assert [(paso["donde"], paso["que"]) for paso in pasos] == [
        ("Caseta", "Julia entra en la caseta."),
        ("Mina", "Julia para a Ezequiel en la mina."),
    ]


def test_lo_que_pasa_en_la_caseta_de_la_mina_pasa_en_la_mina():
    """Se le pidió tres veces que Julia, en la caseta, estuviera en la mina."""
    lugares = [{"nombre": "Mina"}, {"nombre": "Caseta", "dentro_de": "Mina"}, {"nombre": "Plaza", "dentro_de": ""}]
    modelo = SimpleNamespace(pasa_en=lambda _que, donde, *_: donde == "Caseta")
    sitios = Sitios({"lugares": lugares}, modelo)
    assert sitios.cabe("Julia entra en la caseta.", "Mina")
    assert not sitios.cabe("Julia entra en la caseta.", "Plaza") and not sitios.cabe("Julia baja al pozo.", "Mina")


def test_el_sitio_que_ya_decia_su_paso_no_se_discute():
    sitios = Sitios({"lugares": [{"nombre": uno} for uno in ("Pueblo", "Casa", "Oficina")]}, None)
    paso = {"donde": "Pueblo", "que": "Julia para a Bruno frente a su casa."}
    assert sitios.lo_dice_su_paso("Julia le enseña la hoja a Bruno en la puerta de su casa.", paso)
    assert not sitios.lo_dice_su_paso("Julia escribe el informe en la oficina.", paso)
    assert not sitios.lo_dice_su_paso("Julia baja al pozo.", paso)


def test_quien_sale_en_la_idea_es_como_lo_cuenta_el_autor():
    """El velador salía de «antiguo ayudante, que vive en la periferia»."""
    idea = "Pregunta a Mateo, el velador, que entonces era un muchacho; a Ana, y a Rosario, que heredó la plaza. Bruno calla."
    gente = [{"nombre": nombre, "quien_es": "vecino"} for nombre in ("Mateo", "Ana", "Rosario", "Bruno")]
    dichos = armazon._como_los_cuenta_el_autor({"personajes": gente}, idea)["personajes"]
    assert [uno["quien_es"] for uno in dichos] == [
        "el velador, que entonces era un muchacho",
        "vecino",
        "vecino, que heredó la plaza",
        "vecino",
    ]


def test_quien_era_un_muchacho_no_tenia_cuarenta():
    mateo = {"nombre": "Mateo", "quien_es": "el velador, que entonces era un muchacho", "nace": 1931}
    plan = {"personajes": [{"nombre": "Julia", "nace": 1962}, mateo]}
    modelo = SimpleNamespace(era_un_muchacho=lambda *_: True, ya_era_adulto=lambda *_: False)
    _con_edad(plan, "En 1971 se hundió la mina. Mateo era un muchacho.", modelo)
    assert [ficha["nace"] for ficha in plan["personajes"]] == [1962, 1957]


def test_la_pregunta_que_decide_el_final_va_la_ultima():
    preguntas = [{"clave": "informe", "pregunta": "¿Qué firma?"}, {"clave": "culpable", "pregunta": "¿Quién fue?"}]
    modelo = SimpleNamespace(cual=lambda *_: 0)
    con_final = armazon._con_su_final({"preguntas": preguntas}, "Una mina.", modelo)
    assert [una["clave"] for una in con_final["preguntas"]] == ["culpable", "informe"]


def test_lo_que_se_descubre_y_lo_que_responde_van_en_la_misma_escena():
    """El capataz confesaba en la once, porque se descubría, y otra vez en la doce, porque se respondía."""
    plan = {
        "secretos": [{"clave": "borrado", "que": "Alguien borró el aviso"}],
        "preguntas": [
            {"clave": "culpable", "pregunta": "¿Quién fue?", "respuesta": "Ezequiel."},
            {"clave": "informe", "pregunta": "¿Qué firma Julia?", "respuesta": "Que no se abra."},
        ],
    }
    toca = lo_que_toca(plan, 5, 4)
    juntas = [n for n, uno in enumerate(toca) if uno["secretos"]]
    assert [n for n, uno in enumerate(toca) if uno["responde"]][-1] == 18
    assert contar_lo_que_toca(plan, toca[18])[-1].endswith("¿Qué firma Julia? Que no se abra.")
    assert all(n % 4 == 3 for n in juntas)


def test_lo_que_va_dentro_de_la_maleta_va_con_ella():
    fichas = [{"clave": "maleta", "lo_tiene": "", "esta_en": "Taller"}]
    fichas.append({"clave": "billete", "lo_tiene": "", "esta_en": "Taller", "dentro": "maleta"})
    cosas = Cosas({"objetos": fichas})

    def pasa(**acaba):
        escena = {"lugar": "Taller", "presentes": ["Irene", "Fermín"], "que_pasa": "", "al_acabar": acaba}
        return [(uno["accion"], uno["objeto"]) for uno in cosas.mover(escena)]

    assert "«billete» va dentro de «maleta»." in cosas.donde()
    assert pasa(maleta="Irene", billete=IGUAL) == [("coge", "maleta"), ("coge", "billete")]
    assert pasa(maleta=IGUAL, billete="Fermín") == [("da", "billete")]
    assert pasa(maleta=AQUI, billete=IGUAL) == [("deja", "maleta")]  # el billete ya no iba en ella


EN_LA_GUERRA = {
    "mundo": "Madrid, en 2024: se paga en euros",
    "empieza": "2024-10-12",
    "personajes": [{"nombre": "Julián", "nace": 1985}, {"nombre": "Mateo", "nace": 1940}],
    "ausentes": [{"nombre": "Lucía", "nace": 1950}, {"nombre": "Andrés", "nace": 1912}],
    "relaciones": [{"de": "Lucía", "es": "madre de", "de_quien": "Julián"}],
    "antes_del_libro": [
        {"que": "Andrés le roba el piano a Lucía", "fecha": "1939-05-12"},
        {"que": "Mateo se jubila", "fecha": "2005-06-30"},
    ],
    "no_cambia": [{"de": "piano", "que": "el recibo", "es": "del 9 de octubre de 2024"}],
    "capitulos": [{"titulo": "I", "escenas": [{"titulo": "El salón", "fecha": "2024-10-12", "que_pasa": "Afina."}]}],
}


class DeOtraEpoca:
    def le_pasa(self, quien, *_):
        return quien == "Lucía"

    def datos(self, mensajes, *_):
        return {"mundo": f"Madrid, en {mensajes[1]['content'][-4:]}: se paga en pesetas"}


def test_el_libro_se_va_a_la_epoca_en_que_caben_las_edades():
    """La guerra se queda donde está. Todos siguen teniendo la edad que tenían, menos quien ya la había vivido."""
    plan = copy.deepcopy(EN_LA_GUERRA)
    epoca.ajustar(plan, "El piano que le robaron a su madre en la guerra.", DeOtraEpoca())
    nacen = {ficha["nombre"]: ficha["nace"] for ficha in plan["personajes"] + plan["ausentes"]}
    assert nacen == {"Julián": 1956, "Mateo": 1911, "Lucía": 1921, "Andrés": 1912}
    assert [suceso["fecha"] for suceso in plan["antes_del_libro"]] == ["1939-05-12", "1976-06-30"]
    assert plan["empieza"] == plan["capitulos"][0]["escenas"][0]["fecha"] == "1995-10-12"
    assert plan["mundo"] == "Madrid, en 1995: se paga en pesetas" and "de 1995" in plan["no_cambia"][0]["es"]


def test_si_el_autor_dice_el_ano_no_se_mueve():
    plan = copy.deepcopy(EN_LA_GUERRA)
    epoca.ajustar(plan, "En 2024, un afinador encuentra el piano de su madre.", DeOtraEpoca())
    assert plan == EN_LA_GUERRA


def test_nadie_tiene_un_hijo_a_los_setenta_anos():
    plan = copy.deepcopy(EN_LA_GUERRA)
    plan["ausentes"][0]["nace"] = 1915  # así ya cabía lo del piano, y lo demás no
    epoca.ajustar(plan, "El piano que le robaron a su madre en la guerra.", DeOtraEpoca())
    lucia, julian = plan["ausentes"][0]["nace"], plan["personajes"][0]["nace"]
    assert (lucia, julian) == (1921, 1951)


@pytest.mark.parametrize(
    "dice, queda",
    [
        ("Otoño de 1978. No le habla hace veinte años y calla.", "Otoño de 1978. No le habla hace veinte años (en 1958) y calla."),
        ("En 2024 vuelve; hace más de treinta y dos años que falta.", "En 2024 vuelve; hace más de treinta y dos años (en 1992) que falta."),
        ("En 2024 abre lo que se cerró hace medio siglo.", "En 2024 abre lo que se cerró hace medio siglo (en 1974)."),
        ("En 2024 abre lo que se cerró hace 40 años, en 1984.", "En 2024 abre lo que se cerró hace 40 años, en 1984."),
        ("En 2024 vuelve; hace muchos años que falta.", "En 2024 vuelve; hace muchos años que falta."),
        ("En 1937 huyó, y vuelve en 1980; hace dos años murió Rosa.", "En 1937 huyó, y vuelve en 1980; hace dos años murió Rosa."),
        ("Vuelve hace dos años.", "Vuelve hace dos años."),
    ],
)  # fmt: skip
def test_hace_veinte_anos_lleva_su_ano(dice, queda):
    """El niño que nadie nombraba hacía veinte años salió muerto en 1976, y el libro era de 1978."""
    assert Idea(dice).entera == queda


def test_si_el_ano_lo_pone_el_plan_se_cuenta_desde_ahi():
    assert con_su_ano("Vuelve al pueblo hace unos cuarenta años.", 2024).endswith("cuarenta años (en 1984).")


def test_el_amigo_del_nino_era_un_nino():
    """El guarda tenía 46 años cuando murió «su amigo», que tenía ocho. Ahora los dos son de la misma edad, y pasó cuando lo eran."""
    plan = {
        "personajes": [{"nombre": "Fermín", "nace": 1938, "quien_es": "el guarda de la obra, que era amigo del niño"}],
        "ausentes": [{"nombre": "Tomás", "nace": 1965, "quien_es": "niño que murió en el pozo"}],
        "antes_del_libro": [
            {"que": "Los vecinos firman", "fecha": "1972-08-14"},
            {"que": "Remedios y Mateo dejan de hablarse", "fecha": "1958-05-20"},
        ],
        "capitulos": [{"escenas": [{"fecha": "1978-10-12", "que_pasa": "Inés encuentra las firmas de 1972."}]}],
    }
    epoca.con_amigos_de_su_edad(plan)
    arreglado = copy.deepcopy(plan)
    assert plan["ausentes"][0]["nace"] == 1938 and plan["personajes"][0]["nace"] == 1938
    assert [suceso["fecha"] for suceso in plan["antes_del_libro"]] == ["1945-08-14", "1958-05-20"]
    assert plan["capitulos"][0]["escenas"][0] == {
        "fecha": "1978-10-12",
        "que_pasa": "Inés encuentra las firmas de 1945.",
    }
    epoca.con_amigos_de_su_edad(plan)
    assert plan == arreglado  # ya no hay nada que mover


def test_si_el_nino_acaba_de_morir_el_amigo_es_mayor_de_verdad():
    plan = {
        "empieza": "1978-10-12",
        "personajes": [{"nombre": "Fermín", "nace": 1938, "quien_es": "el guarda, amigo de Tomás"}],
        "ausentes": [{"nombre": "Tomás", "nace": 1970, "quien_es": "niño que murió en el pozo"}],
        "antes_del_libro": [{"que": "Tomás cae al pozo", "fecha": "1978-03-14"}],
    }
    arreglado = copy.deepcopy(plan)
    epoca.con_amigos_de_su_edad(plan)
    assert plan == arreglado

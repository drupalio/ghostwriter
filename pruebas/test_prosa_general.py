"""Cartas, manuales y artículos: ni personajes ni fuentes. Lo que se comprueba son los datos del autor. Con un modelo de
mentira."""

from __future__ import annotations

import copy
import json

import pytest
from test_por_pasos import Banco, como

from ghostwriter.arnes.arnes import Arnes
from ghostwriter.arnes.plan import con_lo_del_autor
from ghostwriter.escritor import oficios, retoques
from ghostwriter.escritor.articulo import ARTICULISTA
from ghostwriter.escritor.escritor import Escritor
from ghostwriter.escritor.modelo import FRASES, Modelo
from ghostwriter.escritor.planificador import Idea
from ghostwriter.escritor.prosa import REDACTOR
from ghostwriter.escritor.prosa.traduccion import Traduccion
from ghostwriter.ia import ollama
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import partes, prosa
from ghostwriter.revision import auditor_de_datos, estilo, segunda_opinion
from ghostwriter.terminal import principal
from ghostwriter.textos import lo_pedido, los_datos, publicar

CARTA = """genero reclamacion
historia "Comisión"
manuscrito "carta.md"
dato "El 3 de marzo el Banco Sol me cobró 45 euros"
dato "Me llamo Ana Ruiz"
escena 1 "Comisión"
"""
BUENA = """Estimados señores:

El 3 de marzo el Banco Sol me cobró 45 euros por una transferencia. Les pido que me los devuelvan antes de [fecha límite], y que me
expliquen por escrito de qué son, porque nadie me avisó.

Atentamente,
Ana Ruiz"""


def leida(cabecera, *datos, cuantas=1):
    lineas = [f"genero {cabecera}", 'historia "Uno"', *(f'dato "{dato}"' for dato in datos)]
    return lectura.leer("\n".join([*lineas, *(f'escena {n} "Parte {n}"' for n in range(1, cuantas + 1))]) + "\n")


def avisos(historia, texto, clase=None):
    return [uno for uno in los_datos.comprobar(historia, texto) if clase in (None, uno.clase)]


def cosas(historia, texto, clase):
    return [cosa for uno in avisos(historia, texto, clase) for cosa in uno.cosas]


# El lenguaje: «dato» es lo que cuenta el autor


@pytest.mark.parametrize("clave", ["carta", "correo", "manual", "receta", "articulo", "opinion"])
def test_un_dato_vale_en_lo_que_no_tiene_ni_personajes_ni_fuentes(clave):
    historia = leida(clave, "Cuesta 45 euros")
    assert [dato for dato, _ in historia.aportado] == ["Cuesta 45 euros"]
    assert historia.genero.informa and not (historia.genero.cuenta or historia.genero.argumenta)


@pytest.mark.parametrize("clave", ["ensayo", "informe", "poema"])  # en una novela, «dato» es de un personaje
def test_y_no_vale_en_lo_demas(clave):
    with pytest.raises(ErrorGhost, match="«dato» no se usa en este género"):
        leida(clave, "Cuesta 45 euros")


def test_un_dato_es_de_todo_el_texto_o_de_la_parte_en_la_que_va():
    ghost = 'genero manual\ndato "Pesa 3 kilos"\nescena 1 "Una"\n  dato "Cuesta 45 euros"\nescena 2 "Otra"\n'
    assert [(dato, hecho.escena) for dato, hecho in lectura.leer(ghost).aportado] == [
        ("Pesa 3 kilos", None),
        ("Cuesta 45 euros", "1"),
    ]


# Los datos, comprobados sin IA


def test_en_una_carta_no_entra_nada_que_no_haya_dicho_el_autor():
    historia = lectura.leer(CARTA)
    texto = "**1.** El 3 de marzo Luis Pérez me cobró 60 euros, contra la Ley 16/2009. Escriban a ana@correo.es."
    sobran = cosas(historia, texto, los_datos.NO_LO_HAS_DICHO)
    assert sobran == ["Luis Pérez", "60 euros", "Ley", "16/2009", "ana@correo.es"]


def test_la_firma_tambien_se_comprueba():
    firmada = "**1.** Hola, abuela:\n\nMe acuerdo de ti.\n\nUn beso,\n{}\n"
    assert cosas(leida("carta", "Me llamo Ana"), firmada.format("Luis"), los_datos.NO_LO_HAS_DICHO) == ["Luis"]
    assert not avisos(leida("carta", "Me llamo Ana"), firmada.format("Ana"), los_datos.NO_LO_HAS_DICHO)


def test_lo_que_ha_dicho_y_los_huecos_no_son_datos_nuevos():
    assert [uno.clase for uno in avisos(lectura.leer(CARTA), f"**1.** {BUENA}")] == [los_datos.POR_RELLENAR]
    assert cosas(lectura.leer(CARTA), f"**1.** {BUENA}", los_datos.POR_RELLENAR) == ["fecha límite"]


def test_una_nota_o_un_enlace_no_son_huecos():
    texto = "**1.** Mira [esto](https://uno.es) y ![eso](eso.png). [[nota: por aquí]]"
    assert not cosas(leida("carta"), texto, los_datos.POR_RELLENAR)


def test_un_dato_sin_usar_se_dice_cuando_esta_todo_escrito():
    historia = leida("articulo", "Cuesta 45 euros", "Lo dice Marta", "Comprobado: 7 gramos", cuantas=2)
    assert not avisos(historia, "**1.** Empieza así.", los_datos.SIN_USAR)
    faltan = cosas_que_faltan(historia, "**1.** Empieza así.\n\n**2.** Lo dice Marta.")
    assert faltan == ["No has usado «45 euros», que está en tus datos"]


def cosas_que_faltan(historia, texto):
    return [uno.motivo for uno in avisos(historia, texto, los_datos.SIN_USAR)]


def test_en_una_receta_se_comprueban_todas_las_medidas_y_ningun_numero_de_paso():
    texto = "**1.**\n\nIngredientes:\n- 4 patatas\n- 6 huevos\n\nPreparación:\n1. Corta las patatas.\n2. Fríelas de 5 a 7 minutos."
    pasos = "los pasos de «Parte 1»"
    por_comprobar = cosas(leida("receta", "Con 4 patatas"), texto, los_datos.POR_COMPROBAR)
    assert por_comprobar == ["6 huevos", "5 a 7 minutos", pasos]
    assert not avisos(
        leida("receta", "Con 4 patatas", "Comprobado: 6 huevos, 5 a 7 minutos", f"Comprobado: {pasos}"), texto
    )


def test_un_dia_o_un_mes_tambien_es_un_dato():
    historia = leida("carta", "Me quedé en paro en septiembre", "La reunión es el viernes 3 de mayo")
    texto = "**1.** Leo va a ese colegio desde el curso anterior. Ayer, en septiembre, me quedé en paro. Fue en abril."
    assert cosas(historia, texto, los_datos.NO_LO_HAS_DICHO) == ["curso anterior", "Ayer", "abril"]
    assert cosas_que_faltan(historia, texto) == ["No has usado «viernes» y «3 de mayo», que están en tus datos"]


def test_una_medida_es_la_cantidad_y_lo_que_se_cuenta():
    texto = "**1.** 4 patatas, 200 g de sal y 30 minutos a 180°C."
    suyos = ("Es para 4 personas", "Lleva 200 gramos de sal", "Al horno, 180 grados")
    assert cosas(leida("receta", *suyos), texto, los_datos.POR_COMPROBAR) == ["4 patatas", "30 minutos"]


def test_los_pasos_de_un_manual_los_tiene_que_comprobar_el_autor():
    texto = "**1.** Antes de empezar, lee esto.\n\n**2.**\n\n1. Corta la luz.\n2. Quita la tapa."
    [aviso] = avisos(leida("manual", cuantas=2), texto)
    assert (aviso.parte, aviso.cosas) == ("2", ("los pasos de «Parte 2»",))
    assert not avisos(leida("articulo", cuantas=2), texto)  # ahí no los propone la IA


# Lo que no es una cifra: lo mira la IA


@pytest.fixture
def opina(monkeypatch):
    """La segunda opinión de mentira: es un hecho lo que lleva «desde», y lo apoya un dato que lleva «años»."""
    monkeypatch.setattr(segunda_opinion, "da_un_hecho", lambda frase, _: float("desde" in frase))
    monkeypatch.setattr(segunda_opinion, "es_verdad", lambda *_: 0.9)
    monkeypatch.setattr(segunda_opinion, "lo_apoya", lambda _, datos, __: float("años" in " ".join(datos)))


DESDE = "Trabaja a media jornada desde hace mucho tiempo. Les pido que lo tengan en cuenta."


def test_lo_que_se_da_por_cierto_sin_haberlo_dicho(opina):
    hallazgo = {
        "tipo": "no lo has dicho",
        "motivo": auditor_de_datos.NO_LO_HAS_DICHO,
        "cita": DESDE.split(". ")[0] + ".",
    }
    assert list(auditor_de_datos.auditar(DESDE, leida("carta", "Trabaja a media jornada"))) == [hallazgo]
    assert not list(auditor_de_datos.auditar(DESDE, leida("carta", "Trabaja a media jornada hace años")))


def test_en_un_articulo_lo_comprueba_el_autor_y_no_se_le_manda_a_la_ia(opina):
    [hallazgo] = auditor_de_datos.auditar(DESDE, leida("articulo", "Trabaja a media jornada"))
    assert hallazgo["tipo"] == auditor_de_datos.COMPRUEBALO


# Lo que cada clase lleva siempre


@pytest.mark.parametrize(
    "clave, texto, falta",
    [
        ("carta", BUENA, False),
        ("carta", BUENA.split("\n\n", 1)[1], True),
        ("carta", BUENA.rsplit("\n\n", 1)[0], True),
        ("correo", "Asunto: La reunión\n\nHola a todos:\n\nPasa al viernes.\n\nUn saludo,\nMarta", False),
        ("receta", "- Patatas\n- Huevos\n\n1. Corta.\n2. Fríe.", False),
        ("receta", "1. Corta.\n2. Fríe.", True),
    ],
)
def test_le_falta_lo_que_su_clase_lleva(clave, texto, falta):
    clases = [uno.clase for uno in lo_pedido.comprobar(leida(clave), f"**1.** {texto}\n")]
    assert (lo_pedido.NO_LLEVA in clases) == falta


# El plan


PLAN = {
    "titulo": "Comisión indebida",
    "partes": [{"titulo": "Todo", "que_cuenta": "Le cobraron 45 euros el 3 de marzo y pide que se los devuelvan."}],
}
IDEA = "El 3 de marzo el Banco Sol me cobró 45 euros. Quiero que me los devuelvan."


def traduccion(plan=PLAN, clave="reclamacion", idea=IDEA, partes=1):
    return Traduccion(plan, Idea(idea, partes, "", ghost=f'genero {clave}\nhistoria "?"\n'), "m", partes)


def con_plan(**cambios):
    plan = copy.deepcopy(PLAN)
    plan["partes"][0].update(cambios)
    return plan


def test_en_una_carta_todo_lo_que_cuenta_el_autor_es_un_dato():
    plan = traduccion()
    historia = lectura.leer(con_lo_del_autor(plan.ghost, 'genero reclamacion\nhistoria "?"\n'))
    assert plan.errores == [] and historia.titulo == "Comisión indebida"
    assert [dato for dato, _ in historia.aportado] == [
        "El 3 de marzo el Banco Sol me cobró 45 euros.",
        "Quiero que me los devuelvan.",
    ]
    assert historia.escenas["1"].titulo == historia.titulo  # una carta no tiene apartados


def test_en_un_articulo_solo_lo_que_se_puede_comprobar():
    assert traduccion(clave="articulo").ghost.count("\ndato ") == 1


@pytest.mark.parametrize(
    "plan, dice",
    [
        (con_plan(que_cuenta="Le cobraron 60 euros el 3 de marzo y pide que se los devuelvan."), "dice «60 euros»"),
        (con_plan(que_cuenta="El problema."), "no dice qué cuenta"),
        ({"titulo": "Nada", "partes": []}, "no tiene partes"),
        ({**PLAN, "partes": PLAN["partes"] * 2}, "tiene 2 partes y tienen que ser 1"),
        ({**PLAN, "partes": PLAN["partes"] * 2}, "Hay dos partes que se titulan"),
    ],
)
def test_lo_que_esta_mal_en_el_plan_se_le_dice_al_modelo(plan, dice):
    if "se titulan" in dice:
        plan = {**plan, "partes": [*plan["partes"], *plan["partes"]]}
    assert any(dice in error for error in traduccion(plan).errores)


def test_en_un_manual_la_ia_si_propone_medidas():
    assert traduccion(con_plan(que_cuenta="Se afloja el tornillo con una llave de 13 mm."), "manual").errores == []


def test_cada_texto_lo_escribe_su_oficio():
    son = {clave: oficios.de(generos.GENEROS[clave]) for clave in ("carta", "receta", "opinion", "informe", "ensayo")}
    assert son["carta"] is REDACTOR and son["receta"] is son["opinion"] is ARTICULISTA
    assert son["informe"] is not son["ensayo"]


# Los pasos numerados


PASOS = "Se hace así.\n1. Corta la luz. Compruébalo.\n2. Quita la tapa.\n3. Afloja el tornillo."


def test_al_cambiar_una_frase_los_pasos_siguen_siendo_pasos():
    frases = [frase for _, frase in retoques.en_frases(PASOS)]
    assert frases[1:3] == ["1. Corta la luz.", "Compruébalo."]
    cambiado = retoques.sustituir(PASOS, {3: "Saca la tapa con cuidado."})
    assert "\n2. Saca la tapa con cuidado.\n" in cambiado


def test_al_quitar_un_paso_los_demas_se_numeran_otra_vez():
    assert retoques.sustituir(PASOS, {3: ""}).split("\n") == [
        "Se hace así.",
        "1. Corta la luz. Compruébalo.",
        "2. Afloja el tornillo.",
    ]


def test_una_lista_no_va_pegada_al_numero_de_su_parte():
    assert partes.con_su_numero("1", "- Patatas\n- Huevos") == "**1.**\n\n- Patatas\n- Huevos"
    assert partes.con_su_numero("1", "Había una vez.") == "**1.** Había una vez."


def test_en_una_lista_repetir_no_es_un_descuido():
    receta = "- 4 patatas\n- 2 cebollas\n1. Corta las patatas y las cebollas.\n2. Fríe las patatas y las cebollas."
    assert estilo.revisar(receta)[0]
    assert not estilo.revisar(prosa.sin_listas(receta))[0]


# Para mandarla


def test_una_carta_se_publica_sin_titulo_y_con_cada_renglon_en_su_sitio():
    texto = publicar.publicable(lectura.leer(CARTA), f"# Comisión\n\n**1.** {BUENA}\n", ".")
    assert texto.startswith("Estimados señores:") and "Comisión" not in texto
    assert "Atentamente,  \nAna Ruiz" in texto or "Atentamente,\\\nAna Ruiz" in texto


# El camino entero, con el autor aprobando


class Redactor:
    """Hace de Ollama: da el plan y, después, las prosas de una cola."""

    def __init__(self, *prosas):
        self.prosas, self.recibidos = list(prosas), []

    def __call__(self, mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1):
        self.recibidos.append(copy.deepcopy(mensajes))
        if formato is None:
            return {"message": {"content": self.prosas.pop(0) if self.prosas else ""}, "done_reason": "stop"}
        datos = {"frases": []} if formato is FRASES else PLAN
        return {"message": {"content": json.dumps(datos, ensure_ascii=False)}, "done_reason": "stop"}


@pytest.fixture
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(ollama, "comprobar_ia", lambda modelo: None)
    monkeypatch.setattr("ghostwriter.revision.auditor_de_datos.auditar", lambda *a: [])
    monkeypatch.setattr("ghostwriter.revision.critico.criticar", lambda *a: [])
    b = Banco(tmp_path, monkeypatch)
    (tmp_path / b.archivo).write_text('genero reclamacion\nhistoria "Carta"\nmanuscrito "carta.md"\n', encoding="utf-8")
    return b


def redactor(banco, *prosas):
    falso = Redactor(*prosas)
    banco.monkeypatch.setattr(ollama, "charlar", falso)
    return falso


def test_del_encargo_a_la_carta(banco):
    falso = redactor(banco, BUENA)
    vista = banco.pide("empezar", idea=IDEA + " Me llamo Ana Ruiz.", escenas=1)
    assert vista["plan"]["problemas"] == []
    vista = banco.pide("aprobar")
    parte = vista["por_aprobar"][0]
    assert parte["le_falta"] == ["Falta un dato: fecha límite"] and parte["avisos"] == []
    pedido = falso.recibidos[-1][1]["content"]
    assert "- El 3 de marzo el Banco Sol me cobró 45 euros." in pedido and "La primera línea es el saludo" in pedido
    assert como(banco.aprobar(vista)) == ["escrita"]
    assert "Atentamente,\nAna Ruiz" in banco.leer("md")


def test_sin_saludo_se_escribe_otra_vez(banco):
    redactor(banco, BUENA.split("\n\n", 1)[1], BUENA)
    banco.pide("empezar", idea=IDEA + " Me llamo Ana Ruiz.", escenas=1)
    parte = banco.pide("aprobar")["por_aprobar"][0]
    assert parte["texto"].startswith("Estimados señores:")


def test_el_autor_rellena_un_hueco_y_pasa_a_ser_un_dato_suyo(banco):
    (banco.carpeta / "carta.ghost").write_text(CARTA, encoding="utf-8")
    (banco.carpeta / "carta.md").write_text(f"**1.** {BUENA}\n", encoding="utf-8")
    cambiar = banco.taller.cambios.cambiar
    pide = {"archivo": "carta.ghost", "accion": "rellenar", "hueco": "fecha límite", "valor": "el 30 de abril"}
    vista = cambiar(pide)
    assert "antes del 30 de abril" in banco.leer("md")
    assert 'dato "fecha límite: el 30 de abril"' in banco.leer("ghost")
    assert not [uno for uno in vista["avisos"] if uno.get("que")]
    with pytest.raises(ErrorGhost, match="ya no está en el texto"):
        cambiar(pide)
    cambiar({"archivo": "carta.ghost", "accion": "deshacer"})
    assert "[fecha límite]" in banco.leer("md") and "30 de abril" not in banco.leer("ghost")


def test_lo_que_solo_sabe_el_autor_no_se_le_pide_a_la_ia(banco):
    """En una carta, un dato inventado vuelve al modelo; en un artículo, lo que dice la IA lo comprueba el autor."""
    dudoso = {"tipo": auditor_de_datos.COMPRUEBALO, "motivo": "compruébalo", "cita": "por una transferencia"}
    banco.monkeypatch.setattr("ghostwriter.revision.auditor_de_datos.auditar", lambda *a: [dudoso])
    falso = redactor(banco, BUENA, "No tendría que pedirse otra.")
    banco.pide("empezar", idea=IDEA + " Me llamo Ana Ruiz.", escenas=1)
    parte = banco.pide("aprobar")["por_aprobar"][0]
    assert falso.prosas == ["No tendría que pedirse otra."]
    assert [uno["tipo"] for uno in parte["hallazgos"] if uno["tipo"] == dudoso["tipo"]] == [dudoso["tipo"]]


@pytest.mark.parametrize("clave, se_queda", [("divulgativo", False), ("manual", True)])
def test_lo_que_parece_falso_y_no_se_arregla_se_quita_menos_un_paso(banco, clave, se_queda):
    """De un manual no: sin un paso puede ser peor. Lo mira el autor."""
    falsa = "La Luna atrae el mar igual que un imán."
    entero = f"El mar sube y baja dos veces al día en casi todas las costas. {falsa} Por eso los barcos esperan en el puerto."
    (banco.carpeta / banco.archivo).write_text(
        f'genero {clave}\nhistoria "Mareas"\nmanuscrito "carta.md"\n', encoding="utf-8"
    )
    auditar = lambda texto, *_: (
        [{"tipo": auditor_de_datos.PARECE_FALSO, "motivo": "falso", "cita": falsa}] if falsa in texto else []
    )
    banco.monkeypatch.setattr("ghostwriter.revision.auditor_de_datos.auditar", auditar)
    banco.monkeypatch.setattr(segunda_opinion, "es_verdad", lambda *_: 0.9)
    redactor(banco, *[entero] * 6)
    escritor = Escritor(Arnes(banco.carpeta), "carta", Modelo("m"), decir=lambda _: None)
    escritor.arnes.declarar("carta", (banco.carpeta / banco.archivo).read_text(encoding="utf-8") + 'escena 1 "Una"\n')
    escritor.revisar(escritor.escribir_escena("1"))
    escrito = banco.leer("md")
    assert (falsa in escrito) is se_queda and "los barcos esperan" in escrito


def test_la_pagina_sabe_que_una_carta_va_de_una_pieza(banco):
    (banco.carpeta / "carta.ghost").write_text(CARTA.replace('escena 1 "Comisión"\n', ""), encoding="utf-8")
    (banco.carpeta / "carta.md").write_text(BUENA, encoding="utf-8")
    vista = banco.taller.historias.ver("carta.ghost")
    assert "prosa" in vista["genero"]["familia"] and "por-partes" not in vista["genero"]["familia"]
    assert [parte["titulo"] for parte in vista["escenas"]] == ["Carta 1"]  # la que no está declarada
    assert generos.GENEROS["manual"].de_una_pieza is False


def test_en_la_terminal_se_despide_como_lo_que_es(tmp_path, capsys):
    ruta = tmp_path / "carta.ghost"
    ruta.write_text(CARTA, encoding="utf-8")
    texto = BUENA.replace("[fecha límite]", "el 3 de marzo")
    (tmp_path / "carta.md").write_text(texto, encoding="utf-8")
    assert principal.main(["revisar", str(ruta)]) == 0
    assert "son los que has dado" in capsys.readouterr().out
    (tmp_path / "carta.md").write_text(BUENA, encoding="utf-8")
    assert principal.main(["revisar", str(ruta)]) == 0  # un hueco no es un error, pero queda por hacer
    dicho = capsys.readouterr().out
    assert "fecha límite" in dicho and "solo lo puedes resolver tú" in dicho and "verso" not in dicho


@pytest.mark.parametrize(
    "escrito, queda",
    [
        ("7. Tira.\n8. Afloja.", "1. Tira.\n2. Afloja."),  # seguía la cuenta del apartado anterior
        ("1. Tira.\n1. Afloja.", "1. Tira.\n2. Afloja."),
        ("15. Ese era el número de la puerta.", "15. Ese era el número de la puerta."),
        ("1. Tira.\nOjo, que quema.\n2. Afloja.", "1. Tira.\nOjo, que quema.\n2. Afloja."),
        ("1. Tira.\n\nSi no sale:\n1. Afloja.", "1. Tira.\n\nSi no sale:\n1. Afloja."),
    ],
)
def test_cada_apartado_cuenta_sus_pasos_desde_el_uno(escrito, queda):
    assert retoques.numerar(escrito) == queda == REDACTOR.anotar(None, "2", escrito)
    assert REDACTOR.anotar(None, "2", escrito, del_autor=True) == escrito

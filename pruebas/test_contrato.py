"""Contratos: quiénes firman, qué se acuerda en cada cláusula y que nada se contradiga. Con un modelo de mentira."""

from __future__ import annotations

import copy

import pytest

from ghostwriter.escritor.contrato import redactor
from ghostwriter.escritor.contrato.traduccion import Traduccion, asentar, repasar
from ghostwriter.escritor.planificador import Idea
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.textos import avisos, clausulas, firmas, los_datos, publicar

DOS = (
    'firmante Vendedor "Iván Roca Mir, con DNI 12345678Z"',
    'firmante Compradora "Sara Pons Vidal, con DNI 87654321X"',
)


def contrato(*clausulas_, firman=DOS):
    """La historia de un contrato con esas cláusulas: cada una, la lista de sus datos."""
    lineas = ["genero compraventa", 'historia "La venta del coche"', *firman]
    for n, datos in enumerate(clausulas_ or ([],), 1):
        lineas += [f'escena {n} "Cláusula {n}"', *(f'  dato "{dato}"' for dato in datos)]
    return lectura.leer("\n".join(lineas) + "\n")


def no_encaja(texto, historia=None):
    encontrados = clausulas.comprobar(historia or contrato(), f"**1.** {texto}\n")
    return [aviso.motivo for aviso in encontrados if aviso.clase == clausulas.NO_ENCAJA]


# El lenguaje


def test_firmante_dice_como_se_le_llama_y_quien_es():
    historia = contrato()
    assert {papel: uno.quien for papel, uno in historia.firmantes.items()} == {
        "Vendedor": "Iván Roca Mir, con DNI 12345678Z",
        "Compradora": "Sara Pons Vidal, con DNI 87654321X",
    }
    assert historia.genero.se_firma and historia.genero.parte == ("cláusula", "cláusulas")


def test_fuera_de_un_contrato_no_firma_nadie():
    with pytest.raises(ErrorGhost, match="«firmante» no se usa en este género"):
        lectura.leer(f"genero carta\n{DOS[0]}\n")


# Que cuadre consigo mismo


@pytest.mark.parametrize(
    "texto, dice",
    [
        ("El Arrendador entrega el coche.", "usa siempre el mismo nombre"),
        ("El Vendedor entrega el coche a Sara Pons Vidal.", "se le llama «la Compradora»"),
        ("Se paga como dice la cláusula 7.", "solo hay 1"),
        ("El precio es de cuatro mil euros (4.500 euros).", "no es lo mismo"),
        ("Son 1.500 euros, en 3 pagos de 400 euros.", "suman 1 200"),
        ("Dura un año, del 1 de marzo de 2026 al 31 de agosto de 2026.", "no van «un año»"),
        ("Dura del 1 de marzo de 2026 al 1 de febrero de 2026.", "antes de empezar"),
    ],
)
def test_lo_que_se_contradice_se_avisa(texto, dice):
    [motivo] = no_encaja(texto)
    assert dice in motivo


@pytest.mark.parametrize(
    "texto",
    [
        "El Vendedor entrega el coche a la Compradora.",
        "El precio es de cuatro mil euros (4.000 euros), en 4 pagos de 1.000 euros.",
        "Dura un año, del 1 de marzo de 2026 al 28 de febrero de 2027.",
        "Se paga como dice la cláusula primera.",
    ],
)
def test_lo_que_cuadra_no(texto):
    assert no_encaja(texto) == []


def test_siempre_queda_que_lo_lea_un_abogado_y_quien_firma_sale_en_alguna_clausula():
    historia, texto = contrato(), "**1.** El Vendedor entrega el coche.\n"
    clases = {aviso.clase: aviso.motivo for aviso in clausulas.comprobar(historia, texto)}
    assert "«Compradora» firma" in clases[clausulas.SIN_PAPEL]
    assert "abogado" in clases[los_datos.POR_COMPROBAR]
    assert clausulas.comprobar(historia, "") == []  # aún sin escribir
    assert clausulas.comprobar(lectura.leer('genero carta\nescena 1 "T"\n'), "**1.** La cláusula 9.") == []


# Publicarlo: quién firma lo pone el programa


def test_al_publicar_salen_quienes_firman_y_el_sitio_para_firmar():
    texto = publicar.publicable(contrato([], []), "**1.** El coche es azul.\n\n**2.** Se paga hoy.\n", ".")
    assert "De una parte, Iván Roca Mir, con DNI 12345678Z. En este contrato se le llama «el Vendedor»." in texto
    assert "## Primera. Cláusula 1" in texto and "## Segunda. Cláusula 2" in texto
    assert texto.index("## Quiénes firman") < texto.index("## Primera") < texto.index("## Firmas")
    assert texto.rstrip().endswith("Compradora")


@pytest.mark.parametrize(
    "papel, con, de",
    [
        ("Arrendador", "el Arrendador", "del Arrendador"),
        ("Clienta", "la Clienta", "de la Clienta"),
        ("Prestamista", "el Prestamista", "del Prestamista"),
        ("Parte vendedora", "la Parte vendedora", "de la Parte vendedora"),
    ],
)
def test_cada_papel_con_su_articulo(papel, con, de):
    assert (firmas.con_articulo(papel), firmas.de_quien(papel)) == (con, de)


# El plan


CUENTA = "Le vendo mi coche a Sara Pons por 4.000 euros. Yo soy Iván Roca, con DNI 12345678Z. Me paga al firmar."
PLAN = {
    "firmantes": [
        {"papel": "vendedor", "quien": "Iván Roca, con DNI 12345678Z"},
        {"papel": "Compradora", "quien": "Sara Pons"},
    ],
    "titulo": "La venta del coche",
    "partes": [
        {"datos": [1], "titulo": "Qué se vende", "falta": []},
        {"datos": [3], "titulo": "El pago", "falta": ["cómo se paga", "cuánto cuesta"]},
    ],
    "fuera": [],
}


def idea(cuenta=CUENTA):
    return Idea(cuenta, 2, "", ghost='genero compraventa\nhistoria "?"\n')


def asentado(plan=PLAN):
    return asentar(copy.deepcopy(plan), idea())


def test_quien_es_cada_uno_no_hace_falta_en_una_clausula():
    plan = asentado()
    assert plan["sin_sitio"] == [] and plan["partes"][1]["dicen"] == ["Me paga al firmar."]


def test_ni_se_escribe_en_una_aunque_la_ponga_el_modelo():
    partes = [{**PLAN["partes"][0], "datos": [1, 2]}, PLAN["partes"][1]]
    assert asentado({**PLAN, "partes": partes})["partes"][0]["dicen"] == [
        "Le vendo mi coche a Sara Pons por 4.000 euros."
    ]


def test_lo_que_se_acuerda_no_se_pierde_aunque_nombre_a_quien_firma():
    cuenta = "Voy a hacerle la web a Sara Pons. Yo soy Iván Roca, con DNI 12345678Z."
    plan = asentar({**copy.deepcopy(PLAN), "partes": []}, idea(cuenta))
    assert plan["sin_sitio"] == ["Voy a hacerle la web a Sara Pons."]


def test_el_plan_deja_un_hueco_donde_falta_un_dato():
    traducido = Traduccion(asentado(), idea(), "m", 2)
    historia = lectura.leer(f"genero compraventa\n{traducido.ghost}")
    assert traducido.errores == [] and list(historia.firmantes) == ["Vendedor", "Compradora"]
    assert historia.firmantes["Compradora"].quien == "Sara Pons, con documento [número del documento de la Compradora]"
    assert "# qué pasa: Queda por decidir: cómo se paga; cuánto cuesta" in traducido.ghost


@pytest.mark.parametrize(
    "firman, dice",
    [
        (PLAN["firmantes"][:1], "al menos dos"),
        ([PLAN["firmantes"][0], {"papel": "Compradora", "quien": "Lola Díaz"}], "no ha dado esos datos"),
    ],
)
def test_no_se_inventa_a_quien_firma(firman, dice):
    errores = Traduccion(asentado({**PLAN, "firmantes": firman}), idea(), "m", 2).errores
    assert any(dice in error for error in errores)


class Contesta:
    """Hace de modelo: escribe las frases de una cola y contesta a cada pregunta lo que se le diga."""

    def __init__(self, *frases, cual=lambda pregunta, contexto, opciones: 0, apoya=1.0):
        self.frases, self.elige, self.apoya, self.pedidos = list(frases), cual, apoya, []

    def cual(self, pregunta, contexto, opciones, _instrucciones):
        return self.elige(pregunta, contexto, opciones)

    def lo_apoya(self, _frase, _pruebas):
        return self.apoya

    def texto(self, mensajes, _tope, _temperatura, _semilla):
        self.pedidos.append(mensajes[1]["content"])
        return self.frases.pop(0) if self.frases else ""


def test_lo_que_ya_ha_dicho_no_queda_por_decidir():
    modelo = Contesta(cual=lambda pregunta, *_: 0 if "cuánto cuesta" in pregunta else 1)
    assert [parte["falta"] for parte in repasar(asentado(), None, modelo)["partes"]] == [[], ["cómo se paga"]]


def test_lo_que_falta_se_pregunta_una_sola_vez():
    plan = asentado()
    plan["partes"][0]["falta"] = ["cómo se paga"]
    quedan = repasar(plan, None, Contesta(cual=lambda *_: 1))["partes"]
    assert [parte["falta"] for parte in quedan] == [["cómo se paga"], ["cuánto cuesta"]]


# Escribir: cada cosa acordada, en su frase


def redacta(dato, *frases, lo_cuenta=0, de_quien=0, apoya=1.0, falta=""):
    """(lo que queda escrito, el modelo) de una cláusula con ese dato. `lo_cuenta`: 0, el Vendedor."""

    def cual(pregunta, *_):
        return lo_cuenta if "cuenta" in pregunta else de_quien

    ghost = "\n".join(["genero compraventa", "# idea: Le vendo mi coche.", 'historia "V"', *DOS, 'escena 1 "El pago"'])
    ghost += f"\n  # qué pasa: Queda por decidir: {falta}" if falta else ""
    ghost += f'\n  dato "{dato}"\n' if dato else "\n"

    class Parte:
        historia, escena = lectura.leer(ghost), "1"

    Parte.ghost, modelo = ghost, Contesta(*frases, cual=cual, apoya=apoya)
    return redactor.Redactor(modelo, Parte, lambda _: None, 0).escribir(), modelo


def test_lo_que_no_habla_de_nadie_se_queda_como_esta():
    escrito, modelo = redacta("La fianza es de 300 euros", de_quien=1)
    assert escrito == "La fianza es de 300 euros." and modelo.pedidos == []


@pytest.mark.parametrize(
    "dato, mala, buena",
    [
        ("Me paga 1.000 euros al firmar.", "El Vendedor paga 1.000 euros al firmar.", "La Compradora paga 1.000 euros al firmar."),
        ("La revisión la pago yo.", "La Compradora paga la revisión.", "El Vendedor paga la revisión."),
        ("El seguro lo cambia ella.", "El Vendedor cambia el seguro.", "La Compradora cambia el seguro."),
        ("Le doy las llaves el 3 de mayo.", "La Compradora da las llaves el 3 de mayo.", "El Vendedor da las llaves el 3 de mayo."),
    ],
)  # fmt: skip
def test_quien_hace_que_lo_dice_la_gramatica(dato, mala, buena):
    escrito, modelo = redacta(dato, mala, buena)
    assert escrito == buena and len(modelo.pedidos) == 2
    assert f"(lo hace {'el Vendedor' if 'Vendedor' in buena else 'la Compradora'})" in modelo.pedidos[0]


@pytest.mark.parametrize(
    "mala",
    [
        "Yo pago 200 euros.",  # en primera persona
        "El Vendedor paga 300 euros.",  # otra cifra
        "El Vendedor paga.",  # se deja la cifra
        "El Arrendador paga 200 euros.",  # quien no firma
        "El Vendedor paga 200 euros " + "sin demora ni excusa " * 5,  # se enrolla
    ],
)
def test_una_frase_que_no_dice_lo_mismo_no_vale(mala):
    assert redacta("Pago 200 euros.", mala, "El Vendedor paga 200 euros.")[0] == "El Vendedor paga 200 euros."


def test_si_ninguna_vale_queda_lo_que_dijo_el_autor():
    escrito, modelo = redacta("Pago 200 euros", "El Vendedor paga 200 euros.", apoya=0.1)
    assert escrito == "Pago 200 euros." and len(modelo.pedidos) == redactor.INTENTOS


@pytest.mark.parametrize(
    "escribe, queda",
    [
        ("El Vendedor entrega el coche al Comprador.", "El Vendedor entrega el coche a la Compradora."),
        ("El Comprador recibe el coche.", "La Compradora recibe el coche."),
        ("La Compradora recibe el coche de El Vendedor.", "La Compradora recibe el coche del Vendedor."),
        ("Iván Roca Mir entrega el coche a Sara Pons Vidal.", "El Vendedor entrega el coche a la Compradora."),
    ],
)
def test_cada_uno_se_llama_como_dice_quienes_firman(escribe, queda):
    assert redacta("Entrego el coche.", escribe)[0] == queda


def test_a_su_negocio_tambien_se_le_llama_por_su_papel():
    ghost = 'genero servicios\nfirmante Profesional "Hugo Lara"\nfirmante Cliente "Marta Solís, de la panadería Trigo Limpio, '
    ghost += 'con documento [número]"\nescena 1 "T"\n  dato "La panadería pone las fotos"\n'

    class Parte:
        historia, escena = lectura.leer(ghost), "1"

    Parte.ghost = ghost
    escribe = redactor.Redactor(Contesta("La panadería Trigo Limpio pone las fotos."), Parte, lambda _: None, 0)
    assert escribe.escribir() == "El Cliente pone las fotos."


def _con_un_dato(dato, *contesta):
    ghost = f'genero compraventa\nfirmante Vendedor "Iván Roca Mir"\nfirmante Compradora "Sara Pons Vidal"\nescena 1 "T"\n  dato "{dato}"\n'

    class Parte:
        historia, escena = lectura.leer(ghost), "1"

    Parte.ghost = ghost
    return redactor.Redactor(Contesta(*contesta), Parte, lambda _: None, 0)


def test_si_la_frase_pierde_parte_de_lo_acordado_no_vale():
    dato = "No tiene golpes, pero el aire acondicionado no funciona y ella lo sabe"
    escribe = _con_un_dato(dato)
    sabe = "La Compradora sabe que el aire acondicionado no funciona."
    assert escribe._por_que_no(sabe, dato) == "falta decir «No tiene golpes»"
    assert not escribe._por_que_no(f"El coche no tiene golpes. {sabe}", dato)


def test_al_repetir_una_frase_se_le_dice_que_le_faltaba():
    escribe = _con_un_dato("Pago 200 euros.", "El Vendedor paga.", "El Vendedor paga 200 euros.")
    escribe.modelo.elige = lambda pregunta, contexto, opciones: 0
    assert escribe.escribir() == "El Vendedor paga 200 euros."
    assert "falta decir" in escribe.modelo.pedidos[1] or "falta algún dato" in escribe.modelo.pedidos[1]


def test_una_frase_puede_decir_lo_que_se_acordo_en_otra():
    """«Me los devuelve en 10 meses» → «devuelve los 3.000 euros»: la cifra está en otra cláusula."""
    ghost = 'genero prestamo\nfirmante Prestamista "Teresa Gil"\nfirmante Prestatario "Óscar Vela"\n'
    ghost += 'escena 1 "A"\n  dato "Le dejo 3.000 euros."\nescena 2 "B"\n  dato "Me los devuelve en 10 meses."\n'

    class Parte:
        historia, escena = lectura.leer(ghost), "2"

    Parte.ghost = ghost
    bien = "El Prestatario devuelve los 3.000 euros en 10 meses."
    modelo = Contesta(bien)
    assert redactor.Redactor(modelo, Parte, lambda _: None, 0).escribir() == bien
    assert redactor.Redactor(Contesta(), Parte, lambda _: None, 0)._por_que_no(
        "Son 4.000 euros en 10 meses.", "Me los devuelve en 10 meses."
    )


@pytest.mark.parametrize(
    "dato, lo_hace",
    [
        ("Si vende el coche antes, me lo devuelve todo de golpe.", "Compradora"),
        ("Si se echa atrás, pierde los 1.000 euros.", "Compradora"),
        ("Se lo doy el lunes.", "Vendedor"),
        ("Si se pierde la llave, se cambia la cerradura.", None),
        ("El coche tiene 90.000 kilómetros.", None),
    ],
)
def test_de_quien_habla_quien_no_lo_dice(dato, lo_hace):
    assert _con_un_dato(dato)._quien_lo_hace(dato, "Vendedor") == lo_hace


def test_lo_que_se_queda_como_lo_dijo_no_dice_ella():
    escribe = _con_un_dato("El seguro lo cambia ella en una semana.")
    dicho = "El seguro lo cambia la Compradora en una semana."
    assert escribe._sin_pronombre("El seguro lo cambia ella en una semana.", "Compradora") == dicho


def test_lo_que_falta_lleva_su_hueco_y_ninguno_mas():
    malas = ("Se paga al contado.", "Se paga con [cómo se paga] el [qué día].", "La cláusula dice [cómo se paga].")
    assert redacta("", *malas, falta="cómo se paga")[0] == "Cómo se paga: [cómo se paga]."
    de_uno = "La Compradora tiene que pagar [cómo se paga]."  # y eso, ¿quién lo ha dicho?
    assert redacta("", de_uno, falta="cómo se paga")[0] == "Cómo se paga: [cómo se paga]."
    assert (
        redacta("", "El precio se paga [cómo se paga].", falta="cómo se paga")[0] == "El precio se paga [cómo se paga]."
    )


def test_la_frase_del_hueco_no_empieza_preguntando():
    escribe = _con_un_dato(
        "Pago 200 euros.", "Cómo se paga el coche, se paga [cómo se paga].", "El precio se paga [cómo se paga]."
    )
    assert escribe._sin_decidir("cómo se paga") == "El precio se paga [cómo se paga]."


def test_un_cambio_que_pide_el_autor_se_hace_en_toda_la_clausula():
    _, modelo = redacta("", falta="")
    ghost = "\n".join(["genero compraventa", 'historia "V"', *DOS, 'escena 1 "El pago"']) + "\n"

    class Parte:
        historia, escena = lectura.leer(ghost), "1"

    Parte.ghost, modelo.frases = ghost, ["Se paga en junio."]
    escribe = redactor.Redactor(modelo, Parte, lambda _: None, 0)
    assert escribe.cambiar("Se paga en mayo.", "que sea en junio") == "Se paga en junio."
    assert (
        "que sea en junio" in modelo.pedidos[0]
        and escribe.cambiar("Se paga en mayo.", "otra cosa") == "Se paga en mayo."
    )


def test_los_avisos_del_contrato_llegan_a_la_app():
    assert [
        aviso.clase for aviso in avisos.comprobar(contrato(), "**1.** El Arrendador entrega el coche.\n", None)
    ].count(clausulas.NO_ENCAJA) == 1

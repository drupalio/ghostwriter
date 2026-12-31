"""Un ensayo con fuentes: los documentos, las notas copiadas de ellos y lo que el texto dice que sale de ahí."""

from __future__ import annotations

import base64
import http.client
import io
import json
import platform
import sys
import threading
import zipfile
from xml.etree import ElementTree

import pytest
from comun import docx

from ghostwriter.fuentes import cifras, documentos, literal, notas, publicar, respaldo
from ghostwriter.fuentes.documentos import Documento
from ghostwriter.lenguaje import frases, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, epub, escribir_word
from ghostwriter.nucleo import cumplimiento
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.taller import fuentes
from ghostwriter.taller.taller import Taller
from ghostwriter.terminal import principal
from ghostwriter.web.servidor import Servidor

PLAN = """Plan del agua de la ciudad.

El 31 % del agua suministrada se pierde por fugas en la red antigua. La red tiene 1.240 kilómetros.

Renovar un kilómetro de tubería cuesta 180.000 euros. Traer agua del río Alto costaría 95 millones de euros."""
FICHAS = """genero ensayo
historia "El agua"
manuscrito "agua.md"
tesis "Reparar sale más barato"
fuente plan "fuentes/plan.txt" "Ayuntamiento, Plan del agua (2019)"
nota plan-1 de plan "El 31 % del agua suministrada se pierde por fugas"
idea fugas "La red pierde demasiada agua" con plan-1
"""
SECCION = 'escena 1 "Cuánta"\n'


@pytest.fixture
def carpeta(tmp_path):
    (tmp_path / "fuentes").mkdir()
    (tmp_path / "fuentes" / "plan.txt").write_text(PLAN, encoding="utf-8")
    return tmp_path


def dice(carpeta, prosa, fichas=FICHAS, secciones=SECCION):
    """[(clase, motivo)] de lo que no está respaldado."""
    md = f"# El agua\n\n:: sostiene fugas\n\n{prosa}\n"
    historia = lectura.leer(anotaciones.combinar(fichas + secciones, md)[0])
    return [(aviso.clase, aviso.motivo) for aviso in respaldo.comprobar(historia, md, carpeta)]


@pytest.mark.parametrize(
    "prosa, avisa",
    [
        ("Los autores consideran que esta estrategia permite un ahorro.", True),
        ("Según el informe, la red es vieja.", True),
        ("Los autores consideran que ahorra[[cita plan-1]].", False),
        ("Los autores consideran que ahorra[[propio]].", False),
        ("Es un informe largo. Las pérdidas pueden crecer.", False),
        ("Mi abuela dice que antes no pasaba.", False),  # no es un documento
    ],
)
def test_lo_que_se_pone_en_boca_de_un_documento_lleva_su_cita(carpeta, prosa, avisa):
    assert any("no lo citas" in motivo for _, motivo in dice(carpeta, prosa)) == avisa


@pytest.mark.parametrize(
    "frase", ["Las pérdidas van a crecer", "Es una red sostenible", "Un gasto considerable", "Lo dicho"]
)
def test_hay_palabras_que_se_parecen_a_un_verbo_de_decir(frase):
    assert not notas.LO_ATRIBUYE.search(frase)


@pytest.mark.parametrize(
    "frase", ["Señala que sí", "Añadió que no", "El técnico cree que no", "Concluye que sirve", "Sostuvo que era caro"]
)
def test_lo_que_dice_alguien(frase):
    assert notas.solo_lo_dice_alguien(frase) and notas.LO_ATRIBUYE.search(frase)


def test_el_titulo_de_un_documento_entre_comillas_no_es_una_cita(carpeta):
    fichas = FICHAS.replace("Ayuntamiento, Plan del agua (2019)", "Plan general del agua de la ciudad")
    dicho = "Según «Plan general del agua de la ciudad», se pierde el 31 %[[cita plan-1]]."
    assert dice(carpeta, dicho, fichas) == []
    assert "no están en ninguna fuente" in dice(carpeta, dicho.replace("Plan general", "Plan antiguo"), fichas)[0][1]


# El lenguaje


def test_un_ensayo_se_lee_y_se_cuenta_en_espanol():
    historia = lectura.leer(FICHAS + SECCION + "  debe sostiene fugas\n  debe cita plan-1\n")
    assert historia.tesis == "Reparar sale más barato"
    assert historia.fuentes["plan"].archivo == "fuentes/plan.txt"
    assert historia.ideas["fugas"].notas == ["plan-1"]
    assert frases.de_linea("sostiene fugas", historia) == "Sostiene que «La red pierde demasiada agua»"
    assert "El 31 %" in frases.de_linea("cita plan-1", historia)
    assert [falta for _, falta, _ in Nucleo(historia).por_escribir] == ["sostiene fugas", "cita plan-1"]


@pytest.mark.parametrize(
    "prosa, avisa",
    [
        ("El trasvase no reduce las pérdidas[[cita plan-2]].", True),
        ("Según el técnico, el trasvase no reduce las pérdidas[[cita plan-2]].", False),
        ("El técnico municipal explica que no reduce las pérdidas[[cita plan-2]].", False),
        ("Se pierde el 31 %[[cita plan-1]].", False),  # lo dice el documento, no una persona
        ("El trasvase no arregla nada, y se pierde el 31 %[[cita plan-1 plan-2]].", False),  # hay otra prueba
    ],
)
def test_lo_que_solo_dice_alguien_no_se_da_por_probado(carpeta, prosa, avisa):
    dicho = "Explica que el trasvase no reduce las pérdidas"
    (carpeta / "fuentes" / "plan.txt").write_text(f"{PLAN}\n\n{dicho}.", encoding="utf-8")
    fichas = FICHAS.replace("idea fugas", f'nota plan-2 de plan "{dicho}"\nidea fugas')
    avisos = [motivo for clase, motivo in dice(carpeta, prosa, fichas) if clase == "sin_fuente"]
    assert any("di quién lo dice" in motivo for motivo in avisos) == avisa


def test_una_idea_queda_sostenida_al_citar_una_de_sus_notas():
    pide = FICHAS + SECCION + "  debe sostiene fugas\n"
    historia = lectura.leer(pide)
    escena, falta, _ = Nucleo(historia).por_escribir[0]
    assert cumplimiento.decir(escena, falta, historia) == (
        "Falta en la escena 1: sostiene que «La red pierde demasiada agua»"
    )
    assert Nucleo(lectura.leer(pide + "  cita plan-1\n")).por_escribir == []


def test_el_plan_se_cumple_con_lo_que_se_anota():
    texto = FICHAS + SECCION + "  debe sostiene fugas\n  debe cita plan-1\n  sostiene fugas\n  cita plan-1\n"
    assert Nucleo(lectura.leer(texto)).por_escribir == []


@pytest.mark.parametrize(
    ("linea", "motivo"),
    [
        ('nota n de nadie "algo"', "línea 8: fuente sin declarar: nadie"),
        ('idea otra "algo" con plan-9', "línea 8: nota sin declarar: plan-9; ¿querías decir plan-1?"),
        ('tesis "otra"', "la tesis va una vez"),
        ("cita plan-1", "«cita» va dentro de una escena"),
        ("personaje Ana", r"«personaje» no se usa en este género \(ensayo\)"),
        (SECCION + 'fuente dos "x.txt"', "«fuente» va delante de las escenas"),
        (SECCION + "sostiene nada", "idea sin declarar: nada"),
    ],
)
def test_lo_que_esta_mal_escrito_se_dice(linea, motivo):
    with pytest.raises(ErrorGhost, match=motivo):
        lectura.leer(FICHAS + linea + "\n")


def test_una_idea_puede_nombrar_una_nota_que_se_copia_despues():
    historia = lectura.leer(FICHAS + 'idea x "algo" con plan-2\nnota plan-2 de plan "La red tiene 1.240 kilómetros"\n')
    assert historia.ideas["x"].notas == ["plan-2"]


def test_una_novela_no_cambia():
    historia = lectura.leer('historia "T"\ntipo Voz := alta | baja\npropiedad nota : Personaje -> Voz\npersonaje Ana\n')
    assert "nota" in historia.propiedades
    assert respaldo.comprobar(historia, "Son 500.", ".") == []


# Los documentos


def test_lee_word_y_texto(tmp_path):
    docx(tmp_path / "a.docx", [("Ttulo1", "Informe"), [("Se pierde ", ""), ("un tercio", "b")]])
    (tmp_path / "b.txt").write_bytes("Año de sequía".encode("cp1252"))
    assert documentos.leer(tmp_path, "a.docx").texto == "Informe\n\nSe pierde un tercio"
    assert documentos.leer(tmp_path, "b.txt").texto == "Año de sequía"


@pytest.fixture(params=["Darwin", "pypdf"])
def lector_de_pdf(request, monkeypatch):
    """El del Mac, donde lo hay, y el de los demás sistemas, donde está instalado."""
    if request.param == "pypdf":
        pytest.importorskip("pypdf")
    elif platform.system() != "Darwin":
        pytest.skip("solo en un Mac")
    monkeypatch.setattr(documentos.platform, "system", lambda: request.param)


def test_lee_pdf_por_paginas(tmp_path, lector_de_pdf):
    (tmp_path / "c.pdf").write_bytes(_pdf(["Se pierde agua", "Cuesta 95 millones"]))
    documento = documentos.leer(tmp_path, "c.pdf")
    assert documento.con_paginas
    assert literal.pagina("cuesta 95 millones", documento) == 2


@pytest.mark.parametrize("contenido", [b"esto no es un PDF", b"%PDF-1.4\n1 0 obj\n<<", b""])
def test_un_pdf_roto_se_dice(tmp_path, lector_de_pdf, contenido):
    (tmp_path / "roto.pdf").write_bytes(contenido)
    with pytest.raises(ErrorGhost, match="no puedo leer roto.pdf|no tiene texto"):
        documentos.leer(tmp_path, "roto.pdf")


def test_sin_pypdf_se_dice_como_ponerlo(tmp_path, monkeypatch):
    (tmp_path / "c.pdf").write_bytes(_pdf(["Se pierde agua"]))
    monkeypatch.setattr(documentos.platform, "system", lambda: "Windows")
    monkeypatch.setitem(sys.modules, "pypdf", None)
    with pytest.raises(ErrorGhost, match="requirements.txt"):
        documentos.leer(tmp_path, "c.pdf")


def _pdf(paginas):
    """Un PDF mínimo: una línea por página."""
    n = len(paginas)
    objetos = ["<< /Type /Catalog /Pages 2 0 R >>"]
    objetos.append(f"<< /Type /Pages /Count {n} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(n))}] >>")
    objetos.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, texto in enumerate(paginas):
        objetos.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 400] /Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {5 + 2 * i} 0 R >>"
        )
        orden = f"BT /F1 12 Tf 50 300 Td ({texto}) Tj ET"
        objetos.append(f"<< /Length {len(orden)} >>\nstream\n{orden}\nendstream")
    salida, sitios = b"%PDF-1.4\n", []
    for numero, objeto in enumerate(objetos, 1):
        sitios.append(len(salida))
        salida += f"{numero} 0 obj\n{objeto}\nendobj\n".encode()
    tabla = "".join(f"{sitio:010} 00000 n \n" for sitio in sitios)
    final = (
        f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n{tabla}trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>"
    )
    return salida + f"{final}\nstartxref\n{len(salida)}\n%%EOF\n".encode()


@pytest.mark.parametrize(
    ("archivo", "contenido", "motivo"),
    [
        ("nada.txt", None, "no encuentro"),
        ("vacio.txt", b" \n ", "no tiene texto"),
        ("foto.png", b"x", "no sé leer foto.png"),
        ("roto.docx", b"x", "no puedo leer roto.docx"),
        ("../fuera.txt", b"x", "no está en la carpeta"),
    ],
)
def test_un_documento_que_no_se_puede_leer_se_dice(tmp_path, archivo, contenido, motivo):
    dentro = tmp_path / "dentro"
    dentro.mkdir()
    if contenido is not None:
        (dentro / archivo).write_bytes(contenido)
    with pytest.raises(ErrorGhost, match=motivo):
        documentos.leer(dentro, archivo)


def test_los_cortes_de_linea_de_un_pdf():
    assert (
        documentos._sin_cortes("la tube-\nría vieja\nde hierro.\nOtra frase")
        == "la tubería vieja de hierro.\nOtra frase"
    )
    assert documentos._sin_cortes("siem\u2010\npre modiﬁcar") == "siempre modificar"


# Tal cual


@pytest.mark.parametrize(
    ("frase", "esta"),
    [
        ("el 31% del agua suministrada", True),
        ("El 31 % del agua […] red antigua.", True),
        ("en la red antigua […] El 31 %", False),  # en otro orden
        ("El 32 % del agua", False),
        ("El 31 % del agua potable", False),
        ("kilometros", False),  # las tildes cuentan
        ("…", False),
    ],
)
def test_buscar_tal_cual(frase, esta):
    assert (literal.buscar(frase, Documento(PLAN)) is not None) is esta


def test_las_comillas_y_los_espacios_del_pdf_no_cuentan():
    assert literal.buscar('dijo "basta ya"', Documento("Y dijo «bas ta\nya» sin más")) is not None


# Las cifras


@pytest.mark.parametrize(
    ("texto", "vale"),
    [("1.200", {1200, 1.2}), ("1 200", {1200}), ("3,5", {3.5}), ("31.5", {31.5}), ("1.234,5", {1234.5}), ("95", {95})],
)
def test_lo_que_vale_una_cifra(texto, vale):
    assert cifras.valores_de(f"Son {texto} en total") == vale


def test_que_cifras_piden_una_fuente():
    dato = lambda texto: [cifra.escrita for cifra in cifras.en(texto) if cifra.es_dato]
    assert dato("En 2019, las 3 razones de la COVID-19") == []
    assert dato("3 millones, 450 casas y el 5 %") == ["3", "450", "5 %"]


# El respaldo


def test_todo_en_su_sitio(carpeta):
    assert dice(carpeta, "El 31 % del agua se pierde en fugas [[cita plan-1]].") == []


def test_una_nota_que_no_esta_en_el_documento(carpeta):
    malas = FICHAS.replace("El 31 %", "El 41 %")
    assert dice(carpeta, "Se pierde mucha [[cita plan-1]].", malas)[0] == (
        "falso",
        "La nota [plan-1] no está en «plan» tal como está escrita: cópiala otra vez",
    )


def test_un_documento_que_falta(carpeta):
    (carpeta / "fuentes" / "plan.txt").unlink()
    ((clase, motivo),) = dice(carpeta, "Se pierde mucha [[cita plan-1]].")
    assert clase == "falso" and "no encuentro el documento" in motivo


@pytest.mark.parametrize(
    ("prosa", "clase", "motivo"),
    [
        ("Se pierde el 45 % del agua [[cita plan-1]].", "falso", "«45 %» no sale en lo que citas"),
        (
            "El 31 % de 1.240 kilómetros [[cita plan-1]].",
            "sin_fuente",
            "«1.240» está en la fuente, pero no en la frase",
        ),
        ("Hay fugas [[cita plan-1]].\n\nSon 450 casas.", "sin_fuente", "El dato «450» no dice de dónde sale"),
        ("Hay fugas [[cita plan-1]]. En 1999 ya las había.", "falso", "«1999» no sale en lo que citas"),
        (
            "Hay fugas [[cita plan-1]]. Dice que «el agua es de todos los vecinos».",
            "falso",
            "no están en ninguna fuente",
        ),
        ("Se pierde mucha agua.", "sin_fuente", "sin citar ninguna de sus notas"),
    ],
)
def test_lo_que_no_esta_respaldado(carpeta, prosa, clase, motivo):
    ((cual, dicho),) = dice(carpeta, prosa)
    assert cual == clase and motivo in dicho


@pytest.mark.parametrize(
    "prosa",
    [
        "El 31 % se pierde, según el plan de 2019 [[cita plan-1]].",  # el año está en la referencia
        'Se pierde el 31 % [[cita plan-1]].\n\nSon 62 litros de 200 [[propio "cálculo mío"]].',
        "Hay fugas [[cita plan-1]], y «renovar un kilómetro de tubería cuesta 180.000 euros».",
        "Hay fugas [[cita plan-1]].\n\n1. Primera razón.\n2. Segunda razón.",
        "Hay 2 soluciones para lo que llaman «gran fuga» [[cita plan-1]].",
    ],
)
def test_lo_que_no_hay_que_avisar(carpeta, prosa):
    assert dice(carpeta, prosa) == []


def test_ideas_y_fuentes_sueltas(carpeta):
    (carpeta / "fuentes" / "otro.txt").write_text("Nada", encoding="utf-8")
    fichas = FICHAS + 'fuente otro "fuentes/otro.txt"\nidea sola "Hay que actuar"\nidea mia "Es urgente" propia\n'
    dicho = dice(carpeta, "Hay fugas [[cita plan-1]].", fichas)
    assert dicho == [
        ("sin_fuente", "La idea «Hay que actuar» no se apoya en ninguna nota: dale una, o márcala como propia"),
        ("suelto", "De la fuente «otro» no se ha copiado ninguna nota"),
        ("suelto", "La idea «Hay que actuar» no sale en ninguna escena"),
        ("suelto", "La idea «Es urgente» no sale en ninguna escena"),
    ]


# En la app


@pytest.fixture
def taller(tmp_path):
    t = Taller(tmp_path)
    t.historias.crear({"titulo": "Agua", "genero": "ensayo", "texto": "Se pierde el 45 % del agua."})
    return t


def _subir(taller, nombre="Plan del agua 2019.txt", texto=PLAN):
    datos = base64.b64encode(texto.encode()).decode()
    return taller.fuentes.anadir({"archivo": "agua.ghost", "nombre": nombre, "datos": datos})


def test_traer_un_documento_y_copiar_una_nota(taller, tmp_path):
    vista = _subir(taller)
    assert vista["genero"]["partes"] == "secciones"
    assert [(f["nombre"], f["archivo"], f["problema"]) for f in vista["fuentes"]] == [
        ("plan-agua", "fuentes/Plan del agua 2019.txt", None)
    ]
    leido = taller.fuentes.leer({"archivo": "agua.ghost", "fuente": "plan-agua"})
    assert "180.000 euros" in leido["paginas"][0][0]["texto"]
    copia = {"archivo": "agua.ghost", "fuente": "plan-agua", "texto": "La red tiene\n1.240 kilómetros."}
    vista = taller.fuentes.copiar(copia)
    assert [(n["nombre"], n["texto"], n["citada"]) for n in vista["notas"]] == [
        ("plan-agua-1", "La red tiene 1.240 kilómetros.", False)
    ]
    with pytest.raises(ErrorGhost, match="ya está entre las notas"):
        taller.fuentes.copiar(copia)
    with pytest.raises(ErrorGhost, match="no está en el documento tal cual"):
        taller.fuentes.copiar({**copia, "texto": "La red tiene 1.250 kilómetros."})
    assert taller.archivos()["manuscritos"] == ["agua.md"]
    vista = taller.cambios.cambiar({"archivo": "agua.ghost", "accion": "deshacer"})
    assert vista["notas"] == [] and len(vista["fuentes"]) == 1


def test_un_ensayo_entero_por_donde_lo_pide_la_pagina(tmp_path):
    servidor = Servidor(tmp_path, 0)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()

    def pedir(ruta, **pide):
        conexion = http.client.HTTPConnection("127.0.0.1", servidor.server_address[1])
        cuerpo = json.dumps({"archivo": "agua.ghost", **pide}) if pide else None
        conexion.request("POST" if pide else "GET", ruta, cuerpo, {"Content-Type": "application/json"})
        respuesta = conexion.getresponse()
        dicho = json.loads(respuesta.read())
        assert respuesta.status == 200, dicho
        return dicho

    try:
        assert "ensayo" in [genero["clave"] for genero in pedir("/api/archivos")["generos"]]
        pedir("/api/crear", titulo="Agua", genero="ensayo", texto="La red tiene 1.240 kilómetros.")
        datos = base64.b64encode(PLAN.encode()).decode()
        pedir("/api/fuente_nueva", nombre="Plan del agua 2019.txt", datos=datos)
        pedir("/api/fuente_como", fuente="plan-agua", referencia="Plan del agua, 2019")
        pedir("/api/nota_nueva", fuente="plan-agua", texto="La red tiene 1.240 kilómetros.")
        pedir("/api/tesis", texto="La red es demasiado larga")
        vista = pedir("/api/idea", texto="La red es muy larga", notas=["plan-agua-1"])
        assert (vista["tesis"], [idea["notas"] for idea in vista["ideas"]]) == (
            "La red es demasiado larga",
            [["plan-agua-1"]],
        )
        assert pedir("/api/fuente?archivo=agua.ghost&fuente=plan-agua")["paginas"][0][0]["texto"]
        citado = "# Agua\n\n**1.** La red tiene 1.240 kilómetros[[cita plan-agua-1]].\n"
        assert (
            "[^1]: Plan del agua, 2019: «La red tiene 1.240 kilómetros»."
            in pedir("/api/publicable", md=citado)["texto"]
        )
        pedir("/api/fuente_quitar", idea=vista["ideas"][0]["nombre"])
    finally:
        servidor.shutdown()


def test_el_documento_se_ve_por_paginas_con_sus_notas():
    documento = Documento("Uno. Dos y\ntres.\fCuatro y cinco.\fSeis.", con_paginas=True)
    notas = {"p-1": "Dos y tres. Cuatro", "p-2": "y tres", "p-3": "cinco", "p-4": "no está"}
    assert fuentes._en_trozos(documento, notas) == [
        [{"texto": "Uno. "}, {"texto": "Dos y\ntres.", "nota": "p-1"}],
        [{"texto": "Cuatro", "nota": "p-1"}, {"texto": " y "}, {"texto": "cinco", "nota": "p-3"}, {"texto": "."}],
        [{"texto": "Seis."}],
    ]


def test_como_se_cita_un_documento(taller):
    _subir(taller)
    vista = taller.fuentes.citar_como({"archivo": "agua.ghost", "fuente": "plan-agua", "referencia": "Ayto., 2019"})
    assert [(f["referencia"], f["archivo"]) for f in vista["fuentes"]] == [
        ("Ayto., 2019", "fuentes/Plan del agua 2019.txt")
    ]


def test_la_tesis_y_las_ideas_se_cambian_desde_la_pantalla(taller, tmp_path):
    pide = {"archivo": "agua.ghost"}
    ghost = tmp_path / "agua.ghost"
    ghost.write_text(FICHAS + SECCION + "  debe sostiene fugas\n", encoding="utf-8")
    assert (
        taller.fuentes.cambiar_tesis({**pide, "texto": "Reparar es «lo primero»"})["tesis"] == "Reparar es «lo primero»"
    )
    assert ghost.read_text(encoding="utf-8").count("tesis") == 1
    assert not taller.fuentes.cambiar_tesis({**pide, "texto": " "})["tesis"]
    ideas = taller.fuentes.apuntar_idea({**pide, "texto": "Traer agua es caro", "propia": True})["ideas"]
    assert [(idea["nombre"], idea["notas"], idea["propia"]) for idea in ideas][-1] == ("traer-agua", [], True)
    cambiada = {**pide, "idea": "traer-agua", "texto": "Traer agua cuesta más", "notas": ["plan-1"]}
    ideas = taller.fuentes.apuntar_idea(cambiada)["ideas"]
    assert [(idea["texto"], idea["notas"]) for idea in ideas][-1] == ("Traer agua cuesta más", ["plan-1"])
    with pytest.raises(ErrorGhost, match="nota sin declarar"):
        taller.fuentes.apuntar_idea({**pide, "texto": "Otra", "notas": ["nada-9"]})


def test_lo_que_se_objetaba_a_una_idea_que_se_quita_va_contra_la_tesis(taller, tmp_path):
    pide, ghost = {"archivo": "agua.ghost"}, tmp_path / "agua.ghost"
    suya = 'objecion plazo a fugas "Se tardaría décadas, y es mucho" con plan-1\n'
    ghost.write_text(FICHAS + suya + SECCION + "  debe contesta plazo\n", encoding="utf-8")
    with pytest.raises(ErrorGhost, match="ahí se apoya la idea"):
        taller.fuentes.quitar({**pide, "nota": "plan-1"})
    taller.fuentes.quitar({**pide, "idea": "fugas"})
    historia = lectura.leer(ghost.read_text(encoding="utf-8"))
    assert historia.objeciones["plazo"][:3] == ("tesis", "Se tardaría décadas, y es mucho", ["plan-1"])
    with pytest.raises(ErrorGhost, match="ahí se apoya una objeción"):
        taller.fuentes.quitar({**pide, "nota": "plan-1"})


def test_quitar_no_deja_nada_cojo(taller, tmp_path):
    pide, ghost, md = {"archivo": "agua.ghost"}, tmp_path / "agua.ghost", tmp_path / "agua.md"
    (tmp_path / "fuentes").mkdir(exist_ok=True)
    (tmp_path / "fuentes" / "plan.txt").write_text(PLAN, encoding="utf-8")
    ghost.write_text(FICHAS + SECCION + "  debe sostiene fugas\n", encoding="utf-8")
    md.write_text("# Cuánta\n\nSe pierde el 31 % [[cita plan-1]].\n", encoding="utf-8")
    for que in ({"fuente": "plan"}, {"nota": "plan-1"}):
        with pytest.raises(ErrorGhost, match="ahí se apoya la idea «La red pierde demasiada agua»"):
            taller.fuentes.quitar({**pide, **que})
    assert taller.fuentes.quitar({**pide, "idea": "fugas"})["ideas"] == []
    assert "sostiene" not in ghost.read_text(encoding="utf-8")  # tampoco lo que la sección tenía que sostener
    with pytest.raises(ErrorGhost, match="se cita en la escena 1, «Cuánta»"):
        taller.fuentes.quitar({**pide, "nota": "plan-1"})
    md.write_text("# Cuánta\n\nSe pierde mucha.\n", encoding="utf-8")
    queda = taller.fuentes.quitar({**pide, "fuente": "plan"})
    assert (queda["fuentes"], queda["notas"]) == ([], [])
    assert (tmp_path / "fuentes" / "plan.txt").exists()  # el documento es del autor


def test_un_documento_malo_no_se_queda(taller, tmp_path):
    with pytest.raises(ErrorGhost, match="no tiene texto"):
        _subir(taller, texto="  ")
    with pytest.raises(ErrorGhost, match="no sé leer"):
        _subir(taller, "foto.png")
    assert not any((tmp_path / "fuentes").iterdir())
    _subir(taller)
    with pytest.raises(ErrorGhost, match="ya está entre las fuentes"):
        _subir(taller)
    assert [f["archivo"] for f in _subir(taller, texto="Otro plan distinto")["fuentes"]] == [
        "fuentes/Plan del agua 2019.txt",
        "fuentes/Plan del agua 2019 2.txt",
    ]


def test_los_avisos_dicen_seccion_y_llevan_a_la_frase(taller):
    aviso = next(a for a in taller.historias.ver("agua.ghost")["avisos"] if a["tipo"] == "texto")
    assert (aviso["clase"], aviso["nombre"]) == ("hueco", "Sin fuente")
    assert aviso["hechos"] == [
        {
            "linea": None,
            "escena": "1",
            "cita": None,
            "frase": "«Se pierde el 45 % del agua.»",
            "sitio": (3, 13, 15),
        }
    ]
    abierto = taller.editor.abrir("agua.ghost")
    pide = {"archivo": "agua.ghost", "ghost": abierto["ghost"]["texto"], "md": abierto["md"]["texto"]}
    comprobado = taller.editor.comprobar(pide)
    assert [(d["fichero"], d["linea"], d["desde"], d["clase"]) for d in comprobado["diagnosticos"]] == [
        ("md", 3, 13, "hueco")
    ]


def test_una_novela_no_tiene_fuentes(tmp_path):
    t = Taller(tmp_path)
    t.historias.crear({"titulo": "Agua"})
    with pytest.raises(ErrorGhost, match=r"en este género \(novela\) no hay fuentes"):
        _subir(t)


def test_las_versiones_guardan_las_fuentes(taller):
    _subir(taller)
    assert "fuentes/Plan del agua 2019.txt" in taller.versiones.almacen.archivos("agua.ghost")


# Publicarlo: notas al pie y bibliografía


PARA_PUBLICAR = """genero ensayo
historia "El agua"
manuscrito "agua.md"
fuente plan "plan.txt" "Plan del agua, 2019"
fuente acta "acta.txt"
nota a de plan "El 31 % del agua se pierde por fugas."
nota b de acta "El trasvase «no arregla nada», dijo el técnico."
idea x "Se pierde mucha agua" con a b
tesis "Primero, las fugas"
escena 1 "Lo que se pierde"
escena 2 "Lo que cuesta"
"""
PROSA_PUBLICADA = """# El agua

**1.** Se pierde el 31 %[[cita a]]. Y el trasvase no ayuda[[cita b a]]. Eso creo[[propio]].

- Un motivo.
- Otro, con *cursiva*[[cita b]].

:: sostiene x

**2.** Nada que citar.
"""


def _publicado(tmp_path, md=PROSA_PUBLICADA):
    (tmp_path / "plan.txt").write_text("El 31 % del agua se pierde por fugas.", encoding="utf-8")
    (tmp_path / "acta.txt").write_text("El trasvase «no arregla nada», dijo el técnico.", encoding="utf-8")
    return publicar.publicar(lectura.leer(PARA_PUBLICAR), md, tmp_path)


def test_cada_cita_sale_con_su_nota_y_al_final_la_bibliografia(tmp_path):
    assert (
        _publicado(tmp_path)
        == """# El agua

## Lo que se pierde

Se pierde el 31 %[^1]. Y el trasvase no ayuda[^2]. Eso creo.

- Un motivo.
- Otro, con *cursiva*[^3].

## Lo que cuesta

Nada que citar.

## Bibliografía

- acta.
- Plan del agua, 2019.

[^1]: Plan del agua, 2019: «El 31 % del agua se pierde por fugas».
[^2]: acta: «El trasvase “no arregla nada”, dijo el técnico»; véase la nota 1.
[^3]: véase la nota 2.
"""
    )


def test_con_capitulos_las_secciones_van_debajo(tmp_path):
    md = "# El agua\n\n## Primera parte\n\n**1.** Uno.\n\n**2.** Dos.\n"
    assert _publicado(tmp_path, md) == (
        "# El agua\n\n## Primera parte\n\n### Lo que se pierde\n\nUno.\n\n### Lo que cuesta\n\nDos.\n"
    )


def test_word_lleva_notas_al_pie_de_verdad(tmp_path):
    ruta = tmp_path / "e.docx"
    ruta.write_bytes(escribir_word.publicado_a_word(_publicado(tmp_path), "El agua"))
    with zipfile.ZipFile(ruta) as z:
        documento, notas = z.read("word/document.xml").decode(), z.read("word/footnotes.xml").decode()
        for archivo in z.namelist():
            ElementTree.fromstring(z.read(archivo))
        assert "footnotes+xml" in z.read("[Content_Types].xml").decode()
        assert "footnotes.xml" in z.read("word/_rels/document.xml.rels").decode()
    assert documento.count("<w:footnoteReference ") == 3 and "[^" not in documento
    assert 'w:val="Heading1"/></w:pPr><w:r><w:t xml:space="preserve">Lo que se pierde' in documento
    assert notas.count("<w:footnote ") == 5 and "«El 31 % del agua se pierde por fugas»" in notas
    assert "El 31 % del agua se pierde por fugas" in documentos.leer_ruta(ruta).texto  # y otro ensayo lo puede citar


def test_el_epub_enlaza_cada_nota(tmp_path):
    datos, _ = epub.publicado_a_epub(_publicado(tmp_path), "El agua", "Yo")
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        uno = z.read("OEBPS/capitulo-001.xhtml").decode()
        for archivo in z.namelist():
            if archivo.endswith(("xhtml", "opf", "ncx")):
                ElementTree.fromstring(z.read(archivo))
        assert "Bibliografía" in z.read("OEBPS/nav.xhtml").decode()
    assert '31 %<a class="llamada" epub:type="noteref" href="#nota-1" id="llamada-1">1</a>.' in uno
    assert uno.count("<aside ") == 3 and "<ul><li>Un motivo.</li>" in uno and "[^" not in uno


def test_se_exporta_desde_la_app_y_desde_la_terminal(tmp_path, capsys):
    _publicado(tmp_path)
    (tmp_path / "agua.ghost").write_text(PARA_PUBLICAR, encoding="utf-8")
    (tmp_path / "agua.md").write_text(PROSA_PUBLICADA, encoding="utf-8")
    taller = Taller(tmp_path)
    assert b"footnotes" in taller.historias.a_word({"archivo": "agua.ghost"})
    assert taller.historias.a_epub({"archivo": "agua.ghost"})[1] == 0
    sin_guardar = taller.historias.publicable({"archivo": "agua.ghost", "md": "# El agua\n\n**2.** Cambiado.\n"})[1]
    assert sin_guardar == "# El agua\n\n## Lo que cuesta\n\nCambiado.\n"
    assert principal.main(["exportar", str(tmp_path / "agua.ghost"), "--como", "word"]) == 0
    assert (tmp_path / "agua.docx").is_file() and "Guardado" in capsys.readouterr().out

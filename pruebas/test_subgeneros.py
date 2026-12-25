"""Un subgénero de punta a punta: se elige en el .ghost, cambia lo que se le dice al modelo, choca con lo que no le cabe
y se ve en la app. Con un modelo de mentira."""

from __future__ import annotations

import pytest
from test_escritor import plan
from test_por_pasos import PROSA, banco  # noqa: F401  (es el decorado)

from ghostwriter.arnes import texto
from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.piezas import ESCRIBIR, PLANEAR, Clase, Regla
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller import como_se_escribe
from ghostwriter.terminal import principal
from ghostwriter.textos import lo_pedido

UNA_ESCENA = 'historia "T"\nescena 1 "Uno"\n'


def con_cabecera(banco, *lineas):  # noqa: F811
    """Pone esas líneas delante de lo que ya tiene el .ghost."""
    ruta = banco.carpeta / "carta.ghost"
    genero, *pide = lineas
    ruta.write_text("\n".join([genero, ruta.read_text(encoding="utf-8").rstrip(), *pide, ""]), encoding="utf-8")


def sistema(falso):
    """Lo que se le dice al modelo que es, en cada petición."""
    return [pedido["mensajes"][0]["content"] for pedido in falso.recibidos]


# Lo que se pide en el .ghost


def test_el_genero_puede_ser_cualquiera_del_arbol_con_tilde_o_sin_ella():
    assert lectura.leer("genero fabula\n" + UNA_ESCENA).genero is generos.GENEROS["fabula"]
    assert lectura.leer("genero fábula\n" + UNA_ESCENA).genero is generos.GENEROS["fabula"]
    for reune in ("literario", "academico", "texto"):  # no son un texto: solo reúnen a otros
        with pytest.raises(ErrorGhost, match="género"):
            lectura.leer(f"genero {reune}\n" + UNA_ESCENA)


def test_lo_que_se_pide_vale_para_todo_y_en_una_escena_solo_para_ella():
    historia = lectura.leer('historia "T"\npide tono "seco"\nescena 1 "a"\n  pide tono "tierno"\nescena 2 "b"\n')
    tonos = [historia.genero.en(parte).configuracion().valores["tono"].es for parte in historia.escenas.values()]
    assert tonos == ["tierno", "seco"]


@pytest.mark.parametrize(
    "lineas, error",
    [
        ("pide tono", 'así: pide tono "irónico"|pide tono'),
        ("pide versos 8", "«pide versos» no se puede aquí. Se puede pedir: "),
        ("pide palabras muchas", "«muchas» tendría que ser un número"),
        ('pide tono "a"\npide tono "b"', "línea 3: «pide tono» ya está dicho"),
        ('escena 1 "a"\n  pide partes 3', "no se puede aquí"),
    ],
)
def test_lo_que_no_se_puede_pedir_se_dice(lineas, error):
    with pytest.raises(ErrorGhost, match=error):
        lectura.leer('historia "T"\n' + lineas + "\n")


def test_una_propiedad_puede_seguir_llamandose_pide():
    historia = lectura.leer(
        'historia "T"\ntipo Plato := sopa | queso\npropiedad pide : Personaje -> Plato\npersonaje Ana\npide Ana = sopa\n'
    )
    assert historia.valores and not historia.genero.pedido


# Lo que choca se para


CHOCAN = {
    "un soneto de 20 versos": ("genero soneto", "pide versos 20", "dejar 14"),
    "un haiku de 5 versos": ("genero haiku", "pide versos 5", "dejar 3"),
    "un haiku que sea un soneto": ("genero haiku", "pide forma soneto", "dejar «haiku»"),
    "un microrrelato de 2000 palabras": ("genero microrrelato", "pide palabras 2000", "«Cuento o relato»"),
}


@pytest.mark.parametrize("caso", CHOCAN)
def test_lo_que_no_cabe_para_a_la_ia_y_dice_que_se_puede_hacer(caso, banco, capsys):  # noqa: F811
    genero, pide, salida = CHOCAN[caso]
    con_cabecera(banco, genero, pide)
    falso = banco.modelo(plan())
    motivo = banco.pasos.ver("carta.ghost")["no_puede"]
    assert "No cabe todo lo que pides" in motivo and salida in motivo
    with pytest.raises(ErrorGhost, match="No cabe"):
        banco.pide("empezar", idea="Una carta que llega tarde", escenas=1)
    assert principal.main(["escribir", str(banco.carpeta), "carta", "--idea", "Una carta que llega tarde"]) == 2
    assert salida in capsys.readouterr().err
    assert falso.recibidos == []  # ni se le pregunta al modelo
    [aviso] = banco.taller.historias.ver("carta.ghost")["avisos"]
    assert aviso["clase"] == "choque" and salida in aviso["motivo"]


def test_lo_que_no_cabe_en_una_escena_dice_en_cual():
    historia = lectura.leer('genero romance\nhistoria "T"\nescena 1 "a"\nescena 2 "b"\n  pide forma soneto\n')
    chocan = [aviso for aviso in lo_pedido.comprobar(historia, "") if aviso.clase == lo_pedido.NO_CABE]
    assert [aviso.parte for aviso in chocan] == ["2"]


def test_lo_que_se_puede_contar_se_cuenta_en_el_texto():
    def dice(cabecera, palabras):
        md = f"# T\n\n**1.** {'palabra ' * palabras}\n"
        return [(aviso.clase, aviso.motivo) for aviso in lo_pedido.comprobar(lectura.leer(cabecera + UNA_ESCENA), md)]

    assert dice("genero microrrelato\n", 200) == []
    [(tipo, motivo)] = dice("genero microrrelato\n", 400)
    assert tipo == "se sale" and "Tiene 400 palabras, y «Microrrelato» pide de 20 a 300" in motivo
    assert dice("pide palabras 300\n", 330) == []  # «300» son unas 300
    assert dice("pide palabras 300\n", 900) == [("otro largo", "Tiene 900 palabras, y pides 300")]


# Llega al modelo


def test_un_subgenero_que_son_solo_datos_recorre_el_camino_entero(banco, monkeypatch):  # noqa: F811
    """Criterio 9: ninguna línea de código sabe qué es una novela de espías."""
    al_planear = Regla("plan-espias", "Alguien trabaja para dos bandos.", (PLANEAR,), obliga=True)
    al_escribir = Regla("espias", "Nadie dice para quién trabaja.", (ESCRIBIR,))
    espias = Clase("espias", "Espías", "novela", "Dobles juegos.", es="una de espías", reglas=(al_planear, al_escribir))
    monkeypatch.setitem(CATALOGO.clases, "espias", espias)
    monkeypatch.setitem(generos.GENEROS, "espias", generos.del_catalogo("espias"))
    con_cabecera(banco, "genero espias", 'pide tono "seco"')
    falso = banco.modelo(plan())

    vista = banco.pide("empezar", idea="Una carta sin firma hace volver a Elena", escenas=2)
    al_plan = sistema(falso)[0]
    assert "- Alguien trabaja para dos bandos." in al_plan and "- Pocos elementos y bien usados" in al_plan
    assert "Tono: seco. Lo ha pedido el autor." in al_plan
    assert vista["plan"]["problemas"] == []

    vista = banco.pide("aprobar")
    a_la_escena = sistema(falso)[-1]
    assert "- Nadie dice para quién trabaja." in a_la_escena and "Tono: seco." in a_la_escena
    assert "Alguien trabaja" not in a_la_escena  # eso era para el plan
    banco.aprobar(banco.aprobar(vista))
    historia = lectura.leer(banco.leer("ghost"))
    assert historia.genero.clave == "espias" and historia.genero.pedido == {"tono": "seco"}  # el plan no se lo lleva
    assert len(texto.partir(banco.leer("md"))) == 2

    datos = banco.taller.historias.ver("carta.ghost")
    assert datos["genero"]["familia"][:2] == ["espias", "novela"]  # la página lo trata como a una novela
    assert "espias" in [tipo["clave"] for tipo in datos["como"]["tipos"]]


def test_lo_que_se_pide_en_una_escena_solo_llega_a_esa(banco):  # noqa: F811
    falso = banco.modelo(plan())
    banco.con_plan()
    ruta = banco.carpeta / "carta.ghost"
    ghost = ruta.read_text(encoding="utf-8")
    segunda = next(linea for linea in ghost.splitlines() if linea.startswith("escena 2"))
    ruta.write_text(ghost.replace(segunda, segunda + '\n  pide voz "la cuenta el perro"'), encoding="utf-8")
    assert not any("la cuenta el perro" in dicho for dicho in sistema(falso))
    banco.aprobar(banco.pasos.ver("carta.ghost"))
    assert "Voz: la cuenta el perro." in sistema(falso)[-1]
    assert falso.recibidos[-1]["mensajes"][1]["content"].endswith("\nVoz: la cuenta el perro. Lo ha pedido el autor.")


def una_sola(p):
    p["capitulos"][0]["escenas"] = p["capitulos"][0]["escenas"][:1]
    p["capitulos"][0]["escenas"][0].update(responde=[], plantea=[])
    p.update(secretos=[], objetos=[], preguntas=[])


def test_un_relato_no_se_parte_en_capitulos_y_tiene_las_escenas_de_su_clase(banco):  # noqa: F811
    con_cabecera(banco, "genero fabula")
    assert banco.pasos.ver("carta.ghost")["cuanto"]["partes"] == {"es": 1, "de": 1, "a": 1}

    falso = banco.modelo(plan(una_sola), prosas=[PROSA.format("Elena")] * 9)
    vista = banco.pide("empezar", idea="Una cigarra llama a la hormiga", escenas=6)  # pide seis: en una fábula, una
    assert "Una fábula" in falso.recibidos[0]["mensajes"][1]["content"] or "fábula" in sistema(falso)[0]
    assert vista["idea"]["escenas"] == 1
    banco.pide("aprobar", aunque_choque=True)
    ghost = banco.leer("ghost")
    assert "capitulo" not in ghost and list(lectura.leer(ghost).escenas) == ["1"]
    assert "- Acaba con la moraleja" in sistema(falso)[-1]


def test_si_la_ia_se_deja_la_moraleja_se_le_pide_solo_eso(banco):  # noqa: F811
    con_cabecera(banco, "genero fabula")
    cuento = PROSA.format("Elena")
    falso = banco.modelo(plan(una_sola), prosas=[cuento, "Quien no guarda, no abre."])
    banco.pide("empezar", idea="Una cigarra llama a la hormiga", escenas=1)
    escrita = banco.pide("aprobar", aunque_choque=True)["por_aprobar"][0]["texto"]
    assert "Le falta algo: «Fábula» lo lleva siempre" in falso.recibidos[2]["mensajes"][1]["content"]
    assert escrita.rstrip().endswith("\n\nQuien no guarda, no abre.")
    assert cuento.split("\n")[0] in escrita  # lo demás, como estaba


# «Así se va a escribir»


def como(ghost):
    return como_se_escribe.ver(lectura.leer(ghost + UNA_ESCENA))


def test_la_tarjeta_dice_de_donde_sale_cada_cosa():
    suyo = como('genero fabula\npide tono "irónico"\npide voz "primera persona"\n')
    dicho = {cosa["clave"]: cosa for cosa in suyo["se_pide"]}
    assert suyo["es"] == "una fábula" and suyo["linaje"] == ["Literario", "Cuento o relato", "Fábula"]
    assert dicho["tono"]["tuyo"] == "irónico" and dicho["tono"]["de_serie"] is None
    assert dicho["voz"]["tuyo"] == "primera persona" and dicho["voz"]["de_serie"]["de"] == "Cuento o relato"
    assert [(cosa["clave"], cosa["es"], cosa["fijo"]) for cosa in suyo["lleva"]] == [
        ("partes", "1", True),
        ("palabras", "300", False),
    ]
    al_escribir = next(de["reglas"] for de in suyo["reglas"] if de["cuando"] == "Al escribir")
    assert al_escribir[0]["dice"].startswith("Acaba con la moraleja") and al_escribir[0]["obliga"]
    assert {regla["de"] for regla in al_escribir} >= {"Fábula", "Cuento o relato, al narrar", "Literario", "Texto"}
    assert [(quita["de"], "moraleja" in quita["dice"]) for quita in suyo["no_valen"]] == [("Fábula", True)]


@pytest.mark.parametrize("clave", list(generos.GENEROS))
def test_la_tarjeta_sale_en_todos_los_generos(clave):
    suyo = como(f"genero {clave}\n")
    assert suyo["choques"] == [] and suyo["reglas"] and suyo["es"].startswith("un")
    assert not any("{" in regla["dice"] for de in suyo["reglas"] for regla in de["reglas"])


def test_cambiar_de_tipo_o_lo_que_se_pide_se_escribe_en_el_ghost():
    ghost = '# mío\nhistoria "T"\npersonaje Ana\n\ncapitulo "Uno"\nescena 1 "Uno"\n'
    pide = lambda texto, **cambio: como_se_escribe.cambiar(texto, cambio)
    terror = pide(ghost, genero="terror")
    assert terror == "genero terror\n" + ghost
    assert pide(terror, genero="misterio") == "genero misterio\n" + ghost
    assert pide(terror, genero="novela") == ghost  # sin decirlo, es una novela

    seco = pide(ghost, dimension="tono", valor='seco, y "duro"')
    assert "personaje Ana\npide tono" in seco and lectura.leer(seco).genero.pedido["tono"].startswith("seco, y")
    tierno = pide(seco, dimension="tono", valor="tierno")
    assert tierno.count("pide tono") == 1 and lectura.leer(tierno).genero.pedido == {"tono": "tierno"}
    assert pide(tierno, dimension="tono", valor=" ") == ghost
    assert "pide palabras 800\n" in pide(ghost, dimension="palabras", valor="800")
    for mal in ({"genero": "literario"}, {"dimension": "tema", "valor": "x"}, {"dimension": "palabras", "valor": "x"}):
        with pytest.raises(ErrorGhost):
            pide(ghost, **mal)


def test_cuantas_partes_se_proponen_en_cada_genero(banco):  # noqa: F811
    antes, propone = banco.leer("ghost"), {}
    for clave in ("novela", "relato", "microrrelato", "poema", "soneto"):
        (banco.carpeta / "carta.ghost").write_text(f"genero {clave}\n{antes}", encoding="utf-8")
        propone[clave] = banco.pasos.ver("carta.ghost")["cuanto"]["partes"]["es"]
    assert propone == {"novela": 6, "relato": 3, "microrrelato": 1, "poema": 1, "soneto": 1}


def test_en_la_app_se_elige_se_cambia_y_se_deshace(tmp_path, banco):  # noqa: F811
    taller = banco.taller
    elegibles = {
        genero["clave"]: [tipo["clave"] for tipo in genero["tipos"]] for genero in taller.archivos()["generos"]
    }
    assert list(elegibles) == [
        *("novela", "relato", "guion", "ensayo", "tesis", "informe", "carta", "contrato", "manual", "articulo"),
        *("noticia", "discurso", "biografia", "video", "anuncio", "poema", "cancion"),
    ]
    assert "fabula" in elegibles["relato"] and elegibles["poema"] == ["oda", "elegia"]  # las formas se eligen aparte
    taller.historias.crear({"titulo": "La cigarra", "genero": "fabula"})
    vista = taller.historias.cambiar_como({"archivo": "la-cigarra.ghost", "dimension": "tono", "valor": "irónico"})
    assert vista["como"]["se_pide"][2]["tuyo"] == "irónico"
    assert not any(hecho["verbo"] == "pide" for hecho in vista["hechos"])  # no es una ficha: sale en la tarjeta
    taller.cambios.cambiar({"archivo": "la-cigarra.ghost", "accion": "deshacer"})
    assert "pide" not in (tmp_path / "la-cigarra.ghost").read_text(encoding="utf-8")


# Lo que una clase lleva siempre y el programa puede mirar

FABULA = "genero fabula\n" + UNA_ESCENA
CUENTO = "La cigarra llamó. La hormiga no abrió."


def _le_falta(ghost, cuerpo):
    historia = lectura.leer(ghost)
    return [aviso for aviso in lo_pedido.comprobar(historia, f"# T\n\n**1.** {cuerpo}\n") if aviso.clase == "le falta"]


def test_a_una_fabula_sin_moraleja_le_falta_algo():
    [aviso] = _le_falta(FABULA, CUENTO)
    assert "Fábula" in aviso.motivo and "moraleja" in aviso.motivo
    assert _le_falta(FABULA, CUENTO + " Quien no guarda, no abre.")  # pegada al cuento no se lee como moraleja
    assert not _le_falta(FABULA, CUENTO + "\n\nQuien no guarda, no abre.")


def test_solo_se_le_exige_a_quien_la_lleva():
    assert not _le_falta("genero relato\n" + UNA_ESCENA, CUENTO)
    assert not _le_falta(FABULA, "")  # aún sin escribir


def test_lo_que_se_puede_mirar_se_sabe_mirar():
    reglas = [regla for clase in CATALOGO.clases.values() for regla in clase.reglas]
    assert {regla.se_ve for regla in reglas if regla.se_ve} <= set(lo_pedido.SE_VE)

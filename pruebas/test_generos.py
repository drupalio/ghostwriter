"""Los géneros: la novela es el primero, y el camino (encargo, plan, partes, aprobar) no depende de ella."""

from __future__ import annotations

import pytest
from test_por_pasos import PROSA, banco, como  # noqa: F401  (banco es el decorado)

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.piezas import Clase
from ghostwriter.escritor import oficios
from ghostwriter.escritor.oficio import Oficio
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje import generos, lectura
from ghostwriter.lenguaje.modelo import ErrorGhost

NOVELA = 'historia "T"\npersonaje Ana nace 1980\n'


def test_sin_decirlo_es_una_novela():
    assert lectura.leer(NOVELA).genero is generos.NOVELA
    assert lectura.leer("# una nota\n\ngenero novela\n" + NOVELA).genero is generos.NOVELA


def test_el_genero_va_en_la_primera_linea():
    with pytest.raises(ErrorGhost, match="línea 3: «genero» va una vez y en la primera línea"):
        lectura.leer(NOVELA + "genero novela\n")
    with pytest.raises(ErrorGhost, match="género"):
        lectura.leer("genero soneto\n" + NOVELA)


def test_una_novela_puede_tener_una_propiedad_que_se_llame_genero():
    historia = lectura.leer(
        'historia "T"\ntipo Genero := femenino | masculino\npropiedad genero : Personaje -> Genero\n'
        "personaje Ana\ngenero Ana = femenino\n"
    )
    assert [valor[:3] for valor in historia.valores] == [("genero", "Ana", "femenino")]


def test_todos_los_generos_se_saben_escribir():
    for genero in generos.GENEROS.values():
        oficio = oficios.de(genero)
        assert bool(oficio.autor) == (genero.versifica or genero.se_firma), genero.clave
        assert bool(oficio.reunir) == genero.argumenta, genero.clave


# Un género de mentira, sin personajes ni lugares: si algo del camino diera por hecho que es una novela, fallaría

COCINA = Clase("receta", "Receta", "texto", parte=("receta", "recetas"))
RECETA = generos.Genero("receta", "Receta", ("receta", "recetas"), generos.ESTRUCTURA | {"tema", "trata"})


class Recetario:
    """El plan de una receta: {"titulo", "pasos": [{"titulo", "que_pasa"}]}."""

    def __init__(self, plan, _idea, _modelo, _pedidas=None):
        self.errores = [] if plan.get("pasos") else ["Faltan los pasos."]
        self.ghost = f'historia "{plan["titulo"]}"\ntema masa "la masa"\n' + "".join(
            f'escena {n} "{paso["titulo"]}"\n  # qué pasa: {paso["que_pasa"]}\n  debe trata masa\n'
            for n, paso in enumerate(plan["pasos"], 1)
        )


@pytest.fixture
def receta(banco, monkeypatch):  # noqa: F811
    cocinero = Oficio(
        esquema=obj(titulo=TXT, pasos=lista(obj(titulo=TXT, que_pasa=TXT))),
        planea="Planeas recetas.\n{reglas}",
        encargar=lambda idea: f"Quiero {idea.texto}, en {idea.escenas} pasos.",
        traducir=Recetario,
        escribe="Escribes un paso de una receta.",
        conserva="los ingredientes",
        pedido=lambda historia, ghost, parte, estado, palabras: f"El paso «{historia.escenas[parte].titulo}».",
    )
    monkeypatch.setitem(CATALOGO.clases, "receta", COCINA)
    monkeypatch.setitem(generos.GENEROS, "receta", RECETA)
    monkeypatch.setitem(oficios.OFICIOS, "receta", cocinero)
    ruta = banco.carpeta / "carta.ghost"
    ruta.write_text("genero receta\n" + ruta.read_text(encoding="utf-8"), encoding="utf-8")
    return banco


def test_otro_genero_recorre_el_mismo_camino(receta):
    pasos = [{"titulo": "Amasar", "que_pasa": "Se mezcla todo."}, {"titulo": "Hornear", "que_pasa": "Al horno."}]
    f = receta.modelo({"titulo": "Pan", "pasos": pasos}, prosas=[PROSA.format("Alguien")] + [PROSA.format("Otro")] * 9)
    vista = receta.pide("empezar", idea="un pan de pueblo", escenas=2)
    hereda = "- No repitas la misma idea en dos recetas: que cada parte traiga algo nuevo."
    assert f.recibidos[0]["mensajes"][0]["content"] == f"Planeas recetas.\n{hereda}"
    assert f.recibidos[0]["mensajes"][1]["content"] == "Quiero un pan de pueblo, en 2 pasos."
    assert vista["plan"]["problemas"] == []
    vista = receta.pide("aprobar")
    assert receta.leer("ghost").startswith("genero receta\n")
    assert [parte["titulo"] for parte in vista["partes"]] == ["Amasar", "Hornear"]
    assert "El paso «Amasar»." in f.recibidos[-1]["mensajes"][1]["content"]
    vista = receta.pide("aprobar")
    assert como(vista) == ["escrita", "por aprobar"]
    assert como(receta.pide("aprobar")) == ["escrita", "escrita"]
    assert lectura.leer(receta.leer("ghost")).genero is RECETA


def test_lo_que_no_es_del_genero_se_dice(receta):
    with pytest.raises(ErrorGhost, match=r"línea 2: «personaje» no se usa en este género \(receta\)"):
        lectura.leer('genero receta\npersonaje Ana\nhistoria "T"\n')
    with pytest.raises(ErrorGhost, match="«muere» no se usa"):
        lectura.leer('genero receta\nescena 1 "a"\n  debe muere Ana\n')

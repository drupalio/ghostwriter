"""Lo que se comprueba, sin IA, en una noticia, un discurso y un anuncio: que nadie diga lo que no ha dicho, cuánto dura y
que no se prometa nada de más."""

from __future__ import annotations

import pytest

from ghostwriter.escritor.prosa.pedido import pedido
from ghostwriter.ia.clasificar import Encargo
from ghostwriter.lenguaje import cantidades, generos, lectura
from ghostwriter.taller import encargos
from ghostwriter.textos import avisos


def avisa(genero, texto, *datos, titulo="T"):
    """[(qué clase de aviso, qué dice)] de un texto de una sola parte, con esos datos del autor."""
    lineas = [f"genero {genero}", f'historia "{titulo}"', *(f"dato '{dato}'" for dato in datos), 'escena 1 "T"']
    historia = lectura.leer("\n".join(lineas).replace("'", '"') + "\n")
    return [(aviso.clase, aviso.motivo) for aviso in avisos.comprobar(historia, f"# T\n\n**1.** {texto}\n", None)]


# Nadie dice lo que no ha dicho


def test_unas_palabras_entre_comillas_que_no_ha_dado_el_autor_se_avisan():
    [(clase, motivo)] = avisa("noticia", "El centro abrió. «Es un gran paso para el barrio», dijo su directora.")
    assert clase == "no lo has dicho" and "Es un gran paso para el barrio" in motivo


def test_las_que_ha_dado_no():
    dato = "La directora dijo: es un gran paso para el barrio"
    assert avisa("noticia", "«Es un gran paso para el barrio», dijo la directora.", dato) == []


@pytest.mark.parametrize("dicho", ["El llamado «kilómetro cero» abrió.", "Vendían «lo de siempre»."])
def test_un_apodo_entre_comillas_no_es_una_declaracion(dicho):
    assert avisa("noticia", dicho) == []


def test_una_nota_de_prensa_acaba_con_su_contacto():
    assert avisa("comunicado", "La tienda abre un taller.\n\nContacto: [teléfono]")[0][0] == "por rellenar"
    [(clase, motivo)] = avisa("comunicado", "La tienda abre un taller.")
    assert clase == "le falta" and "«Nota de prensa» lo lleva siempre" in motivo


def test_una_cifra_pequena_tambien_es_un_dato_si_todo_sale_del_autor():
    [(clase, motivo)] = avisa("cronica", "Ganó tras 10 kilómetros y dio dos vueltas de más.")
    assert clase == "no lo has dicho" and motivo.startswith("«10 kilómetros»")
    assert avisa("cronica", "Ganó tras 10 kilómetros.", "La carrera tiene 10 kilómetros") == []
    assert avisa("articulo", "Hay 3 maneras de hacerlo.") == []  # ahí la IA explica cosas


# Un discurso se mide en minutos


def test_los_minutos_dicen_lo_largo_solo_de_lo_que_se_dice_en_voz_alta():
    dicho = cantidades.leer("un discurso de tres minutos para la boda de mi hermano")
    assert cantidades.en_palabras(dicho, cantidades.POR_MINUTO) == (390, "tres minutos")
    assert cantidades.en_palabras(dicho) is None  # «una receta de 30 minutos» no son 3900 palabras


def test_al_pedir_minutos_se_proponen_sus_palabras():
    segun = encargos.proponer(Encargo("discurso", medidas=cantidades.leer("de dos minutos")))["segun"]
    assert [(uno["valor"], uno["dice"]) for uno in segun["discurso"]["pide"]] == [(260, "dos minutos")]
    assert segun["receta"]["pide"] == []


def test_se_oye_lo_que_sabe_hablar():
    assert {clave for clave, genero in generos.GENEROS.items() if genero.se_oye} == {
        "discurso",
        "brindis",
        "homenaje",
        "agradecimiento",
        "video",
        "podcast",
    }


def test_un_brindis_acaba_brindando():
    assert avisa("brindis", "Amigos:\n\nLlegó tarde a su propia boda.\n\nPor ellos, levantad la copa.") == []
    assert avisa("brindis", "Amigos:\n\nLlegó tarde. Por ellos, que hoy se casan.") == []
    assert avisa("brindis", "Amigos:\n\nLlegó tarde a su propia boda.")[0][0] == "le falta"


def test_con_pocos_datos_se_pide_un_texto_corto():
    historia = lectura.leer('genero noticia\nhistoria "T"\ndato "La biblioteca abrirá por la noche"\nescena 1 "T"\n')
    assert "de unas 60 palabras" in pedido(historia, "", "1", {}, 200)
    pide = lectura.leer('genero noticia\nhistoria "T"\npide palabras 300\ndato "Abre de noche"\nescena 1 "T"\n')
    assert "de unas 300 palabras" in pedido(pide, "", "1", {}, 300)  # lo ha dicho él


def test_a_un_discurso_se_le_deja_mas_sitio_que_a_una_noticia():
    ghost = 'genero discurso\nhistoria "T"\ndato "Los de segundo sacaron 900 libros en una mañana, y hoy se gradúan 74 alumnos '
    ghost += 'que lo vieron y que no lo van a olvidar"\nescena 1 "T"\n'
    pide = pedido(lectura.leer(ghost), "", "1", {}, 400)
    assert "de unas 90 palabras" in pide and "son apuntes, no frases para copiar" in pide
    assert "de unas 60 palabras" in pedido(lectura.leer(ghost.replace("discurso", "noticia")), "", "1", {}, 400)


def test_quien_habla_no_tiene_que_decir_su_nombre():
    datos = ("Soy la directora, Marta Gil", "Se gradúan 74")
    assert avisa("discurso", "Hoy se gradúan 74.", *datos) == []
    assert avisa("comunicado", "Hoy se gradúan 74.", *datos) != []  # una nota de prensa sí dice de quién es


# Un anuncio no promete de más


@pytest.mark.parametrize(
    "promete", ["Primera clase gratis.", "Somos los mejores.", "Últimas plazas.", "Resultados garantizados."]
)
def test_lo_que_promete_y_no_ha_dicho_el_autor_se_avisa(promete):
    [(clase, motivo)] = avisa("anuncio", f"Clases de guitarra. {promete}")
    assert clase == "no lo has dicho" and "Promete algo que no has dicho" in motivo


def test_lo_que_ha_dicho_con_otras_palabras_vale():
    assert avisa("anuncio", "Clases de guitarra. La primera, gratis.", "La primera clase es sin coste") == []


def test_una_oferta_de_empleo_no_es_una_rebaja():
    assert avisa("empleo", "Oferta de empleo: camarero en una cafetería.") == []


def test_fuera_de_un_anuncio_no_se_miran_las_promesas():
    assert not [motivo for _, motivo in avisa("personal", "Eres la mejor abuela.") if "Promete" in motivo]


def test_una_publicacion_para_redes_no_pasa_de_setenta_palabras():
    [(clase, motivo)] = avisa("redes", "palabra " * 90)
    assert clase == "se sale" and "«Publicación para redes» pide de 5 a 70" in motivo

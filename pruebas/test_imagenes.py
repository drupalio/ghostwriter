"""Las imágenes que vuelven de escena en escena con otras palabras."""

from __future__ import annotations

from ghostwriter.lenguaje import lectura
from ghostwriter.revision import imagenes

HISTORIA = lectura.leer(
    'historia "El faro"\npersonaje Nieves\nlugar Faro\nobjeto libro-guardias en Faro\nescena 1 "La hoja"\n'
)
MESA = {
    "1": "Nieves dejó la hoja sobre la mesa.",
    "2": "—Mira —dijo. Puso la hoja en la mesa y esperó.",
    "3": "La hoja temblaba encima de la mesa.",
}


def test_la_misma_imagen_con_otras_palabras():
    (imagen,) = imagenes.gastadas(MESA, HISTORIA).values()
    assert imagenes.decir(imagen) == "«hoja» y «mesa»" and list(imagen.escenas) == ["1", "2", "3"]
    assert imagenes.recordar(imagenes.gastadas(MESA, HISTORIA)) == ["«hoja» y «mesa»"]


def test_hasta_la_tercera_vez_no_cansa():
    assert imagenes.gastadas({"1": MESA["1"], "2": MESA["2"]}, HISTORIA) == {}
    assert imagenes.muy_vistas(MESA, HISTORIA) == []  # al autor, desde la quinta


def test_las_frases_de_otra_escena_que_la_repiten():
    gastadas = imagenes.gastadas(MESA, HISTORIA)
    texto = "Llovía. Alguien había dejado hojas por las mesas.\n\n—Pon la hoja en la mesa —dijo Celso."
    assert [frase for frase, _ in imagenes.que_vuelven(texto, gastadas, HISTORIA)] == [
        "Alguien había dejado hojas por las mesas."
    ]


def test_la_frase_se_puede_encontrar_en_el_texto():
    """Con un diálogo en medio, la frase se citaba con huecos: no se encontraba, y para cambiarla se reescribía la escena entera."""
    gastadas = imagenes.gastadas(MESA, HISTORIA)
    texto = "—Mira —dijo él, y puso la hoja en la mesa—. Es la de «Santa Olaya». La mesa con la hoja «rota» temblaba."
    citas = [frase for frase, _ in imagenes.que_vuelven(texto, gastadas, HISTORIA)]
    assert citas == ["dijo él, y puso la hoja en la mesa"]
    citas = [frase for frase, _ in imagenes.que_vuelven("La mesa con la hoja «rota» temblaba.", gastadas, HISTORIA)]
    assert citas == ["La mesa con la hoja «rota» temblaba."]


def test_un_apellido_o_una_ciudad_no_son_una_imagen():
    prosas = {str(n): f"Leyó {que} etiqueta: Lucía Ferrán, Madrid." for n, que in enumerate(("la", "otra", "aquella"))}
    assert [imagen.palabras for imagen in imagenes.gastadas(prosas, HISTORIA).values()] == [("leyó", "etiqueta")]


def test_como_es_una_cosa_no_es_una_imagen():
    """«Cuero» y «marrón» son la maleta: para no repetirlas, la llamaba «el contenedor de cuero»."""
    como_es = ["maleta de cuero marrón", "gafas"]
    assert imagenes.lo_que_describe(imagenes.Imagen(("cuero", "marrón")), como_es) == "maleta de cuero marrón"
    assert imagenes.lo_que_describe(imagenes.Imagen(("cuero", "polvo")), como_es) is None


def test_lo_que_se_dice_en_voz_alta_es_como_se_llama():
    """Con «galería norte» entre las imágenes gastadas, escribía «el túnel del norte»."""
    mira = "Ana miró la galería norte, con los nudillos blancos."
    prosas = {
        str(n): f"{mira}\n\n—{dice} —dijo Ana."
        for n, dice in enumerate(("La galería norte", "No", "¿Y la galería norte?"))
    }
    assert ("nudillos", "blancos") in [imagen.palabras for imagen in imagenes.gastadas(prosas, HISTORIA).values()]
    assert ("galería", "norte") not in [imagen.palabras for imagen in imagenes.gastadas(prosas, HISTORIA).values()]
    assert set(imagenes.de_siempre(prosas, HISTORIA)) == {"nudillos", "blancos"}
    de_eso_va = lectura.leer('historia "x"\npersonaje Ana\nsecreto s "tiene los nudillos rotos"\nescena 1 "x"\n')
    assert imagenes.de_siempre(prosas, de_eso_va) == ["blancos"]


def test_un_nombre_no_es_una_imagen():
    """Ni el de los personajes ni el de las cosas: el libro de guardias se llama así."""
    prosas = {
        str(n): f"Nieves {que} al Faro con el libro de guardias." for n, que in enumerate(("subió", "corrió", "entró"))
    }
    assert imagenes.gastadas(prosas, HISTORIA) == {}


def test_que_el_billete_este_en_la_maleta_no_es_una_imagen():
    """Para no juntarlos, al billete lo llamaba «papel moneda» y «título de viaje»."""
    con_cosas = lectura.leer(
        'historia "El ramal"\npersonaje Irene\nobjeto maleta\nobjeto billete\nescena 1 "La consigna"\n'
    )
    prosas = {str(n): f"Irene {que} el billete en la maleta." for n, que in enumerate(("metió", "dejó", "buscó"))}
    assert imagenes.gastadas(prosas, con_cosas) == {}


def test_las_palabras_que_salen_siempre():
    """«Dedos», «madera» y «nudillos» salían en todas las escenas de un libro: un modelo local vuelve a ellas pase lo que pase."""
    prosas = {
        "1": "Nieves apretó los nudillos y miró el Faro. La puerta era de madera.",
        "2": "Se frotó los nudillos. Miró por la ventana, de madera vieja.",
        "3": "Miró la mesa. Tenía los nudillos fríos.",
        "4": "La puerta de madera se abrió. Nieves miró al Faro.",
    }
    assert imagenes.de_siempre(prosas, HISTORIA) == ["nudillos", "madera"]  # ni los nombres ni los verbos
    assert imagenes.de_siempre({"1": prosas["1"], "2": prosas["2"]}, HISTORIA) == []
    assert imagenes.sin_las_de(["nudillos", "madera"], "Celso corta maderas para el fuego") == ["nudillos"]


def test_el_papel_de_la_venta_se_llama_asi():
    """Con dos palabras en medio se tomaba por una imagen gastada, y para no repetirla pasaba a ser «el recibo»."""
    historia = lectura.leer('historia "El rollo"\nobjeto papel\n')
    frases = ("Nicanor abrió el papel de la venta.", "Amparo miró el papel de la venta.", "El papel de la venta ardía.")
    assert ("papel", "venta") not in imagenes.gastadas(dict(enumerate(frases)), historia)
    en_la_mesa = ("Dejó el papel en la mesa.", "Puso el papel sobre la mesa.", "El papel seguía en la mesa.")
    assert ("mesa", "papel") in imagenes.gastadas(dict(enumerate(en_la_mesa)), historia)

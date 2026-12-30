"""Dónde está cada objeto al empezar una escena, y cuáles no pueden salir en ella."""

from __future__ import annotations

from ghostwriter.lenguaje import lectura
from ghostwriter.nucleo.nucleo import Nucleo
from ghostwriter.textos import objetos

HISTORIA = lectura.leer("""historia "El ramal"
personaje Irene
personaje Hugo
lugar Pueblo
lugar Estación en Pueblo
lugar Harinera en Pueblo
objeto maleta en Estación
objeto acta en Harinera
objeto foto
escena 1 "La consigna"
  cuando 1989-07-15 10:00
  en Estación
  presentes Irene
  coge Irene maleta
escena 2 "La hoguera"
  cuando 1989-07-15 12:00
  en Harinera
  presentes Irene, Hugo
  da Irene maleta a Hugo
  destruye acta
escena 3 "La siesta"
  cuando 1989-07-15 16:00
  en Harinera
  presentes Hugo
  deja Hugo maleta
escena 4 "La vuelta"
  cuando 1989-07-15 18:00
  en Estación
  presentes Irene
""")


def test_cada_cosa_donde_la_dejaron():
    nucleo = Nucleo(HISTORIA)
    assert objetos.donde_estan(nucleo, "1") == {"maleta": ("lugar", "Estación"), "acta": ("lugar", "Harinera")}
    assert objetos.donde_estan(nucleo, "3") == {"maleta": ("persona", "Hugo"), "acta": ("destruido", "")}
    assert objetos.donde_estan(nucleo, "4")["maleta"] == ("lugar", "Harinera")


def test_lo_que_no_puede_salir_en_una_escena():
    """Irene dejaba la maleta en casa, y al día siguiente iba con ella por el camino."""
    sitio = {"maleta": ("lugar", "Harinera"), "acta": ("destruido", ""), "foto": ("persona", "Hugo")}
    assert objetos.que_no_estan(HISTORIA, sitio, ["Irene"], "Estación") == {
        "maleta": "se quedó en Harinera",
        "acta": "ya no existe",
        "foto": "lo lleva Hugo, que no está en la escena",
    }
    assert list(objetos.que_no_estan(HISTORIA, sitio, ["Irene", "Hugo"], "Harinera")) == ["acta"]
    assert list(objetos.que_no_estan(HISTORIA, sitio, ["Hugo"], "Pueblo")) == ["acta"]  # la harinera está en el pueblo

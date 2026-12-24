"""Lo que no cuadra en el texto según su género: lo que un ensayo no tiene respaldado, lo que un poema no cumple.

Lo que se contradice en una historia (edades, lugares, secretos) es otra cosa, y lo dice el núcleo.
"""

from __future__ import annotations

from typing import NamedTuple

from ghostwriter.fuentes import respaldo
from ghostwriter.textos import metrica


class Clase(NamedTuple):
    nombre: str
    como: str  # se enseña como un «choque», un «hueco» o algo «abierto»
    falta: bool = False  # no está mal: es que aún no está


CLASES = {
    respaldo.FALSO: Clase("No está en la fuente", "choque"),
    respaldo.SIN_FUENTE: Clase("Sin fuente", "hueco"),
    respaldo.SUELTO: Clase("Suelto", "abierto", falta=True),
    metrica.MEDIDA: Clase("Medida", "choque"),
    metrica.RIMA: Clase("Rima", "choque"),
    metrica.FORMA: Clase("Forma", "abierto", falta=True),
}
BLOQUEAN = tuple(clave for clave, clase in CLASES.items() if not clase.falta)


def comprobar(historia, md, carpeta):
    """[Aviso]. `carpeta`: donde está el .ghost, y con él los documentos de un ensayo."""
    return [*respaldo.comprobar(historia, md, carpeta), *metrica.comprobar(historia, md)]

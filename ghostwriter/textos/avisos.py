"""Lo que no cuadra en el texto según su género: lo que un ensayo no tiene respaldado, lo que un poema no cumple, los datos
de una carta que el autor no ha dado, lo que se ha pedido y no cabe.

Lo que se contradice en una historia (edades, lugares, secretos) es otra cosa, y lo dice el núcleo.
"""

from __future__ import annotations

from typing import NamedTuple

from ghostwriter.fuentes import respaldo
from ghostwriter.textos import (
    clausulas,
    cronologia,
    guion,
    lo_de_antes,
    lo_pedido,
    los_datos,
    metrica,
    promesas,
    repartidos,
)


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
    los_datos.NO_LO_HAS_DICHO: Clase("No lo has dicho tú", "hueco"),
    los_datos.POR_COMPROBAR: Clase("Por comprobar", "abierto", falta=True),
    los_datos.POR_RELLENAR: Clase("Por rellenar", "abierto", falta=True),
    los_datos.SIN_USAR: Clase("Falta un dato tuyo", "abierto", falta=True),
    cronologia.NO_CUADRA: Clase("No cuadran las fechas", "choque"),
    repartidos.YA_CONTADO: Clase("Ya está contado", "hueco"),
    clausulas.NO_ENCAJA: Clase("No encaja", "choque"),
    clausulas.SIN_PAPEL: Clase("Firma y no sale", "abierto", falta=True),
    guion.QUIEN_HABLA: Clase("Quién habla", "choque"),
    guion.SIN_ENCABEZADO: Clase("Sin encabezado", "abierto", falta=True),
    lo_pedido.NO_CABE: Clase("No cabe junto", "choque"),
    lo_pedido.SE_SALE: Clase("Extensión", "choque"),
    lo_pedido.OTRO_LARGO: Clase("Extensión", "abierto", falta=True),
    lo_pedido.LE_FALTA: Clase("Le falta", "abierto", falta=True),
    lo_pedido.NO_LLEVA: Clase("Le falta", "abierto", falta=True),
}
BLOQUEAN = tuple(clave for clave, clase in CLASES.items() if not clase.falta)


def comprobar(historia, md, carpeta):
    """[Aviso]. `carpeta`: donde está el .ghost, y con él los documentos de un ensayo."""
    return [
        *lo_pedido.comprobar(historia, md),
        *respaldo.comprobar(historia, md, carpeta),
        *metrica.comprobar(historia, md),
        *los_datos.comprobar(historia, md),
        *promesas.comprobar(historia, md),
        *cronologia.comprobar(historia, md),
        *lo_de_antes.comprobar(historia, md),
        *repartidos.comprobar(historia, md),
        *clausulas.comprobar(historia, md),
        *guion.comprobar(historia, md),
    ]

"""Lo que pide el autor para su texto: el tono, la voz, cuántas palabras.

    pide tono "irónico"       delante de las escenas: para todo el texto
    pide palabras 800         dentro de una escena: solo para ella

Qué se puede pedir son las dimensiones del catálogo (`catalogo/piezas.py`). Si algo de lo pedido no cabe en el género, no
es un error de escritura: lo dice un aviso (`textos/lo_pedido.py`), con lo que se puede hacer.
"""

from __future__ import annotations

from ghostwriter.catalogo.piezas import DIMENSIONES, SE_CUENTAN
from ghostwriter.lenguaje import sintaxis, versos
from ghostwriter.lenguaje.modelo import ErrorGhost

DE_UN_POEMA = {"forma", "versos"}
DE_LA_PROSA = {"palabras"}
DE_TODO_EL_TEXTO = {"partes", "proposito"}
TOPE = 100_000  # de lo que se cuenta
# Lo que la IA escribe de una vez: (lo mínimo, lo máximo, lo normal si nadie dice otra cosa). Palabras y versos, los de
# cada parte
CUANTO = {"partes": (1, 40, 6), "palabras": (20, 3000, 500), "versos": (3, 80, 16)}
ESCENAS_POR_CAPITULO = 3


def se_puede_pedir(genero, en_una_parte=False):
    """Las dimensiones que se pueden elegir en un género, para todo el texto o para una de sus partes."""
    sobran = (DE_LA_PROSA if genero.versifica else DE_UN_POEMA) | (DE_TODO_EL_TEXTO if en_una_parte else set())
    return [dimension for dimension in DIMENSIONES if dimension not in sobran]


def es_una(verbo, args):
    """Si esa orden pide algo, sin haber leído lo demás: «pide» también puede ser el nombre de una propiedad."""
    return verbo == "pide" and len(args) == 2 and args[0] in DIMENSIONES


def leer(historia, escena, args):
    sintaxis.exigir(len(args) == 2, 'pide tono "irónico"')
    dimension, escrito = args
    puede = se_puede_pedir(historia.genero, en_una_parte=escena is not None)
    ya = historia.genero.pedido if escena is None else escena.pide
    if dimension not in puede:
        raise ErrorGhost(f"«pide {dimension}» no se puede aquí. Se puede pedir: {', '.join(puede)}")
    sintaxis.negar(dimension not in ya, f"«pide {dimension}» ya está dicho más arriba")
    valor = _valor(historia, dimension, escrito)
    if escena is None:
        historia.genero = historia.genero.con(dimension, valor)
    else:
        escena.pide[dimension] = valor


def poner_formas(historia):
    """Cada poema que no dice su forma tiene la del libro: la que se pide para todos, o la de su género."""
    if not historia.genero.versifica:
        return
    suya = historia.genero.configuracion().valores.get("forma")
    for poema in historia.escenas.values():
        if clave := poema.pide.get("forma") or (suya and suya.es):
            poema.forma = versos.buscar(historia, clave)


def _valor(historia, dimension, escrito):
    if dimension in SE_CUENTAN:
        bien = escrito.isdecimal() and 0 < int(escrito) <= TOPE
        sintaxis.negar(bien, f"«{escrito}» tendría que ser un número: pide {dimension} 8")
        return int(escrito)
    if dimension == "forma":
        forma = versos.buscar(historia, escrito)
        return forma.clave if forma else versos.LIBRE
    limpio = sintaxis.limpio(escrito)
    sintaxis.negar(limpio, f'di qué quieres: pide {dimension} "…"')
    return limpio

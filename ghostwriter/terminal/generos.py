"""genero: el árbol de clases de texto, con qué se escribe cada una y cuál le va a lo que quieres."""

from __future__ import annotations

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.piezas import DIMENSIONES, SE_CUENTAN
from ghostwriter.ia import clasificar, ollama
from ghostwriter.lenguaje import generos, instrucciones, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller import encargos


def anadir(ordenes):
    p = ordenes.add_parser("genero", help="qué clases de texto hay, y con qué se escribe cada una")
    p.add_argument("clase", nargs="?", help="la que quieres ver (soneto, ensayo…); sin ella, sale el árbol")
    p.add_argument(
        "--pide",
        action="append",
        default=[],
        metavar="COSA=VALOR",
        help=f"prueba qué pasa si pides algo distinto, como versos=20. Vale: {', '.join(DIMENSIONES)}",
    )
    p.add_argument("--para", metavar="LO QUE QUIERES", help="cuéntalo con tus palabras y la IA propone cuál es")
    p.set_defaults(hacer=genero)


def genero(a):
    if a.para:
        return proponer(a.para)
    if a.clase is None:
        return pintar_arbol()
    claves = {sintaxis.llano(clave): clave for clave in CATALOGO.clases}  # «decima» también vale
    clave = claves.get(sintaxis.llano(a.clase), a.clase)
    sintaxis.conocido(clave, CATALOGO.clases, "clase de texto")
    suyo = generos.del_catalogo(clave)
    try:
        for dimension, valor in map(_leer, a.pide):
            suyo = suyo.con(dimension, valor)
        suya = suyo.configuracion()
    except ValueError as e:
        raise ErrorGhost(str(e)) from None
    pintar(suyo, suya)
    return 1 if suya.choques else 0


def proponer(cuenta):
    """Lo que habría que poner en el .ghost para ese encargo."""
    ollama.comprobar_ia(ollama.MODELO)
    propuesta = encargos.proponer(clasificar.leer(cuenta))
    if propuesta.get("aun_no"):
        print(f"Todavía no sé escribir {propuesta['aun_no']}.")
        return 1
    if not propuesta["clase"]:
        print("No me queda claro qué quieres: ¿un cuento, una carta, un ensayo?")
        return 1
    suyo = propuesta["segun"][propuesta["clase"]]
    print(f"Te propongo {propuesta['es']}.")
    for cosa in suyo["pide"]:
        print(f"  {cosa['nombre']}: {cosa['valor']}  («{cosa['dice']}»)")
    for aviso in suyo["avisos"]:
        print(f"✗ {aviso}")
    print(f"\nEn el .ghost:\n  genero {propuesta['clase']}")
    pide = {cosa["dimension"]: cosa["valor"] for cosa in suyo["pide"]} | (
        {"forma": propuesta["forma"]} if propuesta["forma"] else {}
    )
    for dimension, valor in pide.items():
        print(f"  pide {dimension} {valor if dimension in SE_CUENTAN else sintaxis.entrecomillar(valor)}")
    return 0


def _leer(pide):
    dimension, igual, valor = pide.partition("=")
    dimension, valor = sintaxis.llano(dimension.strip()), valor.strip()
    sintaxis.exigir(igual and valor, "--pide COSA=VALOR, como --pide versos=20")
    return dimension, int(valor) if dimension in SE_CUENTAN and valor.isdigit() else valor


def pintar_arbol(madre=None, sangria=""):
    for clase in CATALOGO.hijas(madre):
        print(f"{sangria}{clase.clave:<{max(1, 24 - len(sangria))}} {clase.dice or clase.nombre}")
        pintar_arbol(clase.clave, sangria + "  ")


def pintar(genero, suya):
    print(" › ".join(clase.nombre for clase in suya.linaje))
    if suya.clase.dice:
        print(suya.clase.dice)
    if suya.capacidades:
        print("\nSabe:")
        for capacidad, quien in suya.capacidades.items():
            print(f"  {capacidad}  ({quien})")
    if suya.valores:
        print("\nLleva:")
        for dimension, puesto in suya.valores.items():
            print(f"  {suya.se_llama(dimension)}: {puesto.es}  ({_de_donde(puesto)})")
    for cuando, dichas in instrucciones.por_momentos(genero).items():
        print(f"\n{cuando}:")
        for dice, puesta in dichas:
            print(f"  - {dice}  ({_de_donde(puesta)})")
    for choque in suya.choques:
        print(f"\n✗ {choque.motivo}")
        if choque.salidas:
            print(f"  Puedes: {' · '.join(choque.salidas)}")


def _de_donde(puesto):
    en_vez_de = f", en vez de «{puesto.tapa[-1][0]}»" if puesto.tapa else ""
    return puesto.de + (", obligatorio" if puesto.obliga else "") + en_vez_de

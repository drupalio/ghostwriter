"""Los datos que da el autor para una carta, una noticia o un anuncio: lo único que la IA puede dar por cierto.

    dato "Me cobraron 45 euros el 3 de marzo"

En un artículo o un manual, lo que se ha pedido se apunta con «Va de: por qué hay mareas».

Delante de las partes vale para todo el texto. Dentro de una, es ella quien lo cuenta: así, en una biografía, nada se dice
dos veces ni se queda sin decir. De quién es la vida, y quién firma un contrato, tienen su propia línea:

    vida "Carmen Ruiz" nace 1931-04-03 muere 2009
    firmante Arrendador "Ana Ruiz Gómez, con DNI 12345678Z"

Que estén todos en el texto, y que el texto no traiga otros, lo mira `textos/los_datos.py`.
"""

from __future__ import annotations

from ghostwriter.lenguaje import fechas, sintaxis
from ghostwriter.lenguaje.modelo import Firmante, Vida

DE_QUE_VA = "Va de: "  # así empieza lo que ha pedido el autor. Vale para comprobar el texto, pero no hay que contarlo
COMPROBADO = "Comprobado: "  # así empieza lo que puso la IA y el autor ha dado por bueno. No tiene por qué salir


def leer(historia, escena, verbo, args, hecho):
    if verbo == "dato":
        sintaxis.exigir(len(args) == 1 and args[0].strip(), 'dato "algo cierto que el texto puede decir"')
        historia.aportado.append((args[0], hecho))
        return
    sintaxis.exigir(escena is None, f"«{verbo}» va delante de las partes")
    {"vida": _vida, "firmante": _firmante}[verbo](historia, args, hecho)


def _vida(historia, args, hecho):
    forma = 'vida "Nombre" [nace FECHA] [muere FECHA]'
    sintaxis.exigir(args and args[0].strip(), forma)
    sintaxis.exigir(historia.vida is None, "«vida» va una sola vez: es la de quien trata el texto")
    cuando, resto = {}, args[1:]
    while resto:
        sintaxis.exigir(resto[0] in ("nace", "muere") and resto[0] not in cuando and len(resto) > 1, forma)
        de_que = resto[0]
        suya, resto = fechas.tomar_periodo(resto[1:])
        cuando[de_que] = fechas.leer_periodo(suya)
    nace, muere = cuando.get("nace"), cuando.get("muere")
    sintaxis.exigir(not (nace and muere) or nace[0] <= muere[1], f"{args[0]} no puede morir antes de nacer")
    historia.vida = Vida(args[0], nace, muere, hecho)


def _firmante(historia, args, hecho):
    sintaxis.exigir(len(args) == 2 and args[1].strip(), 'firmante Cliente "quién es"')
    sintaxis.nuevo(args[0], historia.firmantes, "firmante")
    historia.firmantes[args[0]] = Firmante(args[1], hecho)

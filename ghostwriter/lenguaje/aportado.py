"""Los datos que da el autor para una carta, una noticia o un anuncio: lo único que la IA puede dar por cierto.

    dato "Me cobraron 45 euros el 3 de marzo"

Que estén todos en el texto, y que el texto no traiga otros, lo mira `textos/los_datos.py`.
"""

from __future__ import annotations

from ghostwriter.lenguaje import sintaxis

COMPROBADO = "Comprobado: "  # así empieza lo que puso la IA y el autor ha dado por bueno. No tiene por qué salir


def leer(historia, escena, args, hecho):
    sintaxis.negar(escena is None, "«dato» va delante de las escenas")
    sintaxis.exigir(len(args) == 1 and args[0].strip(), 'dato "algo cierto que el texto puede decir"')
    historia.aportado.append((args[0], hecho))

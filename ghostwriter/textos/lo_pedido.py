"""Si lo que se pide para el texto cabe junto y, en lo que se puede contar, si el texto lo cumple.

Que el tono sea irónico no se puede contar: de eso se ocupa quien escribe, y lo mira el crítico.
"""

from __future__ import annotations

from ghostwriter.catalogo.configuracion import AUTOR
from ghostwriter.manuscrito import anotaciones, partes, prosa, versos
from ghostwriter.manuscrito.avisos import Aviso

NO_CABE = "no cabe"  # dos cosas pedidas no pueden ir juntas
SE_SALE = "se sale"  # el texto se sale de los límites de su clase
OTRO_LARGO = "otro largo"  # no es lo largo que pedía el autor
LE_FALTA = "le falta"  # algo que su clase lleva siempre, y no está
MAS_O_MENOS = 1 / 3  # cuánto se puede apartar de las palabras que pide el autor: «800» son unas 800


def comprobar(historia, md):
    """[Aviso]"""
    chocan = [Aviso(NO_CABE, decir(choque), [], parte) for parte, choque in choques(historia)]
    return [*chocan, *_partes(historia), *_largos(historia, md), *_lo_que_falta(historia, md)]


def choques(historia):
    """[(la parte, o None si es de todo el texto; su Choque)]"""
    de_todo = historia.genero.configuracion().choques
    salida = [(None, choque) for choque in de_todo]
    for ident, parte in historia.escenas.items():
        if parte.pide:
            suyos = historia.genero.en(parte).configuracion().choques
            salida += [(ident, choque) for choque in suyos if choque not in de_todo]
    return salida


def decir(choque):
    """El choque, con lo que se puede hacer."""
    if not choque.salidas:
        return choque.motivo
    *primeras, ultima = choque.salidas
    return f"{choque.motivo}. Puedes " + (f"{', '.join(primeras)} o {ultima}" if primeras else ultima)


def _partes(historia):
    suya = historia.genero.configuracion()
    if puesto := suya.valores.get("partes"):
        hay = len(historia.escenas)
        if hay and puesto.limite and not puesto.limite.cabe(hay):
            motivo = f"«{suya.clase.nombre}» lleva {_cuantas(puesto.limite, *suya.parte)}, y hay {hay}"
            yield Aviso(SE_SALE, motivo)
        elif hay and puesto.de == AUTOR and puesto.es != hay:
            yield Aviso(OTRO_LARGO, f"Pides {_cuantas(puesto.es, *suya.parte)}, y hay {hay}")


def _largos(historia, md):
    que = "versos" if historia.genero.versifica else "palabras"
    for ident, desde, hasta in partes.tramos(md or ""):
        parte = historia.escenas.get(ident)
        puesto = parte and historia.genero.en(parte).configuracion().valores.get(que)
        if not puesto or que == "versos" and parte.forma:
            continue  # cuántos versos tiene una forma lo mira `metrica.py`
        hay = _versos(md, desde, hasta) if que == "versos" else len(anotaciones.limpiar(md[desde:hasta]).split())
        if not hay:
            continue
        if puesto.limite and not puesto.limite.cabe(hay):
            motivo = f"Tiene {hay} {que}, y «{puesto.quien_limita}» pide {puesto.limite}"
            yield Aviso(SE_SALE, motivo, [], ident)
        elif puesto.de == AUTOR and abs(hay - puesto.es) > (0 if que == "versos" else puesto.es * MAS_O_MENOS):
            yield Aviso(OTRO_LARGO, f"Tiene {hay} {que}, y pides {puesto.es}", [], ident)


def _lo_que_falta(historia, md):
    """Lo que obliga su clase, cuando se puede ver sin leer: que una fábula acabe con su moraleja."""
    for ident, desde, hasta in partes.tramos(md or ""):
        parte = historia.escenas.get(ident)
        texto = anotaciones.limpiar(md[desde:hasta]).strip()
        if not parte or not texto:
            continue
        for puesta in historia.genero.en(parte).configuracion().reglas.values():
            if puesta.obliga and puesta.es.se_ve and not SE_VE[puesta.es.se_ve](texto):
                yield Aviso(LE_FALTA, f"«{puesta.de}» lo lleva siempre, y no está. {puesta.es.dice}", [], ident)


def _frase_aparte(texto):
    """Si acaba con un párrafo de una sola frase, y tiene más."""
    *otros, ultimo = [parrafo for parrafo in texto.split("\n") if parrafo.strip()]
    return bool(otros) and len(prosa.frases(ultimo)) == 1


SE_VE = {"una frase aparte al final": _frase_aparte}


def _versos(md, desde, hasta):
    return len(versos.de_un_poema(md, desde, hasta))


def _cuantas(cuantas, una, varias):
    return f"{cuantas} {una if str(cuantas) == '1' else varias}"

"""Si lo que se pide para el texto cabe junto y, en lo que se puede contar, si el texto lo cumple.

Que el tono sea irónico no se puede contar: de eso se ocupa quien escribe, y lo mira el crítico.
"""

from __future__ import annotations

import re

from ghostwriter.catalogo.configuracion import AUTOR
from ghostwriter.catalogo.reglas import PASO_A_PASO
from ghostwriter.manuscrito import anotaciones, estribillo, partes, prosa, versos
from ghostwriter.manuscrito.avisos import Aviso

NO_CABE = "no cabe"  # dos cosas pedidas no pueden ir juntas
SE_SALE = "se sale"  # el texto se sale de los límites de su clase
OTRO_LARGO = "otro largo"  # no es lo largo que pedía el autor
LE_FALTA = "le falta"  # algo que su clase lleva siempre al final, y no está: con añadirlo basta
NO_LLEVA = "no lleva"  # lo mismo, pero va dentro: el saludo de una carta, los pasos de una receta
CORTO = 8  # palabras de un saludo o de una firma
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
        hay = len(historia.escenas.keys() - historia.trasfondos.keys())  # lo que pasó antes no es una parte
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
    """Lo que obliga su clase, cuando se puede ver sin leer: que una fábula acabe con su moraleja. Y el estribillo."""
    for ident, desde, hasta in partes.tramos(md or ""):
        parte = historia.escenas.get(ident)
        texto = anotaciones.limpiar(md[desde:hasta]).strip()
        if not parte or not texto:
            continue
        if historia.genero.versifica and estribillo.sin_escribir(texto):
            yield Aviso(
                NO_LLEVA, "Dices dónde va el estribillo y no está escrito: ponlo debajo de [Estribillo]", [], ident
            )
        for puesta in historia.genero.en(parte).configuracion().reglas.values():
            if puesta.es.se_ve and not SE_VE[puesta.es.se_ve](texto):
                clase = LE_FALTA if puesta.es.se_ve in AL_FINAL else NO_LLEVA
                yield Aviso(clase, f"«{puesta.de}» lo lleva siempre, y no está. {puesta.es.dice}", [], ident)


def _frase_aparte(texto):
    """Si acaba con un párrafo de una sola frase, y tiene más."""
    *otros, ultimo = [parrafo for parrafo in texto.split("\n") if parrafo.strip()]
    return bool(otros) and len(prosa.frases(ultimo)) == 1


def _saludo_y_despedida(texto):
    """Si empieza y acaba con un renglón corto: «Estimada señora:», «Un saludo,». El asunto va antes del saludo."""
    renglones = [renglon for renglon in texto.split("\n") if renglon.strip() and not renglon.startswith("Asunto")]
    return len(renglones) > 2 and all(len(renglones[donde].split()) <= CORTO for donde in (0, -1))


def _contacto(texto):
    """Si la última línea dice a quién llamar."""
    return bool(re.match(r"\W*contacto\b", texto.rstrip().split("\n")[-1], re.I))


def _brindis(texto):
    """Si en el último párrafo se levanta la copa."""
    final = texto.rstrip().split("\n")[-1]
    ultima = re.split(r"(?<=[.!?…])\s+", final)[-1]
    return bool(re.search(r"(?i)\b(brind\w+|salud|copas?)\b", final) or re.match(r"\W*Por\b", ultima))


def va_por_pasos(genero):
    """Si lo que hay que hacer va en pasos numerados."""
    return PASO_A_PASO.clave in genero.configuracion().reglas


def hay_pasos(texto):
    return bool(re.search(r"(?m)^\s*2[.)] ", texto))


def _lista_y_pasos(texto):
    return hay_pasos(texto) and bool(re.search(r"(?m)^\s*[-•*] ", texto))


def _lo_que_se_ve(texto):
    """Si empieza por «Se ve:», y detrás se dice algo."""
    renglones = [renglon for renglon in texto.split("\n") if renglon.strip()]
    en_pantalla = [bool(re.match(r"\W*Se ve\b", renglon, re.I)) for renglon in renglones]
    return en_pantalla[0] and not all(en_pantalla)


AL_FINAL = {
    "una frase aparte al final": _frase_aparte,
    "una línea de contacto": _contacto,
    "un brindis al final": _brindis,
}
SE_VE = {
    **AL_FINAL,
    "un saludo y una despedida": _saludo_y_despedida,
    "una lista y unos pasos": _lista_y_pasos,
    "lo que se ve, delante": _lo_que_se_ve,
}


def _versos(md, desde, hasta):
    return len(versos.de_un_poema(md, desde, hasta))


def _cuantas(cuantas, una, varias):
    return f"{cuantas} {una if str(cuantas) == '1' else varias}"

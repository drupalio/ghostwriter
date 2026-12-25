"""Lo largo que quiere alguien un texto, leído de sus palabras: «unas 200 palabras», «doce capítulos», «tres minutos»."""

from __future__ import annotations

import re

from ghostwriter.lenguaje.sintaxis import llano

SUELTOS = {
    palabra: cuanto
    for cuanto, palabras in {
        0.5: "media medio", 1: "un una uno", 2: "dos par", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete",
        8: "ocho", 9: "nueve", 10: "diez", 11: "once", 12: "doce docena", 13: "trece", 14: "catorce", 15: "quince",
        16: "dieciseis", 17: "diecisiete", 18: "dieciocho", 19: "diecinueve", 20: "veinte", 21: "veintiun veintiuno veintiuna",
        22: "veintidos", 23: "veintitres", 24: "veinticuatro", 25: "veinticinco", 26: "veintiseis", 27: "veintisiete",
        28: "veintiocho", 29: "veintinueve",
        30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa",
        100: "cien ciento", 200: "doscientas doscientos", 300: "trescientas trescientos",
        400: "cuatrocientas cuatrocientos", 500: "quinientas quinientos", 600: "seiscientas seiscientos",
        700: "setecientas setecientos", 800: "ochocientas ochocientos", 900: "novecientas novecientos",
    }.items()
    for palabra in palabras.split()
}  # fmt: skip
UNIDADES = {
    "palabras": "palabras palabra",
    "minutos": "minutos minuto",
    "páginas": "paginas pagina hojas hoja cuartillas cuartilla folios folio",
    "versos": "versos verso",
    "poemas": "poemas sonetos haikus",
    "escenas": "escenas escena",
    "capítulos": "capitulos capitulo",
    "secciones": "secciones seccion apartados apartado",
}
POR_PAGINA = 300  # palabras
POR_MINUTO = 130  # palabras, dichas en voz alta y sin prisa
EN_ESCENA = 180  # las de un guion, que también cuenta lo que se ve: una página, un minuto
DE_QUE = {nombre: unidad for unidad, nombres in UNIDADES.items() for nombre in nombres.split()}
CIFRAS = re.compile(r"\d{1,3}(?:[.,]\d{3})+|\d+")
UNEN = {"y", "de"}  # «treinta y cinco», «un par de páginas»


def leer(dicho):
    """{unidad: (cuánto, las palabras que lo dicen)}, con la primera vez que sale cada una."""
    palabras = dicho.split()
    planas = [llano(palabra).strip(".,;:()¡!¿?«»\"'") for palabra in palabras]
    salida = {}
    for n, palabra in enumerate(planas):
        unidad = DE_QUE.get(palabra)
        desde = n
        while desde and (_numero(planas[desde - 1]) is not None or planas[desde - 1] in UNEN | {"mil"}):
            desde -= 1
        while desde < n and planas[desde] in UNEN:
            desde += 1
        if unidad and desde < n and unidad not in salida:
            salida[unidad] = _sumar(planas[desde:n]), " ".join(palabras[desde : n + 1]).strip(".,;:()")
    return salida


def en_un_minuto(genero):
    """Cuántas palabras suyas caben en un minuto, si importa lo que dura: un discurso, un guion."""
    return EN_ESCENA if genero.se_representa else POR_MINUTO if genero.se_oye else None


def en_palabras(medidas, por_minuto=None):
    """(las palabras de todo el texto, cómo lo dice el autor), o None si no lo dice. Los minutos solo cuentan si se
    sabe cuántas palabras caben en uno: los de una receta son otra cosa."""
    por = {"palabras": 1, "páginas": POR_PAGINA, **({"minutos": por_minuto} if por_minuto else {})}
    return next((((medidas[de][0] * cada), medidas[de][1]) for de, cada in por.items() if de in medidas), None)


def cuanto_es(dicho):
    """«treinta y uno» -> 31; «1.200» -> 1200. None si no es un número."""
    palabras = [llano(palabra) for palabra in dicho.split()]
    son = [palabra for palabra in palabras if palabra not in UNEN and palabra != "mil"]
    if not palabras or any(_numero(palabra) is None for palabra in son) or not (son or "mil" in palabras):
        return None
    return _sumar(palabras)


def _numero(palabra):
    if CIFRAS.fullmatch(palabra):
        return int(re.sub(r"\D", "", palabra))
    return SUELTOS.get(palabra)


def _sumar(palabras):
    """«dos mil quinientas» -> 2500; «un par de» -> 2."""
    total = suma = 0
    for palabra in palabras:
        if palabra == "mil":
            total, suma = total + (suma or 1) * 1000, 0
        elif palabra not in UNEN:
            suma = _numero(palabra) if palabra in ("par", "docena") else suma + _numero(palabra)
    return total + suma

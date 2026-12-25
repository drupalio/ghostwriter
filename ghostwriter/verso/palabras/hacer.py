"""Hace el diccionario de rimas (rimas.txt.gz) con el de ortografía de LibreOffice. Solo hay que volver a pasarlo si
cambia `comunes.txt`, la manera de rimar (verso/rima.py) o el diccionario.

    python ghostwriter/verso/palabras/hacer.py [CARPETA]

CARPETA: donde están es_ES.dic y es_ES.aff. En un Mac con LibreOffice no hace falta decirla.

Una línea por rima: cómo suena, y las palabras en cuatro grupos separados por «|»: las comunes, las formas de los
verbos comunes, los demás nombres y adjetivos, y las formas de los demás verbos.
"""

from __future__ import annotations

import gzip
import re
import sys
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parents[2]))

from ghostwriter.verso.rima import como_suena  # noqa: E402
from ghostwriter.verso.silabas import silabas  # noqa: E402

LIBREOFFICE = Path("/Applications/LibreOffice.app/Contents/Resources/extensions/dict-es")
VARIANTES = ("es_ES", "es_MX")
# Lo que forma cada marca del diccionario. Fuera quedan los diminutivos, los superlativos, los adverbios en -mente y los
# verbos con pronombre («dándoselo»): harían la lista inmensa y casi nunca son la rima que se busca.
NOMBRES, VERBOS, DERIVADOS = "SG", "REIXD", "ABCFKPQT"
PALABRA = re.compile(r"[a-záéíóúüñ]+")
# El futuro de subjuntivo: «amare», «comiéremos», «hiriere». Lo que queda delante, con su «ar», «er» o «ir», es un verbo; así no
# se van con él «quiere», «prepare» ni «prefiere»
FUTURO = re.compile(r"^(.+?)(a|ie)re(?:s|n|is)?$")
SEGURO = re.compile(r"[áé]remos$|(?:uv|ic|ij|ud|us|up|raj|duj)ie?re(?:s|n|is)?$")
CAMBIA = str.maketrans("iu", "eo")  # «hirió» es de «herir», y «durmió», de «dormir»


def leer_reglas(ruta):
    """{marca: [(lo que quita, lo que pone, sus marcas, cuándo)]}."""
    reglas = defaultdict(list)
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        piezas = linea.split()
        if len(piezas) >= 5 and piezas[0] == "SFX":
            _, marca, quita, pone, cuando = piezas[:5]
            pone, _, marcas = pone.partition("/")
            reglas[marca].append(
                ("" if quita == "0" else quita, "" if pone == "0" else pone, marcas, re.compile(f"(?:{cuando})$"))
            )
    return reglas


def formas(palabra, marcas, reglas, cuales):
    """[(forma, sus marcas)] de una palabra."""
    for marca in set(marcas) & set(cuales):
        for quita, pone, suyas, cuando in reglas.get(marca, ()):
            if palabra.endswith(quita) and cuando.search(palabra):
                yield palabra[: len(palabra) - len(quita)] + pone, suyas


def plurales(palabra, marcas, reglas):
    salida = {palabra}
    for femenina, suyas in formas(palabra, marcas, reglas, "G"):
        salida.add(femenina)
        if not femenina.endswith("s"):  # el diccionario ya da también «rotas»: de ahí saldría «rotases»
            salida.update(forma for forma, _ in formas(femenina, suyas + "S", reglas, "S"))
    salida.update(forma for forma, _ in formas(palabra, marcas, reglas, "S"))
    return salida


def nadie_la_usa(palabra, verbos):
    m = FUTURO.match(palabra)
    if SEGURO.search(palabra) or not m:
        return bool(SEGURO.search(palabra))
    if m[2] == "a":
        return m[1] + "ar" in verbos
    raiz = m[1][:-3] + m[1][-3:].translate(CAMBIA)
    return m[1] + "er" in verbos or m[1] + "ir" in verbos or raiz + "ir" in verbos


def leer(carpeta, comunes):
    """{palabra: 0 si es común, 1 si es de un verbo común, 2 los demás nombres, 3 los demás verbos}."""
    clase, verbos = {}, set()

    def apuntar(palabras, cual):
        for palabra in palabras:
            if PALABRA.fullmatch(palabra):
                clase[palabra] = min(cual, clase.get(palabra, 3))

    for variante in VARIANTES:
        reglas = leer_reglas(carpeta / f"{variante}.aff")
        for linea in (carpeta / f"{variante}.dic").read_text(encoding="utf-8").splitlines()[1:]:
            palabra, _, marcas = linea.strip().partition("/")
            conocida = palabra in comunes
            if palabra.endswith(("ar", "er", "ir")):
                verbos.add(palabra)
            apuntar(plurales(palabra, marcas, reglas), 0 if conocida else 2)
            apuntar((forma for forma, _ in formas(palabra, marcas, reglas, VERBOS)), 1 if conocida else 3)
            for derivada, suyas in formas(palabra, marcas, reglas, DERIVADOS):
                apuntar(plurales(derivada, suyas, reglas), 0 if derivada in comunes else 2)
    apuntar(comunes, 0)
    return {palabra: cual for palabra, cual in clase.items() if not nadie_la_usa(palabra, verbos)}


def main():
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else LIBREOFFICE
    escritas = re.sub(r"(?m)^#.*$", "", (AQUI / "comunes.txt").read_text(encoding="utf-8")).split()
    clase, rimas = leer(carpeta, set(escritas)), defaultdict(lambda: ([], [], [], []))
    for palabra, cual in clase.items():
        rimas[como_suena(palabra)][cual].append(palabra)
    por_largo = lambda palabra: (len(silabas(palabra)), palabra)
    texto = "".join(
        f"{suena}\t{'|'.join(' '.join(sorted(grupo, key=por_largo)) for grupo in grupos)}\n"
        for suena, grupos in sorted(rimas.items())
    )
    salida = AQUI / "rimas.txt.gz"
    salida.write_bytes(gzip.compress(texto.encode(), 9, mtime=0))
    print(f"{len(clase)} palabras, {len(rimas)} rimas, {salida.stat().st_size // 1024} KB")
    if sueltas := sorted(set(escritas) - {p for p, cual in clase.items() if cual == 0}):
        print("De comunes.txt, no valen:", " ".join(sueltas))


if __name__ == "__main__":
    main()

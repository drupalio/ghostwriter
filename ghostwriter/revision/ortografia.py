"""Las palabras que no existen: «chiruiera», «lasitorres». A la IA se le escapan una o dos en cada libro.

Leyendo la escena entera no las ve ningún modelo: entiende la frase y sigue. Por eso se le dan sueltas, en una lista, y solo las que
no salen en ninguna otra escena. Así señala casi todas, y de paso muchas que están bien («negara», «guardapolvo»). De esas decide el
que sabe, una a una y con su frase delante: de 27 medidas, acertó las 27.
"""

from __future__ import annotations

import re

from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.manuscrito import anotaciones
from ghostwriter.manuscrito import prosa as leida
from ghostwriter.revision import segunda_opinion

ERRATA = "errata"
NO_EXISTE = "La palabra «{}» no existe o está mal escrita: pon la que es, y deja igual lo demás"
PALABRA = re.compile(r"(?<!\w)[a-záéíóúüñ]{4,}(?!\w)")  # las que empiezan por mayúscula pueden ser nombres
# «con un炭 lápiz»: letras chinas, japonesas, coreanas, cirílicas o árabes, que a estos modelos se les escapan
DE_OTRO_ALFABETO = re.compile(r"[\u0400-\u052f\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]+")
SUELTAS = 2  # si hay más, el autor las ha puesto a propósito
SOBRA = "Hay letras de otro alfabeto, «{}», que no pintan nada: quítalas, y deja igual lo demás"
POCAS = 8  # si hay menos palabras nuevas, no hace falta buscar: se pregunta por todas
EXISTE = 0.5
BUSCA = """Eres corrector ortográfico. Te dan una lista de palabras sueltas de un texto en español. Copia las que no existen: erratas, sílabas
de más, dos palabras pegadas, verbos mal conjugados. Las raras, antiguas o técnicas que sí existen no cuentan, ni las que llevan
pronombre («dejándolo», «entregárselo»). Lo normal es que no haya ninguna. Devuelve JSON: {"palabras": ["…"]}."""


def dudosas(texto, conocidas, modelo):
    """Las que podrían no existir, a falta de mirarlas en su frase. `conocidas`: las que ya no hay que mirar."""
    nuevas = sorted(palabras(texto) - conocidas)
    if len(nuevas) <= POCAS:
        return nuevas
    dichas = ollama.pedir_o({"palabras": []}, BUSCA, ", ".join(nuevas), obj(palabras=lista(TXT, POCAS)), modelo)
    return [palabra for palabra in nuevas if palabra in dichas["palabras"]]


def auditar(texto, dudosas, modelo):
    """Las que de verdad no existen, y las letras sueltas de otro alfabeto."""
    dichas = leida.frases(anotaciones.limpiar(texto))
    hallazgos = _de_otro_alfabeto(dichas)
    for palabra in dudosas:
        frase = next((frase for frase in dichas if palabra in palabras(frase)), None)
        if frase and segunda_opinion.esta_bien_escrita(palabra, frase, modelo) < EXISTE:
            hallazgos.append({"tipo": ERRATA, "cita": frase, "motivo": NO_EXISTE.format(palabra)})
    return hallazgos


def _de_otro_alfabeto(dichas):
    sueltas = [(frase, letras) for frase in dichas for letras in DE_OTRO_ALFABETO.findall(frase)]
    if len(sueltas) > SUELTAS:
        return []
    return [{"tipo": ERRATA, "cita": frase, "motivo": SOBRA.format(letras)} for frase, letras in sueltas]


def ya_miradas(lectura):
    """Las de la última vez, menos las que salieron mal. `lectura`: {"texto", "hallazgos"}, o None."""
    if not lectura:
        return set()
    malas = [uno["motivo"].partition("«")[2].partition("»")[0] for uno in lectura["hallazgos"] if uno["tipo"] == ERRATA]
    return palabras(lectura["texto"]) - set(malas)


def palabras(texto):
    return set(PALABRA.findall(anotaciones.limpiar(texto)))

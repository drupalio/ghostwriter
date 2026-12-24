"""¿Apoya cada prueba lo que se dice de ella? ¿Y lo que se afirma sin prueba, la necesitaba?

Que la nota está en el documento y que las cifras salen de ella ya lo sabe `fuentes/respaldo.py`, sin IA. Esto es lo otro:
una opinión del modelo, que puede equivocarse, y por eso sale como algo que mirar y no como un error.
"""

from __future__ import annotations

from ghostwriter.fuentes import cifras, publicar
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import sintaxis
from ghostwriter.manuscrito import anotaciones, prosa
from ghostwriter.revision import segunda_opinion

APOYA = 0.4  # por debajo, el modelo cree que la prueba no dice eso
PIDE_FUENTE = 0.7  # por encima, cree que esa frase da algo por cierto
CORTA = 6  # palabras: una frase más corta no afirma gran cosa
MAXIMO = 4  # frases sin fuente que se señalan en una sección
SIN_PRUEBA = "Esto se da por cierto y no lleva prueba: cita una, dilo como opinión o quítalo"
SIN_CITAR = "Esto sale de {} y el párrafo no cita nada: pon la cita"


def auditar(texto, historia, modelo=MODELO):
    """Hallazgos de una sección escrita: pruebas que no apoyan su frase y hechos sin prueba."""
    citadas = _citadas(texto, historia)
    return [*_que_no_apoyan(citadas, modelo), *_sin_fuente(texto, citadas, historia, modelo)]


def _citadas(texto, historia):
    """{frase: las notas que se citan en ella, o None si el autor la da por suya}."""
    frases = {}
    for _, hecho, frase, _ in anotaciones.leer(texto):
        if not frase:
            continue
        verbo, *args = [pieza for pieza, _ in sintaxis.trocear(hecho)]
        if verbo == "propio":
            frases[frase] = None
        elif verbo == "cita" and frases.get(frase, []) is not None:
            frases.setdefault(frase, []).extend(historia.notas[nota] for nota in args if nota in historia.notas)
    return frases


def _que_no_apoyan(citadas, modelo):
    for frase, notas in citadas.items():
        if not notas or segunda_opinion.lo_apoya(frase, [nota.texto for nota in notas], modelo) >= APOYA:
            continue
        dicen = sintaxis.con_y(f"«{nota.texto}»" for nota in notas)
        motivo = f"La prueba que citas no parece decir eso. Dice: {dicen}. Ajusta la frase, o cambia de prueba"
        yield {"tipo": "no lo apoya", "motivo": motivo, "cita": frase}


def _sin_fuente(texto, citadas, historia, modelo):
    """Lo que se da por cierto y no sale de las notas del autor, o sale de ellas en un párrafo que no cita ninguna."""
    notas = [nota.texto for nota in historia.notas.values()]
    con_cita, puestas = set(map(_con_forma, citadas)), 0
    for parrafo in texto.split("\n"):
        for frase in prosa.frases(anotaciones.limpiar(parrafo)):
            if puestas == MAXIMO:
                return
            if len(frase.split()) < CORTA or _con_forma(frase) in con_cita:
                continue
            if any(cifra.es_dato for cifra in cifras.en(frase)):
                continue  # las cifras ya las mira el respaldo
            if segunda_opinion.da_un_hecho(frase, modelo) < PIDE_FUENTE:
                continue
            sale_de_ellas = bool(notas) and segunda_opinion.lo_apoya(frase, notas, modelo) >= APOYA
            if sale_de_ellas and publicar.CITA.search(parrafo):
                continue
            puestas += 1
            motivo = SIN_CITAR.format(_de_cual(frase, notas, modelo)) if sale_de_ellas else SIN_PRUEBA
            yield {"tipo": "sin fuente", "motivo": motivo, "cita": frase}


def _de_cual(frase, notas, modelo):
    """La nota de la que sale una frase, o todas si hacen falta varias."""
    apoyos = {nota: segunda_opinion.lo_apoya(frase, [nota], modelo) for nota in notas}
    mejor = max(apoyos, key=apoyos.get)
    return f"tu nota «{mejor}»" if apoyos[mejor] >= APOYA else "tus notas"


def _con_forma(frase):
    return sintaxis.llano(frase).strip(" .—«»")

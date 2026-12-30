"""¿Apoya cada prueba lo que se dice de ella? ¿Y lo que se afirma sin prueba, la necesitaba?

Que la nota está en el documento y que las cifras salen de ella ya lo sabe `fuentes/respaldo.py`, sin IA. Esto es lo otro:
una opinión del modelo, que puede equivocarse, y por eso sale como algo que mirar y no como un error.
"""

from __future__ import annotations

import re

from ghostwriter.fuentes import cifras, publicar
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import sintaxis
from ghostwriter.manuscrito import anotaciones, prosa
from ghostwriter.revision import segunda_opinion

APOYA = 0.4  # por debajo, el modelo cree que la prueba no dice eso
PIDE_FUENTE = 0.7  # por encima, cree que esa frase da algo por cierto
CORTA = 6  # palabras: una frase más corta no afirma gran cosa
MAXIMO = 4  # frases sin fuente que se señalan en una sección
LO_DICE = 0.75  # por encima, otra prueba sí dice eso, y se propone en lugar de la que hay
SE_PARECEN = 4  # las notas que más se parecen a la frase: preguntar por todas sería tardar
RAIZ = 5  # letras
LE_NOMBRAN = 2  # palabras de quien lo dijo: «el técnico municipal», de «el técnico municipal, don Andrés Quiroga»
# Donde empieza a decirse otra cosa
PARTE = re.compile(r"[,;:]\s+|\s(?=(?:que|pues|porque|pero|y que|ya que|dado que|aunque|si)\s)")
ENLACE = re.compile(r"^(?:(?:y|e|pero|que|pues|porque|ya|dado|aunque|si) )+")
SIN_PRUEBA = "Esto se da por cierto y no lleva prueba: cita una, dilo como opinión o quítalo"
SIN_CITAR = "Esto sale de {} y el párrafo no cita nada: pon la cita"
NO_LO_DICE = "La prueba que citas no parece decir eso. Dice: {}. "
AJUSTA, CITA_ESA, SIN_CITA = (
    "Ajusta la frase, o cambia de prueba",
    "Lo dice otra: «{}». Cita esa",
    "Es una opinión tuya: quita la cita",
)


def auditar(texto, historia, modelo=MODELO):
    """Hallazgos de una sección escrita: pruebas que no apoyan su frase y hechos sin prueba."""
    citadas = _citadas(texto, historia)
    return [*_que_no_apoyan(citadas, historia, modelo), *_sin_fuente(texto, citadas, historia, modelo)]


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


def _que_no_apoyan(citadas, historia, modelo):
    """`en_su_lugar`: los nombres de las notas que habría que citar, si se sabe. Ninguna, si es una opinión."""
    anterior = ""
    for frase, notas in citadas.items():
        suyo = frase.removeprefix(anterior) if anterior else frase
        anterior = frase
        if not notas or _la_apoyan(frase, suyo, notas, modelo) >= APOYA:
            continue
        hallazgo = {"tipo": "no lo apoya", "cita": frase}
        dicen = NO_LO_DICE.format(sintaxis.con_y(f"«{nota.texto}»" for nota in notas))
        if _se_lo_atribuye(suyo, notas):
            yield {**hallazgo, "motivo": dicen + AJUSTA}
        elif otra := _la_que_lo_dice(suyo, notas, historia, modelo):
            yield {**hallazgo, "motivo": dicen + CITA_ESA.format(historia.notas[otra].texto), "en_su_lugar": [otra]}
        elif _es_una_opinion(suyo, modelo):
            yield {**hallazgo, "motivo": dicen + SIN_CITA, "en_su_lugar": []}
        else:
            yield {**hallazgo, "motivo": dicen + AJUSTA}


def _se_lo_atribuye(suyo, notas):
    """«El técnico afirma que el trasvase es imprescindible», y no lo ha dicho: sin la cita, o con otra, seguiría puesto en su boca."""
    for nota in notas:
        suyas = _raices(nota.quien or "")
        if suyas and len(suyas & _raices(suyo)) >= min(LE_NOMBRAN, len(suyas)):
            return True
    return False


def _la_apoyan(frase, suyo, notas, modelo):
    """Una cita responde de lo que tiene justo delante, no de la frase entera: en «es un paso necesario, pero sigue siendo muy
    lento [5]», de lo segundo. Se mira la frase, lo que va desde la cita anterior y lo último que se dice."""
    textos, mejor = [nota.texto for nota in notas], 0
    for trozo in dict.fromkeys((frase, _sin_enlace(suyo), _lo_ultimo(suyo))):
        mejor = max(mejor, segunda_opinion.lo_apoya(trozo, textos, modelo))
        if mejor >= APOYA:
            break
    return mejor


def _la_que_lo_dice(suyo, notas, historia, modelo):
    """El nombre de la nota que dice eso, si no es ninguna de las que se citan."""
    raices, trozos = _raices(suyo), dict.fromkeys((_sin_enlace(suyo), _lo_ultimo(suyo)))
    otras = [nombre for nombre, nota in historia.notas.items() if nota not in notas]
    otras.sort(key=lambda nombre: -len(raices & _raices(historia.notas[nombre].texto)))
    apoyos = {
        nombre: max(segunda_opinion.lo_apoya(trozo, [historia.notas[nombre].texto], modelo) for trozo in trozos)
        for nombre in otras[:SE_PARECEN]
    }
    mejor = max(apoyos, key=apoyos.get, default=None)
    return mejor if mejor and apoyos[mejor] >= LO_DICE else None


def _es_una_opinion(suyo, modelo):
    """Sin datos, sin palabras de otro y sin dar nada por cierto, tampoco en lo último: «es necesario reconocer que la red pierde
    la mitad» lo da."""
    if "«" in suyo or any(cifra.es_dato for cifra in cifras.en(suyo)):
        return False
    trozos = dict.fromkeys((_sin_enlace(suyo), _lo_ultimo(suyo)))
    return all(segunda_opinion.da_un_hecho(trozo, modelo) < PIDE_FUENTE for trozo in trozos)


def _lo_ultimo(trozo):
    """Lo último que se dice en una frase: «y la obra es cara, pero la red pierde un tercio del agua», lo del agua."""
    for corte in reversed(list(PARTE.finditer(trozo))):
        ultimo = _sin_enlace(trozo[corte.end() :])
        if len(ultimo.split()) >= CORTA:
            return ultimo
    return _sin_enlace(trozo)


def _sin_enlace(trozo):
    return ENLACE.sub("", trozo.strip(" ,.;"))


def _raices(texto):
    return {palabra[:RAIZ] for palabra in re.findall(r"\w{4,}", sintaxis.llano(texto))}


def _sin_fuente(texto, citadas, historia, modelo):
    """Lo que se da por cierto y no sale de las notas del autor, o sale de ellas en un párrafo que no cita ninguna. Si sale de una
    sola, su nombre va en `en_su_lugar`."""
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
            hallazgo = {"tipo": "sin fuente", "cita": frase}
            if not sale_de_ellas:
                yield {**hallazgo, "motivo": SIN_PRUEBA}
            elif una := _de_cual(frase, historia, modelo):
                nota = f"tu nota «{historia.notas[una].texto}»"
                yield {**hallazgo, "motivo": SIN_CITAR.format(nota), "en_su_lugar": [una]}
            else:
                yield {**hallazgo, "motivo": SIN_CITAR.format("tus notas")}


def _de_cual(frase, historia, modelo):
    """El nombre de la nota de la que sale una frase, o None si hacen falta varias."""
    apoyos = {nombre: segunda_opinion.lo_apoya(frase, [nota.texto], modelo) for nombre, nota in historia.notas.items()}
    mejor = max(apoyos, key=apoyos.get)
    return mejor if apoyos[mejor] >= APOYA else None


def _con_forma(frase):
    return sintaxis.llano(frase).strip(" .—«»")

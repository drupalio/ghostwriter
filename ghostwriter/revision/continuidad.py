"""Si una escena se lleva bien con lo que ya cuentan las de antes.

El núcleo comprueba lo que está anotado; aquí se mira lo demás, lo que solo dice el texto: Nicanor le devolvía la llave a Amparo, y en la
escena siguiente la seguía teniendo él. De cada escena se apunta lo que deja hecho. Lo apuntado se le recuerda a quien escribe las
siguientes, y luego se compara, de dos en dos, con lo que cuentan ellas.

Preguntar por el libro entero de una vez no sirve: copiaba los apuntes en vez de buscar los que chocan."""

from __future__ import annotations

import re

from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import anotaciones
from ghostwriter.manuscrito.prosa import frases
from ghostwriter.revision import segunda_opinion

NO_SIGUE = "no sigue"  # el tipo de sus hallazgos
SEIS = 6  # apuntes por escena
CUATRO = 4  # apuntes de antes con los que se compara cada uno: los últimos que hablan de lo mismo
DOCE = 12  # los que se le recuerdan a quien escribe
CHOCAN, YA_SABIA = 0.6, 0.8
RAIZ, CORTA = 5, 4  # letras
APUNTA = """Llevas la continuidad de un libro. Lees una escena y apuntas lo que las siguientes tienen que respetar: lo que alguien ha hecho y no se
deshace, qué objeto tiene cada uno al acabar o dónde se queda, qué se ha roto, quién se ha enterado de qué, en qué ha quedado cada
trato, y los datos nuevos de alguien (una herida, un parentesco, un oficio). Cada apunte, una frase corta, en pasado, con el nombre de
quién y de qué: que se entienda sola. Nada de ambiente, de gestos ni de lo que alguien siente. De tres a seis. En JSON."""
SE_ENTERA = re.compile(r"(?P<quien>\w+) (?:se enteró de|supo|descubrió|averiguó|confirmó) que (?P<que>.+)")
LO_DICE = re.compile(r"(?P<quien>\w+) (?:reveló|confesó|contó|informó|admitió|explicó)\b.*? que (?P<que>.+)")
NO_DICEN = set(
    """sobre desde entre hasta cuando donde para quien entero supo dejo guardo puso confeso revelo descubrio confirmo decidio conto
    recibio entrego conservo quedo tomo saco mesa mano manos""".split()
)


def apuntar(texto, modelo):
    """[apunte]: lo que deja hecho una escena. Sin un modelo que sepa, nada."""
    prosa = anotaciones.limpiar(texto).strip()
    if not (modelo and prosa):
        return []
    dicho = ollama.pedir_o({"apuntes": []}, APUNTA, prosa, obj(apuntes=lista(TXT, SEIS)), modelo)
    return [" ".join(apunte.split()) for apunte in dicho["apuntes"] if apunte.strip()]


def comprobar(texto, apuntes, antes, nombres, modelo):
    """Los hallazgos de una escena: sus `apuntes` contra los de `antes`, {escena: [apunte]}."""
    if not modelo:
        return []
    prosa, hallazgos = anotaciones.limpiar(texto), []
    for apunte in apuntes:
        motivo = _deshace(apunte, antes, nombres, modelo) or _ya_lo_sabia(apunte, antes, modelo)
        cita = motivo and _donde_lo_cuenta(apunte, prosa, nombres)
        if cita and cita not in [uno["cita"] for uno in hallazgos]:
            hallazgos.append({"tipo": NO_SIGUE, "cita": cita, "motivo": motivo, "apunte": apunte})
    return hallazgos


def repasar(lectura, texto):
    """(los apuntes, los hallazgos) de casi el mismo texto, sin preguntar: al pulir unas frases, la escena cuenta lo mismo. Si la frase
    que no cuadraba ya no está, su apunte tampoco vale."""
    prosa = " ".join(anotaciones.limpiar(texto).split())
    suyos = [uno for uno in lectura["hallazgos"] if uno["tipo"] == NO_SIGUE]
    siguen = [uno for uno in suyos if uno["cita"] in prosa]
    resueltos = [uno["apunte"] for uno in suyos if uno not in siguen]
    return [apunte for apunte in lectura["apuntes"] if apunte not in resueltos], siguen


def recordar(antes, texto, nombres):
    """Los apuntes de `antes` que hacen falta para escribir una escena de la que se sabe `texto`: los que hablan de lo mismo, y los de la
    última. En el orden en que pasaron."""
    todos = [apunte for apuntes in antes.values() for apunte in apuntes]
    recientes, suyas = todos[-SEIS:], raices(texto, nombres)
    tocan = [apunte for apunte in todos if raices(apunte, nombres) & suyas and apunte not in recientes]
    return [*tocan[-(DOCE - len(recientes)) :], *recientes]


def _deshace(apunte, antes, nombres, modelo):
    """Por qué no puede pasar después de lo de antes, si es que no puede."""
    suyas, tocan = raices(apunte, nombres), []
    for escena, dichos in antes.items():
        tocan += [(escena, dicho) for dicho in dichos if len(suyas & raices(dicho, nombres)) >= min(2, len(suyas)) > 0]
    for escena, dicho in reversed(tocan[-CUATRO:]):
        if segunda_opinion.no_puede_seguir(dicho, apunte, modelo) >= CHOCAN:
            return f"No cuadra con la escena {escena}, donde pasa esto: «{dicho.rstrip('.')}». Aquí parece lo contrario, o que vuelve a pasar"
    return None


def _ya_lo_sabia(apunte, antes, modelo):
    """Nicanor se enteraba tres veces de que la lancha había llegado."""
    se_entera = SE_ENTERA.match(apunte)
    if not se_entera:
        return None
    quien, que, sabia = se_entera["quien"], se_entera["que"].rstrip("."), []
    for escena, dichos in antes.items():
        for dicho in filter(None, map(_que_sabe, dichos)):
            if dicho["quien"] == quien:
                sabia.append((escena, dicho["que"].rstrip(".")))
    if not sabia or segunda_opinion.se_deduce(que, _seguidas(sabia), modelo) < YA_SABIA:
        return None
    escena = next((n for n, dicho in sabia if segunda_opinion.se_deduce(que, dicho, modelo) >= YA_SABIA), sabia[-1][0])
    return f"{quien} ya sabía desde la escena {escena} que {que}: aquí no puede enterarse, ni sorprenderse"


def _que_sabe(apunte):
    return SE_ENTERA.match(apunte) or LO_DICE.match(apunte)


def _seguidas(sabia):
    return "\n".join(f"{dicho}." for _, dicho in sabia)


def _donde_lo_cuenta(apunte, prosa, nombres):
    """La frase del texto que más se parece a un apunte, tal cual está. Si no comparte ninguna palabra con él, ninguna."""
    suyas, dichas = raices(apunte, ()), frases(prosa)
    parecidas = [
        (len(suyas & raices(frase, ())), bool(raices(frase, nombres) & suyas), -n) for n, frase in enumerate(dichas)
    ]
    cuantas, de_lo_mismo, puesto = max(parecidas, default=(0, False, 0))
    return dichas[-puesto] if cuantas and de_lo_mismo else None


def raices(texto, nombres):
    """Las palabras que dicen de qué habla, sin los nombres de la gente: «llave», «hierro»."""
    de_gente = {llano(nombre) for nombre in nombres}
    palabras = re.findall(rf"[a-z]{{{CORTA},}}", llano(texto))
    return {palabra[:RAIZ] for palabra in palabras if palabra not in NO_DICEN and palabra not in de_gente}

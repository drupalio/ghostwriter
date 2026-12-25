"""Lee la escena como un editor y señala lo que no funciona."""

from __future__ import annotations

import re

from ghostwriter.catalogo.piezas import CRITICAR
from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import instrucciones, sintaxis
from ghostwriter.manuscrito import anotaciones
from ghostwriter.revision import segunda_opinion

MUY_CORTA = 60  # palabras: con menos no hay escena que juzgar
MAXIMO = 5  # problemas por escena
SEGURO = 0.6  # de la segunda opinión
CRITICO = """Eres un editor exigente. Lees UNA escena de {clase}. Marcas solo problemas claros, de los que un editor
marcaría en rojo. Tipos:
{faltas}
Cada problema lleva «cita»: el trozo exacto, copiado LETRA POR LETRA de la escena (una frase o menos); «por_que», en
una frase; y «propuesta», cómo arreglarlo sin escribirlo por el autor. Pocos y seguros: si la escena está bien,
devuelve la lista vacía. Responde en español.
{reglas}"""
FIN_DE_FRASE = re.compile(r"(?<=[.?!…;:])\s+|\n\s*\n")
RARO = "Puede que no se entienda, o que algo no concuerde. Si es a propósito, déjalo."


def criticar_poema(texto, modelo=MODELO):
    """Las frases de un poema que no parecen español. Frase a frase, y no verso a verso: un verso puede acabar a medias."""
    hallazgos = []
    for frase in FIN_DE_FRASE.split(anotaciones.limpiar(texto).strip()):
        dicha = " ".join(frase.split())
        if len(dicha.split()) > 2 and not segunda_opinion.encaja(dicha, modelo):
            hallazgos.append(
                {"tipo": "raro", "cita": " / ".join(map(str.strip, frase.strip().split("\n"))), "motivo": RARO}
            )
    return hallazgos


def criticar(texto, genero, modelo=MODELO):
    """Los problemas que ve un editor, como hallazgos: qué es un problema lo dicen las reglas de su clase de texto. Un
    crítico local marca de más: lo que no supera el umbral en la segunda opinión es ruido."""
    prosa = anotaciones.limpiar(texto).strip()
    en_una_linea = " ".join(prosa.split())
    if len(en_una_linea.split()) < MUY_CORTA:
        return []
    problema = esquemas.obj(
        tipo=esquemas.uno_de(list(instrucciones.faltas(genero))), cita=TXT, por_que=TXT, propuesta=TXT
    )
    respuesta = ollama.pedir(
        instrucciones_de(genero), prosa, esquemas.obj(problemas=esquemas.lista(problema, MAXIMO)), modelo
    )
    hallazgos, vistas = [], set()
    for problema in respuesta["problemas"]:
        cita = citas.citada(problema["cita"], en_una_linea)
        if not cita or len(cita.split()) < 3 or cita in vistas:
            continue  # sin cita literal, no hay problema que mirar
        vistas.add(cita)
        tipo, por_que = problema["tipo"], sintaxis.limpio(problema["por_que"]).rstrip(".") + "."
        if segunda_opinion.es_un_problema(prosa, cita, f"{tipo}: {por_que}", modelo, genero.decir) < SEGURO:
            continue
        motivo = f"{tipo[:1].upper()}{tipo[1:]}: {por_que} Propuesta: {sintaxis.limpio(problema['propuesta'])}"
        hallazgos.append({"tipo": tipo, "cita": cita, "motivo": motivo})
    return hallazgos


def instrucciones_de(genero):
    """Lo que se le dice al crítico de una clase de texto."""
    dichas = instrucciones.en_lista(f'"{tipo}": {en_que}' for tipo, en_que in instrucciones.faltas(genero).items())
    suyo = genero.decir(CRITICO).replace("{faltas}", dichas)
    return instrucciones.con_reglas(suyo, genero, CRITICAR).strip()

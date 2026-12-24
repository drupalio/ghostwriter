"""Etapa 6. Pregunta a Markov qué suele venir, y comprueba lo que propone antes de enseñarlo.

Lo que dice Markov describe costumbres: nunca hace mejor ni peor el resultado (véase `veredicto.py`)."""

from __future__ import annotations

from collections import Counter

from ghostwriter.contratos import contratos
from ghostwriter.evaluador.caso import (
    BLOQUEA,
    ESCENA,
    IDEA,
    NOTA,
    OBRA,
    RIESGO,
    TEXTO,
    hallazgo,
    leida,
    prueba,
    sin_marca,
)
from ghostwriter.flujo.ensayo import avisos
from ghostwriter.lenguaje import frases, sintaxis
from ghostwriter.markov import contexto
from ghostwriter.markov.hechos import DE_LA_TRAMA

ALTERNATIVAS = 3
CANDIDATOS = 40  # los que se miran, del más al menos probable
LO_PRIMERO = 3  # lo que se llama «esperable»
DE_CADA_VERBO = 2  # para que no salga seis veces «se ve…»
MINIMO = 0.01  # menos probable que esto no es una propuesta: es ruido
RARO = 0.95  # más lejos de lo habitual que el 95 % de sus escenas


def predecir(caso, antes):
    salida = {"findings": [], "alternatives": [], "disagreements": [], "notes": []}
    for mirar in DE_CADA_CLASE[caso.clase]:
        mirar(caso, antes, salida)
    return salida


def _pedir(caso, operacion, texto="", **mas):
    peticion = {"engine": "markov", "operation": operacion, "context_id": caso.archivo, "text": texto, **mas}
    return caso.motores.prediccion(contratos.sellar("peticion-prediccion", peticion))


# Qué suele pasar después


def _desarrollos(caso, antes, salida):
    """Lo que esperaría de una escena así quien ha leído estas historias."""
    lineas = [sin_marca(linea) for linea in antes["decomposition"]["lines"]]
    presentes = [quien for linea in lineas if linea.startswith("presentes ") for quien in _args(linea)]
    candidatos = _candidatos(caso, presentes or None, antes["intake"]["place"], salida)
    if candidatos:
        _como_de_habitual(caso, antes, lineas, candidatos, salida)
        base = [linea for linea in antes["decomposition"]["lines"] if linea.split()[0] in ("en", "presentes")]
        otros = [uno for uno in candidatos if uno["notation"] not in lineas]
        _probar_alternativas(caso, base, otros, salida)


def que_podria_venir(caso):
    """Sin propuesta ninguna: los pasos más probables detrás de una escena que caben en la historia. `base`: lo que se da
    por hecho en la escena que vendría, que siguen los mismos."""
    ultima = caso.historia.escenas[caso.escena]
    base = [f"presentes {', '.join(map(sintaxis.entrecomillar, ultima.presentes))}"] if ultima.presentes else []
    salida = {"base": base, "alternatives": [], "disagreements": [], "notes": []}
    _probar_alternativas(caso, base, _candidatos(caso, None, None, salida), salida, 2 * ALTERNATIVAS)
    return salida


def _candidatos(caso, presentes, lugar, salida):
    with caso.turno:
        donde = contexto.detras_de(caso.nucleo, caso.texto, caso.escena, presentes, lugar)
    dicho = _pedir(caso, "predict_scene", scene=caso.escena, context=donde, count=CANDIDATOS)
    if dicho["status"] != "ok":
        salida["notes"].append(f"Markov no puede decir nada: {dicho['reason']}")
    return [uno for uno in dicho["candidates"] if uno.get("notation")]


def _args(linea):
    return [pieza[0] for pieza in sintaxis.trocear(linea)][1:]


def _como_de_habitual(caso, antes, lineas, candidatos, salida):
    """Si lo que propone está entre lo esperado. Que no lo esté no es un defecto."""
    trama = [linea for linea in lineas if linea.split()[0] in DE_LA_TRAMA]
    esperadas = {uno["notation"] for uno in candidatos}
    lo_primero = {uno["notation"]: uno["probability"] for uno in candidatos[:LO_PRIMERO]}
    imposible = any(uno["severity"] == BLOQUEA for uno in antes["formal"]["findings"])
    for linea in trama:
        if linea not in lo_primero:
            continue
        dice = frases.de_linea(linea, caso.historia)
        salida["findings"].append(
            hallazgo(
                "pattern",
                RIESGO,
                NOTA,
                "markov",
                f"Es de lo más esperable en este punto: «{dice}»",
                certainty="INFERRED",
                evidence=[prueba("statistic", f"Probabilidad según Markov: {lo_primero[linea]:.0%}")],
            )
        )
        if imposible:
            salida["disagreements"].append(
                {
                    "between": ["markov", "lean"],
                    "description": f"Es un paso habitual («{dice}»), pero las comprobaciones encuentran una contradicción",
                    "resolution": "Manda lo comprobado: que algo sea probable no lo hace posible aquí.",
                }
            )
    habituales = {linea.split()[0] for linea in esperadas}
    if trama and candidatos and not any(linea.split()[0] in habituales for linea in trama):
        salida["findings"].append(
            hallazgo(
                "pattern",
                RIESGO,
                NOTA,
                "markov",
                "No es lo que se suele hacer en este punto, según lo leído: puede ser un acierto o descolocar al lector",
                certainty="INFERRED",
                evidence=[prueba("statistic", f"Lo más habitual sería: {candidatos[0]['text']}")],
            )
        )


def _probar_alternativas(caso, lineas, candidatos, salida, cuantas=ALTERNATIVAS):
    """Los candidatos que caben en la historia. Uno muy probable que no cabe se cuenta como desacuerdo."""
    ya, vistos = set(avisos(caso.con(lineas)[0])), Counter()
    for puesto, uno in enumerate(candidatos):
        if len(salida["alternatives"]) == cuantas:
            return
        linea = uno["notation"]
        verbo = linea.split()[0]
        if uno["probability"] < MINIMO or vistos[verbo] == DE_CADA_VERBO:
            continue
        if caso.se_puede_decir(linea):
            continue
        nucleo, _ = caso.con([*lineas, leida(linea)])
        dice = frases.de_linea(linea, caso.historia)
        choca = [choque.regla.motivo for choque in nucleo.conflictos if choque.regla.motivo not in ya]
        if choca and puesto == 0:
            salida["disagreements"].append(
                {
                    "between": ["markov", "nucleus"],
                    "description": f"Lo más probable sería «{dice}», pero no cabe: {choca[0]}",
                    "resolution": "No se propone: una predicción no vale contra una contradicción.",
                }
            )
        if not choca:
            vistos[verbo] += 1
            nuevos = [motivo for motivo in avisos(nucleo) if motivo not in ya and "nunca" not in motivo]
            notas = ["Comprobado: no contradice nada", *(f"Ojo: {motivo}" for motivo in nuevos[:2])]
            salida["alternatives"].append(
                {"text": dice, "origin": "markov", "notation": linea, "probability": uno["probability"], "notes": notas}
            )


# Cómo está escrito, frente a lo demás


def estilo(caso):
    """Cuánto se aparta el texto de cómo suena la obra."""
    texto = caso.propuesta["text"] or caso.prosas.get(caso.escena, "")
    return _pedir(caso, "style_deviation", texto, models=[f"obra:{caso.archivo}"])


def _lejos_del_estilo(caso, _antes, salida):
    dicho = estilo(caso)
    if dicho["status"] != "ok":
        salida["notes"].append(f"Markov no puede medir el estilo: {dicho['reason']}")
    elif (dicho.get("percentile") or 0) >= RARO:
        rasgos = [uno["what"] for uno in dicho.get("differences") or [] if uno.get("what")][:3]
        salida["findings"].append(
            hallazgo(
                "style",
                RIESGO,
                NOTA,
                "markov",
                f"Suena distinto del resto del libro: más que el {dicho['percentile']:.0%} de tus escenas",
                certainty="INFERRED",
                recommendation="Si es otra voz o un momento especial, es lo que toca.",
                evidence=[prueba("statistic", rasgo) for rasgo in rasgos],
                scenes=[caso.escena] if caso.clase == ESCENA else [],
            )
        )


VUELVE = {
    "lexical": "«{que}» sale {veces} veces",
    "syntactic": "Hay {veces} frases con el mismo molde, como «{que}»",
    "discursive": "Las frases se ordenan igual {veces} veces: {que}",
}


def _repeticiones(caso, _antes, salida):
    texto = (
        "\n\n".join(caso.prosas.values())
        if caso.clase == OBRA
        else caso.propuesta["text"] or caso.prosas.get(caso.escena, "")
    )
    dicho = _pedir(caso, "repetition", texto)
    for uno in (dicho.get("patterns") or [])[:3]:
        salida["findings"].append(
            hallazgo(
                "pattern",
                RIESGO,
                NOTA,
                "markov",
                VUELVE[uno["model"]].format(que=uno["text"].replace(" ¶ ", ", y aparte "), veces=uno["seen"]),
                certainty="INFERRED",
                scenes=[caso.escena] if caso.clase == ESCENA else [],
            )
        )


DE_CADA_CLASE = {
    IDEA: (_desarrollos,),
    TEXTO: (_desarrollos, _lejos_del_estilo, _repeticiones),
    ESCENA: (_lejos_del_estilo, _repeticiones),
    OBRA: (_repeticiones,),
}

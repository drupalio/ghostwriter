"""Lo que un texto deja en el aire: algo que hizo alguien, y no se dice quién fue.

En un libro, alguien había arrancado una página de la bitácora y alguien había abierto la caja fuerte antes que Nicanor. Se contaba en
tres escenas, y en ninguna se sabía quién. Un misterio del que el plan o el resto del libro dicen la respuesta es lo que tiene que haber;
los demás se señalan donde empiezan."""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.ia import ollama
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.ia.lectura import citas
from ghostwriter.manuscrito import anotaciones
from ghostwriter.revision import segunda_opinion
from ghostwriter.revision.continuidad import raices

EN_EL_AIRE, SIN_RESPONDER, FUE_OTRO = "en el aire", "sin responder", "fue otro"  # los tipos de sus hallazgos
SE_SABE = 0.5  # las que miran si hay respuesta contestan casi 0 o casi 1
CUATRO = 4  # escenas de después en las que se busca la respuesta: las que más hablan de eso
BUSCA = """Lees una escena de una novela y buscas misterios: algo que alguien ha hecho y que se cuenta sin decir quién fue («alguien arrancó la página»,
«no te diré quién lo mandó»). De cada uno, la pregunta que se hace el lector, que empiece por «¿Quién», en una frase que se entienda sola, y la frase de
la escena donde se plantea, copiada letra por letra. Si se sabe quién fue, no es un misterio. Lo normal es que no haya ninguno; como mucho, dos. En JSON."""
# «Anselmo arrancó la página»: lo que, si lo hace uno, ya no lo hace otro. Una caja se abre muchas veces
UNA_SOLA_VEZ = re.compile(
    r"\b(?P<quien>[A-ZÁÉÍÓÚÑ]\w+) (?P<que>(?:arranc|romp|rasg|quem|incendi|rob|mat|asesin|envenen|borr|falsific|destruy)\w*ó)"
    r" (?:a )?(?:(?:el|la|los|las|un|una|su|sus|esa|ese|aquella|aquel) )?(?P<cosa>\w+)"
)
MISTERIOS = obj(misterios=lista(obj(pregunta=TXT, frase=TXT), 2))


class Misterio(NamedTuple):
    pregunta: str  # «¿Quién arrancó la página de la bitácora?»
    frase: str  # dónde se plantea, tal cual


def buscar(texto, modelo):
    """[Misterio], los que se plantean en un texto, se resuelvan luego o no."""
    en_una_linea = " ".join(anotaciones.limpiar(texto).split())
    if not en_una_linea:
        return []
    dichos = ollama.pedir_o({"misterios": []}, BUSCA, en_una_linea, MISTERIOS, modelo)["misterios"]
    vistos = {}
    for uno in dichos:
        frase = citas.citada(uno["frase"], en_una_linea)
        if frase and uno["pregunta"].startswith("¿Qui"):
            vistos.setdefault(frase, Misterio(uno["pregunta"], frase))
    return list(vistos.values())


def lo_planeado(historia, ghost):
    """Lo que se sabe del libro antes de leerlo: sus secretos, y lo que dicen los comentarios del .ghost."""
    comentarios = re.findall(r"(?m)^[ \t]*#[ \t]*(\S.*)$", ghost)
    return "\n".join([*historia.secretos.values(), *comentarios])


def auditar(texto, plan, despues, nombres, modelo):
    """Los que no contesta ni el `plan` ni las escenas de `despues`, [su texto]."""
    hallazgos = []
    for pregunta, frase in buscar(texto, modelo) if modelo else []:
        if not _se_sabe(pregunta, plan, despues, nombres, modelo):
            motivo = f"Nada en el libro contesta todavía a «{pregunta}»: cuéntalo en alguna escena, o quita el misterio"
            hallazgos.append({"tipo": EN_EL_AIRE, "cita": frase, "motivo": motivo})
    return hallazgos


def siguen(hallazgos, texto):
    """Los que ya se vieron y siguen ahí, después de pulir unas frases."""
    prosa = " ".join(anotaciones.limpiar(texto).split())
    return [uno for uno in hallazgos if uno["tipo"] == EN_EL_AIRE and uno["cita"] in prosa]


def _se_sabe(pregunta, plan, despues, nombres, modelo):
    if plan and segunda_opinion.lo_dice_el_plan(pregunta, plan, modelo) >= SE_SABE:
        return True
    suyas = raices(pregunta, nombres)
    tocan = sorted(despues, key=lambda otra: -len(suyas & raices(otra, nombres)))[:CUATRO]
    return any(
        suyas & raices(otra, nombres) and segunda_opinion.contesta(pregunta, otra, modelo) >= SE_SABE for otra in tocan
    )


def auditar_quien_fue(texto, historia, plan):
    """Lo que una escena cuenta que hizo uno, y en la respuesta de su misterio lo hizo otro: Inés arrancaba la página en la escena 11, y en
    la 17 preguntaba quién la había arrancado. Sin IA."""
    prosa, hallazgos = " ".join(anotaciones.limpiar(texto).split()), []
    for dicha in re.findall(r"(?m)^respuesta a \w+: *(.+)$", plan):
        fue = UNA_SOLA_VEZ.match(dicha)
        for aqui in UNA_SOLA_VEZ.finditer(prosa) if fue else []:
            es_otro = aqui["quien"] in historia.personajes and aqui["quien"] != fue["quien"]
            if es_otro and aqui.group("que", "cosa") == fue.group("que", "cosa"):
                motivo = f"Aquí lo hace {aqui['quien']}, y según el plan fue {fue['quien']}: «{dicha.strip()}». Cuéntalo sin eso"
                hallazgos.append({"tipo": FUE_OTRO, "cita": aqui[0], "motivo": motivo})
    return hallazgos


def auditar_respuestas(texto, lineas, historia, plan, modelo):
    """Las preguntas que la escena dice que cierra, y que al leerla siguen sin respuesta. `lineas`: [(anotación, línea)]."""
    hallazgos, prosa = [], anotaciones.limpiar(texto).strip()
    for anotado, linea in lineas if modelo and prosa else []:
        verbo, _, hilo = anotado.partition(" ")
        pregunta = historia.hilos.get(hilo.strip(), "") if verbo == "cierra" else ""
        if "?" in pregunta and segunda_opinion.contesta(pregunta, prosa, modelo) < SE_SABE:
            dicha = re.search(rf"(?m)^respuesta a {re.escape(hilo.strip())}: *(.+)$", plan)
            segun = f". Según el plan: «{dicha[1].strip()}»" if dicha else ""
            motivo = f"Aquí se tenía que contestar «{pregunta}», y al leerlo sigue sin saberse{segun}"
            hallazgos.append({"tipo": SIN_RESPONDER, "cita": "", "motivo": motivo, "linea": linea})
    return hallazgos

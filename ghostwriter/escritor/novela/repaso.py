"""Lo que se arregla de un plan preguntando al modelo, sin pedir otro: lo que contradice la idea, una pregunta sin responder, un
secreto que nadie descubre, la misma escena dos veces. Lo que no hace falta preguntar va en `asiento.py`."""

from __future__ import annotations

import re

from ghostwriter.escritor.novela import cabos_sueltos, epoca
from ghostwriter.escritor.novela.dudas import ADULTO, de_ninos, lo_sabido
from ghostwriter.escritor.novela.entonces import anos_de
from ghostwriter.escritor.novela.nombres import clave_de, escenas_de, fichas_de
from ghostwriter.ia.esquemas import TXT, obj, uno_de

YA_TENIA = 20  # años, al nacer su hijo
EDAD = 30  # años que se le ponen a quien tenía que ser mayor y no lo era
DE_MUCHACHO = 14  # y los que tenía entonces quien era un muchacho, y en el plan ya tenía cuarenta
ERA_JOVEN = re.compile(r"\b(?:muchach|niñ|chic[oa]|crí[oa]|chaval|adolescen|aprendiz|zagal)", re.IGNORECASE)
SITUA = "Lees el plan de un libro y dices en qué escena pasa algo. Devuelve solo su número, en JSON."
CONTRA_LA_IDEA = "algo de ella contradice la idea de su autor"
CONTRA_SI_MISMA = "alguien hace en ella una cosa y también la contraria, y solo puede pasar una de las dos"
RECUENTA = """Corriges una escena del plan de un libro: {falla}. Vuelve a contar qué pasa, en dos o tres
frases y en presente. Cambia solo lo que la contradice: siguen los mismos personajes, y lo que ya ha pasado antes no se deshace ni se
repite. Devuelve solo eso, en JSON."""
ANTES = 6  # escenas anteriores que se le enseñan


def repasar(plan, idea, modelo):
    """Sin lo que contradice la idea del autor, sin preguntas que se queden abiertas y sin secretos que nadie descubra."""
    if not isinstance(plan, dict):
        return plan
    _sin_parientes_de_mas(plan, idea.entera, modelo)
    epoca.ajustar(plan, idea.entera, modelo)
    _con_edad(plan, idea.entera, modelo)
    _sin_saberlo_ya(plan, idea.entera, modelo)
    escenas, sabido = escenas_de(plan), _lo_sabido(plan, idea.entera)
    for n, escena in enumerate(escenas):
        antes = escenas[max(0, n - ANTES) : n]
        if escena.get("que_pasa") and not modelo.cabe_en(escena["que_pasa"], sabido):
            _recontar(escena, antes, sabido, modelo, CONTRA_LA_IDEA)
        if escena.get("que_pasa") and modelo.se_contradice(escena["que_pasa"]):
            _recontar(escena, antes, sabido, modelo, CONTRA_SI_MISMA)
    cabos_sueltos.atar(plan, idea.entera, modelo)
    _responder(plan, modelo)
    _descubrir(plan, modelo)
    _sin_contar_de_mas(plan, idea.entera, modelo)
    return plan


def _sin_parientes_de_mas(plan, idea, modelo):
    def cabe(ficha):
        es = str(ficha.get("es") or "").removesuffix(" de")
        return modelo.cabe_en(f"{ficha.get('de')} es {es} de {ficha.get('de_quien')}", idea)

    plan["relaciones"] = [ficha for ficha in fichas_de(plan, "relaciones") if cabe(ficha)]


def _sin_saberlo_ya(plan, idea, modelo):
    """El protagonista es quien lo averigua: Amparo empezaba el libro sabiendo que su tío lo había filmado todo. Si la idea dice que lo
    esconde él, sí lo sabe."""
    el = next((ficha.get("nombre") for ficha in fichas_de(plan, "personajes")), None)
    for ficha in fichas_de(plan, "secretos"):
        saben = ficha.get("lo_saben_al_empezar") or []
        if el in saben and not modelo.ya_lo_sabia(el, ficha.get("que"), idea):
            ficha["lo_saben_al_empezar"] = [quien for quien in saben if quien != el]


def _con_edad(plan, idea, modelo):
    fichas = {ficha["nombre"]: ficha for ficha in fichas_de(plan, "personajes") if ficha.get("nombre")}
    nacen = {nombre: ficha["nace"] for nombre, ficha in fichas.items() if ficha.get("nace")}
    for quien, _, ano in de_ninos(nacen, idea):
        if modelo.ya_era_adulto(quien, ano, idea):
            fichas[quien]["nace"] = min(fichas[quien]["nace"], ano - EDAD)
    for quien, ficha in fichas.items():
        if ERA_JOVEN.search(str(ficha.get("quien_es"))) and quien in idea:
            _con_edad_de_muchacho(quien, ficha, idea, modelo)
    epoca.con_amigos_de_su_edad(plan)
    _con_edad_de_ser_padres(plan)


def _con_edad_de_muchacho(quien, ficha, idea, modelo):
    """Llevaba el agua a los mineros, y en el plan tenía cuarenta años."""
    for ano in anos_de(idea):
        mayor = ficha.get("nace") and ano - ficha["nace"] > ADULTO
        if mayor and modelo.era_un_muchacho(quien, ano, idea):
            ficha["nace"] = ano - DE_MUCHACHO
            return


def _con_edad_de_ser_padres(plan):
    """La maestra tenía trece años cuando nació su hija. El núcleo solo ve lo imposible. La edad del protagonista no se toca."""
    el = fichas_de(plan, "personajes")[:1]
    gente = {ficha.get("nombre"): ficha for clase in ("personajes", "ausentes") for ficha in fichas_de(plan, clase)}
    for ficha in fichas_de(plan, "relaciones"):
        uno, otro = gente.get(ficha.get("de")), gente.get(ficha.get("de_quien"))
        es = str(ficha.get("es") or "").removesuffix(" de")
        mayor, menor = (uno, otro) if es in ("madre", "padre") else (otro, uno)
        if es in ("madre", "padre", "hijo", "hija") and mayor and menor and mayor.get("nace") and menor.get("nace"):
            if [mayor] == el:
                menor["nace"] = max(menor["nace"], mayor["nace"] + YA_TENIA)
            else:
                mayor["nace"] = min(mayor["nace"], menor["nace"] - YA_TENIA)


def _lo_sabido(plan, idea):
    """Lo mismo que mira `dudar` cuando el plan ya está hecho: así, lo que aquí se da por bueno no se vuelve a preguntar."""
    gente = [(ficha.get("nombre"), ficha.get("quien_es"), ficha.get("nace")) for ficha in fichas_de(plan, "personajes")]
    secretos = [str(ficha["que"]) for ficha in fichas_de(plan, "secretos") if ficha.get("que")]
    return lo_sabido(idea, gente, secretos, [ficha.get("fecha") for ficha in fichas_de(plan, "antes_del_libro")])


def _recontar(escena, antes, idea, modelo, falla):
    """Lo que pasa en ella, dicho de otra manera. Si tampoco cabe, o deshace lo que ya ha pasado, se queda como estaba y el autor lo
    verá: el modelo ve a veces un choque donde no lo hay, y al arreglarlo se carga el final."""
    pasado = "\n".join(f"- {una.get('que_pasa')}" for una in antes)
    pide = (
        f"LA IDEA DEL AUTOR:\n{idea}\n\nLO QUE YA HA PASADO:\n{pasado or '- Nada: es la primera.'}\n\n"
        f"LA ESCENA QUE CORRIGES, «{escena.get('titulo')}»:\n{escena['que_pasa']}\n"
        f"Están en ella: {', '.join(map(str, escena.get('presentes') or []))}."
    )
    nuevo = modelo.datos(_mensajes(RECUENTA.format(falla=falla), pide), obj(que_pasa=TXT), 300).get("que_pasa")
    if (
        nuevo
        and modelo.cabe_en(nuevo, idea)
        and (not pasado or modelo.cabe_en(nuevo, pasado))
        and not modelo.se_contradice(nuevo)
    ):
        escena["que_pasa"] = nuevo


def _responder(plan, modelo):
    """Cada pregunta que se plantea y nadie responde, respondida en la escena que diga el modelo."""
    escenas = escenas_de(plan)
    respondidas = {clave_de(una, "pregunta") for escena in escenas for una in escena.get("responde") or []}
    for ficha in fichas_de(plan, "preguntas"):
        clave = clave_de(ficha.get("clave"), "pregunta")
        salen = [n for n, escena in enumerate(escenas) if clave in _que_plantea(escena)]
        if clave in respondidas or not salen or salen[0] + 1 == len(escenas):
            continue
        ahi = _en_cual(f"se responde del todo «{ficha.get('pregunta')}»", escenas, salen[0] + 1, modelo)
        escenas[ahi]["responde"] = [*(escenas[ahi].get("responde") or []), ficha["clave"]]
        for escena in escenas[ahi:]:
            escena["plantea"] = [una for una in escena.get("plantea") or [] if clave_de(una, "pregunta") != clave]


def _descubrir(plan, modelo):
    """Cada secreto que no sale a la luz, descubierto en la escena que diga el modelo por alguien que no lo supiera."""
    escenas = escenas_de(plan)
    salen = {
        clave_de(uno.get("secreto"), "secreto")
        for escena in escenas
        for clave in ("revelaciones", "descubrimientos")
        for uno in fichas_de(escena, clave)
    }
    for ficha in fichas_de(plan, "secretos"):
        if not escenas or clave_de(ficha.get("clave"), "secreto") in salen:
            continue
        escena = escenas[_en_cual(f"se descubre que {ficha.get('que')}", escenas, 0, modelo)]
        saben = {clave_de(uno, "personaje") for uno in ficha.get("lo_saben_al_empezar") or []}
        quien = next((uno for uno in escena.get("presentes") or [] if clave_de(uno, "personaje") not in saben), None)
        if quien:
            nuevo = {"quien": quien, "secreto": ficha["clave"]}
            escena["descubrimientos"] = [*fichas_de(escena, "descubrimientos"), nuevo]


def _sin_contar_de_mas(plan, idea, modelo):
    """Lo de antes del libro y los detalles se le dicen al que escribe en todas las escenas: ahí no puede haber un secreto, ni algo
    que contradiga la idea."""
    secretos = [str(ficha["que"]) for ficha in fichas_de(plan, "secretos") if ficha.get("que")]
    for clave in ("antes_del_libro", "no_cambia"):
        dichos = [(ficha, " ".join(str(dato) for dato in ficha.values() if dato)) for ficha in fichas_de(plan, clave)]
        juntos = "\n".join(dicho for _, dicho in dichos)
        cuenta = [secreto for secreto in secretos if dichos and modelo.delata(juntos, secreto)]
        plan[clave] = [
            ficha
            for ficha, dicho in dichos
            if modelo.cabe_en(dicho, idea) and not any(modelo.delata(dicho, secreto) for secreto in cuenta)
        ]


def _en_cual(que, escenas, desde, modelo):
    """En qué escena pasa algo, según el modelo: su puesto. Si no contesta, la última."""
    numeros = [str(n + 1) for n in range(desde, len(escenas))]
    cuenta = "\n".join(f"{n}. {escenas[int(n) - 1].get('que_pasa')}" for n in numeros)
    pide = f"LAS ESCENAS:\n{cuenta}\n\n¿En cuál {que}?"
    return int(modelo.datos(_mensajes(SITUA, pide), obj(escena=uno_de(numeros)), 30).get("escena") or len(escenas)) - 1


def _que_plantea(escena):
    return {clave_de(una, "pregunta") for una in escena.get("plantea") or []}


def _mensajes(sistema, pide):
    return [{"role": "system", "content": sistema}, {"role": "user", "content": pide}]

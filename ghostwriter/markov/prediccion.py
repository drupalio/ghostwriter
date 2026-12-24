"""Lo que podría venir: frases, párrafos, escenas y otras palabras.

La probabilidad de un candidato es la de su estado (una palabra, un hecho). La de una frase o un párrafo es la media por
palabra: sirve para comparar unas con otras, no para decir cuánto de probable es que alguien la escriba.
"""

from __future__ import annotations

import random

from ghostwriter.manuscrito.prosa import frases
from ghostwriter.markov import discurso, fichas, gramatica, hechos, voces
from ghostwriter.markov.cadena import FIN, INICIO, sin_haber_leido
from ghostwriter.markov.corpus import Seleccion
from ghostwriter.markov.generador import Generador, tiene_cuerpo

INTENTOS = 25  # frases que se escriben por cada una que se pide
CON_CONTENIDO = {"NOM", "VPAS", "VIMP", "VPRE", "VFUT", "PART", "GER", "INF", "ADV"}


def _candidato(texto, probabilidad, modelo, factores=(), **mas):
    return {"text": texto, "probability": round(probabilidad, 6), "model": modelo, "factors": list(factores)[:4], **mas}


def _generador(encargo, cadenas):
    leido = [frase for _, texto in encargo.corpus.fichas(Seleccion()) for parrafo in texto for frase in parrafo]
    obra = next((modelo for modelo in encargo.modelos if modelo.donde), Seleccion())  # o su saga, si es de una
    narra = Seleccion(obra.donde, voces.NARRA)
    contado = [texto for _, texto in encargo.corpus.fichas(narra)]
    presentes = [nombre.split()[0] for nombre in encargo.contexto.get("present") or ()]
    return Generador(cadenas["lexica"], cadenas["sintactica"], leido, encargo.semilla, contado, presentes)


# 1. Continuar una frase


def de_frase(encargo, cadenas):
    """Las palabras que más encajan ahora, y frases enteras que podrían seguir."""
    generador = _generador(encargo, cadenas)
    empieza = _a_medias(encargo)
    salen = []
    for ficha, p in generador.siguientes(empieza, encargo.cuantos + 1):
        if ficha != FIN and not ficha.isdigit():
            salen.append(_candidato(ficha, p, "lexical", cadenas["lexica"].factores(empieza, ficha), form="word"))
    for frase in _alternadas(
        _variadas(
            dict.fromkeys(_nuevas(generador, generador.con_acciones, empieza, encargo.cuantos), 0), encargo.cuantos
        ),
        _variadas(_nuevas(generador, generador.frase, empieza, encargo.cuantos), encargo.cuantos),
        encargo.cuantos,
    ):
        bits = generador.bits(frase, empieza)
        texto = fichas.unir(frase, empieza=not empieza)
        factores = cadenas["lexica"].factores(empieza, frase[0])
        salen.append(_candidato(texto, 2**-bits, "lexical", factores, form="sentence", bits=round(bits, 2)))
    return {"candidates": salen[: 2 * encargo.cuantos]}


def _nuevas(generador, escribe, empieza, cuantas):
    """{frase: lo que tropieza quien la lee}"""
    escritas = (escribe(empieza) for _ in range(INTENTOS * cuantas))
    return {tuple(frase): generador.tropiezo(frase, empieza) for frase in escritas if frase and _acaba(empieza, frase)}


def _alternadas(seguras, sueltas, cuantas):
    """Dos hechas con acciones enteras por cada una escrita palabra a palabra, que sorprende más y se entiende menos."""
    seguras, sueltas, salen = list(seguras), list(sueltas), []
    while len(salen) < cuantas and (seguras or sueltas):
        de = sueltas if sueltas and (len(salen) % 3 == 2 or not seguras) else seguras
        salen.append(de.pop(0))
    return salen


def _acaba(empieza, frase):
    """¿Es un buen final para lo empezado? Una palabra basta («la puerta del» «salón.»); una coma y una palabra, no."""
    con_cuerpo = tiene_cuerpo(frase) or frase[0][0].isalpha() and tiene_cuerpo([*empieza, *frase])
    return con_cuerpo and frase[-1] in (*fichas.FINALES, "»", "—")


def _a_medias(encargo):
    """Las fichas de la frase sin acabar con la que termina el texto; ninguna si la última está cerrada."""
    ultimo = encargo.texto.rpartition("\n")[2]
    ultima = (frases(ultimo) or [""])[-1]
    escritas = fichas.de_frase(ultima, encargo.propios())
    return [] if not escritas or escritas[-1] in fichas.FINALES else escritas


def _variadas(frases_nuevas, cuantas):
    """Las que mejor se leen, sin dos que empiecen igual."""
    vistas = set()
    for frase, _ in sorted(frases_nuevas.items(), key=lambda una: una[1]):
        if frase[:3] not in vistas:
            vistas.add(frase[:3])
            yield frase
            if len(vistas) == cuantas:
                return


# 2. Continuar un párrafo


def de_parrafo(encargo, cadenas):
    """Primero la cadena discursiva dice qué hace cada frase; después, las otras dos la escriben."""
    generador, azar = _generador(encargo, cadenas), random.Random(encargo.semilla)
    escrito = fichas.de_texto(encargo.texto, encargo.propios())
    antes = [*discurso.de_texto(escrito), discurso.PARRAFO] if escrito else []
    cerca = {ficha for parrafo in escrito[-2:] for frase in parrafo for ficha in _contenido(frase)}
    pega = lambda frase: len(cerca & set(_contenido(frase))) - generador.tropiezo(frase)
    salen, planes = [], set()
    for _ in range(INTENTOS):
        plan, p = _plan(cadenas["discursiva"], antes, azar)
        if not plan or plan in planes:
            continue
        planes.add(plan)
        parrafo = []
        for forma in plan:
            parrafo.append(generador.con_forma(forma, prefiere=pega, tras=filter(None, parrafo)))
        if None in parrafo:
            continue
        texto = " ".join(fichas.unir(frase) for frase in parrafo)
        factores = cadenas["discursiva"].factores(antes, plan[0])
        salen.append(_candidato(texto, p, "discursive", factores, form=" · ".join(plan)))
        if len(salen) == encargo.cuantos:
            break
    salen.sort(key=lambda uno: -uno["probability"])
    return {"candidates": salen, **({} if salen else {"reason": "no me sale ningún párrafo sin copiar lo ya escrito"})}


def _plan(cadena, antes, azar, frases_como_mucho=6):
    """(las formas de un párrafo, la probabilidad media de cada una)"""
    formas, p = [], 1.0
    while len(formas) < frases_como_mucho:
        opciones = [uno for uno in cadena.distribucion([*antes, *formas]) if uno[0] != INICIO]
        forma, suya = azar.choices(opciones, [peso for _, peso in opciones])[0]
        if forma in (discurso.PARRAFO, FIN):
            break
        formas.append(forma)
        p *= suya
    return tuple(formas), p ** (1 / len(formas)) if formas else 0.0


def _contenido(frase):
    return [f.lower() for f, clase in zip(frase, gramatica.etiquetar(frase)) if clase in CON_CONTENIDO]


# 3. Continuar la historia


def de_escena(encargo, cadenas):
    """Qué clase de hecho suele venir ahora, y con quién puede ser en esta historia."""
    contexto, cadena = _CONTEXTO | encargo.contexto, cadenas["semantica"]
    antes = [contexto["position"], *contexto["history"]]
    ya_leida = [antes] if contexto["history"] and contexto["learned"] else []
    juntas = encargo.corpus.asociaciones(Seleccion())
    asocia = lambda uno, otro: juntas[uno][otro] if uno in juntas else 0
    salen = []
    with sin_haber_leido(cadena, ya_leida):  # si no, lo que «viene ahora» sería lo que ya está escrito
        siguen = [(verbo, p, cadena.factores(antes, verbo)) for verbo, p in cadena.distribucion(antes)]
    for verbo, p, factores in siguen:
        if verbo == FIN:
            salen.append(_candidato("La escena termina aquí", p, "semantic", factores, form="end"))
            continue
        for args, peso in hechos.posibles(verbo, contexto, asocia):
            texto, notacion = hechos.decir(verbo, args), hechos.linea(verbo, args)
            salen.append(_candidato(texto, p * peso, "semantic", factores, form="event", notation=notacion))
    salen.sort(key=lambda uno: (-uno["probability"], uno["text"]))
    salen = _repartidos(salen, encargo.cuantos)
    previas = contexto.get("previous_scenes") or []
    for forma, p in cadenas["escenas"].distribucion(previas, 3) if cadenas["escenas"].vistos else ():
        if forma not in (FIN, INICIO, "capítulo"):
            factores = cadenas["escenas"].factores(previas, forma)
            salen.append(_candidato(f"Una escena que va de {forma}", p, "discursive", factores, form="scene"))
    return {"candidates": salen}


_CONTEXTO = {
    "position": "medio", "history": [], "present": [], "place": None, "secrets": [], "knows": {}, "reader_knows": [],
    "holds": {}, "wounds": {}, "open_threads": [], "unopened_threads": [], "expected_events": [], "themes": [], "learned": False,
}  # fmt: skip


def _repartidos(candidatos, cuantos, del_mismo=2):
    """Los primeros, sin que un solo tipo de hecho lo llene todo."""
    llevan, salen = {}, []
    for uno in candidatos:
        verbo = (uno.get("notation") or uno["form"]).split()[0]
        llevan[verbo] = llevan.get(verbo, 0) + 1
        if llevan[verbo] <= del_mismo:
            salen.append(uno)
    return salen[:cuantos]


# 7. Decirlo de otra manera


def otras_palabras(encargo, cadenas):
    """Por cada palabra con contenido, otras de su misma clase que encajan entre las de antes y las de después."""
    lexica, salen = cadenas["lexica"], []
    for parrafo in fichas.de_texto(encargo.texto, encargo.propios()):
        for frase in parrafo:
            for i, clase in enumerate(gramatica.etiquetar(frase)):
                if clase in CON_CONTENIDO:
                    salen += _en_su_sitio(lexica, frase, i, clase)
    salen.sort(key=lambda uno: (-uno["probability"], uno["text"]))
    vistas, elegidas = {}, []
    for uno in salen:
        vistas[uno["replaces"]] = vistas.get(uno["replaces"], 0) + 1
        if vistas[uno["replaces"]] <= 2:
            elegidas.append(uno)
    return {"candidates": elegidas[: encargo.cuantos]}


def _en_su_sitio(lexica, frase, i, clase):
    antes, actual, sigue = frase[:i], frase[i], frase[i + 1] if i + 1 < len(frase) else FIN
    encaja = lambda otra: lexica.probabilidad(antes, otra) * lexica.probabilidad([*antes, otra], sigue)
    pesos = {}
    for otra in lexica.candidatos(antes):
        if otra not in (FIN, INICIO, actual) and _cambiable(actual, otra, frase, i, clase):
            pesos[otra] = encaja(otra)
    total = sum(pesos.values()) + encaja(actual)
    for otra, peso in pesos.items():
        factores = lexica.factores(antes, otra)
        if factores and factores[0]["order"] > 1:  # si solo está por ser frecuente, no es una propuesta
            texto = fichas.unir([*antes, otra, *frase[i + 1 :]])
            yield _candidato(texto, peso / total, "lexical", factores, form="word", replaces=f"{actual} → {otra}")


def _cambiable(una, otra, frase, i, clase):
    """Misma clase y misma terminación: así no se pierde la concordancia."""
    final = 2 if clase in ("VPAS", "VIMP", "PART") else 1
    return (
        una[-final:] == otra[-final:]
        and una[0].islower() == otra[0].islower()
        and gramatica.etiquetar([*frase[:i], otra, *frase[i + 1 : i + 2]])[i] == clase
    )

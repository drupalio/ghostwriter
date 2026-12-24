"""Etapa 3. Los analizadores: cada uno mira una cosa y devuelve hallazgos con su prueba.

Todos menos el último (`analista.py`, la IA local) son código: con la misma propuesta dicen siempre lo mismo."""

from __future__ import annotations

import re

from ghostwriter.evaluador import analista
from ghostwriter.evaluador.caso import (
    BLOQUEA,
    DEMOSTRABLE,
    EDITORIAL,
    ESCENA,
    GRAVE,
    IDEA,
    LEVE,
    NOTA,
    OBRA,
    TEXTO,
    de_hecho,
    hallazgo,
    prueba,
    sin_marca,
)
from ghostwriter.flujo.ensayo import avisos
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje.modelo import CONFIRMADO, SIN_RESOLVER
from ghostwriter.lenguaje.sintaxis import con_y, trocear
from ghostwriter.manuscrito.prosa import frases
from ghostwriter.markov.hechos import DE_LA_TRAMA
from ghostwriter.revision import estilo

VUELVE = re.compile(r"\b(?:regres\w+|vuelv\w+|volv\w+|retorn\w+|de nuevo|otra vez)\b", re.I)
CATEGORIA = {"tiempo": "chronology", "edad": "chronology", "lugar": "continuity", "conocimiento": "knowledge"}
DE_ESTILO = 6  # hallazgos de estilo que se enseñan como mucho


def analizar(caso, antes):
    hallazgos, notas = [], []
    for mirar in DE_CADA_CLASE[caso.clase]:
        hallazgos += mirar(caso, antes)
    if caso.motores.modelo:
        suyos, aviso = analista.leer(caso, antes)
        hallazgos += suyos
        notas += [aviso] if aviso else []
    return {"findings": hallazgos, "resolves": _resuelve(caso, antes), "notes": notas}


def _lineas(antes):
    return antes["decomposition"]["lines"]


def _nombres(linea):
    """El verbo de la línea y lo que nombra."""
    return [pieza for pieza, _ in trocear(sin_marca(linea))]


def _certeza(antes):
    """Lo que se diga de la propuesta vale lo que valga su lectura."""
    return CONFIRMADO if antes["decomposition"]["reader"] in ("author", "none") else "INFERRED"


# Lo que dice el núcleo


def _coherencia(caso, antes):
    """Lo que se rompe o se queda sin explicar al añadir la propuesta; de lo ya escrito, lo que falla."""
    if caso.es_nuevo:
        nucleo, nueva = caso.con(_lineas(antes))
        ya, motivos = avisos(caso.nucleo), avisos(nucleo)
        motivos = {motivo: escenas for motivo, escenas in motivos.items() if motivo not in ya}
    else:
        nucleo, nueva, motivos = caso.nucleo, None, avisos(caso.nucleo)
        if caso.clase == ESCENA:
            motivos = {motivo: escenas for motivo, escenas in motivos.items() if caso.escena in escenas}
    choques = {choque.regla.motivo: choque for choque in nucleo.conflictos}
    dudosos = {motivo: hecho for motivo, hecho in nucleo.sin_explicar}
    pendientes = {motivo: hecho for motivo, hecho in nucleo.abiertos}
    for motivo, escenas in motivos.items():
        if motivo in choques:
            choque = choques[motivo]
            yield hallazgo(
                CATEGORIA.get(choque.regla.tipo, "contradiction"),
                DEMOSTRABLE,
                BLOQUEA,
                "nucleus",
                motivo,
                certainty=_la_peor(choque.hechos),
                recommendation=_que_hacer(choque.regla.pista),
                evidence=[de_hecho(hecho, nueva) for hecho in choque.hechos],
                scenes=escenas,
            )
        elif motivo in dudosos:
            hecho = dudosos[motivo]
            yield hallazgo(
                "gap",
                DEMOSTRABLE,
                LEVE,
                "nucleus",
                motivo,
                certainty=hecho.certeza,
                evidence=[]
                if nueva and hecho.linea == nueva.desde
                else [de_hecho(hecho, nueva)],  # no «hay una escena»
                scenes=escenas,
            )
        elif not caso.es_nuevo:  # una idea no tiene que cerrar todo lo que abre
            hecho = pendientes[motivo]
            yield hallazgo("gap", EDITORIAL, LEVE, "nucleus", motivo, evidence=[de_hecho(hecho)], scenes=escenas)


def _que_hacer(pista):
    """«mueve la escena · quita al personaje · intencional vida» -> una frase. Lo adrede se marca en la escena, y esta
    aún no existe."""
    salidas = [parte for parte in pista.split(" · ") if parte and not parte.startswith("intencional")]
    una = " o ".join(salidas)
    return f"{una[:1].upper()}{una[1:]}." if una else None


def _la_peor(hechos):
    orden = ["CONFIRMED", "INFERRED", "UNCERTAIN", "UNRESOLVED"]
    return max((hecho.certeza for hecho in hechos), key=orden.index, default=CONFIRMADO)


def _resuelve(caso, antes):
    """Lo que la propuesta arregla de la novela: también cuenta."""
    if not caso.es_nuevo:
        return []
    ahora = avisos(caso.con(_lineas(antes))[0])
    return [motivo for motivo in avisos(caso.nucleo) if motivo not in ahora]


# Lo que falta por saber


def _sin_resolver(caso, antes):
    for duda in antes["intake"]["unresolved"]:
        opciones = f"Di cuál: {con_y(duda['options'])}." if duda["options"] else None
        yield hallazgo(
            "information",
            DEMOSTRABLE,
            GRAVE,
            "nucleus",
            f"«{duda['phrase']}»: {duda['why']}",
            certainty=SIN_RESOLVER,
            recommendation=opciones,
            evidence=[prueba("quote", duda["phrase"])],
        )
    for pregunta in antes["decomposition"]["questions"]:
        yield hallazgo("information", EDITORIAL, NOTA, "analyst", pregunta, certainty=SIN_RESOLVER, verified=None)
    for consta in antes["intake"]["earlier"]:
        if consta["certainty"] != CONFIRMADO:
            yield hallazgo(
                "information",
                DEMOSTRABLE,
                LEVE,
                "nucleus",
                f"Se apoya en algo que no has confirmado: {sin_marca(consta['text'])}",
                certainty=consta["certainty"],
                evidence=[{campo: consta[campo] for campo in ("kind", "text", "scene", "line")}],
            )


def _volver(caso, antes):
    """«Regresa» dice que ya estuvo allí: ¿consta?"""
    dicho, lugar = VUELVE.search(caso.propuesta["text"]), antes["intake"]["place"]
    quienes = antes["intake"]["mentions"]["characters"]
    if not (dicho and lugar and quienes):
        return
    escenas = [escena for escena in caso.nucleo.historia.escenas.values() if escena.lugar and escena.lugar[0] == lugar]
    if not any(caso.nucleo.es(quienes[0], otro) for escena in escenas for otro in escena.presentes):
        yield hallazgo(
            "continuity",
            DEMOSTRABLE,
            LEVE,
            "nucleus",
            f"«{dicho[0]}» da a entender que {quienes[0]} ya ha estado en {lugar}, y no sale en ninguna escena",
            recommendation="Cuéntalo antes, en una escena o un trasfondo, o di «va» en vez de «vuelve».",
            evidence=[prueba("quote", dicho[0])],
        )


# Para qué sirve


def _quiza_contesta(caso, antes):
    """La idea habla de una pregunta abierta y no dice si la contesta."""
    dichos = {
        pieza
        for linea in _lineas(antes)
        if linea.startswith(("abre ", "avanza ", "cierra "))
        for pieza in _nombres(linea)
    }
    for hilo in antes["intake"]["mentions"]["threads"]:
        que = caso.historia.hilos[hilo]
        if hilo in dichos or not citas.se_rozan(que, caso.propuesta["text"]):
            continue
        cierra = next((ident for ident, escena in caso.historia.escenas.items() if _hace(escena, "cierra", hilo)), None)
        yield hallazgo(
            "purpose",
            EDITORIAL,
            NOTA,
            "nucleus",
            f"Puede que conteste a «{que}»" + (f", que ahora se cierra en la escena {cierra}" if cierra else ""),
            certainty="UNCERTAIN",
            recommendation=f"Si es así, al llevarla a una escena añade el hecho «cierra {hilo}».",
            scenes=[cierra] if cierra else [],
        )


def _hace(escena, verbo, que):
    return any(suyo == verbo and que in piezas for suyo, piezas, _ in escena.lineas)


def _proposito(caso, antes):
    """¿Cambia algo en la historia? ¿Cuenta lo que el plan pedía?"""
    escena = caso.nucleo.libro.escenas[caso.escena] if caso.clase == ESCENA else None
    verbos = [verbo for verbo, _, _ in escena.lineas] if escena else [linea.split()[0] for linea in _lineas(antes)]
    if caso.es_nuevo and (contesta := list(_quiza_contesta(caso, antes))):
        yield from contesta
    elif verbos and not DE_LA_TRAMA & set(verbos):
        yield hallazgo(
            "purpose",
            EDITORIAL,
            LEVE,
            "nucleus",
            "No veo qué cambia en la historia: nadie se entera de nada, nada cambia de manos y no se abre ni se cierra "
            "ninguna pregunta",
            certainty=_certeza(antes),
            recommendation="Decide qué es distinto al acabarla. Si su función es dar calma o ambiente, está bien así.",
            scenes=[escena.id] if escena else [],
        )
    if not escena:
        return
    for ident, pide, hecho in caso.nucleo.por_escribir:
        if ident == escena.id:
            yield hallazgo(
                "purpose",
                DEMOSTRABLE,
                GRAVE,
                "nucleus",
                f"El plan pide que la escena {ident} cuente «{pide}», y no lo cuenta",
                evidence=[de_hecho(hecho)],
                scenes=[ident],
            )


# Lo que se repite y lo que se queda corto


def _ya_contado(caso, antes):
    """Lo que afirma la idea y se parece mucho a una frase ya escrita."""
    afirma = [uno["text"] for uno in antes["decomposition"]["claims"] if uno["quote"]]
    for dice in afirma or frases(caso.propuesta["text"]):
        if len(citas.palabras(dice)) < 3:
            continue
        for ident, prosa in caso.prosas.items():
            frase = next((f for f in frases(prosa) if len(f) < 300 and citas.parecidas(dice, f)), None)
            if frase and len(citas.palabras(frase)) >= 3:
                yield hallazgo(
                    "redundancy",
                    EDITORIAL,
                    LEVE,
                    "nucleus",
                    f"«{dice}» se parece a lo que ya cuenta la escena {ident}",
                    certainty="INFERRED",
                    evidence=[prueba("quote", frase, ident)],
                    scenes=[ident],
                )
                break


def _corta(caso, antes):
    """Poco que evaluar: ni hechos ni nombres."""
    if not _lineas(antes) and not any(antes["intake"]["mentions"].values()):
        yield hallazgo(
            "information",
            DEMOSTRABLE,
            GRAVE,
            "nucleus",
            "No reconozco a nadie ni nada de tu novela en la propuesta",
            certainty=SIN_RESOLVER,
            recommendation="Di quién, dónde y qué pasa, con los nombres que usas en la historia.",
        )


def _sin_fondo(caso, antes):
    """De quien está en la escena no se sabe qué quiere: no se puede decir si lo que hace es propio de él."""
    estan = {
        q for linea in _lineas(antes) for verbo, *quienes in [_nombres(linea)] if verbo == "presentes" for q in quienes
    }
    con_psique = {caso.nucleo.uno.get(quien, quien) for quien, *_ in caso.historia.psique}
    vacios = [q for q in caso.historia.personajes if q in estan and caso.nucleo.uno.get(q, q) not in con_psique]
    if vacios:
        yield hallazgo(
            "underdeveloped",
            EDITORIAL,
            NOTA,
            "nucleus",
            f"No has escrito qué quiere ni qué teme {con_y(vacios)}: no puedo decir si es propio de esa forma de ser",
            recommendation="Añádelo en su ficha: un deseo y un miedo bastan.",
        )


# Cómo está escrito


def _estilo(caso, _antes):
    prosa = caso.propuesta["text"] or caso.prosas.get(caso.escena, "")
    nombres = [*caso.historia.personajes, *caso.historia.lugares, *caso.historia.objetos]
    encontrado, _ = estilo.revisar(prosa, nombres, "\n\n".join(caso.prosas.values()))
    for uno in encontrado[:DE_ESTILO]:
        yield hallazgo(
            "style",
            EDITORIAL,
            NOTA,
            "critic",
            uno["motivo"],
            evidence=[prueba("quote", uno["cita"], caso.escena if caso.clase == ESCENA else None)]
            if uno["cita"]
            else [],
            scenes=[caso.escena] if caso.clase == ESCENA else [],
        )


# La obra entera


def _estructura(caso, _antes):
    """Capítulos muy desiguales y escenas en las que no cambia nada."""
    escenas = caso.nucleo.libro.escenas.values()
    quietas = [escena.id for escena in escenas if not DE_LA_TRAMA & {verbo for verbo, _, _ in escena.lineas}]
    if quietas:
        yield hallazgo(
            "purpose",
            EDITORIAL,
            LEVE,
            "nucleus",
            f"En {len(quietas)} de {len(escenas)} escenas no hay ningún hecho de la trama anotado",
            recommendation="O no pasa nada nuevo, o falta anotarlo.",
            scenes=quietas,
        )
    largos = {}
    for escena in escenas:
        if escena.capitulo and escena.id in caso.prosas:
            largos[escena.capitulo] = largos.get(escena.capitulo, 0) + len(caso.prosas[escena.id].split())
    if len(largos) > 2:
        mayor, menor = max(largos, key=largos.get), min(largos, key=largos.get)
        if largos[mayor] > 4 * max(largos[menor], 1):
            yield hallazgo(
                "pattern",
                EDITORIAL,
                NOTA,
                "nucleus",
                f"El capítulo «{mayor}» ({largos[mayor]} palabras) es mucho más largo que «{menor}» ({largos[menor]})",
            )


DE_CADA_CLASE = {
    IDEA: (_corta, _sin_resolver, _coherencia, _volver, _proposito, _ya_contado, _sin_fondo),
    TEXTO: (_corta, _sin_resolver, _coherencia, _proposito, _estilo),
    ESCENA: (_coherencia, _proposito, _estilo),
    OBRA: (_coherencia, _estructura),
}

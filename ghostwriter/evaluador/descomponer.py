"""Etapa 2. Qué afirma la propuesta, hecho a hecho, en líneas .ghost que los otros motores puedan comprobar.

La IA local propone y las reglas de aquí completan; nada de lo que se lee así se da por confirmado hasta que el escritor
lo diga (`facts` en la propuesta)."""

from __future__ import annotations

import re

from ghostwriter.evaluador.caso import TEXTO, leida, sin_marca
from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas, leer_escenas
from ghostwriter.lenguaje import frases, sintaxis
from ghostwriter.lenguaje.sintaxis import entrecomillar

LECTOR = """Te dan una idea para una novela: algo que podría pasar en la próxima escena. La descompones, sin juzgarla y
sin añadir nada que no diga.
- afirmaciones: cada cosa que la idea da por hecha, una por una, en una frase corta. «cita» copia LETRA POR LETRA las
  palabras de la idea que lo dicen.
- presentes: personajes de la lista que la idea dice que están. Quien solo se nombra («la casa de Luis») no está, y con
  «todos» o «el pueblo» no se sabe quién.
- lugar: el de la lista donde pasaría, o null si no lo dice o no está en la lista.
- mueren: quién muere en ella.
- saberes: quién se entera de un secreto de la lista («descubre») o se lo cuenta a otros («revela», con «oyentes»).
- dudas: lo que habría que saber para evaluarla y la idea no dice, como preguntas cortas. Pocas y concretas."""
MUERE = r"\b(?:muere|mueren|fallece|matan a|mata a|asesinan a)\b"
ENTERA = r"\b(?:descubre|se entera|averigua|comprende|encuentra)\b"
CUENTA = r"\b(?:cuenta|confiesa|revela|dice|confía)\b"


def descomponer(caso, antes):
    """claims, lines (los hechos), discarded y questions; `reader`: quién ha leído."""
    if not caso.es_nuevo:
        return {"claims": [], "lines": [], "discarded": [], "questions": [], "reader": "none"}
    if caso.propuesta["facts"]:  # el escritor ya ha dicho qué afirma
        lineas, fuera = _que_valen(caso, [sin_marca(linea) for linea in caso.propuesta["facts"]])
        return {
            "claims": _dichas(caso, lineas),
            "lines": lineas,
            "discarded": fuera,
            "questions": [],
            "reader": "author",
        }
    leido = {"claims": [], "lines": [], "discarded": [], "questions": []}
    if caso.motores.modelo:
        leido = _leer_texto(caso) if caso.clase == TEXTO else _leer_idea(caso, antes["intake"])
    lineas, fuera = _que_valen(caso, _juntar(leido["lines"], _por_reglas(caso, antes["intake"])))
    return {
        "claims": leido["claims"] or _dichas(caso, lineas),
        "lines": [leida(linea) for linea in lineas],
        "discarded": leido["discarded"] + fuera,
        "questions": leido["questions"],
        "reader": "model" if caso.motores.modelo else "rules",
    }


# Con la IA local


def _leer_texto(caso):
    """Una escena ya escrita se lee como las demás."""
    _, lineas, descartes = leer_escenas.leer_escena(
        "nueva", caso.propuesta["text"], caso.historia, caso.motores.modelo, False
    )
    return {"claims": [], "lines": lineas, "discarded": descartes, "questions": []}


def _leer_idea(caso, entrada):
    historia, idea = caso.historia, caso.propuesta["text"]
    listas = [f"Personajes: {', '.join(historia.personajes)}", f"Lugares: {', '.join(historia.lugares)}"]
    listas += ["Secretos:", *(f"- {secreto}: {que}" for secreto, que in historia.secretos.items())]
    instrucciones = LECTOR + "\n\n" + "\n".join(listas)
    dicho = ollama.pedir(instrucciones, f"IDEA\n\n{idea}", _esquema(historia), caso.motores.modelo)
    dichos = {quien for quien in historia.personajes if _lo_nombra(idea, quien)}
    dichos |= set(entrada["relatives"].values())  # «su hermano»
    lineas = []
    if dicho["lugar"] and _lo_nombra(idea, dicho["lugar"], de_pila=True):
        lineas.append(f"en {entrecomillar(dicho['lugar'])}")
    estan = [*(quien for quien in dicho["presentes"] if quien in dichos), *_sujetos(idea, historia.personajes)]
    if estan:
        lineas.append(_presentes(estan))
    lineas += [f"muere {entrecomillar(quien)}" for quien in dict.fromkeys(dicho["mueren"]) if quien in dichos]
    lineas += _saberes(_de_los_dichos(dicho["saberes"], dichos), idea, _los_que_estan(idea, historia.personajes))
    una_linea = " ".join(idea.split())
    afirma = [(uno["dice"], citas.citada(uno["cita"], una_linea)) for uno in dicho["afirmaciones"]]
    return {
        "claims": [{"text": sintaxis.limpio(dice), "quote": cita} for dice, cita in afirma if cita],
        "lines": lineas,
        "discarded": [f"{dice} (la idea no lo dice)" for dice, cita in afirma if not cita],
        "questions": [sintaxis.limpio(duda) for duda in dicho["dudas"]],
    }


def _lo_nombra(idea, nombre, de_pila=False):
    """¿Sale en la idea, aunque no sea con el nombre completo? Un modelo pequeño añade a quien no se ha nombrado.
    `de_pila`: tiene que salir la primera palabra («Taller de Clara» no sale porque salga Clara)."""
    dichas = set(re.findall(r"\w+", sintaxis.llano(idea)))
    palabras = re.findall(r"\w{3,}", sintaxis.llano(nombre)) or [sintaxis.llano(nombre)]
    return any(palabra in dichas for palabra in palabras[: 1 if de_pila else None])


def _de_los_dichos(leidos, dichos):
    """Lo que se entera o cuenta alguien que la idea nombra."""
    return [
        {**saber, "oyentes": [otro for otro in saber["oyentes"] if otro in dichos]}
        for saber in leidos
        if saber["personaje"] in dichos
    ]


def _saberes(leidos, idea, estan):
    """Quién se entera y quién lo cuenta. Si la frase dice claro quién habla, manda la frase: un modelo pequeño confunde
    a quien cuenta el secreto con quien sale en él."""
    habla, contados = _quien_hace(CUENTA, idea, estan), {}
    for saber in leidos:
        if saber["accion"] == "revela":
            quien = habla or saber["personaje"]
            oyentes = [otro for otro in [*saber["oyentes"], *_a_quien(idea, estan)] if otro != quien]
            if oyentes:
                contados[saber["secreto"]] = _saber("revela", quien, saber["secreto"], dict.fromkeys(oyentes))
    descubren = [saber for saber in leidos if saber["accion"] == "descubre" and saber["secreto"] not in contados]
    return [*contados.values(), *(_saber("descubre", uno["personaje"], uno["secreto"], []) for uno in descubren)]


def _esquema(historia):
    quien = esquemas.uno_de(historia.personajes) if historia.personajes else TXT
    saberes = {"type": "array", "maxItems": 0}
    if historia.secretos:
        saber = esquemas.obj(
            personaje=quien,
            accion=esquemas.uno_de(["descubre", "revela"]),
            secreto=esquemas.uno_de(historia.secretos),
            oyentes=esquemas.lista(quien, 4),
        )
        saberes = esquemas.lista(saber, 4)
    return esquemas.obj(
        afirmaciones=esquemas.lista(esquemas.obj(cita=TXT, dice=TXT), 8),
        presentes=esquemas.lista(quien, 8),
        lugar=esquemas.o_nada(esquemas.uno_de(historia.lugares)) if historia.lugares else {"type": "null"},
        mueren=esquemas.lista(quien, 3),
        saberes=saberes,
        dudas=esquemas.lista(TXT, 3),
    )


# Sin IA: lo que se reconoce por los nombres


def _por_reglas(caso, entrada):
    texto, hay = caso.propuesta["text"], entrada["mentions"]
    estan = _los_que_estan(texto, hay["characters"])
    if entrada["place"]:
        yield f"en {entrecomillar(entrada['place'])}"
    if estan:
        yield _presentes(estan)
    for quien in hay["characters"]:
        nombre = re.escape(quien)
        if re.search(rf"{MUERE} {nombre}(?!\w)|(?<!\w){nombre} (?:muere|fallece)\b", texto, re.I):
            yield f"muere {entrecomillar(quien)}"
    for secreto in hay["secrets"]:
        if len(estan) > 1 and (quien := _quien_hace(CUENTA, texto, estan)):
            oyentes = _a_quien(texto, estan) or [otro for otro in estan if otro != quien]
            yield _saber("revela", quien, secreto, oyentes)
        elif quien := _quien_hace(ENTERA, texto, estan):
            yield _saber("descubre", quien, secreto, [])


def _los_que_estan(texto, nombres):
    """Los nombrados, menos quien solo da nombre a otra cosa («la casa de Luis») o sale en lo que se cuenta («que Inés
    vendió»)."""
    return [quien for quien in nombres if re.search(rf"(?<!\bde )(?<!\bque ){re.escape(quien)}(?!\w)", texto)]


def _sujetos(texto, nombres):
    """Con quién empieza una frase: «En Madrid, Clara recibe…». Esos están en la escena."""
    empieza = r"(?:^|[.!?]\s+)(?:[^.,;:!?]{0,60},\s+)?"
    return [quien for quien in nombres if re.search(rf"{empieza}{re.escape(quien)}(?!\w)", texto.strip())]


def _a_quien(texto, estan):
    """«le confiesa a Clara»: a quién se lo dice."""
    m = re.search(rf"{CUENTA}[^.;:]*?\ba ({'|'.join(map(re.escape, estan))})(?!\w)", texto, re.I) if estan else None
    return [quien for quien in estan if m and quien.lower() == m[1].lower()]


def _quien_hace(verbos, texto, estan):
    """El último nombrado antes del verbo: «Clara llega y Tomás le confiesa…»."""
    m = re.search(verbos, texto, re.I)
    antes = [quien for quien in estan if m and quien in texto[: m.start()]]
    return max(antes, key=texto[: m.start()].rfind) if antes else None


def _presentes(quienes):
    return "presentes " + ", ".join(map(entrecomillar, dict.fromkeys(quienes)))


def _saber(accion, quien, secreto, oyentes):
    linea = f"{accion} {entrecomillar(quien)} {entrecomillar(secreto)}"
    return linea + (f" a {', '.join(map(entrecomillar, oyentes))}" if accion == "revela" else "")


def _juntar(leidas, por_reglas):
    """Las de la IA y, de las reglas, lo que ella no haya dicho. Lugar y presentes solo puede haber uno."""
    lineas = list(dict.fromkeys(leidas))
    dichos = {linea.split()[0] for linea in lineas}
    for linea in por_reglas:
        if linea.split()[0] not in dichos and linea not in lineas:
            lineas.append(linea)
    return lineas


def _que_valen(caso, lineas):
    """(las que se pueden decir en esta historia, las que no y por qué)"""
    motivos = {linea: caso.se_puede_decir(linea) for linea in dict.fromkeys(filter(None, lineas))}
    return (
        [linea for linea, motivo in motivos.items() if not motivo],
        [f"{linea} ({motivo})" for linea, motivo in motivos.items() if motivo],
    )


def _dichas(caso, lineas):
    return [{"text": frases.de_linea(sin_marca(linea), caso.historia), "quote": None} for linea in lineas]

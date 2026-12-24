"""Etapa 1. De qué habla la propuesta y qué consta ya sobre ello en la novela."""

from __future__ import annotations

import re

from ghostwriter.evaluador import suposiciones
from ghostwriter.evaluador.caso import IDEA, TEXTO, prueba
from ghostwriter.ia.asistente.reconocer import AL_REVES
from ghostwriter.ia.lectura import citas
from ghostwriter.lenguaje.sintaxis import con_y, llano

PARIENTE = re.compile(
    r"\b(?:su|sus|mi)\s+(herman[oa]|padre|madre|hij[oa]|espos[oa]|marido|mujer|t[ií][oa]|sobrin[oa]|abuel[oa]|niet[oa])\b",
    re.I,
)
SITIO = r"(?:casa|piso|cuarto|habitación|taller|tienda|finca|despacho|estudio|oficina)"
CUANTAS = 3  # referencias anteriores que se recuerdan de cada cosa


def entrada(caso, _antes):
    texto, historia = caso.propuesta["text"], caso.historia
    salen = {
        "characters": _nombrados(texto, historia.personajes),
        "places": _nombrados(texto, historia.lugares),
        "objects": _nombrados(texto, historia.objetos),
        "secrets": _de_que(texto, historia.secretos, _cuenta_lo_mismo),
        "threads": _de_que(texto, historia.hilos, citas.se_rozan),
    }
    parientes, dudas, consta = _parientes(caso, salen["characters"])
    lugar, duda = _sitio_de(caso, texto, parientes)
    if caso.clase == IDEA and not caso.propuesta["facts"] and suposiciones.nada_pasa(texto):
        dudas.insert(0, _duda(texto.strip(" ."), "es una suposición. Di qué pasa de verdad en la escena"))
    lugar = lugar or _donde_pasa(texto if caso.clase == TEXTO else suposiciones.lo_que_pasa(texto), historia.lugares)
    if lugar and lugar not in salen["places"]:
        salen["places"].append(lugar)
    return {
        "understood": _entendido(texto, parientes, lugar, caso),
        "mentions": salen,
        "relatives": parientes,
        "place": lugar,
        "unresolved": dudas + ([duda] if duda else []),
        "earlier": consta + _referencias(caso, salen),
    }


def _entendido(texto, parientes, lugar, caso):
    """Lo que la propuesta no dice con su nombre, y a quién o a qué se ha entendido que se refiere."""
    dicho = [f"«{frase}» es {quien}" for frase, quien in parientes.items()]
    if lugar and lugar not in texto:
        dicho.append(f"pasa en {lugar}")
    if caso.es_nuevo:
        dicho.append(f"va detrás de la escena {caso.escena} («{caso.historia.escenas[caso.escena].titulo}»)")
    return dicho


def _nombrados(texto, nombres):
    """Los que salen con su nombre, en el orden del texto. Un nombre dentro de otro más largo no cuenta."""
    hallados, tapado = {}, texto
    for nombre in sorted(nombres, key=len, reverse=True):
        patron = re.compile(rf"(?<!\w){re.escape(nombre)}(?!\w)")
        if m := patron.search(tapado):
            hallados[nombre] = m.start()
            tapado = patron.sub(lambda m: " " * len(m[0]), tapado)
    return sorted(hallados, key=hallados.get)


def _de_que(texto, frases, de_lo_mismo=citas.parecidas):
    """Los secretos o hilos de los que habla: por su nombre, o porque comparte casi todas sus palabras."""
    dichas = set(re.findall(r"\w+", llano(texto)))
    return [nombre for nombre, que in frases.items() if llano(nombre) in dichas or de_lo_mismo(que, texto)]


def _cuenta_lo_mismo(secreto, texto):
    """Casi las mismas palabras, o al menos las tres primeras que pesan: «Inés vendió la maquinaria» habla del secreto
    «Inés vendió la maquinaria original a Vidal en 2004 para pagar las deudas»."""
    lo_primero = [palabra for palabra in re.findall(r"\w+", secreto) if citas.palabras(palabra)][:3]
    return citas.parecidas(secreto, texto) or citas.palabras(" ".join(lo_primero)) <= citas.palabras(texto)


# «su hermano»: ¿quién es?


def _parientes(caso, nombrados):
    """({lo que dice: quién es}, lo que no se sabe, lo que consta del parentesco)"""
    texto, quien_es, dudas, consta = caso.propuesta["text"], {}, [], []
    for m in PARIENTE.finditer(texto):
        frase, palabra = m[0].lower(), llano(m[1])
        antes = [nombre for nombre in nombrados if texto.find(nombre) < m.start()]
        if frase in quien_es:
            continue
        if not antes:
            dudas.append(_duda(m[0], "no dice de quién", caso.historia.personajes))
            continue
        de_quien = max(antes, key=lambda nombre: texto.rfind(nombre, 0, m.start()))  # el último que se ha nombrado
        posibles = {uno: hecho for uno, hecho in _lazos(caso, de_quien, palabra) if uno != de_quien}
        if len(posibles) == 1:
            ((uno, hecho),) = posibles.items()
            quien_es[frase] = uno
            consta.append({"about": uno, "certainty": hecho.certeza, **prueba("fact", hecho.texto, None, hecho.linea)})
        elif posibles:
            dudas.append(_duda(m[0], f"{de_quien} tiene más de uno: {con_y(list(posibles))}", posibles))
        else:
            otros = [nombre for nombre in caso.historia.personajes if nombre != de_quien]
            dudas.append(_duda(m[0], f"no consta quién es: falta la relación de {de_quien}", otros))
    return quien_es, dudas, consta


def _duda(frase, por_que, opciones=()):
    return {"phrase": frase, "why": por_que, "options": list(opciones)[:6]}


def _lazos(caso, de_quien, palabra):
    """[(quién es «su padre», el hecho que lo dice)], lo haya anotado el uno o el otro."""
    for uno, tipo, otro, hecho in caso.historia.relaciones:
        como = llano(tipo).split()[0]
        if otro == de_quien and como[:-1] == palabra[:-1]:
            yield uno, hecho
        if uno == de_quien and any(llano(vuelta)[:-1] == palabra[:-1] for vuelta in AL_REVES.get(como, ())):
            yield otro, hecho


# «la casa de su hermano»: ¿qué lugar es?


def _sitio_de(caso, texto, parientes):
    """(lugar, duda): el que es de alguien, si la propuesta va a casa de alguien."""
    m = re.search(rf"\b({SITIO}) de (?:(su \w+)|([A-ZÁÉÍÓÚÑ]\w+))", texto)
    if not m:
        return None, None
    dueno = parientes.get((m[2] or "").lower()) or m[3]
    if not dueno:
        return None, None  # ya hay una duda: quién es
    suyos = [lugar for lugar in caso.historia.lugares if re.search(rf"\b{re.escape(dueno)}\b", lugar)]
    if len(suyos) == 1:
        return suyos[0], None
    if dueno not in caso.historia.personajes:
        return None, None
    por_que = f"{dueno} tiene varios lugares" if suyos else f"no hay ningún lugar que sea de {dueno}"
    return None, _duda(m[0], por_que, suyos or caso.historia.lugares)


def _donde_pasa(texto, lugares):
    """«vuelve a la torre», «en Madrid»: el lugar que va detrás de una preposición, aunque vaya en minúscula."""
    texto = llano(texto)
    for lugar in sorted(lugares, key=len, reverse=True):
        nombre = re.escape(llano(lugar))
        if re.search(rf"\b(?:en|a|al|hasta|hacia|para) (?:(?:el|la|los|las) )?{nombre}\b(?! de )", texto):
            return lugar
    return None


# Lo que ya se ha contado


def _referencias(caso, salen):
    """Las últimas escenas en las que ha estado cada personaje y se ha pisado cada lugar, hasta la de la propuesta."""
    escenas = list(caso.historia.escenas.values())
    if caso.es_nuevo:
        escenas = escenas[: list(caso.historia.escenas).index(caso.escena) + 1]
    salida = []
    for quien in salen["characters"]:
        suyas = [escena for escena in escenas if any(caso.nucleo.es(quien, otro) for otro in escena.presentes)]
        for escena in suyas[-CUANTAS:]:
            donde = f", en {escena.lugar[0]}" if escena.lugar else ""
            salida.append({"about": quien, **_en(escena, f"{quien} está en «{escena.titulo}»{donde}")})
    for lugar in salen["places"]:
        suyas = [escena for escena in escenas if escena.lugar and escena.lugar[0] == lugar]
        for escena in suyas[-CUANTAS:]:
            gente = f": {con_y(escena.presentes)}" if escena.presentes else ""
            salida.append({"about": lugar, **_en(escena, f"«{escena.titulo}» pasa en {lugar}{gente}")})
    return salida


def _en(escena, texto):
    return {"certainty": escena.hecho.certeza, **prueba("fact", texto, escena.id, escena.hecho.linea)}

"""Quién sabe qué, quién miente y dónde pasa: respuestas que da el programa, porque el modelo se deja nombres."""

from __future__ import annotations

from ghostwriter.ia.asistente import menciones
from ghostwriter.lenguaje import sintaxis

SE_ENTERA = ("descubre", "se entera")
EL_LECTOR = "el lector"


def su_muerte(novela, gente):
    """La escena o el trasfondo donde muere el primero de ellos que muere."""
    mueren = {}
    for arista in novela.aristas:
        if arista["tipo"] == "muere":
            mueren.setdefault(arista["a"], arista["escena"])
    return next((mueren[ident] for ident in gente if ident in mueren), None)


def los_que_saben(novela, secreto, escena=None, incluida=False):
    """{quien: desde qué escena, o None si es desde el principio} de los que saben un secreto al empezar una escena
    (o al acabarla), o al final. El lector va por el orden del libro; los demás, por el de la historia."""
    desde = {}
    for arista in novela.aristas:
        quien, cuando = arista["de"], arista.get("escena")
        if arista["a"] != secreto or arista["tipo"] not in ("sabe", *SE_ENTERA):
            continue
        if quien != "lector" and not quien.startswith("personaje:"):
            continue
        orden = novela.lectura if quien == "lector" else novela.cronologia
        tope = (orden.index(escena) if escena in orden else len(orden)) + incluida
        puesto = -1 if cuando is None else orden.index(cuando) if cuando in orden else len(orden)
        if puesto < tope and (quien not in desde or puesto < desde[quien][0]):
            desde[quien] = puesto, cuando
    return {quien: cuando for quien, (_, cuando) in desde.items()}


def quien_sabe(novela, secreto, escena, incluida):
    saben = los_que_saben(novela, secreto, escena, incluida)

    def desde(quien):
        cuando = "el principio" if saben[quien] is None else menciones.decir_escenas(novela, [saben[quien]])
        muerte = su_muerte(novela, [quien])
        ha_muerto = muerte and (escena is None or novela.cronologia.index(muerte) < novela.cronologia.index(escena))
        return f"desde {cuando}" + (f"; muere en {menciones.decir_escenas(novela, [muerte])}" if ha_muerto else "")

    gente = [f"{novela.nombre(quien)} ({desde(quien)})" for quien in saben if quien != "lector"]
    lector = f"El lector lo sabe {desde('lector')}." if "lector" in saben else "El lector todavía no lo sabe."
    cuando = "Al final"
    if escena is not None:
        cuando = f"Al {'acabar' if incluida else 'empezar'} {menciones.decir_escenas(novela, [escena])}"
    return (
        f"{cuando}, saben que «{novela.nombre(secreto)}» {len(gente)} personajes: {sintaxis.con_y(gente) or 'ninguno'}. "
        f"{lector} Nadie más lo sabe."
    )


def mentiras(novela, gente):
    """Las aristas donde alguien cuenta de un secreto algo que no es verdad: las que tocan a esa gente, o todas."""
    todas = [arista for arista in novela.aristas if arista["tipo"] in ("miente sobre", "cuenta otra versión de")]
    if not gente:
        return todas
    return [
        mentira
        for mentira in todas
        if mentira["de"] in gente or any(f"personaje:{oyente}" in gente for oyente in _oyentes(mentira))
    ]


def contar_mentiras(novela, suyas):
    """La ficha lo dice, pero el modelo no lo ve: se le da en frases."""
    frases = []
    for mentira in suyas:
        a_quien = sintaxis.con_y(_oyentes(mentira))
        a_quien = "al lector" if a_quien == EL_LECTOR else f"a {a_quien}"
        verbo = "miente" if mentira["tipo"] == "miente sobre" else "le cuenta, sin saber la verdad,"
        en_escena = mentira.get("escena") in novela.escenas
        donde = f"En {menciones.decir_escenas(novela, [mentira['escena']])}, " if en_escena else ""
        frases.append(
            f"- {donde}{novela.nombre(mentira['de'])} {verbo} {a_quien}: dice que «{mentira['dice']}». "
            f"La verdad: {novela.nombre(mentira['a'])}."
            + "".join(" " + _cuando_lo_sabe(novela, oyente, mentira) for oyente in _oyentes(mentira))
        )
    return "Quién cuenta sobre un secreto algo que no es verdad, y a quién:\n" + "\n".join(frases)


def _oyentes(mentira):
    return mentira["oyentes"].split(", ")


def _cuando_lo_sabe(novela, oyente, mentira):
    """«Clara se entera de la verdad en la escena 11.»"""
    es_lector = oyente == EL_LECTOR
    ident = "lector" if es_lector else f"personaje:{oyente}"
    suyas = [arista for arista in novela.aristas if (arista["de"], arista["a"]) == (ident, mentira["a"])]
    descubre = [
        arista["escena"] for arista in suyas if arista["tipo"] in SE_ENTERA and arista.get("escena") in novela.escenas
    ]
    primera = min(descubre, key=novela.lectura.index, default=None)
    ya_lo_sabia = any(
        arista["tipo"] == "oye mentir sobre" and arista.get("linea") == mentira.get("linea") for arista in suyas
    )
    if es_lector and primera and mentira.get("escena") in novela.escenas:
        ya_lo_sabia |= novela.lectura.index(primera) < novela.lectura.index(mentira["escena"])
    nombre = "El lector" if es_lector else oyente
    if ya_lo_sabia:
        return f"{nombre} ya sabía la verdad."
    if not primera:
        return f"No consta que {oyente} se entere de la verdad."
    return f"{nombre} se entera de la verdad en {menciones.decir_escenas(novela, [primera])}."


def donde_se_cuenta(novela, trata, gente):
    """Dónde mirar un porqué: la escena donde pasa aquello de lo que trata la pregunta y la anterior en que sale
    alguno de los personajes que nombra, que es donde suele contarse el motivo."""
    for ident in trata:
        pasa = [
            arista["escena"]
            for arista in novela.aristas
            if ident in (arista["de"], arista["a"])
            and arista.get("escena") in novela.escenas
            and (arista["tipo"] in ("ocurre", "cierra") or _lo_descubre(arista, gente))
        ]
        if pasa:
            donde = min(pasa, key=novela.lectura.index)
            salen = set(donde_salen(novela, gente))
            antes = [escena for escena in novela.lectura[: novela.lectura.index(donde)] if escena in salen]
            return [*antes[-1:], donde]
    return []


def _lo_descubre(arista, gente):
    return arista["tipo"] == "descubre" and (arista["de"] in gente or not gente)


def donde_salen(novela, gente):
    """Las escenas donde está alguno de ellos."""
    return [
        arista["escena"]
        for arista in novela.aristas
        if arista["tipo"] == "está" and arista["a"] in gente and arista.get("escena") in novela.escenas
    ]

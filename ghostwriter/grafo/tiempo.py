"""Cuándo pasa cada escena y qué se sabe al empezarla."""

from __future__ import annotations

from collections import defaultdict

from ghostwriter.grafo import palabras
from ghostwriter.grafo.elementos import SIN_LIMITE
from ghostwriter.lenguaje.fechas import DIA


def fechas_escritas(grafo, eid):
    """(primer día, último día) en que puede empezar la escena; None donde no se puede acotar."""
    desde, hasta = grafo.nucleo.ventanas[eid]
    return (palabras.dia(desde) if desde > DIA else None, palabras.dia(hasta) if hasta < SIN_LIMITE else None)


def epoca(grafo, numero):
    """(primer año, último año) de un libro de la saga, o None si no tiene fechas."""
    fechas = [fechas_escritas(grafo, e) for e in grafo.lectura if grafo.libro_de(e) == numero]
    desde, hasta = [a.year for a, _ in fechas if a], [b.year for _, b in fechas if b]
    return (min(desde), max(hasta)) if desde and hasta else None


def cuando(grafo, eid):
    escena = grafo.historia.escenas[eid]
    dichos = [dicho[-1].texto for dicho in (escena.dia, escena.cuando, escena.sin_anio) if dicho]
    dicho = " ".join(texto.partition(" ")[2] for texto in dichos)  # sin el verbo
    desde, hasta = fechas_escritas(grafo, eid)
    if desde and hasta:
        deducido = desde.isoformat() if desde == hasta else f"entre {desde.isoformat()} y {hasta.isoformat()}"
    elif desde:
        deducido = f"después de {desde.isoformat()}"
    elif hasta:
        deducido = f"antes de {hasta.isoformat()}"
    else:
        deducido = None
    if dicho and deducido and dicho.split()[0] in deducido:
        return dicho
    return dicho or (f"{deducido} (deducido)" if deducido else None)


def en_periodo(grafo, eid, filtro):
    """¿Puede pasar la escena dentro del periodo? Lo que no se puede acotar se queda."""
    if eid is None or not filtro.periodo():
        return True
    desde, hasta = fechas_escritas(grafo, eid)
    acaba_antes = filtro.desde and hasta and hasta < filtro.desde
    empieza_despues = filtro.hasta and desde and desde > filtro.hasta
    return not (acaba_antes or empieza_despues)


def saber_antes(grafo, eid):
    """Personaje -> secretos que sabe al empezar la escena (en el orden de la historia)."""
    sabe = defaultdict(set)
    for personaje, secreto, _ in grafo.historia.sabidos:
        sabe[personaje].add(secreto)
    hasta = grafo.puesto[eid]
    for escena in grafo.historia.escenas.values():
        if grafo.puesto[escena.id] < hasta:
            for verbo, personaje, secreto, oyentes, _ in escena.saberes:
                for quien in oyentes + ([personaje] if verbo == "descubre" else []):
                    sabe[quien].add(secreto)
    for nombre in grafo.nucleo.uno if grafo.nucleo.pruebas else ():  # con otro nombre, sabe lo mismo
        for otro in grafo.nucleo.nombres(nombre)[1:]:
            sabe[nombre] |= sabe[otro]
    return sabe


def estado(grafo, eid):
    situacion, sabe = grafo.nucleo.situacion.get(eid, {}), saber_antes(grafo, eid)
    personajes = {}
    for personaje in grafo.nucleo.personas(grafo.historia.escenas[eid].presentes):
        tiene = {campo: situacion.get(personaje, {}).get(campo) for campo in ("muerto", "lleva", "sufre")}
        if not tiene["muerto"]:
            tiene["sabe"] = sorted(sabe.get(personaje, ()))
            tiene["cree"] = situacion.get(personaje, {}).get("cree")
        tiene = {campo: valor for campo, valor in tiene.items() if valor}
        if tiene:
            personajes[personaje] = tiene
    lector = grafo.nucleo.lector.get(eid) or {}
    return {"personajes": personajes, "lector": lector, "rasgos": grafo.nucleo.rasgos(eid)}

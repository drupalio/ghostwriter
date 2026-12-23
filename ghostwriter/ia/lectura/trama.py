"""Hilos, objetos, heridas, muertes y rasgos de un libro entero."""

from __future__ import annotations

from ghostwriter.ia.lectura import buscar_hilos, buscar_objetos, cuerpos, rasgos
from ghostwriter.lenguaje.sintaxis import entrecomillar


def buscar_trama(escenas, personajes, lugares, modelo, avance=lambda paso, total: None):
    """(fichas, {escena: [hechos]}, descartes)."""
    total = 3 * len(escenas) + 1
    hilos, descartes = buscar_hilos.buscar_hilos(escenas, modelo, lambda n: avance(n + 1, total))
    avance(2 * len(escenas) + 1, total)
    objetos = buscar_objetos.buscar_objetos(escenas, personajes, lugares, modelo)
    fichas, hechos = [], {escena: [] for escena, _ in escenas}
    usados = set()
    for pregunta, abre, cita_que_abre, cierra, cita_que_cierra in hilos:
        nombre = buscar_hilos.apodo(pregunta, personajes, usados)
        usados.add(nombre)
        fichas.append(f'hilo {entrecomillar(nombre)} "{pregunta}"')
        hechos[abre].append(f'abre {entrecomillar(nombre)} | "{cita_que_abre}"')
        if cierra:
            hechos[cierra].append(f'cierra {entrecomillar(nombre)} | "{cita_que_cierra}"')
    fichas += [f"objeto {entrecomillar(objeto)}" for objeto in objetos]
    for n, (escena, prosa) in enumerate(escenas, 2 * len(escenas) + 1):
        avance(n, total)
        del_cuerpo, fuera = cuerpos.buscar_cuerpos(prosa, personajes, modelo)
        descartes += fuera
        hechos[escena] += del_cuerpo + rasgos.buscar_rasgos(prosa, personajes, modelo)
        suyos = [objeto for objeto, donde in objetos.items() if escena in donde]
        if suyos:
            hechos[escena] += buscar_objetos.buscar_manos(prosa, suyos, personajes, modelo)
    return fichas, hechos, descartes

"""Cuándo pasa cada escena."""

from __future__ import annotations

import calendar
from datetime import date

import z3

from ghostwriter.lenguaje.fechas import DIA, SEMANA
from ghostwriter.nucleo.modelo import Regla

PISTA = "cambia la fecha · cambia el orden · intencional tiempo"


def ventanas(nucleo):
    """{escena: [primer, último inicio posible]}, según lo ya aceptado."""
    aceptadas, escenas = nucleo.motor.lineas_aceptadas(), nucleo.historia.escenas
    posible = {ident: [DIA, (date.max.toordinal() + 1) * DIA] for ident in escenas}
    for escena in escenas.values():
        if escena.cuando and escena.cuando[2].linea in aceptadas:
            posible[escena.id] = list(escena.cuando[:2])
    for _ in posible:  # cada escena acota a sus vecinas; se repite hasta que nada cambia
        antes = {ident: tuple(ventana) for ident, ventana in posible.items()}
        for escena in escenas.values():
            for otra, minimo, maximo, hecho in escena.tras:
                if hecho.linea in aceptadas:
                    _acotar_tras(posible[otra], posible[escena.id], escenas[otra].dura, minimo, maximo)
            for otra, hecho in escena.durante:
                if hecho.linea in aceptadas:
                    _acotar_durante(posible[otra], posible[escena.id], escenas[otra].dura)
        if all(tuple(ventana) == antes[ident] for ident, ventana in posible.items()):
            break
    return posible


def _acotar_tras(previa, escena, dura, minimo, maximo):
    escena[0] = max(escena[0], previa[0] + dura + minimo)
    previa[1] = min(previa[1], escena[1] - dura - minimo)
    if maximo is not None:
        escena[1] = min(escena[1], previa[1] + dura + maximo)
        previa[0] = max(previa[0], escena[0] - dura - maximo)


def _acotar_durante(otra, escena, dura):
    """Empieza entre el principio y el final de la otra."""
    escena[0], escena[1] = max(escena[0], otra[0]), min(escena[1], otra[1] + dura)
    otra[0], otra[1] = max(otra[0], escena[0] - dura), min(otra[1], escena[1])


def cronologia(nucleo):
    """Escenas en orden cronológico; donde no se sabe, en el orden del libro."""
    quedan = list(nucleo.historia.escenas)
    aceptadas = nucleo.motor.lineas_aceptadas()
    ventana = nucleo.ventanas
    antes = {b: {a for a in quedan if a != b and ventana[a][1] < ventana[b][0]} for b in quedan}
    for escena in nucleo.historia.escenas.values():
        antes[escena.id] |= {otra for otra, _, _, hecho in escena.tras if hecho.linea in aceptadas}
    orden, puestas = [], set()
    while quedan:
        siguiente = next((ident for ident in quedan if antes[ident] <= puestas), quedan[0])
        orden.append(siguiente)
        puestas.add(siguiente)
        quedan.remove(siguiente)
    return orden


def anios(nucleo):
    """En qué años buscar las fechas sin año. Si la historia no dice ninguno, basta un siglo
    cualquiera: en cien años salen todas las combinaciones de día y día de la semana."""
    escenas, personajes = nucleo.historia.escenas.values(), nucleo.historia.personajes.values()
    dichos = [date.fromordinal(minuto // DIA).year for escena in escenas for minuto in (escena.cuando or ())[:2]]
    dichos += [dia.year for nace in personajes if nace for dia in nace[:2]]
    dichos = [anio for anio in dichos if 1 < anio < 9999]  # «antes de» y «después de» no dicen un año
    edades = [edad for escena in escenas for _, edad, _ in escena.edades]
    esperas = sum(minimo for escena in escenas for _, minimo, _, _ in escena.tras) // (365 * DIA)
    margen = 50 + esperas + max(edades, default=0)
    return range(max(1, min(dichos, default=1900) - margen), min(9998, max(dichos, default=1900) + margen) + 1)


def reglas(nucleo, escena):
    """Lo que el escritor dice de cuándo empieza la escena."""
    empieza = nucleo.inicio[escena.id]
    if escena.cuando:
        desde, hasta, hecho = escena.cuando
        motivo = f"La fecha de la escena {escena.id} no encaja con el orden de la historia"
        yield _regla(escena, z3.And(empieza >= desde, empieza <= hasta), hecho, motivo)
    if escena.sin_anio:
        yield _sin_anio(nucleo, escena, empieza)
    if escena.dia:
        yield _dia_de_la_semana(escena, empieza)
    for otra, minimo, maximo, hecho in escena.tras:
        acaba = nucleo.inicio[otra] + nucleo.historia.escenas[otra].dura
        condiciones = [empieza >= acaba + minimo]
        if maximo != 0:  # «tras» es después, no a la vez
            condiciones.append(empieza > nucleo.inicio[otra])
        if maximo is not None:
            condiciones.append(empieza <= acaba + maximo)
        motivo = f"La escena {escena.id} no puede ir donde dice respecto a la {otra}"
        yield _regla(escena, z3.And(*condiciones), hecho, motivo)
    for otra, hecho in escena.durante:
        inicio = nucleo.inicio[otra]
        mientras = z3.And(empieza >= inicio, empieza <= inicio + nucleo.historia.escenas[otra].dura)
        yield _regla(escena, mientras, hecho, f"La escena {escena.id} no puede pasar durante la {otra}")


def _regla(escena, condicion, hecho, motivo, pista=PISTA):
    return Regla("tiempo", condicion, [hecho], motivo, (escena.id,), pista)


def _sin_anio(nucleo, escena, empieza):
    """«cuando 24-12»: ese día, de alguno de los años posibles."""
    alguno = z3.Or([z3.And(empieza >= desde, empieza <= hasta) for desde, hasta in ventanas_sin_anio(nucleo, escena)])
    return _regla(
        escena, alguno, escena.sin_anio[-1], f"El día de la escena {escena.id} no encaja con el orden de la historia"
    )


def ventanas_sin_anio(nucleo, escena):
    """[(primer minuto, último)] de ese día en cada año posible."""
    mes, dia, desde, hasta, _ = escena.sin_anio
    anios = [anio for anio in nucleo.anios if (mes, dia) != (2, 29) or calendar.isleap(anio)]
    dias = [date(anio, mes, dia).toordinal() * DIA for anio in anios]
    return [(ese + desde, ese + hasta) for ese in dias]


def _dia_de_la_semana(escena, empieza):
    numero, hecho = escena.dia
    semana = z3.Int(f"semana_{escena.id}")
    desde = (semana * 7 + 1 + numero) * DIA  # el 1 de enero del año 1 fue lunes
    motivo = f"La escena {escena.id} no puede caer en {SEMANA[numero]}"
    pista = "cambia el día de la semana o la fecha · intencional tiempo"
    return _regla(escena, z3.And(empieza >= desde, empieza < desde + DIA), hecho, motivo, pista)

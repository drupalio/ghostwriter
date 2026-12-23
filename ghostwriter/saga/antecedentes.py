"""Qué se sabe y cómo están las cosas al empezar una escena o un libro."""

from __future__ import annotations


def sabe_al_empezar(nucleo, eid):
    """{(personaje, secreto)} al empezar una escena, en el orden de la historia."""
    historia, orden = nucleo.historia, nucleo.cronologia
    puesto = {escena: i for i, escena in enumerate(orden)}
    sabe = {(personaje, secreto) for personaje, secreto, _ in historia.sabidos}
    for escena in [*historia.escenas.values(), *historia.trasfondos.values()]:
        if puesto.get(escena.id, len(orden)) < puesto[eid]:
            for verbo, personaje, secreto, oyentes, _ in escena.saberes:
                sabe |= {(quien, secreto) for quien in oyentes + ([personaje] if verbo == "descubre" else [])}
    if nucleo.pruebas:  # con otro nombre, sabe lo mismo
        sabe |= {(nombre, secreto) for personaje, secreto in sabe for nombre in nucleo.nombres(personaje)}
    return sabe


def comienzos(unida, nucleo, numero):
    """Dónde empieza un libro en la historia: su primera escena y, si cuenta antes algo en un trasfondo, ese también. Lo
    que el libro da por sabido puede referirse a cualquiera de los dos. Lista vacía si no tiene escenas."""
    suyas = [escena for escena in nucleo.cronologia if unida.libro_de(escena) == numero]
    primera = next((escena for escena in suyas if escena in nucleo.libro.escenas), None)
    return [] if primera is None else [primera] + ([suyas[0]] if suyas[0] != primera else [])


def ultimo(lista, es, unida, numero):
    """El último valor dicho antes de empezar el libro `numero`: en la teoría o en una escena de un libro anterior."""
    valor = None
    for x in lista:
        escena = x[-1].escena
        libro = unida.libro_de(escena)
        if es(x) and (escena is None or libro is not None and libro < numero):
            valor = x
    return valor

"""Por los ojos de quién se cuenta cada escena, y de qué trata el libro."""

from __future__ import annotations


def seguir(nucleo):
    for escena in nucleo.libro.escenas.values():
        narrador = de_escena(nucleo.libro, escena)
        if narrador and "narrador" not in escena.intencional:
            _comprobar(nucleo, escena, *narrador)
    _comprobar_temas(nucleo)


def de_escena(historia, escena):
    """(quién la cuenta, el hecho que lo dice), o None si no está dicho."""
    return escena.narra or historia.narra


def _comprobar(nucleo, escena, narrador, hecho):
    """Quien narra solo puede contar lo que vive: es una regla que se puede romper, si se dice que es adrede."""
    if escena.presentes and not any(nucleo.es(narrador, otro) for otro in escena.presentes):
        nucleo.preguntar(
            f"{narrador} cuenta la escena {escena.id} y no está en ella; si es adrede, «intencional narrador»",
            hecho if hecho.escena else escena.hecho,
        )
    for verbo, personaje, _, suyo in escena.a_solas:
        if not nucleo.es(narrador, personaje):
            como = "habla para sí" if verbo == "soliloquio" else "dice un aparte"
            nucleo.preguntar(
                f"{personaje} {como} en la escena {escena.id}, que cuenta {narrador}: no podría saberlo; si es adrede, "
                "«intencional narrador»",
                suyo,
            )


def _comprobar_temas(nucleo):
    tratados = {tema for escena in nucleo.libro.escenas.values() for tema, _ in escena.temas}
    for tema, que in nucleo.libro.temas.items():
        if tema not in tratados and nucleo.libro.escenas:
            nucleo.deber(f"El tema «{tema}» ({que}) no aparece en ninguna escena", nucleo.libro.fichas["tema", tema])

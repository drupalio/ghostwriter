"""Si el texto ya cuenta lo que el plan pide."""

from __future__ import annotations


def por_escribir(historia):
    """[(escena, lo que pide, hecho)]: el plan que el texto aún no cuenta."""
    return [
        (escena.id, " ".join(piezas), hecho)
        for escena in historia.escenas.values()
        for piezas, hecho in escena.debe
        if not cumplido(piezas, escena.lineas)
    ]


def cumplido(debe, lineas):
    """Si lo que afirma la escena cubre lo que pide el plan. Basta con empezar igual: «coge Clara llave» queda
    cubierto por «coge Clara llave porque "…"». Los presentes se suman: «presentes Clara» lo cubre cualquier línea
    que la ponga en escena."""
    if debe[0] == "mismo":  # da igual a quién se nombre primero
        return any(v == "mismo" and set(a) == set(debe[1:]) for v, a, _ in lineas)
    if debe[0] == "presentes":
        hay = {p for v, a, _ in lineas if v == "presentes" for p in a}
        return set(debe[1:]) <= hay
    return any(((v,) + a)[: len(debe)] == debe for v, a, _ in lineas)

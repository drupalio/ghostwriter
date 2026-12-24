"""Si el texto ya cuenta lo que el plan pide."""

from __future__ import annotations

from ghostwriter.lenguaje import frases


def por_escribir(historia):
    """[(escena, lo que pide, hecho)]: el plan que el texto aún no cuenta."""
    return [
        (escena.id, " ".join(piezas), hecho)
        for escena in historia.escenas.values()
        for piezas, hecho in escena.debe
        if not cumplido(piezas, escena.lineas, historia.ideas)
    ]


def decir(escena, pide, historia):
    """Lo que falta por contar en una escena, para el autor."""
    if historia.genero.argumenta:
        frase = frases.de_linea(pide, historia)
        return f"Falta en la escena {escena}: {frase[:1].lower()}{frase[1:]}"
    return f"La escena {escena} tiene que contar: {pide}"


def cumplido(debe, lineas, ideas):
    """Si lo que afirma la escena cubre lo que pide el plan. Basta con empezar igual: «coge Clara llave» queda
    cubierto por «coge Clara llave porque "…"». Los presentes y las citas se suman: «presentes Clara» lo cubre
    cualquier línea que la ponga en escena. Una idea queda sostenida, sin decirlo, al citar alguna de sus notas."""
    if debe[0] == "mismo":  # da igual a quién se nombre primero
        return any(v == "mismo" and set(a) == set(debe[1:]) for v, a, _ in lineas)
    if debe[0] in ("presentes", "cita"):
        hay = {nombre for v, a, _ in lineas if v == debe[0] for nombre in a}
        return set(debe[1:]) <= hay
    if debe[0] == "sostiene" and any(v == "cita" and set(a) & set(ideas[debe[1]].notas) for v, a, _ in lineas):
        return True
    return any(((v,) + a)[: len(debe)] == debe for v, a, _ in lineas)

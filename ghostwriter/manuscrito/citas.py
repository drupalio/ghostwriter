"""Las frases del texto que respaldan cada hecho."""

from __future__ import annotations

import re

from ghostwriter.lenguaje.modelo import ErrorGhost


def citas_perdidas(historia, carpeta):
    """Citas que no aparecen literalmente en el manuscrito."""
    if not historia.manuscrito:
        return []
    ruta = carpeta / historia.manuscrito[0]
    try:
        texto = ruta.read_text(encoding="utf-8")
        texto = re.sub(r"\[\[.*?\]\]", "", re.sub(r"(?m)^[ \t]*::.*$", "", texto))  # sin anotaciones
        limpio = " ".join(texto.split())
    except OSError:
        raise ErrorGhost(f"línea {historia.manuscrito[1].linea}: no puedo leer {historia.manuscrito[0]}") from None
    hechos = [
        x[-1]
        for x in historia.pendientes
        + historia.sabidos
        + historia.relaciones
        + historia.psique
        + historia.giros
        + historia.emociones
        + historia.vinculos
        + historia.sucesos
        + historia.datos
        + historia.identidades
    ] + list(historia.fichas.values())
    hechos += [x[2] for x in historia.personajes.values() if x]
    for escena in historia.escenas.values():
        hechos += [escena.hecho] + [x[-1] for x in (escena.cuando, escena.sin_anio, escena.dia, escena.lugar) if x]
        hechos += [
            x[-1] for x in escena.tras + escena.durante + escena.edades + escena.saberes + escena.versiones
        ] + list(escena.quienes.values())
    return [f for f in hechos if f.cita and " ".join(f.cita.split()) not in limpio]

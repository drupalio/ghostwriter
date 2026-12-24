"""Las notas al pie en Markdown: la llamada [^1] en el texto y, abajo, «[^1]: lo que dice»."""

from __future__ import annotations

import re

LLAMADA = re.compile(r"\[\^(\d+)\]")
NOTA = re.compile(r"(?m)^\[\^(\d+)\]:[ \t]*(.*)$\n?")


def separar(texto):
    """(el texto con sus llamadas, {número: lo que dice la nota})."""
    return NOTA.sub("", texto), {m[1]: m[2].strip() for m in NOTA.finditer(texto)}


def montar(notas):
    """Las notas [lo que dice cada una], para el final del texto."""
    return "\n".join(f"[^{n}]: {dice}" for n, dice in enumerate(notas, 1))

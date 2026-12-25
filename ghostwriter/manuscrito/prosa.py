"""La prosa que lee el lector: sin anotaciones, partida en narración, diálogo y frases."""

from __future__ import annotations

import re

from ghostwriter.manuscrito import anotaciones, partes

PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")


def prosa(texto):
    """Lo que lee el lector, sin títulos ni separadores."""
    t = anotaciones.limpiar(texto)
    t = re.sub(r"^\s*(#.*|\*\s*\*\s*\*|\*\*[^*\s]+\.\*\*)\s*$", "", t, flags=re.M)
    return re.sub(r"\*\*[^*\s]+\.\*\*\s*", "", t)


def sin_listas(texto):
    """Lo que va de corrido: en unos ingredientes o en unos pasos se repiten las cosas, y no es un descuido."""
    return "\n".join(linea for linea in texto.split("\n") if not partes.LISTA.match(linea))


def narracion(texto):
    """El texto con lo que dicen los personajes en blanco (mismo largo, para que las posiciones sigan valiendo): las
    réplicas tras la raya y lo que va entre comillas. Quedan los incisos del narrador («—dijo Marcos—»)."""
    partes = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("—"):
            trozos = linea.split("—")
            linea = "—".join(" " * len(x) if k % 2 else x for k, x in enumerate(trozos))
        partes.append(re.sub(r"«[^»]*»|“[^”]*”", lambda m: " " * len(m[0]), linea))
    return "\n".join(partes)


def frases(texto):
    """Frases, partiendo por . ? ! … aunque vayan dentro de un diálogo."""
    trozos = re.split(r"(?<=[.?!…])\s+(?=[—«“A-ZÁÉÍÓÚÑ¿¡])", " ".join(texto.split()))
    return [f for f in trozos if PALABRA.search(f)]

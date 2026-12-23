"""Cantidades y fechas, dichas en palabras."""

from __future__ import annotations

from datetime import date

from ghostwriter.lenguaje.fechas import DIA


def cuantos(n, uno, varios=None):
    """«1 escena», «3 escenas»."""
    return f"{n} {uno if n == 1 else (varios or uno + ('es' if uno[-1] in 'rnld' else 's'))}"


def dia(minuto):
    return date.fromordinal(minuto // DIA)

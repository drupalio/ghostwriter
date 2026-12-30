"""Lo que vale para todas las pruebas."""

from __future__ import annotations

import pytest

from ghostwriter.ia.ollama import RED, URL, _primera_letra


@pytest.fixture(autouse=True)
def sin_la_ia_de_este_equipo(monkeypatch):
    """Ninguna prueba habla con Ollama, aunque esté abierto: tienen que salir igual en cualquier equipo."""
    abrir, suyo = RED.open, URL.rsplit("/api/", 1)[0]

    def solo_de_mentira(peticion, *resto, **mas):
        if getattr(peticion, "full_url", peticion).startswith(suyo):
            raise OSError("en las pruebas no hay IA")
        return abrir(peticion, *resto, **mas)

    monkeypatch.setattr(RED, "open", solo_de_mentira)
    _primera_letra.cache_clear()  # lo que contestó una IA de mentira no vale para la prueba siguiente

"""Qué función hace cada vista. Todas reciben el grafo, de qué se quiere ver y el filtro, y devuelven un dict."""

from __future__ import annotations

from ghostwriter.grafo.vistas import capa, capitulo, escena, ficha, historia, impacto, libro, relacion

VER = {
    "historia": historia.ver,
    "capa": capa.ver,
    "libro": libro.ver,
    "capitulo": capitulo.ver,
    "escena": escena.ver,
    "ficha": ficha.ver,
    "relacion": relacion.ver,
    "impacto": impacto.impacto,
}

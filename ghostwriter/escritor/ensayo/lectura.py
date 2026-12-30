"""Leer los documentos del autor antes de planear: las frases que se van a poder citar."""

from __future__ import annotations

from ghostwriter.escritor.ensayo import testigos
from ghostwriter.escritor.ensayo.textos import SUBRAYA
from ghostwriter.escritor.subrayado import subrayar, trozos_de
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import ErrorGhost

NOTAS = 36  # en total: más no caben en la cabeza de un modelo pequeño


def reunir(idea, modelo, decir):
    """Lo que se puede citar: {"de": de dónde sale, "notas": [{"fuente", "texto", "quien"}]}, primero las que copió el autor.
    Si ya se había leído lo mismo para lo mismo, no se vuelve a leer."""
    historia = lectura.leer(idea.ghost)
    if not historia.fuentes:
        raise ErrorGhost("añade antes tus documentos en «Fuentes»: la IA solo escribe con lo que hay en ellos")
    propias = [{"fuente": nota.fuente, "texto": nota.texto, "quien": nota.quien} for nota in historia.notas.values()]
    de = [idea.texto, sorted(fuente.archivo for fuente in historia.fuentes.values()), [n["texto"] for n in propias]]
    if idea.material and idea.material["de"] == de:
        return idea.material
    elegidas = subrayar(idea.texto, trozos_de(historia, idea.carpeta), modelo, decir, SUBRAYA, NOTAS)
    ya = {nota["texto"] for nota in propias}
    nuevas = [nota for nota in elegidas if nota["texto"] not in ya][: max(0, NOTAS - len(propias))]
    if not propias and not nuevas:
        raise ErrorGhost("en tus documentos no he encontrado nada sobre ese tema: cambia el encargo o añade otros")
    decir(f"Tengo {len(propias) + len(nuevas)} notas de tus documentos.")
    return {"de": de, "notas": propias + testigos.poner(nuevas, historia, idea.carpeta, modelo)}

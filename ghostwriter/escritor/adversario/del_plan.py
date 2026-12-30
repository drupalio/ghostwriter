"""Las objeciones a un plan, antes de escribirlo: todavía es barato cambiar de idea."""

from __future__ import annotations

from ghostwriter.escritor.adversario import Adversario, busqueda
from ghostwriter.lenguaje.argumentos import TESIS

CONTESTAR = 3  # las que salen ya marcadas para contestarlas; las demás, las marca el autor si quiere
PESA_MUCHO = 0.7  # y solo si hacen tanto daño como esto


def discutir(historia, idea, modelo, decir):
    """(las objeciones, tal como van en el plan; el material, con lo que se ha leído para hacerlas)."""
    material = idea.material
    if material.get("contra") != historia.tesis:  # si no, ya se buscó para esta tesis
        decir("Busco en tus documentos lo que no te da la razón…")
        halladas = busqueda.en_contra(historia, idea.carpeta, material["notas"], modelo, decir)
        material = {**material, "contra": historia.tesis, "notas": [*material["notas"], *halladas]}
    decir("El tribunal intenta echar abajo el plan…")
    objeciones = Adversario(modelo, material["notas"], decir).contra_un_plan(historia)
    cuantas = len(objeciones)
    decir(
        f"Tiene {cuantas} objeci{'ones' if cuantas != 1 else 'ón'}." if cuantas else "No le encuentra puntos débiles."
    )
    return [_en_el_plan(una, n, historia) for n, una in enumerate(objeciones)], material


def _en_el_plan(una, puesto, historia):
    contra = una.contra
    return {
        "objecion": una.texto,
        "contra": "" if contra.contra == TESIS else contra.texto,  # en blanco, lo que defiende el texto
        "por_donde": una.por_donde,
        "notas": list(una.pruebas),
        "seccion": list(historia.escenas).index(contra.escena) + 1
        if contra.escena
        else None,  # None: la que más se le parezca
        "contestar": puesto < CONTESTAR and una.peso >= PESA_MUCHO,
    }

"""Etapa 5. Pregunta a Lean y compara lo que dice con lo que ya había visto el núcleo."""

from __future__ import annotations

from ghostwriter.evaluador.caso import BLOQUEA, DEMOSTRABLE, ESCENA, LEVE, hallazgo, prueba, sin_marca

CATEGORIA = {
    "chronology": "chronology",
    "age": "chronology",
    "kinship": "chronology",
    "location": "continuity",
    "possession": "continuity",
    "body": "continuity",
    "knowledge": "knowledge",
    "events": "gap",
    "perspective": "gap",
    "rewrite": "continuity",
}
DEMOSTRADO = "Lean lo ha demostrado: con esas líneas no hay ninguna cronología posible"
SIN_DEMOSTRAR = "Lean también lo ve, aunque no lo ha podido demostrar para todas las cronologías"


def comprobar(caso, antes):
    lineas = antes["decomposition"]["lines"]
    despues, nueva = caso.con(lineas) if caso.es_nuevo else (caso.nucleo, None)
    previo = caso.nucleo if caso.es_nuevo else None
    with caso.turno:
        dictamen = caso.motores.formal(despues, caso.archivo, previo)
    if dictamen["status"] == "unchecked":
        return {"dictamen": dictamen, "findings": antes["cross_check"]["findings"], "disagreements": []}
    faltas = [falta for falta in dictamen["violations"] if falta.get("introduced", True)]
    if caso.clase == ESCENA:
        faltas = [falta for falta in faltas if caso.escena in falta["scenes"]]
    if nueva:
        for falta in faltas:
            for fuente in falta["sources"]:
                fuente["line"] = nueva.original(fuente["line"])
    hallazgos, discrepan = _cruzar(antes["cross_check"]["findings"], faltas)
    return {"dictamen": dictamen, "findings": hallazgos, "disagreements": discrepan}


def _cruzar(hallazgos, faltas):
    """Lo que ven los dos se queda en uno, con las dos pruebas. Lo que ve solo uno de ellos se dice."""
    salen, discrepan = [{**uno, "evidence": list(uno["evidence"])} for uno in hallazgos], []
    vistos = set()
    for falta in faltas:
        duro = falta["kind"] == "hard"
        hechos = {(fuente["scene"], sin_marca(fuente["text"])) for fuente in falta["sources"]}
        suyo = _el_mismo(salen, hechos, duro)
        if suyo:
            vistos.add(suyo["id"])
            demuestra = prueba("proof", DEMOSTRADO if falta["certified"] else SIN_DEMOSTRAR)
            if duro and demuestra not in suyo["evidence"]:
                suyo["evidence"].append(demuestra)
        elif duro or not any(_ya_dicho(falta, hechos, uno) for uno in salen):
            de_nadie = not any(uno["severity"] == BLOQUEA and hechos & _hechos(uno) for uno in salen)
            salen.append(_de_lean(falta))
            if duro and de_nadie:
                discrepan.append(_solo("lean", "nucleus", falta["description"]))
    for uno in salen:
        if uno["source"] == "nucleus" and uno["severity"] == BLOQUEA and uno["id"] not in vistos:
            if "la ley «" not in uno["description"]:  # tus leyes las comprueba solo el núcleo
                discrepan.append(_solo("nucleus", "lean", uno["description"]))
    return salen, discrepan


def _ya_dicho(falta, hechos, uno):
    """El núcleo ya da ese aviso: con los mismos hechos, o con las mismas palabras y algún consejo más."""
    return hechos <= _hechos(uno) or uno["description"].startswith(falta["description"])


def _hechos(uno):
    """Los hechos en los que se apoya. Con el texto y no con la línea: los de la propuesta aún no tienen."""
    return {(prueba["scene"], prueba["text"]) for prueba in uno["evidence"] if prueba["kind"] == "fact"}


def _el_mismo(hallazgos, hechos, duro):
    """El hallazgo del núcleo que habla de lo mismo: el que más hechos comparte."""
    posibles = [
        uno
        for uno in hallazgos
        if uno["source"] == "nucleus"
        and (uno["severity"] == BLOQUEA) == duro
        and len(_hechos(uno) & hechos) >= 1 + duro
    ]
    return max(posibles, key=lambda uno: len(_hechos(uno) & hechos), default=None)


def _de_lean(falta):
    duro = falta["kind"] == "hard"
    return hallazgo(
        CATEGORIA.get(falta["rule"].partition(".")[0], "contradiction"),
        DEMOSTRABLE,
        BLOQUEA if duro else LEVE,
        "lean",
        falta["description"],
        certainty=falta["certainty"],
        evidence=[prueba("fact", sin_marca(f["text"]), f["scene"], f["line"]) for f in falta["sources"]]
        + ([prueba("proof", DEMOSTRADO)] if duro and falta["certified"] else []),
        scenes=falta["scenes"],
    )


def _solo(uno, otro, que):
    nombres = {"lean": "Lean", "nucleus": "el núcleo"}
    return {
        "between": [uno, otro],
        "description": f"Lo ve {nombres[uno]} y no {nombres[otro]}: {que}",
        "resolution": "Se da por bueno el aviso: ante la duda, una contradicción no se esconde.",
    }

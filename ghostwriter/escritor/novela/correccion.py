"""Corregir solo las escenas de un plan que no cuadran. Rehacer uno de veinte por un cuaderno mal puesto son seis minutos."""

from __future__ import annotations

import copy
import json
import re

from ghostwriter.escritor.novela.nombres import escenas_de
from ghostwriter.escritor.novela.textos import ESCENA

DE_UNA_VEZ = 4  # escenas que se corrigen: si fallan más, el plan está mal pensado
UNA_ESCENA = 900  # tokens que puede ocupar
CORRIGE = """Corriges una escena del plan de un libro: un comprobador ha encontrado en ella algo que no puede ser. Cambia solo lo necesario
para que cuadre, y que siga pasando lo que tiene que pasar. Usa los nombres y las claves del plan, sin inventar otros.
Devuelve la escena entera, corregida, en JSON."""
_CUAL = re.compile(r"\bescenas? (\d+(?:, \d+)*)")


def corregir(plan, problemas, modelo):
    """Otro plan con esas escenas cambiadas, o None si lo que falla no es de unas pocas."""
    escenas = escenas_de(plan)
    donde = {}
    for problema in problemas:
        suyas = {int(n) for dichas in _CUAL.findall(problema) for n in dichas.split(", ")}
        if not suyas or max(suyas) > len(escenas):
            return None
        donde.setdefault(max(suyas), []).append(problema)  # si choca con otra anterior, se cambia la de después
    if not donde or len(donde) > DE_UNA_VEZ:
        return None
    plan = copy.deepcopy(plan)
    for n, suyos in sorted(donde.items()):
        _corregir_una(plan, n, suyos, modelo)
    return plan


def _corregir_una(plan, n, problemas, modelo):
    escenas = escenas_de(plan)
    escena = escenas[n - 1]
    fichas = {clave: plan.get(clave) for clave in ("personajes", "lugares", "secretos", "preguntas", "objetos")}
    pide = (
        f"LAS FICHAS DEL PLAN:\n{_json(fichas)}\n\nLO QUE PASA ANTES:\n{_contadas(escenas[: n - 1], 1)}\n\n"
        f"LO QUE PASA DESPUÉS:\n{_contadas(escenas[n:], n + 1)}\n\n"
        f"LA ESCENA {n}, QUE ES LA QUE CORRIGES:\n{_json(escena)}\n\n"
        "LO QUE NO PUEDE SER:\n" + "\n".join(f"- {problema}" for problema in problemas)
    )
    nueva = modelo.datos(
        [{"role": "system", "content": CORRIGE}, {"role": "user", "content": pide}], ESCENA, UNA_ESCENA
    )
    if set(nueva) >= set(ESCENA["properties"]):
        escena.update(nueva)


def _contadas(escenas, desde):
    """Cada una en una línea, con lo que cambia en ella: quién se entera de qué y qué pasa con cada objeto."""
    lineas = []
    for n, escena in enumerate(escenas, desde):
        cambia = {
            clave: escena[clave]
            for clave in ("plantea", "responde", "revelaciones", "descubrimientos", "objetos", "muertes")
            if escena.get(clave)
        }
        lineas.append(f"{n}. {escena.get('lugar')}: {escena.get('que_pasa')}" + (f" {_json(cambia)}" if cambia else ""))
    return "\n".join(lineas) or "- Nada."


def _json(datos):
    return json.dumps(datos, ensure_ascii=False)

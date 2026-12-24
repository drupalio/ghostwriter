"""Comprueba un JSON contra su esquema. Entiende la parte de JSON Schema que usan los contratos, sin dependencias."""

from __future__ import annotations

import re

TIPOS = {
    "object": lambda x: isinstance(x, dict),
    "array": lambda x: isinstance(x, list),
    "string": lambda x: isinstance(x, str),
    "integer": lambda x: isinstance(x, int) and not isinstance(x, bool),
    "number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
    "boolean": lambda x: isinstance(x, bool),
    "null": lambda x: x is None,
}


def errores(dato, esquema, raiz=None, sitio="$"):
    """[«$.candidates[0].probability: es mayor que 1», …]; vacía si cumple."""
    raiz = raiz or esquema
    if "$ref" in esquema:
        return errores(dato, _definicion(raiz, esquema["$ref"]), raiz, sitio)
    tipos = esquema.get("type")
    if tipos and not any(TIPOS[tipo](dato) for tipo in ([tipos] if isinstance(tipos, str) else tipos)):
        return [f"{sitio}: se esperaba {tipos}"]
    fallos = [f"{sitio}: {motivo}" for motivo in _de_un_valor(dato, esquema)]
    if isinstance(dato, dict):
        fallos += _de_un_objeto(dato, esquema, raiz, sitio)
    if isinstance(dato, list) and "items" in esquema:
        for i, uno in enumerate(dato):
            fallos += errores(uno, esquema["items"], raiz, f"{sitio}[{i}]")
    return fallos


def _definicion(raiz, referencia):
    """«#/$defs/nodo»"""
    for parte in referencia.removeprefix("#/").split("/"):
        raiz = raiz[parte]
    return raiz


def _de_un_valor(dato, esquema):
    if "const" in esquema and dato != esquema["const"]:
        yield f"tiene que ser {esquema['const']!r}"
    if "enum" in esquema and dato not in esquema["enum"]:
        yield f"{dato!r} no es uno de {esquema['enum']}"
    if isinstance(dato, str) and "pattern" in esquema and not re.search(esquema["pattern"], dato):
        yield f"{dato!r} no tiene la forma {esquema['pattern']}"
    if TIPOS["number"](dato):
        if dato < esquema.get("minimum", dato):
            yield f"es menor que {esquema['minimum']}"
        if dato > esquema.get("maximum", dato):
            yield f"es mayor que {esquema['maximum']}"


def _de_un_objeto(dato, esquema, raiz, sitio):
    propiedades, demas = esquema.get("properties", {}), esquema.get("additionalProperties", True)
    fallos = [f"{sitio}: falta «{campo}»" for campo in esquema.get("required", ()) if campo not in dato]
    for campo, valor in dato.items():
        if campo in propiedades:
            fallos += errores(valor, propiedades[campo], raiz, f"{sitio}.{campo}")
        elif demas is False:
            fallos.append(f"{sitio}: sobra «{campo}»")
        elif isinstance(demas, dict):
            fallos += errores(valor, demas, raiz, f"{sitio}.{campo}")
    return fallos

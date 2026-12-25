"""Lo que un contrato lleva además de sus cláusulas: quiénes firman, el número de cada una y el sitio para las firmas.

Lo pone el programa con las líneas «firmante» del .ghost, así que siempre es lo mismo que dicen ellas.
"""

from __future__ import annotations

from ghostwriter.lenguaje.sintaxis import llano

ORDINALES = (
    "primera segunda tercera cuarta quinta sexta séptima octava novena décima undécima duodécima decimotercera decimocuarta "
    "decimoquinta decimosexta decimoséptima decimoctava decimonovena vigésima"
).split()
RAYA = "_" * 24
AL_FIRMAR = "Y en prueba de que están de acuerdo, lo firman en ________________, el ____ de ________________ de ______."


def con_articulo(papel):
    """«el Arrendador», «la Parte vendedora». El género del papel, no el de quien lo tiene."""
    primera = llano(papel).split()[0]
    return f"{'la' if primera.endswith('a') and not primera.endswith('ista') or primera == 'parte' else 'el'} {papel}"


def de_quien(papel):
    """«del Arrendador», «de la Parte vendedora»."""
    suyo = con_articulo(papel)
    return f"d{suyo}" if suyo.startswith("el ") else f"de {suyo}"


def con_su_numero(n, titulo):
    """El título de la cláusula que va en ese puesto, desde el 1."""
    return f"{ORDINALES[n - 1].capitalize() if n <= len(ORDINALES) else n}. {titulo}"


def quienes(historia):
    """[párrafo]: de una parte, uno; de otra, otro."""
    if not historia.firmantes:
        return []
    salida = ["## Quiénes firman"]
    for n, (papel, firmante) in enumerate(historia.firmantes.items(), 1):
        de = "De una parte" if n == 1 else "Y de otra" if n == len(historia.firmantes) else "De otra"
        salida.append(f"{de}, {firmante.quien}. En este contrato se le llama «{con_articulo(papel)}».")
    return [
        *salida,
        "Todos ellos acuerdan lo siguiente:"
        if len(historia.firmantes) > 2
        else "Las dos partes acuerdan lo siguiente:",
    ]


def al_final(historia):
    """[párrafo]: dónde y cuándo se firma, y una raya para cada uno."""
    if not historia.firmantes:
        return []
    return ["## Firmas", AL_FIRMAR, *(_su_raya(*uno) for uno in historia.firmantes.items())]


def _su_raya(papel, firmante):
    return f"{RAYA}  \n{firmante.quien.split(',')[0]}  \n{papel}"

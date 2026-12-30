"""La edad que tenía cada uno cuando pasó lo de antes. Sin decírselo, quien nació en 1965 ve huir a alguien en 1962."""

from __future__ import annotations

import re

UN_ANO = re.compile(r"\b(?:1\d|20)\d\d\b")


def anos_de(*textos):
    """Los años de los que se habla, sin repetir y en orden."""
    return sorted({int(ano) for texto in textos for ano in UN_ANO.findall(str(texto or ""))})


def que_edad(nace, anos):
    """«en 1962 tenía 27 años», o «en 1962 no había nacido y no pudo ver nada». Vacío si no se sabe cuándo nació."""
    if not nace:
        return ""
    return "; ".join(
        f"en {ano} tenía {ano - nace} años" if ano > nace else f"en {ano} no había nacido y no pudo ver nada"
        for ano in anos
        if ano != nace
    )

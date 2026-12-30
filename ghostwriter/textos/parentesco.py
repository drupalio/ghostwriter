"""Quién puede decir «mi tío»: solo quien lo tiene.

En una novela, Hilario era el tío de Amparo, y el proyeccionista decía «mi tío Hilario me dio la orden». El plan contaba «le confiesa que su
tío Hilario…», y el que escribe entendía que era el suyo.
"""

from __future__ import annotations

import re

# Lo que es uno de otro: cómo le llama el segundo al primero, y cómo le llama el primero al segundo
PADRES, HIJOS = r"padre|madre|papá|mamá", r"hij[oa]"
TIOS, SOBRINOS = r"tí[oa]", r"sobrin[oa]"
ABUELOS, NIETOS = r"abuel[oa]", r"niet[oa]"
CASADOS, HERMANOS = r"marido|mujer|espos[oa]", r"herman[oa]"
AL_REVES = {PADRES: HIJOS, TIOS: SOBRINOS, ABUELOS: NIETOS, CASADOS: CASADOS, HERMANOS: HERMANOS}
AL_REVES |= {de: a for a, de in AL_REVES.items()}
FAMILIA = "|".join(AL_REVES)
NO_CONTESTA = re.compile(r"\bno (?:respondió|contestó|dijo)\b")


def sin_duda(texto, nombres):
    """«Le confiesa que Hilario le dio la orden», y no «que su tío Hilario»: ahí no se sabe de quién es tío."""
    return re.sub(rf"\b[Ss]u (?:{FAMILIA}) (?=(?:{_o(nombres)})\b)", "", texto) if nombres else texto


def con_su_nombre(prosa, historia, habla_de):
    """La prosa, sin nadie que llame suyo al pariente de otro: ahí va su nombre. `habla_de(dicho, quién, párrafo)`: si con «mi tío», sin
    más, se refiere a él; puede que hable del suyo."""
    parientes = _parientes(historia)
    parrafos = prosa.split("\n")
    for n, parrafo in enumerate(parrafos):
        habla = _quien_habla(parrafos, n, historia.personajes) if parrafo.startswith("—") else None
        for clase, de_quien in parientes.items() if habla else ():
            if habla in de_quien or habla in {suyo for suyos in de_quien.values() for suyo in suyos}:
                continue
            parrafos[n] = _corregido(parrafos[n], clase, de_quien, habla_de)
    return "\n".join(parrafos)


def _parientes(historia):
    """{«tío o tía»: {Hilario: {Amparo}}}: quién puede llamarle así a quién."""
    salida = {}
    for uno, que, otro, _ in historia.relaciones:
        for clase, al_reves in AL_REVES.items():
            if re.match(rf"(?:{clase}) de\b", que):
                salida.setdefault(clase, {}).setdefault(uno, set()).add(otro)
                salida.setdefault(al_reves, {}).setdefault(otro, set()).add(uno)
    return salida


def _quien_habla(parrafos, n, personajes):
    """El que dice la acotación, «—murmuró Chucho—», o el que hace algo justo antes. None si no se sabe."""
    nombres = _o(personajes)
    if dicho := re.search(rf"(?<=.)—\s*(?:\w+ ){{1,2}}({nombres})\b", parrafos[n]):
        return dicho[1]
    antes = next((uno for uno in reversed(parrafos[:n]) if uno.strip()), "")
    hace = re.match(rf"({nombres})\b", antes)
    return hace[1] if hace and not NO_CONTESTA.search(antes) else None


def _corregido(parrafo, clase, de_quien, habla_de):
    parrafo = re.sub(rf"\b[Mm]i (?:{clase}) (?=(?:{_o(de_quien)})\b)", "", parrafo)
    suelto = re.search(rf"\b[Mm]i (?:{clase})\b(?! [A-ZÁÉÍÓÚÑ])", parrafo)
    if suelto and len(de_quien) == 1:
        quien = next(iter(de_quien))
        if habla_de(suelto[0], quien, parrafo):
            return re.sub(rf"\b[Mm]i (?:{clase})\b(?! [A-ZÁÉÍÓÚÑ])", quien, parrafo)
    return parrafo


def _o(nombres):
    return "|".join(map(re.escape, nombres))

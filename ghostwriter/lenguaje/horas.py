"""El momento del día: cómo se dice una hora, y si la luz que cuenta una frase es la de esa hora.

En un libro escrito por un modelo local, a las siete y media de la mañana alguien miraba una tela «a la luz del mediodía».
"""

from __future__ import annotations

import re

# (desde esa hora, cómo se dice)
MOMENTOS = (
    (21, "de noche"),
    (19, "al caer la tarde"),
    (15, "por la tarde"),
    (12, "a mediodía"),
    (9, "por la mañana"),
    (6, "a primera hora de la mañana"),
    (0, "de madrugada, aún de noche"),
)
LA_LUZ = (  # «la luz limpia de la mañana», «el peso del mediodía»
    r"\b(?:luz|sol|sombras?|claridad|resplandor|brillo|calor|bochorno|frío|fresco|aire|peso|silencio|calma|quietud)"
    r"(?: \w+){0,2}? (?:del|de la|de)"
)
# (cómo se cuenta, entre qué horas puede ser). Con holgura: en julio anochece a las diez, y en enero, a las seis
LUCES = [
    (re.compile(dicho, re.I), desde, hasta)
    for dicho, desde, hasta in (
        (rf"{LA_LUZ} (?:alba|amanecer|madrugada)\b", 3, 10),
        (rf"{LA_LUZ} mañana\b", 5, 13),
        (rf"{LA_LUZ} mediodía\b", 11, 16),
        (rf"{LA_LUZ} tarde\b", 12.5, 22),
        (rf"{LA_LUZ} (?:atardecer|ocaso|crepúsculo)\b|\bsol(?: \w+){{0,6}}? (?:declin|poner|pon[íi]a)\w*", 16, 23),
        (rf"{LA_LUZ} luna\b|\b(?:luna|estrellas) (?:brill|ilumin|alumbr)\w+", 17.5, 31),
    )
]
# «Recordó el sol de la tarde en que…», «hasta la luz del alba», «fría como la luz de la luna»
DE_OTRO_RATO = re.compile(
    r"\b(?:recor\w+|aquel\w*|hasta|antes|cuando era|años|ayer|noche anterior|soñ\w+|como (?:el|la|una?) (?:luz|sol|sombra))\b",
    re.I,
)


def en_horas(hora):
    """10.25, de «10:15»; None, si no es una hora."""
    escrita = re.fullmatch(r"(\d{1,2}):(\d\d)", str(hora or "").strip())
    return int(escrita[1]) + int(escrita[2]) / 60 if escrita else None


def momento(hora):
    """«a primera hora de la mañana», de «07:30»."""
    son = en_horas(hora)
    return "" if son is None else next(dicho for desde, dicho in MOMENTOS if son >= desde)


def otra_luz(frase, hora):
    """La luz que cuenta la frase, si a esa hora no puede ser: «la luz del mediodía», a las 07:30."""
    son = en_horas(hora)
    if son is None or DE_OTRO_RATO.search(frase):
        return ""
    for luz, desde, hasta in LUCES:
        dicha = luz.search(frase)
        if dicha and not (desde <= son <= hasta or desde <= son + 24 <= hasta):
            return dicha[0]
    return ""

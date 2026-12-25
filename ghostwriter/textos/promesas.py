"""Lo que promete un anuncio y el autor no ha dicho: que es gratis, que es el mejor, que quedan pocas plazas.

Son las palabras que un modelo pone solo, porque salen en todos los anuncios. Quien lo publica responde de ellas.
"""

from __future__ import annotations

import re

from ghostwriter.catalogo.reglas import SIN_PROMETER
from ghostwriter.lenguaje import sintaxis
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import Aviso, en_que_frase, sitio
from ghostwriter.textos.los_datos import NO_LO_HAS_DICHO

PROMESAS = [  # cada una, con sus maneras de decirla: si el autor ha dicho «sin coste», «gratis» vale
    re.compile(dicho, re.I)
    for dicho in (
        r"\b(?:gratis|gratuit\w+|sin (?:coste|costo|cargo))\b",
        r"\b(?:garant[ií]\w*|asegurad\w+|te aseguramos)\b",
        r"\b(?:descuentos?|rebajas?|rebajad\w+|promoci[oó]n|promociones|ofertas? (?!de (?:empleo|trabajo))\w+)\b",
        r"\b(?:el|la|los|las) mejor(?:es)?\b|\bn[uú]mero uno\b|\bl[ií]der(?:es)?\b|\binmejorables?\b",
        r"\b(?:[uú]ltim[oa]s (?:plazas|unidades|d[ií]as)|plazas limitadas|(?:solo|s[oó]lo) hasta|por tiempo limitado)\b",
        r"\b(?:sin (?:compromiso|riesgos?|permanencia)|devoluci[oó]n|te devolvemos)\b",
        r"\b(?:premiad\w+|certificad\w+|homologad\w+|oficial(?:es)?|recomendad\w+ por)\b",
        r"\b(?:100 ?%|cien por cien|al instante|en el acto|para siempre|de por vida)",
    )
]


def comprobar(historia, md):
    """[Aviso]"""
    if SIN_PROMETER.clave not in historia.genero.configuracion().reglas:
        return []
    suyo = "\n".join([historia.titulo or "", *(dato for dato, _ in historia.aportado)])
    leido = anotaciones.en_blanco(md or "")
    nuevas = [promesa for promesa in PROMESAS if not promesa.search(suyo)]
    return [
        _aviso(md, leido, parte, m)
        for parte, desde, hasta in partes.tramos(md or "")
        for promesa in nuevas
        if (m := promesa.search(leido, desde, hasta))
    ]


def _aviso(md, leido, parte, m):
    inicio, fin = leido.rfind("\n", 0, m.start()) + 1, leido.find("\n", m.start())
    frase = en_que_frase(leido[inicio : None if fin < 0 else fin], m.start() - inicio)
    motivo = f"Promete algo que no has dicho: {sintaxis.con_y([f'«{m[0]}»'])}"
    return Aviso(NO_LO_HAS_DICHO, motivo, [], parte, frase, sitio(md, *m.span()), (m[0],))

"""Cómo está todo en un punto de la historia: dónde está cada uno, qué edad tiene y qué sabe."""

from __future__ import annotations

from ghostwriter.nucleo import edades, saber
from ghostwriter.nucleo.modelo import ORDEN


def personajes(nucleo, ident):
    """[(personaje, edad, dónde está, [secretos que sabe])] al empezar la escena."""
    historia = nucleo.historia
    minuto = nucleo.inicio[ident]
    dias = nucleo.extremos(minuto)
    anteriores = _escenas_reales_hasta(nucleo, ident)
    muertes = {nucleo.uno[args[0]]: hecho.escena for verbo, args, _, hecho in historia.sucesos if verbo == "muere"}
    filas = []
    for personaje in historia.personajes:
        muerte = muertes.get(nucleo.uno[personaje])
        if _ha_muerto(nucleo, muerte, ident):
            filas.append((personaje, f"murió en la escena {muerte}", "—", []))
            continue
        donde = _donde(nucleo, personaje, historia.escenas[ident], anteriores)
        sabe = [
            secreto
            for secreto in historia.secretos
            if nucleo.seguro(saber.sabe_desde(nucleo, personaje, secreto) < minuto * ORDEN)
        ]
        filas.append((personaje, edades.decir_edad(nucleo, personaje, dias), donde, sabe))
    return filas


def _escenas_reales_hasta(nucleo, ident):
    """La escena y las que seguro que van antes. Las "irreales" (sueños, mentiras) no sitúan a nadie."""
    minuto = nucleo.inicio[ident]
    return [
        otra
        for otra in nucleo.historia.escenas.values()
        if otra.lugar
        and not {"lugar", "vida"} & set(otra.intencional)
        and (otra.id == ident or nucleo.seguro(nucleo.inicio[otra.id] < minuto))
    ]


def _ha_muerto(nucleo, muerte, ident):
    return (
        muerte
        and muerte != ident
        and "vida" not in nucleo.historia.escenas[ident].intencional
        and nucleo.seguro(nucleo.inicio[muerte] < nucleo.inicio[ident])
    )


def _donde(nucleo, personaje, escena, anteriores):
    nombres = set(nucleo.nombres(personaje))
    if nombres & set(escena.presentes) and escena.lugar:
        return f"{escena.lugar[0]} (en escena)"
    suyas = [otra for otra in anteriores if nombres & set(otra.presentes) and otra is not escena]
    va_antes = lambda a, b: a is b or nucleo.seguro(nucleo.inicio[a.id] <= nucleo.inicio[b.id])
    ultima = [una for una in suyas if all(va_antes(otra, una) for otra in suyas)]
    if not ultima:
        return "desconocido"
    return f"visto por última vez en {ultima[0].lugar[0]} (escena {ultima[0].id})"


def rasgos(nucleo, ident, incluida=False):
    """Lo que valen las propiedades y estados al empezar una escena (o al acabarla, con «incluida»): lo de la ficha
    y lo dicho antes."""
    puesto = {escena: i for i, escena in enumerate(nucleo.cronologia)}
    dichos = sorted(
        (-1 if hecho.escena is None else puesto[hecho.escena], hecho.linea, propiedad, quien, valor)
        for propiedad, quien, valor, _, _, hecho in nucleo.historia.valores
    )
    salida = {}
    for cuando, _, propiedad, quien, valor in dichos:
        if cuando < puesto[ident] or incluida and cuando == puesto[ident]:
            salida.setdefault(quien, {})[propiedad] = valor
    return salida

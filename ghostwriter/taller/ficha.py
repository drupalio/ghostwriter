"""Lo que tiene una historia (sus hechos, sus fichas y sus escenas), listo para la app."""

from __future__ import annotations

import calendar
from datetime import date

import z3

from ghostwriter.lenguaje import frases, peticiones, sintaxis
from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.lenguaje.vocabulario import AFECTO, CONFIANZA, MARCA

NO_SON_HECHOS = ("genero", "historia", "manuscrito", "capitulo")
CON_SUCESOS = {"ocurre": 2, "evita": 2, "regla": None}  # orden -> hasta qué pieza puede nombrar un suceso
ANIOS_QUE_SE_PRUEBAN = 200


# Los hechos


def hechos(texto, origen, historia):
    """Cada línea con un hecho: qué dice, en qué escena, si está por aprobar y de dónde sale. `origen`: {línea: dónde
    está anotada en el texto}."""
    salida, escena = [], None
    for numero, linea in enumerate(texto.splitlines(), 1):
        piezas = sintaxis.trocear(linea)
        if not piezas or piezas[0][0] in NO_SON_HECHOS:
            continue
        if escena is None and peticiones.es_una(piezas[0][0], [pieza for pieza, _ in piezas[1:]]):
            continue  # lo que se pide para todo el texto se ve en «Así se va a escribir»
        if piezas[0][0] in ("escena", "sigue"):
            escena = piezas[1][0]
            continue
        cita = None
        if ("|", False) in piezas:
            cita, piezas = piezas[-1][0], piezas[: piezas.index(("|", False))]
        por_aprobar = linea.rstrip().endswith(MARCA)
        salida.append(
            {
                "linea": numero,
                "escena": escena,
                "cita": cita,
                "duda": por_aprobar,
                "original": linea,
                "crudo": (linea.rstrip().removesuffix(MARCA) if por_aprobar else linea).strip(),
                "frase": frases.frase(_con_sucesos([pieza for pieza, _ in piezas], historia)),
                "verbo": piezas[0][0],
                "args": [pieza for pieza, entre_comillas in piezas[1:] if (pieza, entre_comillas) != (MARCA, False)],
                "texto": origen.get(numero),  # [línea, desde, hasta]
            }
        )
    return salida


def _con_sucesos(piezas, historia):
    """En las reglas, el texto del suceso en vez de su nombre corto."""
    if piezas[0] not in CON_SUCESOS:
        return piezas
    hasta = CON_SUCESOS[piezas[0]]
    return piezas[:1] + [historia.posibles.get(p, p) for p in piezas[1:hasta]] + (piezas[hasta:] if hasta else [])


# Las fichas


def fichas(nucleo):
    """Lo declarado en la historia, salvo sus escenas."""
    historia = nucleo.libro
    return {
        "personajes": list(historia.personajes),
        "secretos": historia.secretos,
        "lugares": list(historia.lugares),
        "hilos": historia.hilos,
        "objetos": list(historia.objetos),
        "posibles": historia.posibles,
        "instituciones": historia.instituciones,
        "temas": historia.temas,
        "tipos": historia.tipos,
        "abiertos": [list(clave) for clave in historia.abiertos],
        "propiedades": {
            nombre: {"de": de, "tipo": tipo, "cambia": cambia}
            for nombre, (de, tipo, cambia, _) in historia.propiedades.items()
        },
        "reglas": [
            {"causas": causas, "efecto": efecto, "suceso": suceso, "porque": porque, "linea": hecho.linea}
            for causas, efecto, suceso, porque, hecho in historia.reglas
        ],
        "leyes": [
            {
                "nombre": ley.nombre,
                "frase": frases.ley_en_frase(historia, ley),
                "porque": ley.explicacion,
                "linea": ley.hecho.linea,
            }
            for ley in historia.leyes
        ],
        **_por_dentro(nucleo),
        **_entre_personajes(nucleo),
    }


def _por_dentro(nucleo):
    historia = nucleo.libro
    return {
        "psique": [
            {"quien": quien, "tipo": tipo, "texto": texto, **_sitio(hecho)}
            for quien, tipo, texto, hecho in historia.psique
        ],
        "giros": [
            {"verbo": verbo, "quien": quien, "tipo": tipo, "texto": texto, "porque": porque, **_sitio(hecho)}
            for verbo, quien, tipo, texto, porque, hecho in historia.giros
        ],
        "emociones": [
            {"quien": quien, "emocion": emocion, "intensidad": intensidad, **_sitio(hecho)}
            for quien, emocion, intensidad, hecho in historia.emociones
        ],
        "escalas": {"afecto": AFECTO, "confianza": CONFIANZA},
    }


def _entre_personajes(nucleo):
    historia = nucleo.libro
    return {
        "relaciones": [
            {"a": a, "tipo": tipo, "b": b, **_sitio(hecho)}
            for a, tipo, b, hecho in historia.relaciones
            if {a, b} <= historia.personajes.keys()
        ],
        "vinculos": [
            {"a": a, "b": b, **valores, "porque": porque, **_sitio(hecho)}
            for a, b, valores, porque, hecho in historia.vinculos
        ],
        "mismos": [{"a": a, "b": b, **_sitio(hecho)} for a, b, hecho in historia.identidades],
        # quién cuenta otra cosa de un secreto
        "cuentan": [version for version in nucleo.versiones if version["escena"] in historia.escenas],
    }


def _sitio(hecho):
    return {"escena": hecho.escena, "linea": hecho.linea}


# Las escenas


def escenas(nucleo, prosa):
    decir = nucleo.historia.genero.decir
    return [
        {
            "id": escena.id,
            "numero": numero,
            # la que solo está en el texto se llama «Escena 1»; en una carta, «Carta 1»
            "titulo": decir(escena.titulo) if escena.titulo == f"Escena {escena.id}" else escena.titulo,
            "capitulo": escena.capitulo,
            "prosa": prosa.get(escena.id),
            "lugar": escena.lugar[0] if escena.lugar else None,
            "presentes": escena.presentes,
            "cuando": cuando(escena),
            "momento": momento(nucleo, escena),
            "lector": nucleo.lector[escena.id],
            "situacion": nucleo.situacion[escena.id],
        }
        for numero, escena in enumerate(nucleo.libro.escenas.values())
    ]


def cuando(escena):
    """Lo que se ha escrito del día y la hora de una escena, tal cual, o None."""
    escrito = [x[-1].texto.partition(" ")[2] for x in (escena.dia, escena.cuando, escena.sin_anio) if x]
    return " ".join(escrito) or None


def momento(nucleo, escena):
    """Cuándo empieza la escena, en minutos (día ordinal × 1440), para dibujarla en el calendario. «exacta» si se sabe
    la hora; «dia» si solo se sabe el día; «deducida» si la deduce el núcleo; si no, None."""
    desde, hasta = nucleo.ventanas[escena.id]
    if hasta - desde < DIA:
        return {"minuto": desde, "precision": "exacta" if desde == hasta else "dia"}
    minuto = _en_un_anio_posible(nucleo, escena) if escena.sin_anio else None
    return {"minuto": minuto, "precision": "deducida"} if minuto is not None else None


def _en_un_anio_posible(nucleo, escena):
    """El año lo pone el orden: el posible más cercano al de las escenas con fecha de al lado."""
    mes, dia, desde, hasta, _ = escena.sin_anio
    cerca = _anio_de_al_lado(nucleo, escena.id)
    anios = sorted(nucleo.anios, key=lambda anio: abs(anio - cerca)) if cerca else list(nucleo.anios)
    inicio = nucleo.inicio[escena.id]
    for anio in anios[:ANIOS_QUE_SE_PRUEBAN]:
        if (mes, dia) == (2, 29) and not calendar.isleap(anio):
            continue
        medianoche = date(anio, mes, dia).toordinal() * DIA
        if nucleo.posible(z3.And(inicio >= medianoche + desde, inicio <= medianoche + hasta)):
            return medianoche + desde
    return None


def _anio_de_al_lado(nucleo, ident):
    todas = list(nucleo.historia.escenas.values())
    aqui = next(i for i, escena in enumerate(todas) if escena.id == ident)
    con_fecha = [(abs(i - aqui), escena.cuando[0]) for i, escena in enumerate(todas) if escena.cuando]
    return date.fromordinal(min(con_fecha)[1] // DIA).year if con_fecha else None

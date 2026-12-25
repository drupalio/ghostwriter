"""«Así se va a escribir»: qué clase de texto es, qué lleva de serie, qué ha pedido el autor y qué reglas sigue la IA.

Todo sale de la configuración del texto (`catalogo/`), que se calcula cada vez. Lo que se cambia aquí se escribe en el
.ghost: la línea «genero» y las líneas «pide».
"""

from __future__ import annotations

import re

from ghostwriter.catalogo.arbol import CATALOGO
from ghostwriter.catalogo.configuracion import AUTOR
from ghostwriter.catalogo.piezas import DIMENSIONES, SE_CUENTAN, SE_DICEN
from ghostwriter.lenguaje import generos, instrucciones, lectura, peticiones, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.taller import edicion
from ghostwriter.textos import lo_pedido

EJEMPLOS = {
    "proposito": "que el lector dude de quién cuenta la historia",
    "estilo": "frases cortas, sin adjetivos",
    "tono": "irónico, tierno, seco…",
    "voz": "en primera persona, la cuenta el perro",
    "registro": "coloquial, de pueblo",
}


def ver(historia):
    genero, suya = historia.genero, historia.genero.configuracion()
    return {
        "es": suya.es,
        "linaje": [clase.nombre for clase in suya.linaje[1:]],
        "tipos": _tipos(genero),
        "se_pide": [_lo_que_se_dice(dimension, suya) for dimension in SE_DICEN],
        "lleva": [_lo_que_se_cuenta(dimension, suya, genero) for dimension in _contadas(suya, genero)],
        "reglas": [{"cuando": cuando, "reglas": suyas} for cuando, suyas in _reglas(genero).items() if suyas],
        "no_valen": [
            {"dice": genero.decir(_todas()[clave].dice), "de": quien} for clave, quien in suya.anuladas.items()
        ],
        "choques": [
            {"parte": parte, "dice": genero.decir(lo_pedido.decir(choque))}
            for parte, choque in lo_pedido.choques(historia)
        ],
    }


def _reglas(genero):
    """{cuándo: [regla]}, sin lo que ya sale arriba: el tono, la voz…"""
    return {
        cuando: [_regla(*una) for una in dichas if una[1].es.clave not in DIMENSIONES]
        for cuando, dichas in instrucciones.por_momentos(genero).items()
    }


def _tipos(genero):
    """A qué se puede cambiar sin tocar nada más: su género y los subgéneros de este."""
    for uno in generos.para_elegir():
        suyos = [{**uno, "nombre": f"{uno['nombre']}, sin más"}, *uno["tipos"]]
        if genero.clave in [tipo["clave"] for tipo in suyos]:
            return [
                {clave: tipo[clave] for clave in ("clave", "nombre", "para")} | {"este": tipo["clave"] == genero.clave}
                for tipo in suyos
            ]
    return []


def _lo_que_se_dice(dimension, suya):
    """El tono, la voz…: lo que lleva de serie y lo que ha pedido el autor."""
    puesto = suya.valores.get(dimension)
    tuyo = puesto is not None and puesto.de == AUTOR
    de_serie = (puesto.tapa[-1] if puesto.tapa else None) if tuyo else puesto and (puesto.es, puesto.de)
    return {
        "clave": dimension,
        "nombre": suya.se_llama(dimension),
        "tuyo": puesto.es if tuyo else "",
        "de_serie": {"es": de_serie[0], "de": de_serie[1]} if de_serie else None,
        "ejemplo": EJEMPLOS[dimension],
    }


def _contadas(suya, genero):
    return [
        dimension
        for dimension in DIMENSIONES
        if dimension not in SE_DICEN and dimension in {**suya.valores, **genero.pedido}
    ]


def _lo_que_se_cuenta(dimension, suya, genero):
    """La forma, las palabras… Si lo que pide el autor no cabe, sale lo que pide: el porqué está en los choques."""
    puesto, pedido = suya.valores.get(dimension), genero.pedido.get(dimension)
    limite = str(puesto.limite) if puesto and puesto.limite and dimension in SE_CUENTAN else ""
    fijo = puesto is not None and (puesto.obliga or limite == str(puesto.es))
    return {
        "clave": dimension,
        "nombre": suya.se_llama(dimension),
        "es": str(pedido or puesto.es),
        "tuyo": pedido is not None,
        "de": AUTOR if pedido is not None else puesto.de,
        "fijo": fijo,
        "limite": "" if limite == str(pedido or puesto.es) else limite,
    }


def _regla(dice, puesta):
    return {"dice": dice, "de": puesta.de, "obliga": puesta.obliga}


def _todas():
    piezas = [*CATALOGO.clases.values(), *CATALOGO.capacidades.values()]
    return {regla.clave: regla for pieza in piezas for regla in pieza.reglas}


# Cambiarlo


def cambiar(texto, pide):
    """El .ghost con otra clase de texto (`genero`), o con algo pedido (`dimension` y `valor`; en blanco, se deja de
    pedir)."""
    lineas = texto.splitlines()
    if pide.get("genero"):
        _cambiar_genero(lineas, pide["genero"])
    else:
        _pedir(lineas, pide["dimension"], sintaxis.limpio(str(pide.get("valor") or "")))
    nuevo = "\n".join(lineas).rstrip() + "\n"
    lectura.leer(nuevo)
    return nuevo


def _cambiar_genero(lineas, clave):
    sintaxis.conocido(clave, generos.GENEROS, "género")
    donde = next((n for n, linea in enumerate(lineas) if re.match(r"\s*genero\s+\S+\s*(#.*)?$", linea)), None)
    if donde is not None and lectura.PRIMERA.match("\n".join(lineas[: donde + 1]) + "\n"):
        del lineas[donde]
    if clave != generos.NOVELA.clave:  # sin decirlo, es una novela
        lineas.insert(0, f"genero {clave}")


def _pedir(lineas, dimension, valor):
    if dimension not in DIMENSIONES:
        raise ErrorGhost(f"«{dimension}» no se puede pedir")
    _, fin = edicion.tramo(lineas, None)
    ya = next((n for n in range(fin) if _dice(lineas[n], dimension)), None)
    nueva = f"pide {dimension} {valor if dimension in SE_CUENTAN else sintaxis.entrecomillar(valor)}" if valor else None
    if ya is None and nueva:
        edicion.anadir(lineas, None, [nueva])
    elif ya is not None:
        lineas[ya : ya + 1] = [nueva] if nueva else []


def _dice(linea, dimension):
    verbo, *args = [pieza for pieza, _ in sintaxis.trocear(linea)] or [""]
    return peticiones.es_una(verbo, args) and args[0] == dimension

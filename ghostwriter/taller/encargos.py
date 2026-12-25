"""«Cuenta qué quieres»: lo que propone la app para un encargo dicho con palabras corrientes. Decide el autor.

La IA lee el encargo una vez (`ia/clasificar.py`). Aquí, sin IA, se mira cómo queda lo que pide en cada clase de texto:
así, si el autor elige otra, no hay que volver a preguntar.
"""

from __future__ import annotations

from ghostwriter.catalogo.aun_no import AUN_NO
from ghostwriter.ia import clasificar
from ghostwriter.lenguaje import cantidades, generos
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.peticiones import CUANTO, ESCENAS_POR_CAPITULO, se_puede_pedir
from ghostwriter.textos import lo_pedido

SON_PARTES = ("poemas", "escenas", "secciones")


class Encargos:
    def __init__(self, tareas):
        self.tareas = tareas

    def proponer(self, pide):
        cuenta = " ".join(str(pide.get("cuenta") or "").split())
        if len(cuenta) < 8:
            raise ErrorGhost("cuenta en una frase qué quieres escribir")
        self.tareas.exigir_libre()
        return proponer(clasificar.leer(cuenta))


def proponer(encargo):
    """`aun_no`: lo que pide, si todavía no se sabe escribir. `clase`: la que se propone, o None si no queda claro.
    `segun`: en cada clase que puede elegir el autor, cómo queda lo que pide."""
    if encargo.aun_no:
        return {"aun_no": AUN_NO[encargo.aun_no][0]}
    return {
        "clase": encargo.clase,
        "es": generos.GENEROS[encargo.clase].configuracion().es if encargo.clase else "",
        "forma": encargo.forma or "",
        "segun": {
            tipo["clave"]: _en(generos.GENEROS[tipo["clave"]], encargo)
            for genero in generos.para_elegir()
            for tipo in (genero, *genero["tipos"])
        },
    }


def _en(genero, encargo):
    """Lo que pide el encargo, en una clase de texto: {pide, avisos}."""
    puede = se_puede_pedir(genero)
    dichos = {dimension: dicho for dimension, dicho in encargo.dichos.items() if dimension in puede}
    if encargo.forma and "forma" in puede:
        genero = genero.con("forma", encargo.forma)
    medidas, avisos = _medidas(encargo.medidas, genero)
    cosas = {**{dimension: (dicho, dicho) for dimension, dicho in dichos.items()}, **medidas}
    for dimension, (valor, _) in cosas.items():
        genero = genero.con(dimension, valor)
    suya = genero.configuracion()
    return {
        "pide": [
            {"dimension": dimension, "nombre": suya.se_llama(dimension), "valor": valor, "dice": dice}
            for dimension, (valor, dice) in cosas.items()
        ],
        "avisos": [*avisos, *(lo_pedido.decir(choque) for choque in suya.choques)],
    }


def _medidas(dicho, genero):
    """({dimensión: (cuánto, las palabras del autor)}, avisos), con lo que ya lleva de serie fuera."""
    suya = genero.configuracion()
    if genero.versifica:
        pide = {"versos": dicho.get("versos"), "partes": dicho.get("poemas")}
        return _sin_lo_de_serie({de: (round(una[0]), una[1]) for de, una in pide.items() if una}, suya), []
    partes = next((dicho[de] for de in SON_PARTES if de in dicho), None)
    if partes is None and "capítulos" in dicho:
        cuantos, dice = dicho["capítulos"]
        partes = (cuantos * (ESCENAS_POR_CAPITULO if genero.cuenta else 1), dice)
    pide = {"partes": (round(partes[0]), partes[1])} if partes else {}
    if largo := cantidades.en_palabras(dicho, cantidades.en_un_minuto(genero)):
        _repartir(largo, pide, suya)
    tope = CUANTO["partes"][1]
    if pide.get("partes", (0,))[0] > tope:
        una, varias = suya.parte
        cuantas, _ = pide.pop("partes")
        return _sin_lo_de_serie(pide, suya), [
            f"Son unas {cuantas} {varias}, y la IA planea hasta {tope} de una vez: empieza por un trozo del texto"
        ]
    return _sin_lo_de_serie(pide, suya), []


def _repartir(largo, pide, suya):
    """Lo largo de todo el texto, entre sus partes: `palabras` son las de cada una."""
    total, dice = largo
    minimo, maximo, normal = CUANTO["palabras"]
    if "partes" not in pide:
        limite = suya.limites("partes", 1, max(1, round(total)))
        pide["partes"] = min(max(round(total / normal), limite[0], 1), limite[1]), dice
    pide["palabras"] = min(max(round(total / pide["partes"][0] / 10) * 10, minimo), maximo), dice


def _sin_lo_de_serie(pide, suya):
    de_serie = {dimension: puesto.es for dimension, puesto in suya.valores.items()}
    fijas = {dimension: str(puesto.limite) for dimension, puesto in suya.valores.items() if puesto.limite}
    return {
        dimension: dicho
        for dimension, dicho in pide.items()
        if dicho[0] != de_serie.get(dimension) and str(dicho[0]) != fijas.get(dimension)
    }

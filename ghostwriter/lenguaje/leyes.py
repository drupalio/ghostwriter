"""Las leyes que el escritor pone a su mundo."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import datos, fechas, sintaxis
from ghostwriter.lenguaje.modelo import Ley
from ghostwriter.lenguaje.vocabulario import COMPARA, DOMINIOS, ESTADOS_LEY, EVENTOS_LEY, FICHAS_LEY

FORMA = 'ley NOMBRE : ∀ x y, CONDICIÓN → CONCLUSIÓN [antes de 1d | durante 1d] ["explicación"]'
IGUALES = {"->": "→", "=>": "→", ">=": "≥", "<=": "≤", "!=": "≠"}  # con el teclado normal también vale
PIEZA = re.compile(r'"([^"]*)"|#.*|∀|¬|∧|→|->|=>|>=|<=|!=|≥|≤|≠|[=<>:,]|[^\s"#,:=<>¬∧→≥≤≠!]+')
VARIABLE = re.compile(r"[a-zñ]\w{0,2}")


def trocear_ley(linea):
    """[(pieza, ¿iba entre comillas?)], sin el comentario del final."""
    piezas = []
    for m in PIEZA.finditer(linea):
        if m[0].startswith("#"):
            break
        piezas.append((m[1], True) if m[1] is not None else (IGUALES.get(m[0], m[0]), False))
    return piezas


def leer_ley(historia, linea, hecho):
    """Lee la línea y añade la ley a la historia."""
    piezas = trocear_ley(linea)[1:]
    explicacion = piezas.pop()[0] if piezas and piezas[-1][1] else None
    sintaxis.exigir(piezas and not piezas[0][1], FORMA)
    nombre, *palabras = [texto for texto, _ in piezas]
    sintaxis.exigir(not any(ley.nombre == nombre for ley in historia.leyes), f"ley repetida: {nombre}")
    variables, palabras = _leer_variables(palabras[1:] if palabras[:1] == [":"] else palabras)
    flecha = next((flecha for flecha in ("→", "entonces") if flecha in palabras), None)
    sintaxis.exigir(flecha, FORMA)
    corte = palabras.index(flecha)
    cola, modo, plazo = _leer_plazo(palabras[corte + 1 :])
    condicion = [leer_literal(historia, literal, variables) for literal in _separar(palabras[:corte])]
    conclusion = leer_literal(historia, cola, variables)
    sintaxis.negar(modo != "antes" or not conclusion[0], "«antes de» pide que algo pase: no va con ¬")
    sintaxis.negar(modo != "durante" or conclusion[0], "«durante» prohíbe algo un tiempo: va con ¬")
    sin_uso = [variable for variable, clase in variables.items() if clase is None]
    sintaxis.negar(not sin_uso, f"la variable {', '.join(sin_uso)} no se usa")
    historia.leyes.append(Ley(nombre, variables, condicion, conclusion, modo, plazo, explicacion, hecho))


def _leer_variables(palabras):
    """«∀ p o, resto»: ({variable: None}, resto). De qué clase es cada una se sabe al ver dónde se usa."""
    if palabras[:1] == ["∀"]:
        palabras = palabras[1:]
    elif palabras[:2] == ["para", "todo"]:
        palabras = palabras[2:]
    else:
        return {}, palabras
    coma = palabras.index(",") if "," in palabras else len(palabras)
    for variable in palabras[:coma]:
        sintaxis.exigir(
            VARIABLE.fullmatch(variable), "variables cortas y en minúscula (∀ p o, …), y una coma tras ellas"
        )
    sintaxis.exigir(0 < coma < len(palabras), FORMA)
    return dict.fromkeys(palabras[:coma]), palabras[coma + 1 :]


def _leer_plazo(palabras):
    """(lo que va delante, «antes» o «durante», los minutos)."""
    modo = plazo = None
    for clave in ("antes", "durante"):
        if clave in palabras:
            corte = palabras.index(clave)
            resto = palabras[corte + 1 :]
            if resto[:1] == ["de"]:
                resto = resto[1:]
            sintaxis.exigir(len(resto) == 1, f"{clave} [de] DURACIÓN, al final")
            modo, plazo, palabras = clave, fechas.leer_duracion(resto[0]), palabras[:corte]
    return palabras, modo, plazo


def _separar(palabras):
    """Los hechos de la condición, que van unidos con «∧», «y» o comas."""
    hechos = [[]]
    for palabra in palabras:
        if palabra in ("∧", "y", ","):
            hechos.append([])
        else:
            hechos[-1].append(palabra)
    sintaxis.exigir(all(hechos), FORMA)
    return hechos


def leer_literal(historia, palabras, variables):
    """«[¬] predicado argumentos [operador valor]» → (¿negado?, (predicado, argumentos, operador, valor)). Apunta en
    `variables` de qué clase es cada una."""
    negado = palabras[:1] in (["¬"], ["no"])
    palabras = palabras[1:] if negado else palabras
    sintaxis.exigir(palabras, "un hecho tras «¬»")
    predicado, *args = palabras
    args, operador, valor = _leer_comparacion(predicado, args)
    if predicado in historia.propiedades or predicado == "edad":
        return negado, _leer_propiedad(historia, variables, predicado, args, operador, valor)
    sintaxis.negar(operador is None, f"«{predicado}» no se compara")
    for arg, clase in zip(args, _clases(historia, predicado, args)):
        _exigir_clase(historia, variables, arg, clase)
    return negado, (predicado, args, None, None)


def _leer_comparacion(predicado, args):
    """«p = verde»: (["p"], "=", "verde")."""
    donde = next((i for i, arg in enumerate(args) if arg in COMPARA), None)
    if donde is None:
        return args, None, None
    sintaxis.exigir(donde == len(args) - 2, f"{predicado} ARGUMENTO {args[donde]} VALOR")
    return args[:donde], args[donde], args[donde + 1]


def _leer_propiedad(historia, variables, predicado, args, operador, valor):
    dominio, tipo = ("Personaje", "Número") if predicado == "edad" else historia.propiedades[predicado][:2]
    if operador is None and len(args) == 2:  # «ojos p verde» es «ojos p = verde»
        args, operador, valor = args[:1], "=", args[1]
    sintaxis.exigir(len(args) == 1 and operador, f"{predicado} {dominio.upper()} [= | < | > | ≤ | ≥ | ≠] VALOR")
    _exigir_clase(historia, variables, args[0], dominio.lower())
    if tipo in DOMINIOS and valor in variables:
        _exigir_clase(historia, variables, valor, tipo.lower())
        return predicado, args, operador, valor
    valor = datos.valor_de(historia, tipo, valor)
    if tipo == "Número":
        return predicado, args, operador, float(valor)
    sintaxis.negar(operador in ("=", "≠"), f"{tipo} solo se compara con = o ≠")
    return predicado, args, operador, valor


def _clases(historia, predicado, args):
    """De qué clase tiene que ser cada argumento."""
    de_escena = {**EVENTOS_LEY, **ESTADOS_LEY}
    if predicado in de_escena:
        clases = de_escena[predicado]
        sintaxis.exigir(len(args) == len(clases), f"{predicado} {' '.join(clase.upper() for clase in clases)}")
        return clases
    if predicado not in historia.posibles:
        hay = {**de_escena, **historia.posibles, **historia.propiedades}
        sintaxis.conocido(predicado, hay, "suceso, estado o propiedad")
    sintaxis.exigir(len(args) <= 1, f"{predicado} [PERSONAJE]")
    return ["personaje"] * len(args)


def _exigir_clase(historia, variables, arg, clase):
    """Un nombre tiene que existir; una variable no puede ser dos cosas a la vez."""
    if arg not in variables:
        sintaxis.conocido(arg, getattr(historia, FICHAS_LEY[clase]), clase)
        return
    sintaxis.negar(variables[arg] in (None, clase), f"«{arg}» no puede ser {variables[arg]} y {clase} a la vez")
    variables[arg] = clase

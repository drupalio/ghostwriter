"""Los hechos, dichos en español para la pantalla.

Cada orden del lenguaje tiene su frase en la tabla FRASES. `a` son los argumentos de la orden.
"""

from __future__ import annotations

import re

from ghostwriter.lenguaje import fechas, sintaxis
from ghostwriter.lenguaje.vocabulario import AFECTO, CONFIANZA, DE_HILO, DE_OBJETO, EFECTOS, NOMBRE_PSIQUE

DICE_EFECTO = {"causa": "pasa", "puede": "puede pasar", "impide": "no puede pasar"}


def frase(piezas):
    """Una línea .ghost contada en español corriente. Lo que no tiene frase se queda como está escrito."""
    verbo, args = piezas[0], piezas[1:]
    try:
        return FRASES[verbo](args)
    except (KeyError, IndexError):
        return " ".join(piezas)


def de_linea(linea, historia=None):
    """La línea .ghost tal como está escrita, en español corriente; con la historia, los secretos, los hilos, los sucesos
    y los lugares dicen qué son."""
    piezas = [pieza[0] for pieza in sintaxis.trocear(linea)]
    dicho = frase(piezas)
    if historia is None:
        return dicho
    if piezas[0] in ("cita", "sostiene", "contesta") and historia.genero.argumenta:
        return _argumento(piezas, historia)
    for nombre, que in _lo_que_nombra(piezas[0], historia).items():
        dicho = dicho.replace(f"«{nombre}»", f"«{nombre}» ({que})")
    donde = historia.lugares.get(piezas[1]) if piezas[0] == "en" and len(piezas) > 1 else None
    return f"{dicho} (que está en {donde})" if donde else dicho


def _argumento(piezas, historia):
    verbo, *nombres = piezas
    if verbo == "sostiene":
        return f"Sostiene que «{historia.ideas[nombres[0]].texto}»"
    if verbo == "contesta":
        return f"Contesta a quien dice que «{historia.objeciones[nombres[0]].texto}»"
    return "Cita " + "; ".join(f"[{nota}]: «{historia.notas[nota].texto}»" for nota in nombres)


def _lo_que_nombra(verbo, historia):
    """Un secreto, un hilo y un objeto pueden llamarse igual («carta»): cuál es lo dice el verbo."""
    if verbo in DE_HILO:
        return historia.hilos
    if verbo in DE_OBJETO:
        return {}
    return historia.posibles if verbo in ("ocurre", "evita") else historia.secretos


# Trozos que se repiten


def _nombre(tipo):
    return NOMBRE_PSIQUE.get(tipo, tipo)


def _mayuscula(texto):
    return texto[:1].upper() + texto[1:]


def _lista(nombres):
    return sintaxis.con_y(nombres)


def _porque(a, puesto):
    """El motivo, si la orden llega hasta él: «cambia Ana oficio viuda porque …»."""
    return f", porque {a[puesto]}" if len(a) > puesto else ""


def _motivo(a):
    """El motivo del final, si lo hay."""
    return f", porque {a[-1]}" if len(a) > 2 and a[-2] == "porque" else ""


def _a_quien(a):
    motivo = _motivo(a)
    hay_quien = len(a) - (2 if motivo else 0) > 1
    return (f" a {a[1]}" if hay_quien else "") + motivo


# Las órdenes que necesitan algo más que una plantilla


def vinculo(a):
    valores = dict(zip(a[2::2], a[3::2]))
    partes = [AFECTO[int(valores["afecto"])]] if "afecto" in valores else []
    partes += [f"confianza {CONFIANZA[int(valores['confianza'])]}"] if "confianza" in valores else []
    porque = f", porque {valores['porque']}" if "porque" in valores else ""
    return f"{a[0]} hacia {a[1]}: {', '.join(partes)}{porque}"


def _regla(a):
    i = next(i for i, pieza in enumerate(a) if pieza in EFECTOS)
    causas = " y ".join(f"«{causa}»" for causa in a[:i:2])
    porque = f": {a[i + 2]}" if len(a) > i + 2 else ""
    return f"Si {causas}, {DICE_EFECTO[a[i]]} «{a[i + 1]}»{porque}"


def _cuando(a):
    sin_anio = " (sin decir el año)" if re.fullmatch(r"\d\d-\d\d", a[0]) else ""
    return f"Fecha: {' '.join(a)}{sin_anio}"


def _version(a):
    oyentes = f"a {_lista(a[4:])}" if len(a) > 4 else "al lector"
    return f"{a[0]} cuenta {oyentes} otra versión de «{a[1]}», que no es la verdad: «{a[2]}»"


def _soliloquio(a):
    return f"{a[0]} habla para sí" + (f" y revela «{a[1]}»: lo sabe el lector, nadie más" if len(a) > 1 else "")


def _aparte(a):
    revela = f" y revela «{a[1]}»: lo sabe el lector, no quien está delante" if len(a) > 1 else ""
    return f"{a[0]} dice un aparte{revela}"


def _lector(a):
    que = {
        "sabe": "El lector se entera de «{}»",
        "pista": "El lector recibe una pista de «{}»",
        "necesita": "El lector necesita saber «{}»",
        "ignora": "El lector aún no conoce «{}», a propósito",
    }
    return que[a[0]].format(a[1])


def _objeto(a):
    donde = f", {'lo tiene' if a[1] == 'de' else 'está en'} {a[2]}" if len(a) > 2 else ""
    return f"Objeto: {a[0]}{donde}"


def _deja(a):
    sitio = f" en {a[3]}" if len(a) > 3 and a[2] == "en" else ""
    return f"{a[0]} deja «{a[1]}»{sitio}{_motivo(a)}"


def _tipo(a):
    return f"Tipo {a[0].rstrip(':')}: " + ", ".join(pieza for pieza in a[1:] if pieza not in (":=", ":", "|", "="))


FRASES = {
    # fichas
    "personaje": lambda a: f"Personaje: {a[0]}" + (f", nace {a[2]}" if len(a) > 2 else ""),
    "lugar": lambda a: f"Lugar: {a[0]}" + (f", en {a[2]}" if len(a) > 2 else ""),
    "viaje": lambda a: f"De {a[0]} a {a[1]}: {a[2]} como mínimo",
    "objeto": _objeto,
    "secreto": lambda a: f"Secreto «{a[0]}»: {a[1]}" + (f" (el lector no lo sabrá: {a[3]})" if len(a) > 3 else ""),
    "hilo": lambda a: f"Hilo «{a[0]}»: {a[1]}" + (f" (queda abierto: {a[3]})" if len(a) > 3 else ""),
    "suceso": lambda a: f"Suceso: {a[1]}",
    "institucion": lambda a: f"Institución: {a[0]}, {a[1]}",
    "tema": lambda a: f"Tema «{a[0]}»: {a[1]}",
    "pide": lambda a: f"Pides, solo aquí: {a[0]}, {a[1]}",
    "regla": _regla,
    "relacion": lambda a: f"{a[0]}, {a[1]} {a[2]}",
    "vinculo": vinculo,
    "sabe": lambda a: f"{a[0]} sabe «{a[1]}» desde " + (a[3] if len(a) > 3 else "el principio"),
    "dato": lambda a: f"{_mayuscula(a[1])} de {a[0]}: {a[2]}" if len(a) > 1 else f"Dato: {a[0]}",
    "encabezado": lambda a: f"Encabezado: {a[0]}",
    "vida": lambda a: " ".join([f"La vida de {a[0]}", *a[1:]]),
    "firmante": lambda a: f"{a[0]}: {a[1]}",
    "trasfondo": lambda a: f"Fuera de las páginas: {a[1]}",
    "tipo": _tipo,
    "propiedad": lambda a: f"Propiedad «{a[0].rstrip(':')}»: no cambia sin motivo",
    "estado": lambda a: f"Estado «{a[0].rstrip(':')}»: cambia con la historia",
    "ley": lambda a: f"Ley «{a[0].rstrip(':')}»: " + " ".join(a[1:]).lstrip(": "),
    # cuándo, dónde y quién
    "cuando": _cuando,
    "dia": lambda a: f"Cae en {a[0]}",
    "dura": lambda a: f"Dura {a[0]}",
    "tras": lambda a: f"Va después de la escena {' '.join(a)}",
    "durante": lambda a: f"Pasa mientras dura la escena {a[0]}",
    "en": lambda a: f"Ocurre en {a[0]}",
    "presentes": lambda a: ("Está " if len(a) == 1 else "Están ") + _lista(a),
    "edad": lambda a: f"{a[0]} tiene {a[1]} años",
    "presenta": lambda a: f"Presenta a {a[0]}",
    "narra": lambda a: f"Lo cuenta {a[0]}",
    "trata": lambda a: f"Trata de {_lista(a)}",
    # quién sabe qué
    "descubre": lambda a: f"{a[0]} descubre «{a[1]}»",
    "menciona": lambda a: f"{a[0]} ya sabe «{a[1]}» y lo menciona",
    "revela": lambda a: f"{a[0]} cuenta «{a[1]}» a {_lista(a[3:])}",
    "version": _version,
    "soliloquio": _soliloquio,
    "aparte": _aparte,
    "lector": _lector,
    "mismo": lambda a: f"Se descubre que {sintaxis.con_y(a[:2])} son la misma persona",
    # por dentro
    "psique": lambda a: f"{_nombre(a[1]).capitalize()} de {a[0]}: {a[2]}",
    "emocion": lambda a: f"{a[0]} siente {a[1]} ({a[2]} de 5)",
    "supera": lambda a: f"{a[0]} supera su {_nombre(a[1])}: {a[2]}{_porque(a, 4)}",
    "contradice": lambda a: f"{a[0]} actúa contra su {_nombre(a[1])}: {a[2]}{_porque(a, 4)}",
    "cambia": lambda a: f"Cambia {a[1]} de {a[0]}: ahora, {a[2]}{_porque(a, 4)}",
    # lo que pasa
    "ocurre": lambda a: f"Ocurre «{a[0]}»{_a_quien(a)}",
    "evita": lambda a: f"Se evita o deja de valer «{a[0]}»{_a_quien(a)}",
    "abre": lambda a: f"Abre el hilo «{a[0]}»",
    "avanza": lambda a: f"Avanza el hilo «{a[0]}»",
    "cierra": lambda a: f"Cierra el hilo «{a[0]}»",
    "muestra": lambda a: f"Se ve «{a[0]}»{_motivo(a)}",
    "destruye": lambda a: f"Se destruye «{a[0]}»",
    "coge": lambda a: f"{a[0]} coge «{a[1]}»{_motivo(a)}",
    "usa": lambda a: f"{a[0]} usa «{a[1]}»{_motivo(a)}",
    "da": lambda a: f"{a[0]} da «{a[1]}» a {a[3]}{_motivo(a)}",
    "deja": _deja,
    "muere": lambda a: f"{a[0]} muere",
    "sufre": lambda a: f"{a[0]} sufre: {a[1]}",
    "sana": lambda a: f"{a[0]} se recupera de: {a[1]}",
    # un texto que argumenta
    "fuente": lambda a: f"Fuente «{a[0]}»: {a[2] if len(a) > 2 else a[1]}",
    "nota": lambda a: f"Nota [{a[0]}], de «{a[2]}»: «{a[3]}»",
    "idea": lambda a: f"Idea: {a[1]}" + (f" ({_lista(f'[{nota}]' for nota in a[3:])})" if len(a) > 3 else ""),
    "tesis": lambda a: f"Tesis: {a[0]}",
    "objecion": lambda a: f"Te pueden objetar: {a[3]}",
    "cita": lambda a: f"Cita {_lista(f'[{nota}]' for nota in a)}",
    "sostiene": lambda a: f"Sostiene la idea «{a[0]}»",
    "contesta": lambda a: f"Contesta a la objeción «{a[0]}»",
    "propio": lambda a: "Lo dice quien escribe" + (f": {a[0]}" if a else ""),
    # notas del escritor
    "intencional": lambda a: f"Choque de {a[0]} intencional: {a[1]}",
    "pendiente": lambda a: f"Pendiente: {a[0]}",
}


# Las leyes propias


HECHO_LEY = {
    "usa": "{0} usa {1}",
    "coge": "{0} coge {1}",
    "da": "{0} da {1} a {2}",
    "deja": "{0} deja {1}",
    "destruye": "se destruye {0}",
    "muestra": "se ve {0}",
    "descubre": "{0} descubre «{1}»",
    "revela": "{0} cuenta «{1}»",
    "sufre": "{0} sufre una herida o un mal",
    "sana": "{0} se recupera",
    "presenta": "aparece {0} por primera vez",
    "muere": "{0} muere",
    "presente": "{0} está en la escena",
    "en": "{0} está en {1}",
    "tiene": "{0} lleva {1}",
    "sabe": "{0} sabe «{1}»",
    "vivo": "{0} está vivo",
    "muerto": "{0} está muerto",
}
COMPARA_LEY = {
    "=": "es",
    "≠": "no es",
    "<": "es menor que",
    ">": "es mayor que",
    "≤": "es como mucho",
    "≥": "es al menos",
}


def ley_en_frase(historia, ley):
    """«Para cualquier personaje p: si p usa filtro, entonces “olvida lo que pasó” (p), antes de 1d.»"""
    clases = {}
    for variable, clase in ley.variables.items():
        clases.setdefault(clase, []).append(variable)
    para = "; ".join(f"cualquier {clase} {', '.join(variables)}" for clase, variables in clases.items())
    condicion = " y ".join(_hecho_de_ley(historia, literal, "no es cierto que ") for literal in ley.condicion)
    conclusion = _hecho_de_ley(historia, ley.conclusion, "no puede ser que ")
    plazo = ""
    if ley.modo:
        plazo = f", {ley.modo} {'' if ley.modo == 'durante' else 'de '}{fechas.formato_duracion(ley.plazo)}"
    return (f"Para {para}: " if para else "") + f"si {condicion}, entonces {conclusion}{plazo}."


def _hecho_de_ley(historia, literal, no):
    negada, (predicado, args, compara, valor) = literal
    if compara:
        que = "la edad" if predicado == "edad" else predicado
        texto = f"{que} de {args[0]} {COMPARA_LEY[compara]} {str(valor).removesuffix('.0')}"
    elif predicado in HECHO_LEY:
        if predicado in ("sabe", "descubre", "revela"):
            args = [args[0], historia.secretos.get(args[1], args[1]), *args[2:]]
        texto = HECHO_LEY[predicado].format(*args)
    else:
        texto = f"«{historia.posibles.get(predicado, predicado)}»" + (f" ({args[0]})" if args else "")
    return (no if negada else "") + texto

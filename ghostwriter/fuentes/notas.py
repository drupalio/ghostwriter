"""Las notas: frases copiadas de un documento, con su nombre."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import sintaxis

EN_MINUSCULA = frozenset(
    "el la los las un una unos unas en se no con por para si cada desde ninguna ningún ambas ambos dado aunque cuando como "
    "mientras ya puesto porque esta este esto estas estos su sus al del hay es son lo tras sin hasta también tampoco ante bajo sobre "
    "entre según donde quien quienes nadie nada todo toda todos todas otro otra otros otras muchos muchas pocos pocas algunos algunas "
    "existe existen queda quedan resulta hace hacen falta faltan".split()
)

_DICE = (  # solo lo que hace alguien: «cree», y no «crece»; «sostiene», y no «sostenible»
    r"(?:(?:señal|afirm|asegur|explic|consider|opin|denunci|recomiend|recomend)(?:an?|ó|aron|aban?)"
    r"|(?:añad|sostien|adviert|advirt|cre|expon|insist|defiend|defend|dic|dec|conclu)(?:en?|y?en?|ió|yó|[iy]eron|ían?)"
    r"|(?:sostuv|expus|propus)(?:o|ieron)|dij(?:o|eron)"
    r"|(?:pid|exig)(?:en?|ió|ieron)|(?:solicit|reclam)(?:an?|ó|aron)|propon(?:en?|ían?))"
)
DICE_QUE = re.compile(rf"\b{_DICE}\s+que\b", re.I)
_SEGUN = r"\b(?:según|de acuerdo con|a juicio de|en palabras de|en opinión de)\b"
_LO_CUENTA = (  # no bastan para saber que algo se dice de oídas, pero sí para saber de quién es
    r"(?:(?:indic|destac|subray|apunt|plante|argument|pregunt|manifest|declar|aleg|recalc)(?:an?|ó|aron|aban?)"
    r"|(?:reconoc|sosten|propon|admit|suger|sugier|recuerd|record)(?:en?|an?|ió|ó|ieron|aron|ían?|aban?))"
)
LO_ATRIBUYE = re.compile(rf"{_SEGUN}|\b(?:{_DICE}|{_LO_CUENTA})\b", re.I)  # «según el acta», «el técnico explica»
LO_PIENSA_QUIEN_ESCRIBE = re.compile(  # «Cabe pensar que…», «es posible reconocer…»: eso no lo ha dicho ningún testigo
    r"\b(?:cabe|(?:parece|resulta|es) (?:posible|razonable|lógico|coherente|sensato|oportuno)|queda (?:demostrado|claro|probado)"
    r"|conviene|hay que|se puede|puede pensarse|est[ae] (?:estrategia|decisión|prioridad|postura|conclusión|opción|limitación|solución)"
    r"|a mi juicio|permite (?:afirmar|concluir|deducir|inferir))\b",
    re.I,
)
LA_RAZON = re.compile(
    r"(?:\b(?:porque|pues|(?:ya|puesto|dado|debido a) que)\b|, (?:evit|permit|impid|hac|logr|consigu)(?:a|ie)ndo\b)[^.;:]*$",
    re.I,
)  # «…, porque el agua se perdería igual»
A_UN_DOCUMENTO = re.compile(  # «los autores consideran», «según el estudio»
    r"\b(?:autor(?:es|as?)?|expert[oa]s?|investigador(?:es|as?)?|estudios?|informes?|investigaci(?:ón|ones)|actas?)\b",
    re.I,
)
ENLACE = re.compile(  # «Sin embargo, la obra…»: quién lo dice va detrás
    r"(?:sin embargo|no obstante|además|asimismo|en cambio|ahora bien|por (?:eso|tanto|ello|otr[oa] (?:lado|parte)|último)"
    r"|en (?:primer|segundo) lugar|de hecho|así)(?=, )",
    re.I,
)
VACIAS = set("a al con de del el en es la las lo los más no para por que se su sus the un una y".split())


def limpia(texto):
    """Una frase del documento, lista para escribirla entre comillas en el .ghost y para citarla en el texto."""
    return sintaxis.limpio(texto).replace("]]", "] ]")


def solo_lo_dice_alguien(texto):
    """«Señala que se pierde más agua»: el documento cuenta lo que dijo una persona, no que sea verdad."""
    return bool(DICE_QUE.search(texto))


def se_lo_atribuye_a_un_documento(frase):
    """«Los autores consideran que ahorra»: si no se cita, nadie sabe si lo han dicho."""
    return bool(LO_ATRIBUYE.search(frase) and A_UN_DOCUMENTO.search(frase))


def de_quien(nota, fuentes):
    """Quién dice una nota: la persona, si se sabe, o el documento que lo cuenta."""
    return nota.quien or f"«{fuentes[nota.fuente].como_se_cita}»"


def linea(nombre, nota):
    """Una nota {fuente, texto, quien}, en .ghost."""
    segun = f' segun "{nota["quien"]}"' if nota.get("quien") else ""
    return f'nota {nombre} de {nota["fuente"]} "{nota["texto"]}"{segun}'


def con_quien_lo_dice(frase, quienes):
    """«El trasvase no reduce…» -> «Según el alcalde, el trasvase no reduce…». Si ya lo dice, se queda como está."""
    if LO_ATRIBUYE.search(frase):
        return frase
    dicho = frase.lstrip()
    margen, segun = frase[: len(frase) - len(dicho)], "Según"
    if enlace := ENLACE.match(dicho):
        margen, segun, dicho = f"{margen}{enlace[0]}, ", "según", dicho[enlace.end() + 2 :]
    primera = dicho.split(" ", 1)[0]
    if primera.lower() in EN_MINUSCULA:
        dicho = dicho[0].lower() + dicho[1:]
    return f"{margen}{segun} {sintaxis.con_y(dict.fromkeys(quienes))}, {dicho}"


def nombre(fuente, notas):
    """El de la siguiente nota de esa fuente: plan-1, plan-2…"""
    return next(libre for n in range(1, len(notas) + 2) if (libre := f"{fuente}-{n}") not in notas)


def clave(texto, usadas, si_no="fuente"):
    """«Plan del agua 2019» → plan-agua: corta y que se reconozca."""
    palabras = [palabra for palabra in re.findall(r"[^\W_]+", texto.lower()) if palabra not in VACIAS]
    base = "-".join(palabras[:2]) or si_no
    finales = ("", *"bcdefghijklmnopqrstuvwxyz", *map(str, range(2, len(usadas) + 3)))
    return next(libre for final in finales if (libre := base + final) not in usadas)

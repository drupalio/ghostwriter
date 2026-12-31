"""Las comillas, encajadas en su frase: «el técnico explica que «el agua se pierde»», y no «el técnico «Explica que el agua se pierde»».

El modelo copia la prueba entera, con la mayúscula y con el verbo del acta dentro. Las palabras citadas no cambian: el verbo sale fuera."""

from __future__ import annotations

import re

from ghostwriter.fuentes import notas

DE_UNA_CITA = 5  # palabras: con menos, suele ser un título o una palabra dicha con retintín
OTRAS = re.compile(r"[\"“]([^\"“”«»\n]+)[\"”]")
CITADO = re.compile(r"«([^«»\n]+)»")
ACABA_FRASE = re.compile(r"[.!?…]»?(?:\s*\[+[^\]]*\]+)*\s+")  # con su cita detrás, si la lleva


def encajar(prosa):
    return CITADO.sub(_en_su_frase, OTRAS.sub(_angulares, prosa))


def _angulares(m):
    return f"«{m[1]}»" if len(m[1].split()) >= DE_UNA_CITA else m[0]


def _en_su_frase(m):
    parrafo = m.string[: m.start()].rpartition("\n")[2]
    dicho, delante = m[1], ACABA_FRASE.split(f"{parrafo} ")[-1].strip()
    if len(dicho.split()) < DE_UNA_CITA or not delante:
        return m[0]  # si abre la frase, va como en el documento
    dice = notas.DICE_QUE.match(dicho)
    if dice:
        enlace, dicho = _enlace(delante, dice[0].lower()), dicho[dice.end() :].lstrip()
        return f"{enlace}«{dicho[0].upper() + dicho[1:] if delante.endswith(':') else dicho}»"
    if not delante.endswith(":") and dicho.split(" ", 1)[0].lower() in notas.EN_MINUSCULA:
        dicho = dicho[0].lower() + dicho[1:]
    return f"«{dicho}»"


def _enlace(delante, dice_que):
    """Lo que hace falta entre lo que ya dice la frase y unas palabras a las que se les ha quitado su «señala que»."""
    ultima = delante.rsplit(" ", 1)[-1].lower()
    if ultima in ("que", "de"):  # «explica que «…»», «la petición de que «…»»
        return "" if ultima == "que" else "que "
    if delante.endswith(":"):
        return ""
    if notas.LO_ATRIBUYE.fullmatch(ultima):
        return "que "
    if delante.endswith(",") and notas.LO_ATRIBUYE.search(delante):  # «según el técnico, «…»»
        return ""
    return f"{dice_que} "

"""Si las fechas de una biografía cuadran: la edad que tenía cada año y los años que pasaron entre dos cosas.

Al modelo se le pide que no haga cuentas, y las hace mal. Aquí se hacen, sin IA, con el año en que nació y el que murió.
"""

from __future__ import annotations

import re
from datetime import date

from ghostwriter.lenguaje.cantidades import cuanto_es
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import Aviso, del_texto, frase_en

NO_CUADRA = "la fecha no cuadra"
DE_MAS_O_DE_MENOS = 3  # años: «más de veinte» pueden ser veintitrés
CERCA = 4  # años dichos antes, de los que puede estar hablando «tres años después»
ANIO = re.compile(r"(?<![\d.,])(?:1\d{3}|20\d\d)(?![\d.,]*\d)(?!\s*(?:%|€|euros|pesetas|pesos|kil|metros|personas))")
CUANTOS = r"(\d{1,3}|[^\W\d_]+(?: y [^\W\d_]+)?)"
EDAD = re.compile(  # «a los 21 años», «ya tenía veintiún años»; no «a los tres años de casarse»
    rf"\b(?:a|con|ten[ií]a|tengo|cumpl\w+)\s+(?:(?:los|sus|mis|ya|apenas|solo|casi)\s+)*{CUANTOS}\s+años\b(?!\s+de\s+(?!edad))",
    re.I,
)
PASARON = re.compile(rf"\b{CUANTOS}\s+años\s+(?:después|más\s+tarde)\b", re.I)
DURANTE = re.compile(
    rf"\bdurante\s+(?:(?:más\s+de|casi|unos|cerca\s+de)\s+)?{CUANTOS}\s+años\b(?=[^.\n]*\bhasta\b)", re.I
)
MURIO = re.compile(r"\b(?:muri[oó]|muere|falleci[oó]|fallece)\b", re.I)


def anios(texto):
    """Los años que nombra."""
    return [int(anio) for anio in ANIO.findall(texto)]


def comprobar(historia, md):
    """[Aviso]: lo que no cuadra en el texto y en los propios datos del autor."""
    vida = historia.vida
    if not vida:
        return []
    leido, salida = anotaciones.en_blanco(md or ""), []
    for dato, hecho in historia.aportado:
        for m in EDAD.finditer(dato):
            if motivo := _edad(vida, cuanto_es(m[1]), dato, ""):
                salida.append(Aviso(NO_CUADRA, motivo, [hecho], hecho.escena))
    for parte, desde, hasta in partes.tramos(md or ""):
        for busca, mirar in ((EDAD, _edad), (PASARON, _pasaron), (DURANTE, _duro)):
            for m in busca.finditer(leido, desde, hasta):
                if motivo := mirar(vida, cuanto_es(m[1]), frase_en(leido, m.start()), leido[desde : m.start()]):
                    salida.append(del_texto(NO_CUADRA, motivo, parte, md, leido, *m.span()))
    return salida


def _edad(vida, dice, frase, _antes):
    """La que tenía el año del que habla la frase. Si nombra dos, no se sabe de cuál es."""
    cuando = _cuando(vida, frase)
    if dice is None or not vida.nace or not cuando:
        return None
    menos, mas = max(_anios_entre(vida.nace[1], cuando[0]), 0), _anios_entre(vida.nace[0], cuando[1])
    if mas < 0 or menos <= dice <= mas:  # antes de que naciera, no habla de esa persona
        return None
    tenia = {0: f"{mas}", 1: f"{menos} o {mas}"}.get(mas - menos, f"entre {menos} y {mas}")
    return f"Dice {round(dice)} años, y {vida.quien} tenía {tenia}. Si habla de otra persona, está bien"


def _cuando(vida, frase):
    """El periodo del que habla: el año que nombra o, si dice que murió, el de su muerte."""
    nombra = set(anios(frase))
    if len(nombra) == 1:
        anio = nombra.pop()
        return date(anio, 1, 1), date(anio, 12, 31)
    return vida.muere if not nombra and MURIO.search(frase) else None


def _anios_entre(nacio, dia):
    return dia.year - nacio.year - ((dia.month, dia.day) < (nacio.month, nacio.day))


def _pasaron(_vida, dice, frase, antes):
    """«Tres años después, en 1958»: algo de lo dicho antes tiene que ser de 1955."""
    nombra, previos = anios(frase), anios(antes)[-CERCA:]
    if dice is None or len(nombra) != 1 or not previos:
        return None
    if any(abs(nombra[0] - previo - dice) <= 1 for previo in previos):
        return None
    return f"Dice {round(dice)} años después, y de {previos[-1]} a {nombra[0]} van {nombra[0] - previos[-1]}"


def _duro(_vida, dice, frase, antes):
    """«Durante veinte años, hasta 1974»: algo tuvo que empezar hacia 1954. Lo de «más de» y «casi» deja sitio."""
    *en_la_frase, acaba = anios(frase) or [None]
    previos = [*anios(antes), *en_la_frase][-CERCA:]
    if dice is None or acaba is None or not previos:
        return None
    if any(abs(acaba - previo - dice) <= DE_MAS_O_DE_MENOS for previo in previos):
        return None
    return f"Dice {round(dice)} años, y de {previos[-1]} a {acaba} van {acaba - previos[-1]}"

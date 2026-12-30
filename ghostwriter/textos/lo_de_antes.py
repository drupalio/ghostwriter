"""Si una historia da siempre la misma fecha a lo que pasó antes de empezar.

La fecha la fija el .ghost, con un `trasfondo`. Se mira sin IA: una frase que habla de lo mismo, con otro día.
"""

from __future__ import annotations

import re
from datetime import date

from ghostwriter.lenguaje import fechas
from ghostwriter.lenguaje.cantidades import cuanto_es
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import del_texto, frase_en
from ghostwriter.textos.cronologia import NO_CUADRA

RAIZ = 5  # letras: «naufragio» y «naufragó»
SIN_ANIO = 2  # palabras que tienen que compartir si la fecha no dice el año
DE_UN_NUMERO = r"[^\W\d_]+(?: y [^\W\d_]+)?"
FECHA = re.compile(  # «14 de noviembre de 1951», «el catorce de noviembre», «noviembre de 1951»
    rf"\b(?:(?P<dia>\d{{1,2}}|{DE_UN_NUMERO}) de )?(?P<mes>{'|'.join(fechas.MESES)})\b"
    r"(?: (?:de|del|del año) (?P<anio>\d{4}|mil (?:[^\W\d_]+ ?){1,5}))?",
    re.I,
)


EN_EL = re.compile(  # «en el sesenta», «en el sesenta y dos»
    r"\ben el (?:año )?((?:veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa)(?: y [^\W\d_]+)?)\b(?! por ciento)",
    re.I,
)


def comprobar(historia, md):
    """[Aviso]"""
    return [*_con_otro_dia(historia, md), *_con_otro_ano(historia, md)]


def _con_otro_ano(historia, md):
    """«Hubo un robo en el sesenta», y es de 1962. También cuenta el año que diga un secreto."""
    dichos = [*(suceso.titulo for suceso in historia.trasfondos.values()), *historia.secretos.values()]
    con_ano = [(dicho, int(anos[0])) for dicho in dichos if len(anos := re.findall(r"\b1[89]\d\d\b", dicho)) == 1]
    con_ano += [(suceso.titulo, _dia(suceso).year) for suceso in historia.trasfondos.values() if _dia(suceso)]
    leido, salida = anotaciones.en_blanco(md or ""), []
    for parte, desde, hasta in partes.tramos(md or "") if con_ano else []:
        for m in EN_EL.finditer(leido, desde, hasta):
            suyo, raices = _numero(m[1]) or _numero(m[1].split()[0]), _raices(frase_en(leido, m.start()))
            for dicho, ano in con_ano:
                if raices & _raices(dicho) and ano % 100 != suyo and ano % 100 // 10 == suyo // 10:
                    motivo = f"Dice «{m[0]}», y «{dicho}» es de {ano}"
                    salida.append(del_texto(NO_CUADRA, motivo, parte, md, leido, *m.span()))
                    break
    return salida


def _con_otro_dia(historia, md):
    antes = [suceso for suceso in historia.trasfondos.values() if _dia(suceso)]
    if not antes:
        return []
    leido, salida = anotaciones.en_blanco(md or ""), []
    de_alguna = [_dia(escena) for escena in (*antes, *historia.escenas.values()) if _dia(escena)]
    for parte, desde, hasta in partes.tramos(md or ""):
        for m in FECHA.finditer(leido, desde, hasta):
            raices = _raices(_de_que_habla(leido, m))
            for suceso in antes:
                comparten = len(raices & _raices(suceso.titulo))
                dicha = _leer(m, _dia(suceso))
                if not dicha or comparten < (1 if m["anio"] else SIN_ANIO):
                    continue
                if dicha[0].year == _dia(suceso).year and not any(dicha[0] <= dia <= dicha[1] for dia in de_alguna):
                    es = fechas.en_palabras(_dia(suceso).isoformat())
                    motivo = f"Dice «{m[0].strip()}», y «{suceso.titulo}» es del {es}"
                    salida.append(del_texto(NO_CUADRA, motivo, parte, md, leido, *m.span()))
                    break
    return salida


def _de_que_habla(leido, m):
    """La frase de la fecha. Si es lo último que dice, como en un diario («12 de marzo. Se pierde el barco»), también la otra."""
    sigue = re.compile(r"[.:]\s+(?=\S)").match(leido, m.end())
    return " ".join([frase_en(leido, m.start()), frase_en(leido, sigue.end()) if sigue else ""])


def _dia(escena):
    """El día exacto en que pasó, si se sabe."""
    escrito = re.search(r"\d{4}-\d\d-\d\d", escena.cuando[2].texto) if escena.cuando else None
    return date.fromisoformat(escrito[0]) if escrito and "hacia" not in escena.cuando[2].texto else None


def _leer(m, de):
    """El periodo que nombra: (primer día, último). Sin año, se entiende el del suceso."""
    dia, anio = _numero(m["dia"]), _numero(m["anio"]) if m["anio"] else de.year
    if not anio or not (dia or m["anio"]):
        return None  # «en noviembre», a secas: cualquiera
    escrita = f"{anio:04d}-{fechas.MESES.index(m['mes'].lower()) + 1:02d}" + (f"-{dia:02d}" if dia else "")
    try:
        return fechas.leer_fecha(escrita)
    except ErrorGhost:
        return None


def _numero(dicho):
    cuantos = cuanto_es(dicho.strip()) if dicho else None
    return int(cuantos) if cuantos else None


def _raices(texto):
    return {palabra[:RAIZ].lower() for palabra in re.findall(r"[^\W\d_]{5,}", texto)} - set(
        m[:RAIZ] for m in fechas.MESES
    )

"""Lo que se puede comprobar de un contrato sin saber de leyes y sin IA: que cuadre consigo mismo.

- Cada uno se llama siempre igual, y como dice «Quiénes firman».
- Una cláusula no manda a otra que no existe.
- El importe en letra es el mismo que en cifra, y los pagos suman el total.
- Lo que dura es lo que va de la fecha en que empieza a la fecha en que acaba.

Si es justo, o legal, no lo sabe nadie aquí: por eso queda siempre pendiente que lo lea un abogado.
"""

from __future__ import annotations

import re
from datetime import date

from ghostwriter.fuentes import cifras
from ghostwriter.lenguaje import fechas, sintaxis
from ghostwriter.lenguaje.aportado import COMPROBADO
from ghostwriter.lenguaje.cantidades import cuanto_es
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import Aviso, del_texto
from ghostwriter.textos import firmas, los_datos

NO_ENCAJA = "no encaja"  # algo del contrato no cuadra con otra cosa del contrato
SIN_PAPEL = "sin papel"  # firma, y ninguna cláusula habla de él
CON_UN_ABOGADO = "el contrato, con un abogado"
PAPELES = (  # cómo se llama a quien firma: si se usa uno que no es de los suyos, se está hablando de otro
    "arrendador arrendadora arrendatario arrendataria inquilino inquilina casero casera propietario propietaria vendedor "
    "vendedora comprador compradora prestamista prestatario prestataria prestador prestadora proveedor proveedora contratista "
    "contratante informante receptor receptora avalista fiador fiadora deudor deudora acreedor acreedora cliente"
).split()
DE_ALGUIEN = re.compile(rf"\b(?:el|la|del|al)\s+({'|'.join(PAPELES)})\b", re.I)
OTRA_CLAUSULA = re.compile(
    rf"\bcl[áa]usula\s+(?:n[úu]mero\s+)?(\d{{1,2}}|{'|'.join(firmas.ORDINALES)})(?:\.?ª)?\b", re.I
)
NUMERO = r"\d[\d.,]*\d|\d"
MONEDA = r"(?:€|\$|euros?|pesos?|d[óo]lares|soles|USD|MXN|EUR)"
EN_LETRA = r"[^\W\d_]+(?:\s+[^\W\d_]+){0,7}?"
EN_LETRA_Y_EN_CIFRA = re.compile(
    rf"({EN_LETRA})\s+{MONEDA}\s*\(\s*\$?\s*({NUMERO})\s*{MONEDA}?[^)\n]{{0,12}}\)"
    rf"|\$?\s*({NUMERO})\s*{MONEDA}?\s*\(\s*({EN_LETRA})(?:\s+(?:de\s+)?{MONEDA})?(?:\s+con[^)\n]*)?\s*\)",
    re.I,
)
IMPORTE = re.compile(rf"\$\s*({NUMERO})|({NUMERO})\s*{MONEDA}(?!\w)", re.I)
A_PLAZOS = re.compile(
    rf"\b(\d{{1,3}}|[^\W\d_]+)\s+(?:pagos?|plazos?|cuotas?|entregas?)\s+(?:[^\W\d_]+\s+){{0,3}}?de\s+(?:\$\s*({NUMERO})|({NUMERO})\s*{MONEDA})",
    re.I,
)
MESES = {
    mes: n
    for n, mes in enumerate(
        "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1
    )
}
FECHA = re.compile(rf"\b(\d{{1,2}})\s+de\s+({'|'.join(MESES)})\s+(?:de|del)\s+(\d{{4}})\b", re.I)
HASTA = re.compile(r"\b(?:hasta|al|finaliza\w*|termina\w*|vence\w*|acaba\w*|concluye\w*)\b[^.\n]{0,25}$", re.I)
DURA = re.compile(r"\b(\d{1,3}|[^\W\d_]+)\s+(años?|mes(?:es)?)\b", re.I)


def comprobar(historia, md):
    """[Aviso]"""
    if not historia.genero.se_firma:
        return []
    leido, salida = anotaciones.en_blanco(md or ""), []
    for parte, desde, hasta in partes.tramos(md or ""):
        for mira in (los_que_firman, _a_otra_clausula, _en_letra_y_en_cifra, _a_plazos, _lo_que_dura):
            for motivo, inicio, fin in mira(historia, leido[desde:hasta]):
                salida.append(del_texto(NO_ENCAJA, motivo, parte, md, leido, desde + inicio, desde + fin))
    return [*salida, *_al_acabar(historia, md or "", leido)]


def _al_acabar(historia, md, leido):
    """Lo que solo se sabe con todas las cláusulas escritas."""
    escritas = {parte for parte, desde, hasta in partes.tramos(md) if anotaciones.limpiar(md[desde:hasta]).strip()}
    if not historia.escenas or set(historia.escenas) - escritas:
        return
    dichas = llano(leido)
    for papel, firmante in historia.firmantes.items():
        if llano(papel) not in dichas:
            yield Aviso(SIN_PAPEL, f"«{papel}» firma, y ninguna escena dice a qué se compromete", [firmante.hecho])
    if not any(dato.startswith(COMPROBADO) and CON_UN_ABOGADO in dato for dato, _ in historia.aportado):
        motivo = "Que lo lea un abogado antes de firmarlo: aquí se mira si cuadra, no si es legal"
        yield Aviso(los_datos.POR_COMPROBAR, motivo, cosas=(CON_UN_ABOGADO,))


# Cada una mira una cláusula: (historia, texto) -> [(motivo, desde, hasta)]


def los_que_firman(historia, texto):
    """Nadie se llama de otra manera, ni por su nombre."""
    if not historia.firmantes:
        return
    suyos = {llano(papel) for papel in historia.firmantes}
    como = sintaxis.con_y(f"«{papel}»" for papel in historia.firmantes)
    for m in DE_ALGUIEN.finditer(texto):
        if not any(llano(m[1]) in papel.split() for papel in suyos):
            yield f"Habla de «{m[0]}», y quienes firman se llaman {como}: usa siempre el mismo nombre", *m.span()
    for papel, firmante in historia.firmantes.items():
        nombre = los_datos.NOMBRE.match(firmante.quien)
        if nombre and " " in nombre[0] and (donde := texto.find(nombre[0])) >= 0:
            yield (
                f"En las escenas, a «{nombre[0]}» se le llama «{firmas.con_articulo(papel)}»",
                donde,
                donde + len(nombre[0]),
            )


def _a_otra_clausula(historia, texto):
    cuantas = len(historia.escenas)
    for m in OTRA_CLAUSULA.finditer(texto):
        cual = int(m[1]) if m[1].isdigit() else [llano(una) for una in firmas.ORDINALES].index(llano(m[1])) + 1
        if cual > cuantas:
            yield f"Manda a la «{m[0]}», y solo hay {cuantas}", *m.span()


def _en_letra_y_en_cifra(_historia, texto):
    for m in EN_LETRA_Y_EN_CIFRA.finditer(texto):
        letra, cifra = (m[1], m[2]) if m[1] else (m[4], m[3])
        escrito, dice = _al_final_de(letra)
        if dice is not None and dice not in _valores(cifra):
            yield f"En letra dice «{escrito}» y en cifra, «{cifra}»: no es lo mismo", *m.span()


def _al_final_de(palabras):
    """«la cantidad de ochocientos» -> («ochocientos», 800): las últimas palabras que son un número, y lo que valen."""
    trozos = palabras.split()
    finales = (" ".join(trozos[n:]) for n in range(len(trozos)) if trozos[n] not in ("de", "y"))
    return next(((final, cuanto) for final in finales if (cuanto := cuanto_es(final)) is not None), ("", None))


def _a_plazos(_historia, texto):
    """«1.500 euros, en 3 pagos de 400»."""
    importes = [valor for m in IMPORTE.finditer(texto) for valor in _valores(m[1] or m[2])]
    for m in A_PLAZOS.finditer(texto):
        cuantos, cada = cuanto_es(m[1]), max(_valores(m[2] or m[3]))
        mayores = [importe for importe in importes if importe > cada]
        if cuantos and cuantos > 1 and mayores and all(abs(cuantos * cada - importe) > cuantos for importe in mayores):
            yield f"«{m[0]}» suman {_en_cifra(cuantos * cada)}, y el importe es {_en_cifra(max(mayores))}", *m.span()


def _lo_que_dura(_historia, texto):
    """«Un año, del 1 de marzo de 2026 al 28 de febrero de 2027»."""
    dias = [(m, dia) for m in FECHA.finditer(texto) if (dia := _dia(m))]
    if len(dias) != 2 or not HASTA.search(texto[: dias[1][0].start()]):
        return
    (primera, empieza), (ultima, acaba) = dias
    if acaba <= empieza:
        yield f"Acaba el {ultima[0]}, antes de empezar", *ultima.span()
        return
    duraciones = [(m, cuantos) for m in DURA.finditer(texto) if (cuantos := cuanto_es(m[1]))]
    if len(duraciones) != 1:
        return
    m, cuantos = duraciones[0]
    meses = round(cuantos * (12 if llano(m[2]).startswith("ano") else 1))
    if abs((acaba - fechas.dentro_de(empieza, meses)).days) > 1:
        yield f"Del {primera[0]} al {ultima[0]} no van «{m[0]}»", *m.span()


def _dia(m):
    try:
        return date(int(m[3]), MESES[m[2].lower()], int(m[1]))
    except ValueError:
        return None


def _valores(cifra):
    return cifras.valores_de(cifra.rstrip(".,"))


def _en_cifra(cuanto):
    return f"{cuanto:,.2f}".removesuffix(".00").replace(",", " ").replace(".", ",")

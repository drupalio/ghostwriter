"""Los datos de una carta, un manual o una noticia, comprobados sin IA contra los que ha dado el autor.

- Que no salga ninguno que él no haya dicho: una cifra, una fecha, un nombre, unas palabras entre comillas. Al modelo se
  le escapan.
- Que no falte ninguno de los suyos.
- Que no quede ningún hueco por rellenar: [número de contrato].

En un manual, la IA propone las medidas y los pasos, y el autor los comprueba: ahí no es un error, es algo pendiente.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from ghostwriter.catalogo.reglas import (
    DEJA_EL_HUECO,
    PROPON_MEDIDAS,
    SIN_NOVELAR,
    SOLO_LO_ACORDADO,
    SOLO_LO_QUE_TE_CUENTAN,
)
from ghostwriter.fuentes import cifras
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.aportado import COMPROBADO, DE_QUE_VA
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import Aviso, del_texto, frase_en, sitio
from ghostwriter.textos.lo_pedido import hay_pasos

NO_SE_CUENTAN = (COMPROBADO, DE_QUE_VA)  # los datos que empiezan así están para comprobar el texto
NO_LO_HAS_DICHO = "no lo has dicho"
POR_COMPROBAR = "por comprobar"
POR_RELLENAR = "por rellenar"
SIN_USAR = "sin usar"
# Con cualquiera de estas reglas, la IA no pone nada de su cosecha
TODO_SUYO = (DEJA_EL_HUECO, SOLO_LO_ACORDADO, SIN_NOVELAR, SOLO_LO_QUE_TE_CUENTAN)
HUECO = re.compile(r"(?<!\[)\[([^\[\]\n]{2,80})\](?![\](])")  # [tu nombre], y no [[una nota]] ni [un enlace](…)
CODIGO = re.compile(
    r"\S+@\S+\.\w+|\b(?:https?://|www\.)\S+|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d+/\d{4}\b|\b(?=\w*\d)(?=\w*[^\W\d_])[\w/-]{4,}\b"
)
DE_QUE = re.compile(  # «200 g», «30 días», «3 de marzo», «5 o 7 minutos»
    r"(?:\s?(?:[yoa]|-|–)\s?\d[\d.,]*)?\s?(?:%|°\s?C?|€|de [^\W\d_]+|[^\W\d_]{1,12})(?!\w)"
)
TIEMPO = "año|mes|semana|trimestre|curso|verano|otoño|invierno|primavera"
CUANDO = re.compile(  # «en septiembre», «el viernes», «desde el curso anterior»
    r"\b(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|sep?tiembre|octubre|noviembre|diciembre"
    r"|lunes|martes|miércoles|jueves|viernes|sábado|domingo|anteayer|ayer|anoche"
    rf"|(?:{TIEMPO})\s+(?:pasad[oa]|anterior|próxim[oa]|que\s+viene)|(?:pasad[oa]|próxim[oa])\s+(?:{TIEMPO}))\b",
    re.IGNORECASE,
)
MAYUSCULA = r"[A-ZÁÉÍÓÚÑ][\wáéíóúüñ]+"
NOMBRE = re.compile(rf"{MAYUSCULA}(?:\s+(?:(?:de|del|de la|de los|y)\s+)?{MAYUSCULA})*")
FIRMA = re.compile(rf",[ \t]*\n\s*({NOMBRE.pattern})\s*\Z")  # «Un saludo,» y, debajo, un nombre
QUIEN_HABLA = re.compile(r"(?:soy|me llamo|hablo)\b", re.I)  # en voz alta, ya se le ve: no tiene que decir su nombre
DEL_PROPIO_TEXTO = re.compile(
    r"\b(?:cl[áa]usula|apartado|cap[íi]tulo|parte|punto)s?\s+$", re.I
)  # «la cláusula 2» no es un dato
ENTRE_COMILLAS = re.compile(r"«([^«»\n]+)»|“([^“”\n]+)”|\"([^\"\n]+)\"")
SE_CITA = 4  # palabras entre comillas: menos puede ser un título, un apodo o una palabra dicha con retintín
EMPIEZA = re.compile(r"(?:^|[.?!…:;—«“\"(\n]|\d[.)]|[-*•])\s*[¿¡«“\"(]*$")  # detrás de esto, la mayúscula no dice nada
# Se escriben con mayúscula en una carta y no son datos
DE_CORTESIA = frozenset(
    """usted ustedes ud uds sr sra srta sres don dona dr dra senor senora senores estimado estimada estimados asunto atencion
    cliente departamento servicio atentamente saludo saludos cordialmente ref referencia fecha direccion nombre""".split()
)
# Al explicar algo salen sin que los haya dado nadie, y están bien
DE_TODOS = frozenset("sol luna tierra marte venus europa africa asia america oceania internet dios".split())
DE_LO_SUYO = re.compile(
    r"\b(?:mis?|me|yo|conmigo|nos|nosotr[oa]s|nuestr[oa]s?)\b[^,.;:]{0,30}", re.I
)  # «mi mujer y yo»
LO_HACEMOS = re.compile(r"\b(?!(?:vamos|sabemos|podemos|decimos|vemos|llamamos|tenemos|usamos)\b)\w+[aei]mos\b", re.I)
ENLAZAN = frozenset("de del la los las y el".split())
UNIDADES = {"g": "gramo", "gr": "gramo", "kg": "kilo", "l": "litro", "h": "hora", "min": "minuto", "°": "grado"}
UNIDADES |= {"°c": "grado", "€": "euro", "%": "por"}


class Marca(NamedTuple):
    """Algo del texto que tiene que venir del autor."""

    escrita: str
    desde: int
    hasta: int
    es: frozenset  # lo que vale una cifra, las palabras de un nombre o el código entero

    @property
    def es_cifra(self):
        return any(isinstance(cosa, float) for cosa in self.es)


def comprobar(historia, md):
    """[Aviso]"""
    if not historia.genero.informa:
        return []
    leido = anotaciones.en_blanco(md or "")
    return [
        *_huecos(historia, md or "", leido),
        *_los_que_sobran(historia, md or "", leido),
        *_los_que_faltan(historia, md or "", leido),
        *_los_pasos(historia, md or ""),
    ]


def _es_un_nombre(marca):
    """Una sola palabra con mayúscula: «Newton», «Andes». Con dos ya puede ser un experto que no existe."""
    return bool(re.fullmatch(MAYUSCULA, marca.escrita))


def _huecos(historia, md, leido):
    for papel, firmante in historia.firmantes.items():
        for m in HUECO.finditer(firmante.quien):
            yield Aviso(
                POR_RELLENAR, f"Falta un dato de «{papel}»: {m[1].strip()}", [firmante.hecho], cosas=(m[1].strip(),)
            )
    for parte, desde, hasta in partes.tramos(md):
        for m in HUECO.finditer(leido, desde, hasta):
            falta = m[1].strip()
            yield del_texto(POR_RELLENAR, f"Falta un dato: {falta}", parte, md, leido, *m.span(), cosas=(falta,))


def _los_que_sobran(historia, md, leido):
    suyos = _Suyos(historia)
    for parte, desde, hasta in partes.tramos(md):
        if la_ia_propone(historia.genero):
            medidas = [marca for marca in _medidas(leido[:hasta], desde) if not suyos.miden(marca)]
            if medidas:
                cosas = tuple(dict.fromkeys(marca.escrita for marca in medidas))
                estas = "esta medida" if len(cosas) == 1 else "estas medidas"
                motivo = f"Comprueba {estas}, que no {'está' if len(cosas) == 1 else 'están'} en tus datos: {_en_fila(cosas)}"
                donde = medidas[0][1:3]
                yield del_texto(POR_COMPROBAR, motivo, parte, md, leido, *donde, cosas=cosas)
            continue
        marcas = [*_dichos(leido[:hasta], desde), *_marcas(leido[:hasta], desde)]
        if sale_todo_del_autor(historia.genero):
            ocupado = {letra for marca in marcas for letra in range(marca.desde, marca.desde + len(marca.escrita))}
            marcas += [marca for marca in _pequenas(leido[:hasta], desde) if marca.desde not in ocupado]
        marcas = [marca for marca in marcas if not DEL_PROPIO_TEXTO.search(leido[desde : marca.desde])]
        nuevas = sorted((marca for marca in marcas if marca not in suyos), key=lambda marca: marca.desde)
        if not sale_todo_del_autor(historia.genero):  # explica: «Newton» puede estar bien, pero lo mira el autor
            nuevas = [marca for marca in nuevas if not marca.es <= DE_TODOS]
            nombres = [marca for marca in nuevas if _es_un_nombre(marca)]
            nuevas = [marca for marca in nuevas if marca not in nombres]
            if nombres:
                cosas = tuple(dict.fromkeys(marca.escrita for marca in nombres))
                motivo = f"Comprueba {_en_fila(cosas)}: {'lo' if len(cosas) == 1 else 'los'} ha puesto la IA"
                yield del_texto(POR_COMPROBAR, motivo, parte, md, leido, *nombres[0][1:3], cosas=cosas)
        for frase, juntas in _por_frases(leido, nuevas).items():
            cosas = tuple(dict.fromkeys(marca.escrita for marca in juntas))
            motivo = f"{_en_fila(cosas)} no {'sale' if len(cosas) == 1 else 'salen'} en los datos que has dado"
            yield Aviso(NO_LO_HAS_DICHO, motivo, [], parte, frase, sitio(md, *juntas[0][1:3]), cosas)


def _los_que_faltan(historia, md, leido):
    """Solo cuando está escrito donde tienen que salir: hasta entonces, no es que falte. Un dato que va dentro de una parte es
    de ella; los demás, de todo el texto."""
    escritas = {parte for parte, desde, hasta in partes.tramos(md) if leido[desde:hasta].strip()}
    acabado = bool(historia.escenas) and not set(historia.escenas) - escritas
    hay = _Dichas("\n".join([leido, *(firmante.quien for firmante in historia.firmantes.values())]))
    la_unica = next(iter(escritas)) if len(escritas) == 1 else None
    for dato, hecho in historia.aportado:
        parte = hecho.escena or la_unica
        if hecho.escena not in escritas if hecho.escena else not acabado:
            continue
        if dato.startswith(NO_SE_CUENTAN) or historia.genero.se_oye and QUIEN_HABLA.match(dato):
            continue
        faltan = tuple(dict.fromkeys(marca.escrita for marca in _marcas(dato) if marca not in hay))
        if faltan:
            yield Aviso(
                SIN_USAR,
                f"No has usado {_en_fila(faltan)}, que {'está' if len(faltan) == 1 else 'están'} en tus datos",
                [hecho],
                parte,
            )


def _los_pasos(historia, md):
    """Los de un manual los propone la IA, y quien lo lea los va a seguir: que estén bien solo lo puede decir el autor."""
    if not la_ia_propone(historia.genero):
        return
    comprobado = " ".join(dato for dato, _ in historia.aportado if dato.startswith(COMPROBADO))
    for parte, desde, hasta in partes.tramos(md):
        titulo = historia.escenas[parte].titulo if parte in historia.escenas else parte
        estos = f"los pasos de «{titulo}»"
        if hay_pasos(md[desde:hasta]) and estos not in comprobado:
            motivo = f"Comprueba {estos} uno a uno: la IA puede poner alguno mal o peligroso, y no lo sabe"
            yield Aviso(POR_COMPROBAR, motivo, [], parte, cosas=(estos,))


class _Dichas:
    """Las cifras, los nombres y los códigos que salen en un texto: `marca in dichas`."""

    def __init__(self, texto):
        self.valores = cifras.valores_de(texto)
        self.palabras = frozenset(re.findall(r"\w+", llano(texto)))
        self.junto = llano(texto)

    def __contains__(self, marca):
        if marca.es_cifra:
            return bool(marca.es & self.valores)
        return marca.es <= self.palabras or llano(marca.escrita) in self.junto


class _Suyos(_Dichas):
    """Los del autor: los que ha dado, y lo que él mismo dice al pedir el texto."""

    def __init__(self, historia):
        pide = [str(valor) for valor in historia.genero.pedido.values()]
        fichas = [f"{papel} {firmante.quien}" for papel, firmante in historia.firmantes.items()]
        if historia.vida:
            fichas += [historia.vida.quien, *(str(dia.year) for dia in _sus_dias(historia.vida))]
        datos = [dato for dato, _ in historia.aportado]
        texto = "\n".join([historia.titulo or "", historia.tesis or "", *pide, *fichas, *datos])
        super().__init__(texto)
        self.medidas = {medida for marca in _medidas(texto, 0) for medida in _que_mide(marca)}

    def miden(self, marca):
        """Si el autor ha dado esa cantidad de eso mismo: «4 personas» no da por buenas «4 patatas»."""
        return bool(_que_mide(marca) & self.medidas)


def _sus_dias(vida):
    """Los de una vida que se saben con su año."""
    return [desde for desde, hasta in filter(None, (vida.nace, vida.muere)) if desde.year == hasta.year]


def la_ia_propone(genero):
    """Si en esa clase de texto la IA puede poner medidas suyas, para que el autor las compruebe."""
    return PROPON_MEDIDAS.clave in genero.configuracion().reglas


def sale_todo_del_autor(genero):
    """Si no puede dar por cierto nada que no haya dicho él: en una carta la firma. En un artículo la IA explica cosas."""
    return any(regla.clave in genero.configuracion().reglas for regla in TODO_SUYO)


def mejor_que_falte(genero):
    """Si es peor que sobre una frase a que falte: una vida, un contrato o unas instrucciones con algo inventado no valen. En un
    artículo, solo lo que se cuenta del autor: lo demás lo explica la IA."""
    return not sale_todo_del_autor(genero) or any(
        regla.clave in genero.configuracion().reglas
        for regla in (SOLO_LO_ACORDADO, SIN_NOVELAR, SOLO_LO_QUE_TE_CUENTAN)
    )


def habla_del_autor(frase):
    """Si cuenta algo de quien firma: «mi madre ya no sale sola», «cerramos los lunes»."""
    return bool(DE_LO_SUYO.search(frase) or LO_HACEMOS.search(frase))


def como_habla(historia):
    """Un trozo de lo que ha contado en primera persona, «mi mujer y yo», o None: así se sabe que quien firma habla de lo suyo."""
    dichos = (DE_LO_SUYO.search(dato) for dato, _ in historia.aportado)
    return next((dicho[0].strip() for dicho in dichos if dicho), None)


def cifras_nuevas(historia, texto):
    """Las que hay en un texto y no ha dado el autor."""
    suyos = _Suyos(historia)
    return [marca.escrita for marca in _marcas(texto) if marca.es_cifra and marca not in suyos]


def sale_en(texto, donde):
    """Si todo lo que se puede comprobar de un texto está en otro."""
    hay = _Dichas(donde)
    return all(marca in hay for marca in _marcas(texto))


def tiene_algo(texto):
    """Si dice algo que se puede comprobar."""
    return bool(_marcas(texto))


def _marcas(texto, desde=0):
    """Las de un texto, en orden, desde un sitio."""
    codigos = [Marca(m[0].rstrip(".,;:)"), *m.span(), frozenset([llano(m[0])])) for m in CODIGO.finditer(texto, desde)]
    ocupado = {letra for codigo in codigos for letra in range(codigo.desde, codigo.hasta)}
    ocupado |= {letra for m in HUECO.finditer(texto, desde) for letra in range(*m.span())}
    marcas = [
        Marca(_con_lo_que_cuenta(texto, cifra), cifra.desde, cifra.hasta, cifra.valores)
        for cifra in cifras.en(texto)
        if cifra.desde >= desde and (cifra.es_dato or cifra.es_fecha) and cifra.desde not in ocupado
    ]
    ocupado |= {letra for marca in marcas for letra in range(marca.desde, marca.desde + len(marca.escrita))}
    cuando = [
        Marca(m[0], *m.span(), frozenset(re.findall(r"\w+", llano(m[0]))))
        for m in CUANDO.finditer(texto, desde)
        if m.start() not in ocupado
    ]
    ocupado |= {letra for marca in cuando for letra in range(marca.desde, marca.hasta)}
    marcas += [nombre for nombre in _nombres(texto, desde) if nombre.desde not in ocupado]
    return sorted([*codigos, *marcas, *cuando], key=lambda marca: marca.desde)


def _dichos(texto, desde):
    """Lo que alguien dice con sus palabras: si no las ha dado el autor, se las ha inventado la IA."""
    for m in ENTRE_COMILLAS.finditer(texto, desde):
        dicho = next(filter(None, m.groups())).strip(" .,;")
        palabras = re.findall(r"\w+", llano(dicho))
        if len(palabras) >= SE_CITA:
            yield Marca(dicho, *m.span(), frozenset(palabras))


def _medidas(texto, desde):
    """Todas las cantidades, también las pequeñas: «4 patatas» y «10 minutos» hay que comprobarlas igual."""
    leido = desde
    for cifra in cifras.en(texto):
        if cifra.desde < leido:
            continue
        escrita = _con_lo_que_cuenta(texto, cifra)
        leido = cifra.desde + len(escrita)
        yield Marca(escrita, cifra.desde, cifra.hasta, cifra.valores)


def _pequenas(texto, desde):
    """Las que se escriben con números: «10 kilómetros» es un dato; «dos veces», una manera de hablar."""
    puestos = {m.start(1) for m in re.finditer(r"(?m)^[ \t]*(\d+)[.)] ", texto)}  # los de una lista
    return [marca for marca in _medidas(texto, desde) if marca.escrita[0].isdigit() and marca.desde not in puestos]


def _que_mide(marca):
    """{(4, "patata")}: da igual que se escriba «200 g» o «200 gramos»."""
    unidad = llano(re.sub(r"^.*[\d.,]\s*", "", marca.escrita)).split()[-1:]
    return {(valor, UNIDADES.get(una, una.rstrip("s"))) for valor in marca.es for una in unidad or [""]}


def _con_lo_que_cuenta(texto, cifra):
    es_un_anio = cifra.es_fecha and cifra.hasta - cifra.desde == 4
    detras = None if es_un_anio else DE_QUE.match(texto, cifra.hasta)
    return texto[cifra.desde : detras.end() if detras else cifra.hasta]


def _nombres(texto, desde):
    """Los propios: con mayúscula donde no empieza una frase, y el de la firma. De «En Zaragoza» o «Luis Pérez», al empezar,
    lo que va detrás de la primera palabra, que lleva mayúscula de todas formas."""
    firma = FIRMA.search(texto, desde)
    for m in NOMBRE.finditer(texto, desde):
        inicio = m.start()
        firma_aqui = firma and firma.start(1) == inicio
        if not firma_aqui and EMPIEZA.search(texto[max(0, inicio - 12) : inicio]):
            detras = re.search(r"\s(?=[A-ZÁÉÍÓÚÑ])", m[0])
            if not detras:
                continue
            inicio += detras.end()
        nombre = texto[inicio : m.end()]
        if palabras := frozenset(re.findall(r"\w+", llano(nombre))) - ENLAZAN - DE_CORTESIA:
            yield Marca(nombre, inicio, m.end(), palabras)


def _por_frases(leido, marcas):
    juntas = {}
    for marca in marcas:
        juntas.setdefault(frase_en(leido, marca.desde), []).append(marca)
    return juntas


def _en_fila(cosas):
    return sintaxis.con_y(f"«{cosa}»" for cosa in cosas)

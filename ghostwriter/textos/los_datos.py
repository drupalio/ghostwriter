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

from ghostwriter.catalogo.reglas import DEJA_EL_HUECO, PROPON_MEDIDAS
from ghostwriter.fuentes import cifras
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.aportado import COMPROBADO
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import Aviso, en_que_frase, sitio
from ghostwriter.textos.lo_pedido import hay_pasos

NO_LO_HAS_DICHO = "no lo has dicho"
POR_COMPROBAR = "por comprobar"
POR_RELLENAR = "por rellenar"
SIN_USAR = "sin usar"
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
ENTRE_COMILLAS = re.compile(r"«([^«»\n]+)»|“([^“”\n]+)”|\"([^\"\n]+)\"")
SE_CITA = 4  # palabras entre comillas: menos puede ser un título, un apodo o una palabra dicha con retintín
EMPIEZA = re.compile(r"(?:^|[.?!…:;—«“\"(\n]|\d[.)]|[-*•])\s*[¿¡«“\"(]*$")  # detrás de esto, la mayúscula no dice nada
# Se escriben con mayúscula en una carta y no son datos
DE_CORTESIA = frozenset(
    """usted ustedes ud uds sr sra srta sres don dona dr dra senor senora senores estimado estimada estimados asunto atencion
    cliente departamento servicio atentamente saludo saludos cordialmente ref referencia fecha direccion nombre""".split()
)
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


def _huecos(_historia, md, leido):
    for parte, desde, hasta in partes.tramos(md):
        for m in HUECO.finditer(leido, desde, hasta):
            motivo = f"Falta un dato: {m[1].strip()}"
            yield Aviso(
                POR_RELLENAR, motivo, [], parte, _frase(leido, m.start()), sitio(md, *m.span()), (m[1].strip(),)
            )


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
                yield Aviso(POR_COMPROBAR, motivo, [], parte, _frase(leido, donde[0]), sitio(md, *donde), cosas)
            continue
        marcas = [*_dichos(leido[:hasta], desde), *_marcas(leido[:hasta], desde)]
        if sale_todo_del_autor(historia.genero):
            ocupado = {letra for marca in marcas for letra in range(marca.desde, marca.desde + len(marca.escrita))}
            marcas += [marca for marca in _pequenas(leido[:hasta], desde) if marca.desde not in ocupado]
        nuevas = sorted((marca for marca in marcas if marca not in suyos), key=lambda marca: marca.desde)
        for frase, juntas in _por_frases(leido, nuevas).items():
            cosas = tuple(dict.fromkeys(marca.escrita for marca in juntas))
            motivo = f"{_en_fila(cosas)} no {'sale' if len(cosas) == 1 else 'salen'} en los datos que has dado"
            yield Aviso(NO_LO_HAS_DICHO, motivo, [], parte, frase, sitio(md, *juntas[0][1:3]), cosas)


def _los_que_faltan(historia, md, leido):
    """Solo cuando está todo escrito: hasta entonces, no es que falte."""
    escritas = {parte for parte, desde, hasta in partes.tramos(md) if leido[desde:hasta].strip()}
    if not historia.escenas or set(historia.escenas) - escritas:
        return
    hay = _Dichas(leido)
    parte = next(iter(escritas)) if len(escritas) == 1 else None
    for dato, hecho in historia.aportado:
        if dato.startswith(COMPROBADO) or historia.genero.se_oye and QUIEN_HABLA.match(dato):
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
        texto = "\n".join(
            [historia.titulo or "", historia.tesis or "", *pide, *(dato for dato, _ in historia.aportado)]
        )
        super().__init__(texto)
        self.medidas = {medida for marca in _medidas(texto, 0) for medida in _que_mide(marca)}

    def miden(self, marca):
        """Si el autor ha dado esa cantidad de eso mismo: «4 personas» no da por buenas «4 patatas»."""
        return bool(_que_mide(marca) & self.medidas)


def la_ia_propone(genero):
    """Si en esa clase de texto la IA puede poner medidas suyas, para que el autor las compruebe."""
    return PROPON_MEDIDAS.clave in genero.configuracion().reglas


def sale_todo_del_autor(genero):
    """Si no puede dar por cierto nada que no haya dicho él: en una carta la firma. En un artículo la IA explica cosas."""
    return DEJA_EL_HUECO.clave in genero.configuracion().reglas


def cifras_nuevas(historia, texto):
    """Las que hay en un texto y no ha dado el autor."""
    suyos = _Suyos(historia)
    return [marca.escrita for marca in _marcas(texto) if marca.es_cifra and marca not in suyos]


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
    detras = DE_QUE.match(texto, cifra.hasta)
    return texto[cifra.desde : detras.end() if detras else cifra.hasta]


def _nombres(texto, desde):
    """Los propios: con mayúscula donde no empieza una frase, y el de la firma."""
    firma = FIRMA.search(texto, desde)
    for m in NOMBRE.finditer(texto, desde):
        palabras = frozenset(re.findall(r"\w+", llano(m[0]))) - ENLAZAN - DE_CORTESIA
        firma_aqui = firma and firma.start(1) == m.start()
        if palabras and (firma_aqui or not EMPIEZA.search(texto[max(0, m.start() - 12) : m.start()])):
            yield Marca(m[0], *m.span(), palabras)


def _por_frases(leido, marcas):
    juntas = {}
    for marca in marcas:
        juntas.setdefault(_frase(leido, marca.desde), []).append(marca)
    return juntas


def _frase(leido, posicion):
    """La de su renglón: en una carta o en una lista, un renglón no sigue en el de abajo."""
    inicio, fin = leido.rfind("\n", 0, posicion) + 1, leido.find("\n", posicion)
    return en_que_frase(leido[inicio : None if fin < 0 else fin], posicion - inicio)


def _en_fila(cosas):
    return sintaxis.con_y(f"«{cosa}»" for cosa in cosas)

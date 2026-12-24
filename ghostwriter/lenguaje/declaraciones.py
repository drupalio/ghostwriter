"""Las fichas de la teoría: lo que se declara antes de las escenas (personajes, lugares, secretos, reglas…)."""

from __future__ import annotations

from ghostwriter.lenguaje import datos, fechas, sintaxis
from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.lenguaje.modelo import ErrorGhost, Escena
from ghostwriter.lenguaje.vocabulario import BASICOS, DOMINIOS, EFECTOS, RESERVADAS


def leer(historia, verbo, args, hecho):
    if verbo not in FICHAS:
        raise ErrorGhost(f"no entiendo «{verbo}» fuera de una escena")
    FICHAS[verbo](historia, args, hecho)


def _historia(historia, args, _hecho):
    sintaxis.exigir(len(args) == 1, 'historia "título"')
    historia.titulo = args[0]


def _manuscrito(historia, args, hecho):
    sintaxis.exigir(
        len(args) == 1 or len(args) == 3 and args[1] == "desde" and args[2].lower().endswith(".docx"),
        'manuscrito "archivo.md" [desde "original.docx"]',
    )
    historia.manuscrito = (args[0], hecho)
    historia.origen = args[2] if len(args) == 3 else None


def _personaje(historia, args, hecho):
    forma = "personaje NOMBRE [nace FECHA] [PROPIEDAD VALOR…]"
    sintaxis.exigir(args, forma)
    nombre, resto, nace = args[0], args[1:], None
    if resto[:1] == ["nace"]:
        sintaxis.exigir(len(resto) >= 2, forma)
        nace, resto = fechas.tomar_periodo(resto[1:])
    propiedades, valores = resto[::2], resto[1::2]
    sintaxis.exigir(
        len(propiedades) == len(valores) and all(p in historia.propiedades for p in propiedades),
        forma + " (propiedades declaradas)",
    )
    sintaxis.nuevo(nombre, historia.personajes, "personaje")
    historia.personajes[nombre] = (*fechas.leer_periodo(nace), hecho) if nace else None
    for propiedad, valor in zip(propiedades, valores):
        datos.leer_propiedad(historia, None, propiedad, [nombre, valor], hecho)


def _tipo(historia, args, _hecho):
    nombre = args[0].rstrip(":") if args else ""
    valores = [x for x in args[1:] if x not in (":=", ":", "|", "=")]
    forma = "tipo Nombre := valor | valor | …"
    sintaxis.exigir(nombre[:1].isupper() and valores, forma + " (con mayúscula, como Color)")
    sintaxis.nuevo(nombre, {**historia.tipos, **dict.fromkeys(BASICOS)}, "tipo")
    sintaxis.exigir(len(set(valores)) == len(valores), "valores distintos")
    historia.tipos[nombre] = valores


def _propiedad(historia, args, hecho):
    """Una «propiedad» no cambia sola; hace falta un «cambia» que lo diga."""
    _declarar_propiedad(historia, "propiedad", args, hecho)


def _estado(historia, args, hecho):
    """Un «estado» cambia cuando la historia lo cuenta."""
    _declarar_propiedad(historia, "estado", args, hecho)


def _declarar_propiedad(historia, verbo, args, hecho):
    partes = [x.rstrip(":") for x in args if x not in (":", "→", "->")]
    sintaxis.exigir(len(partes) == 3 and partes[1] in DOMINIOS, f"{verbo} nombre : Personaje|Lugar|Objeto → Tipo")
    nombre, dominio, tipo = partes
    sintaxis.exigir(nombre not in RESERVADAS, f"«{nombre}» ya es una palabra del lenguaje: elige otro nombre")
    sintaxis.nuevo(nombre, historia.propiedades, "propiedad")
    if tipo not in BASICOS:
        sintaxis.conocido(tipo, historia.tipos, "tipo")
    historia.propiedades[nombre] = (dominio, tipo, verbo == "estado", hecho)


def _lugar(historia, args, _hecho):
    sintaxis.exigir(len(args) == 1 or len(args) == 3 and args[1] == "en", "lugar NOMBRE [en LUGAR]")
    sintaxis.nuevo(args[0], historia.lugares, "lugar")
    historia.lugares[args[0]] = sintaxis.conocido(args[2], historia.lugares, "lugar") if len(args) == 3 else None


def _viaje(historia, args, _hecho):
    sintaxis.exigir(len(args) == 3, "viaje LUGAR LUGAR DURACIÓN")
    de, a = (sintaxis.conocido(lugar, historia.lugares, "lugar") for lugar in args[:2])
    historia.viajes.append((de, a, fechas.leer_duracion(args[2])))


def _secreto(historia, args, hecho):
    _con_abierto(historia, "secreto", historia.secretos, 'secreto NOMBRE "descripción"', args, hecho)


def _hilo(historia, args, hecho):
    _con_abierto(historia, "hilo", historia.hilos, 'hilo NOMBRE "promesa o pregunta"', args, hecho)


def _con_abierto(historia, clase, tabla, forma, args, hecho):
    """Un secreto o un hilo, que puede quedar sin resolver a propósito: … abierto "motivo"."""
    sintaxis.exigir(len(args) == 2 or len(args) == 4 and args[2] == "abierto", forma + ' [abierto "motivo"]')
    nombre, texto = args[:2]
    sintaxis.nuevo(nombre, tabla, clase)
    tabla[nombre] = texto
    historia.fichas[clase, nombre] = hecho
    if len(args) == 4:
        historia.abiertos[clase, nombre] = args[3]


def _suceso(historia, args, hecho):
    _con_texto(historia, "suceso", historia.posibles, 'suceso NOMBRE "qué pasa"', args, hecho)


def _institucion(historia, args, hecho):
    _con_texto(historia, "institucion", historia.instituciones, 'institucion NOMBRE "qué es"', args, hecho)


def _tema(historia, args, hecho):
    _con_texto(historia, "tema", historia.temas, 'tema NOMBRE "de qué trata"', args, hecho)


def _con_texto(historia, clase, tabla, forma, args, hecho):
    sintaxis.exigir(len(args) == 2, forma)
    nombre, texto = args
    sintaxis.nuevo(nombre, tabla, clase)
    tabla[nombre] = texto
    historia.fichas[clase, nombre] = hecho


def _narra(historia, args, hecho):
    sintaxis.exigir(len(args) == 1 and historia.narra is None, "un solo «narra PERSONAJE» para todo el libro")
    historia.narra = (sintaxis.conocido(args[0], historia.personajes, "personaje"), hecho)


def _regla(historia, args, hecho):
    corte = next((i for i, x in enumerate(args) if x in EFECTOS), 0)
    causas, efecto = args[:corte], args[corte + 1 : corte + 2]
    sintaxis.exigir(
        corte % 2 == 1 and len(args) in (corte + 2, corte + 3) and all(x == "y" for x in causas[1::2]),
        'regla SUCESO [y SUCESO…] causa|puede|impide SUCESO ["explicación"]',
    )
    causas = [sintaxis.conocido(x, historia.posibles, "suceso") for x in causas[::2]]
    sintaxis.conocido(efecto[0], historia.posibles, "suceso")
    sintaxis.exigir(efecto[0] not in causas, "un efecto distinto de sus causas")
    explicacion = args[corte + 2] if len(args) > corte + 2 else None
    historia.reglas.append((causas, args[corte], efecto[0], explicacion, hecho))


def _objeto(historia, args, hecho):
    sintaxis.exigir(
        len(args) == 1 or len(args) == 3 and args[1] in ("de", "en"), "objeto NOMBRE [de PERSONAJE | en LUGAR]"
    )
    nombre, donde = args[0], None
    sintaxis.nuevo(nombre, historia.objetos, "objeto")
    historia.fichas["objeto", nombre] = hecho
    if len(args) == 3 and args[1] == "de":
        donde = ("persona", sintaxis.conocido(args[2], historia.personajes, "personaje"))
    elif len(args) == 3:
        donde = ("lugar", sintaxis.conocido(args[2], historia.lugares, "lugar"))
    historia.objetos[nombre] = donde


def _sabe(historia, args, hecho):
    sintaxis.exigir(len(args) == 2 or len(args) >= 4 and args[2] == "desde", "sabe PERSONAJE SECRETO [desde FECHA]")
    personaje = sintaxis.conocido(args[0], historia.personajes, "personaje")
    secreto = sintaxis.conocido(args[1], historia.secretos, "secreto")
    if len(args) == 2:  # desde siempre
        historia.sabidos.append((personaje, secreto, hecho))
        return
    # Desde una fecha: es un trasfondo de una línea, en el que se entera.
    primero, ultimo = fechas.leer_periodo(args[3:])
    ident = f"sabe-{personaje}-{secreto}"
    sintaxis.nuevo(ident, historia.trasfondos, "«sabe … desde»")
    hecho.escena = ident
    trasfondo = historia.trasfondos[ident] = Escena(ident, f"{personaje} se entera", hecho, fuera=True)
    trasfondo.cuando = (primero.toordinal() * DIA, (ultimo.toordinal() + 1) * DIA - 1, hecho)
    trasfondo.saberes.append(("descubre", personaje, secreto, [], hecho))


def _pendiente(historia, args, hecho):
    sintaxis.exigir(len(args) == 1, 'pendiente "texto"')
    historia.pendientes.append((args[0], hecho))


def _relacion(historia, args, hecho):
    sintaxis.exigir(len(args) == 3, 'relacion PERSONAJE "hermana de" PERSONAJE')
    a, relacion, b = args
    quienes = {**historia.personajes, **historia.instituciones}
    sintaxis.conocido(a, quienes, "personaje")
    sintaxis.conocido(b, quienes, "personaje")
    sintaxis.exigir(a != b, "dos personajes distintos")
    historia.relaciones.append((a, relacion, b, hecho))


FICHAS = {
    "historia": _historia,
    "manuscrito": _manuscrito,
    "personaje": _personaje,
    "tipo": _tipo,
    "propiedad": _propiedad,
    "estado": _estado,
    "lugar": _lugar,
    "viaje": _viaje,
    "secreto": _secreto,
    "hilo": _hilo,
    "suceso": _suceso,
    "institucion": _institucion,
    "tema": _tema,
    "narra": _narra,
    "regla": _regla,
    "objeto": _objeto,
    "sabe": _sabe,
}
# Estas valen también dentro de una escena
EN_CUALQUIER_SITIO = {"pendiente": _pendiente, "relacion": _relacion}

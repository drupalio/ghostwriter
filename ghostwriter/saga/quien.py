"""Quién es quién entre los libros, y quién podría ser otro con el mismo nombre."""

from __future__ import annotations

import re
from datetime import date

from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.fechas import DIA
from ghostwriter.saga.formato import DEL_LIBRO, TRATOS

# Lo que puede ser lo mismo en varios libros: tipo -> cómo sacarlo de una historia, {nombre: lo que dice de él}
COMPARTE = {
    "personaje": lambda historia: dict.fromkeys(historia.personajes, ""),
    "lugar": lambda historia: dict.fromkeys(historia.lugares, ""),
    "objeto": lambda historia: dict.fromkeys(historia.objetos, ""),
    "secreto": lambda historia: historia.secretos,
    "hilo": lambda historia: historia.hilos,
}
CRIATURA, ANCIANO = 5, 100  # con menos o más años que estos, quizá no es quien dice el otro libro
APELLIDO = r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]{2,}"


# La tabla de quién es quién


def quien_es_quien(saga, historias, mundo=None):
    """{tipo: [fila]}: cada personaje, lugar… de los libros de un mundo, y cómo se llama en cada uno. `historias`:
    {número de libro: su historia leída}. En cada fila, «parecido» es otra que quizá sea la misma con otro nombre."""
    mundo = mundo or saga.mundos()[0]
    leidos = [
        (libro.numero, historias[libro.numero])
        for libro in saga.libros
        if libro.mundo == mundo and historias.get(libro.numero) is not None
    ]
    return {tipo: _filas(saga, leidos, tipo) for tipo in COMPARTE}


def _filas(saga, leidos, tipo):
    filas = {}
    for numero, historia in leidos:
        for nombre, dice in COMPARTE[tipo](historia).items():
            ident = saga.en_libro(nombre, numero)
            fila = filas.setdefault(
                ident,
                {
                    "id": ident,
                    "nombre": DEL_LIBRO.sub("", ident),
                    "dice": dice,
                    "libros": {},
                    "distinto": numero if nombre in saga.distintos.get(numero, ()) else None,
                    "parecido": None,
                    "tambien": [],
                },
            )
            fila["libros"].setdefault(numero, []).append(nombre)
            if tipo == "personaje":
                fila["tambien"] += [
                    [numero, otro if nombre == uno else uno]
                    for uno, otro, _ in historia.identidades
                    if nombre in (uno, otro)
                ]
    for fila in filas.values():
        iguales = [otra["nombre"] for otra in filas.values() if _quiza_la_misma(fila, otra, tipo)]
        fila["parecido"] = iguales[0] if len(iguales) == 1 else None
    return list(filas.values())


def _quiza_la_misma(fila, otra, tipo):
    """Se llaman parecido, no salen juntas en ningún libro y nadie ha dicho que sean distintas."""
    if fila is otra or fila["distinto"] is not None or otra["distinto"] is not None:
        return False
    if set(fila["libros"]) & set(otra["libros"]):
        return False
    return any(_parecidos(uno, otro, tipo) for uno in _nombres(fila) for otro in _nombres(otra))


def _nombres(fila):
    return {fila["nombre"]}.union(*fila["libros"].values())


def _parecidos(uno, otro, tipo):
    """«Tomás» y «Tomas», «Clara» y «Clara Ibarra»: uno es el otro sin tildes o, si es alguien, el otro y algo más
    («Casa» y «Casa de Otilia», en cambio, son dos sitios)."""
    uno, otro = (set(re.findall(r"\w+", sintaxis.llano(nombre))) - TRATOS for nombre in (uno, otro))
    if not uno or not otro:
        return False
    return uno == otro or tipo == "personaje" and (uno <= otro or otro <= uno)


# Los que se llaman igual y quizá no son la misma persona


def tocayos(unida, nucleo, historias, prosas=None):
    """Personajes de libros distintos que se llaman igual y quizá no son la misma persona: [(nombre, libro, motivo,
    escena o None)]. No es un error: es una pregunta para el escritor. Hay dos pistas, y solo si nadie lo ha dicho ya:
    la edad y el apellido. `historias`: {número de libro: su historia leída}. `prosas`: {número de libro: su texto sin
    anotaciones}."""
    dudas = {}  # (nombre, libro) -> (motivo, escena)
    for nombre, libros in _repetidos(unida, historias).items():
        seguros = {numero for numero in libros if nombre in unida.saga.seguros.get(numero, ())}
        nacen = {numero: historias[numero].personajes[nombre] for numero in libros}
        por_edad = _por_edad(unida, nucleo, nombre, nacen, seguros)
        apellidos = {numero: _apellidos(nombre, (prosas or {}).get(numero)) for numero in libros}
        for numero, motivo, escena in [*por_edad, *_por_apellido(nombre, apellidos)]:
            if numero not in seguros:
                dudas.setdefault((nombre, numero), (motivo, escena))
    return [(*quien, *duda) for quien, duda in dudas.items()]


def _repetidos(unida, historias):
    """{nombre: [libros donde sale y nadie ha dicho que sea otro]}, de los que salen en más de uno."""
    donde = {}
    for libro in unida.libros:
        for nombre in historias[libro.numero].personajes:
            if nombre not in unida.saga.distintos.get(libro.numero, ()):
                donde.setdefault(nombre, []).append(libro.numero)
    return {nombre: libros for nombre, libros in donde.items() if len(libros) > 1}


def _por_edad(unida, nucleo, nombre, nacen, seguros):
    """Un libro lo saca sin decir cuándo nació y, según otro, sería una criatura o pasaría de los cien años.
    `nacen`: {libro: (desde, hasta, hecho), o None si no lo dice}."""
    dichos = [numero for numero, nace in nacen.items() if nace]
    if not dichos:
        return
    dice = min(dichos)
    desde, hasta, _ = nacen[dice]
    en_la_saga = unida.saga.nombre(nombre)
    for numero in nacen:
        if nacen[numero] or numero in seguros:
            continue
        for ident in nucleo.cronologia:
            escena = nucleo.historia.escenas.get(ident)
            if unida.libro_de(ident) != numero or not escena or en_la_saga not in escena.presentes:
                continue
            dias = nucleo.extremos(nucleo.inicio[ident])
            rara = _edad_rara(_anios(hasta, dias[0]), _anios(desde, dias[1])) if dias else None
            if rara:
                yield numero, f"{nombre} {rara} en la escena {ident}, si nació cuando dice el libro {dice}", ident
                break


def _edad_rara(menos, mas):
    """«tendría 3 años», si entre `menos` y `mas` no hay una edad que no extrañe."""
    if mas == 0:
        return "no llegaría al año"
    if 0 < mas < CRIATURA:
        return f"tendría {mas} {'año' if mas == 1 else 'años'}"
    return f"tendría {menos} años" if menos > ANCIANO else None


def _anios(nace, minuto):
    dia = date.fromordinal(minuto // DIA)
    return dia.year - nace.year - ((dia.month, dia.day) < (nace.month, nace.day))


def _por_apellido(nombre, apellidos):
    """En un libro el texto lo llama Rodrigo Peña y en otro, Rodrigo Montealbán. `apellidos`: {libro: los que dice}."""
    dichos = {numero: suyos for numero, suyos in apellidos.items() if suyos}
    raros = [
        numero
        for numero, suyos in dichos.items()
        if not suyos & set().union(*(de_otro for otro, de_otro in dichos.items() if otro != numero))
    ]
    if len(raros) == len(dichos):  # ninguno coincide: el primero se da por bueno
        raros = raros[1:]
    for numero in raros:
        otro = next(otro for otro in dichos if otro != numero)
        motivo = (
            f"En el libro {numero} es {nombre} {min(dichos[numero])} y en el libro {otro}, {nombre} {min(dichos[otro])}"
        )
        yield numero, motivo, None


def _apellidos(nombre, prosa):
    """Los apellidos que el texto le pone a un nombre de pila."""
    if not prosa or " " in nombre:
        return set()
    return set(re.findall(rf"(?<!\w){re.escape(nombre)} ({APELLIDO})(?!\w)", prosa))

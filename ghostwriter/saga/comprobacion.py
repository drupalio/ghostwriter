"""Lo que solo se ve con los libros juntos."""

from __future__ import annotations

from dataclasses import dataclass

from ghostwriter.saga import antecedentes, referencias
from ghostwriter.saga.formato import ESCENA_SAGA
from ghostwriter.saga.quien import COMPARTE

SEPARALOS = "Si solo se llaman igual y no son lo mismo, sepáralos en «Quién es quién»"


@dataclass
class Aviso:
    clase: str  # choque | hueco | abierto | estado | distinto
    tipo: str
    motivo: str  # con las escenas como L2-3: legible() lo pasa a palabras
    sitios: list  # [(libro, línea en ese libro, escena en ese libro o None)]
    escena: str | None = None  # escena de la saga (L2-3) donde mirarlo

    def libros(self):
        """Los libros de los que habla: por sus hechos o por las escenas que nombra."""
        return {libro for libro, _, _ in self.sitios} | {int(m[1]) for m in ESCENA_SAGA.finditer(self.motivo)}


def quiza_tocayos(aviso):
    """¿Podría ser que dos libros llamen igual a cosas distintas? Quien vuelve después de morir, una edad que no cuadra
    o dos fichas que no coinciden."""
    if len({libro for libro, _, _ in aviso.sitios}) < 2:
        return False
    if aviso.clase == "distinto":
        return aviso.motivo.lstrip("«").split(" ", 1)[0] in COMPARTE
    return aviso.clase == "choque" and aviso.tipo in ("vida", "edad")


# Lo que cada libro ve solo


def lo_que_ve(nucleo):
    """Lo que un libro avisa por su cuenta: para no repetirlo en la saga."""
    return (
        {choque.regla.motivo for choque in nucleo.conflictos}
        | {texto for texto, _ in nucleo.sin_explicar}
        | {texto for texto, _ in nucleo.abiertos}
    )


def resueltos(unida, nucleo, numero, solo):
    """Lo que un libro deja sin explicar o sin cerrar cuando se lee solo, y los demás explican: {motivo}. `solo`: el
    núcleo de ese libro sin los demás."""
    quedan = [("hueco", *x) for x in nucleo.sin_explicar] + [("abierto", *x) for x in nucleo.abiertos]
    sitios = {(clase, *unida.mapa[hecho.linea]) for clase, _, hecho in quedan if hecho.linea in unida.mapa}
    motivos = {referencias.legible(texto, unida.titulos, numero) for _, texto, _ in quedan}
    de_solo = [("hueco", *x) for x in solo.sin_explicar] + [("abierto", *x) for x in solo.abiertos]
    return {
        texto for clase, texto, hecho in de_solo if texto not in motivos and (clase, numero, hecho.linea) not in sitios
    }


# Lo que se ve con todos juntos


def comprobar(unida, nucleo, solos=None):
    """Los avisos de la saga. `solos`: {número de libro: lo_que_ve(su núcleo a solas)}, para no repetir lo que cada
    libro ya avisa por su cuenta."""
    avisos = [aviso for aviso in _del_nucleo(unida, nucleo) if _es_nuevo(aviso, unida, solos or {})]
    avisos += _lo_que_dan_por_hecho(unida, nucleo)
    for motivo, sitios in unida.distintos:
        avisos.append(Aviso("distinto", "declaración", motivo, [(*sitio, None) for sitio in sitios]))
    return avisos


def _del_nucleo(unida, nucleo):
    def sitios(hechos):
        en_libro = lambda hecho: (referencias.de_escena(hecho.escena) or (None, None))[1]
        return [(*unida.mapa[hecho.linea], en_libro(hecho)) for hecho in hechos if hecho.linea in unida.mapa]

    for choque in nucleo.conflictos:
        regla = choque.regla
        escena = regla.escenas[0] if regla.escenas else None
        yield Aviso("choque", regla.tipo, regla.motivo, sitios(choque.hechos), escena)
    for clase, tipo, lista in (
        ("hueco", "sin explicar", nucleo.sin_explicar),
        ("abierto", "abierto", nucleo.abiertos),
    ):
        for texto, hecho in lista:
            escena = hecho.escena if unida.libro_de(hecho.escena) else None
            yield Aviso(clase, tipo, texto, sitios([hecho]), escena)


def _es_nuevo(aviso, unida, solos):
    """Lo dicen hechos de varios libros, nombra escenas de otro libro, o ese libro solo no lo ve."""
    libros = aviso.libros()
    if len(libros) != 1:
        return True
    (libro,) = libros
    return libro not in solos or referencias.legible(aviso.motivo, unida.titulos, libro) not in solos[libro]


def _lo_que_dan_por_hecho(unida, nucleo):
    """Lo que un libro dice de cómo están las cosas al empezar, si los anteriores no las dejaron así."""
    avisos = []
    for numero, linea, verbo, args in unida.esperados:
        escenas = antecedentes.comienzos(unida, nucleo, numero)
        falla = escenas and FALLAS[verbo](unida, nucleo, numero, escenas, args)
        if falla:
            motivo = f"Al empezar el libro {numero}, «{unida.titulos[numero]}», {falla}"
            avisos.append(Aviso("estado", verbo, motivo, [(numero, linea, None)], escenas[0]))
    return avisos


def _falla_sabe(_unida, nucleo, _numero, escenas, args):
    quien, secreto = args
    if any((quien, secreto) in antecedentes.sabe_al_empezar(nucleo, escena) for escena in escenas):
        return None
    return f"{quien} no sabe «{nucleo.historia.secretos.get(secreto, secreto)}», pero el libro lo da por sabido"


def _falla_objeto(_unida, nucleo, _numero, escenas, args):
    objeto, donde, quien = args
    lo_llevan = [
        [personaje for personaje, x in nucleo.situacion.get(escena, {}).items() if objeto in x.get("lleva", [])]
        for escena in escenas
    ]
    lleva = f"{lo_llevan[0][0]} lleva «{objeto}»" if lo_llevan[0] else f"nadie lleva «{objeto}»"
    if donde == "de" and not any(quien in personajes for personajes in lo_llevan):
        return f"{lleva}, pero el libro dice que es de {quien}"
    if donde == "en" and all(lo_llevan):
        return f"{lleva}, pero el libro dice que está en {quien}"
    return None


def _falla_vinculo(unida, nucleo, numero, _escenas, args):
    a, b, *medidas = args
    antes = antecedentes.ultimo(nucleo.historia.vinculos, lambda x: x[:2] == (a, b), unida, numero)
    valores = antes[2] if antes else {}
    distintos = [
        f"{medida} {valores[medida]}, no {valor}"
        for medida, valor in zip(medidas[::2], medidas[1::2])
        if medida in valores and str(valores[medida]) != valor
    ]
    return f"{a} y {b} tienen {', '.join(distintos)}" if distintos else None


def _falla_dato(unida, nucleo, numero, _escenas, args):
    quien, cual, valor = args
    antes = antecedentes.ultimo(nucleo.historia.datos, lambda x: x[1:3] == (quien, cual), unida, numero)
    if not antes or antes[3] == valor:
        return None
    return f"«{cual}» de {quien} es «{antes[3]}», pero el libro dice «{valor}»"


FALLAS = {"sabe": _falla_sabe, "objeto": _falla_objeto, "vinculo": _falla_vinculo, "dato": _falla_dato}

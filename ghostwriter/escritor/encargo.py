"""El plan de cada escena, leído del .ghost y contado para el modelo."""

from __future__ import annotations

import re

from ghostwriter.lenguaje import sintaxis


def comentarios(ghost):
    """{nombre: descripción} de los comentarios «# Nombre: texto», y la idea."""
    return {m[1]: m[2].strip() for m in re.finditer(r"(?m)^#\s*([\w]+):\s*(.+)$", ghost)}


def bloque(ghost, escena):
    """Las líneas con sangría bajo «escena N "título"»: sus comentarios y sus «debe»."""
    m = re.search(rf"(?m)^[ \t]*escena[ \t]+{re.escape(str(escena))}(?![\w.]).*$", ghost)
    if not m:
        return {}
    datos = {}
    for linea in ghost[m.end() :].split("\n")[1:]:
        if linea.strip() and not linea[:1].isspace():
            break
        c = re.match(r"\s*#\s*(cuando|qué pasa|que pasa|estribillo):\s*(.+)$", linea)
        if c:
            datos["que_pasa" if c[1].startswith("qu") else c[1]] = c[2].strip()
    return datos


EN_SU_FRASE = ("cita",)  # no valen para toda la escena: van pegadas a lo que respaldan


def anotar(historia, ghost, escena):
    """Las líneas «::» de una escena, sacadas del plan: cuándo pasa y cada uno de sus «debe»."""
    lineas = []
    cuando = bloque(ghost, escena).get("cuando")
    if cuando:
        lineas.append(f":: cuando {cuando}")
    for piezas, hecho in historia.escenas[escena].debe:
        if piezas[0] in EN_SU_FRASE:
            continue
        lineas.append(":: " + re.sub(r"^\s*debe\s+", "", hecho.texto).strip())
    return lineas


def como_escrita(historia, ghost, escena):
    """Las líneas «::» de una escena que ya cumpliera su plan, citas incluidas."""
    ideas = [historia.ideas[piezas[1]] for piezas, _ in historia.escenas[escena].debe if piezas[0] == "sostiene"]
    citas = [f":: cita {' '.join(map(sintaxis.entrecomillar, idea.notas))}" for idea in ideas if idea.notas]
    return [*anotar(historia, ghost, escena), *citas]


def explicar(piezas, historia, describe):
    """Un «debe» contado para el modelo que escribe la prosa. `describe`: {nombre: qué es}."""
    verbo, args = piezas[0], list(piezas[1:])
    if verbo not in EXPLICA:
        return " ".join(piezas)
    return EXPLICA[verbo](_Nombres(historia, describe), args)


class _Nombres:
    """Lo que hay detrás de cada nombre corto."""

    def __init__(self, historia, describe):
        self.historia, self.describe = historia, describe

    def secreto(self, nombre):
        return f"«{self.historia.secretos.get(nombre, nombre)}»"

    def intriga(self, nombre):
        return f"«{self.historia.hilos.get(nombre, nombre)}»"

    def objeto(self, nombre):
        return f"{nombre} ({self.describe[nombre]})" if nombre in self.describe else nombre


def _tras(palabra, args):
    """Lo que va detrás de una palabra: en «revela Ana robo a Luis», tras «a», Luis."""
    return args[args.index(palabra) + 1] if palabra in args[:-1] else "?"


def _abre(nombres, args):
    return (
        f"Nace en el lector esta intriga, sin responderla: {nombres.intriga(args[0])}. Que surja de lo que pasa; no la "
        "escribas con esas palabras."
    )


def _version(nombres, args):
    if len(args) > 2:
        return f"{args[0]} le cuenta a {', '.join(args[4:]) or 'quien lee'} algo que no es la verdad: «{args[2]}»."
    return f"{args[0]} cuenta algo que no es la verdad sobre esto: {nombres.secreto(args[1])}."


EXPLICA = {
    "abre": _abre,
    "avanza": lambda nombres, args: (
        f"La intriga {nombres.intriga(args[0])} da un paso (una pista, una duda nueva), sin resolverse."
    ),
    "cierra": lambda nombres, args: f"Queda respondida, con claridad, la intriga {nombres.intriga(args[0])}.",
    "revela": lambda nombres, args: (
        f"{args[0]} le cuenta a {_tras('a', args)}, con sus palabras, esto: {nombres.secreto(args[1])}."
    ),
    "descubre": lambda nombres, args: f"{args[0]} descubre, con sus propios ojos, esto: {nombres.secreto(args[1])}.",
    "version": _version,
    "narra": lambda nombres, args: f"La escena se cuenta por los ojos de {args[0]}: solo lo que ve, oye y sabe.",
    "trata": lambda nombres, args: f"De fondo, el tema: {sintaxis.con_y(args)}.",
    "mismo": lambda nombres, args: f"Se descubre que {sintaxis.con_y(args[:2])} son la misma persona.",
    "menciona": lambda nombres, args: f"{args[0]} deja ver que sabe esto: {nombres.secreto(args[1])}.",
    "coge": lambda nombres, args: f"{args[0]} coge {nombres.objeto(args[1])}.",
    "usa": lambda nombres, args: f"{args[0]} usa {nombres.objeto(args[1])}.",
    "da": lambda nombres, args: f"{args[0]} le da {nombres.objeto(args[1])} a {_tras('a', args)}.",
    "deja": lambda nombres, args: (
        f"{args[0]} deja {nombres.objeto(args[1])}" + (f" en {_tras('en', args)}." if "en" in args else ".")
    ),
    "muestra": lambda nombres, args: f"Se ve {nombres.objeto(args[0])}.",
    "destruye": lambda nombres, args: f"{nombres.objeto(args[0])} queda destruido.",
    "muere": lambda nombres, args: f"{args[0]} muere.",
    "edad": lambda nombres, args: f"{args[0]} tiene {args[1]} años.",
}


def aclarar(historia, motivo):
    """Un aviso del núcleo con lo que el modelo necesita para arreglarlo: los años, en el de las edades."""
    m = re.match(r"Por sus edades, (\w+) no puede ser (.+?) (\w+)$", motivo)
    if not m:
        return motivo
    a, r, b = m.groups()
    anio = lambda q: historia.personajes[q][0].year if historia.personajes.get(q) else "?"
    mayor, menor = (a, b) if r in ("madre de", "padre de") else (b, a)
    return (
        f"{motivo}: {a} nace en {anio(a)} y {b} en {anio(b)}, y {mayor} tiene que nacer al menos 10 años antes "
        f"que {menor}. Cambia un año de nacimiento, o la relación si está al revés (en «relaciones», «de» es "
        f"{a}, «es» es «{r}» y «de_quien» es {b})"
    )

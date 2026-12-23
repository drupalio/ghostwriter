"""Cómo se nombra dentro de la saga lo que cada libro llama a su manera."""

from __future__ import annotations

import re

from ghostwriter.saga import formato
from ghostwriter.saga.formato import DEL_LIBRO, ESCENA_SAGA, SIN_NOMBRES, TOKEN


def id_escena(libro, ident):
    return f"L{libro}-{ident}"


def de_escena(ident):
    """(libro, escena en su libro) de una escena de la saga, o None."""
    m = re.fullmatch(r"L(\d+)-(.+)", str(ident or ""))
    return (int(m[1]), m[2]) if m else None


def renombrar(linea, cambios):
    """Cambia nombres. De lo que va entre comillas, solo los que las necesitan («Clara Ibarra»): lo demás es texto."""
    if not cambios or linea.split(None, 1)[:1] and linea.split(None, 1)[0] in SIN_NOMBRES:
        return linea

    def cambio(t):
        n = t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t
        return formato.entre_comillas(cambios[n]) if n in cambios and (n == t or formato.entre_comillas(n) == t) else t

    trozos = TOKEN.findall(linea)
    corte = trozos.index("|") if "|" in trozos else len(trozos)  # lo que sigue es la cita del texto: no se toca
    return "".join([*map(cambio, trozos[:corte]), *trozos[corte:]])


def con_trasfondos(texto, dichos):
    """Un trasfondo, por su título y no por su clave: «ya ha muerto en la celaya» → «… en el trasfondo «Muere
    Rodrigo…»». `dichos`: {clave: cómo decirlo}."""
    if not dichos:
        return texto
    claves = "|".join(map(re.escape, sorted(dichos, key=len, reverse=True)))
    texto = re.sub(
        rf"\b([Ll]a )?escena ({claves})(?![\w-])|(?<=muere en |uerto en )(la )({claves})(?![\w-])",
        lambda m: {"L": "El ", "l": "el "}.get((m[1] or m[3] or " ")[0], "") + f"trasfondo {dichos[m[2] or m[4]]}",
        texto,
    )
    return texto.replace("de el trasfondo", "del trasfondo").replace(" a el trasfondo", " al trasfondo")


def legible(texto, titulos, propio=None, trasfondos=None):
    """«La escena L2-3…» dicho para quien lee: «La escena 3 de «La maquinaria»…», o «La escena 3» en su libro.
    `trasfondos`: los de la saga unida, {clave: Escena}, para decirlos por su título."""
    de = lambda i: int(ESCENA_SAGA.match(i)[1])
    texto = con_trasfondos(
        texto,
        {
            i: f"«{e.titulo}»" + ("" if de(i) == propio else f" de «{titulos.get(de(i), f'libro {de(i)}')}»")
            for i, e in (trasfondos or {}).items()
            if ESCENA_SAGA.match(i)
        },
    )

    def cambio(m):
        n = int(m[1])
        if n == propio:
            return m[2]
        return f"{m[2]} de «{titulos.get(n, f'libro {n}')}»"

    texto = DEL_LIBRO.sub(lambda m: "" if int(m[1]) == propio else f" (del libro {m[1]})", texto)
    return ESCENA_SAGA.sub(cambio, texto)

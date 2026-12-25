"""Las anotaciones dentro del texto: [[hecho]] pegado a una frase y «:: hecho» para toda la escena."""

from __future__ import annotations

import re

from ghostwriter.manuscrito import partes

EN_FRASE = re.compile(r"\[\[(.*?)\]\]")
DE_ESCENA = re.compile(r"(?m)^[ \t]*::(.*)$")
NO_ES_TEXTO = re.compile(r"(?m)^[ \t]*(#.*|::.*|\*\*\d+\.\*\*|\d+[.)](?=\s)|!\[[^\]]*\]\([^)]*\))")
FIN_FRASE = re.compile(r"[.!?…][»”\"')]*\s+")


def limpiar(md):
    """El texto sin anotaciones: lo que lee el lector."""
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)  # comentarios del autor (Cmd+/ en el editor)
    md = DE_ESCENA.sub("", md)
    md = re.sub(r"\n[ \t]*(?=\n)", "\n", md)  # la línea de la anotación no deja huecos raros
    md = re.sub(r"\n{3,}", "\n\n", md)
    return EN_FRASE.sub("", md)


def en_blanco(md):
    """El texto con lo que no lee el lector tapado con espacios: así las posiciones siguen valiendo."""
    return NO_ES_TEXTO.sub(tapar, EN_FRASE.sub(tapar, md))


def tapar(m):
    return re.sub(r"[^\n]", " ", m[0])


def _frase(md, inicio, fin):
    """La frase a la que va pegada la anotación que ocupa md[inicio:fin], sin anotaciones."""
    parrafo, sigue = md.rfind("\n\n", 0, inicio), md.find("\n\n", fin)
    antes = EN_FRASE.sub("", md[0 if parrafo < 0 else parrafo + 2 : inicio])
    despues = EN_FRASE.sub("", md[fin : None if sigue < 0 else sigue])
    cortes = list(FIN_FRASE.finditer(antes))
    frase = antes[cortes[-1].end() :] if cortes else antes
    frase = re.sub(r"^\s*(\*\*\d+\.\*\*|#+|—|-)\s*", "", frase)
    if len(frase.strip()) < 3:  # la anotación abre la frase: vale la que sigue
        m = FIN_FRASE.search(despues)
        frase = despues[: m.start() + 1] if m else despues
    return " ".join(frase.split()).strip(" —").replace('"', "'")


def leer(md):
    """[(escena, hecho, cita o None, (línea, desde, hasta))]: las anotaciones de cada escena, en orden.
    La línea cuenta desde 1 y las columnas desde 0, en el texto con anotaciones."""
    tramos = partes.tramos(md)
    principio = [_linea_de(md, desde) for _, desde, _ in tramos]  # una línea :: de la escena empieza en su línea

    def escena(pos):
        cual = None
        for (ident, _, _), desde in zip(tramos, principio):
            if desde <= pos:
                cual = ident
        return cual

    def sitio(inicio, fin):
        columna = inicio - _linea_de(md, inicio)
        return md.count("\n", 0, inicio) + 1, columna, columna + (fin - inicio)

    halladas = [(m, _frase(md, m.start(), m.end())) for m in EN_FRASE.finditer(md)]
    halladas += [(m, None) for m in DE_ESCENA.finditer(md)]
    halladas.sort(key=lambda hallada: hallada[0].start())
    return [(escena(m.start()), m[1].strip(), cita, sitio(m.start(), m.end())) for m, cita in halladas]


def _linea_de(md, pos):
    """Dónde empieza la línea de una posición."""
    return md.rfind("\n", 0, pos) + 1


def combinar(ghost, md):
    """(texto .ghost con las anotaciones del manuscrito al final, {línea del texto: (línea, desde, hasta) en md}).
    Las líneas del .ghost no se mueven, así que sus números siguen valiendo."""
    if not md:
        return ghost, {}
    salida = ghost.rstrip("\n").split("\n") if ghost.strip() else []
    origen = {}
    declaradas = set(re.findall(r'(?m)^\s*escena\s+"?([^"\s]+)', ghost))
    anotadas = {}
    for ident, hecho, cita, sitio in leer(md):
        if ident is not None:
            anotadas.setdefault(ident, []).append((hecho, cita, sitio))
    if not anotadas and declaradas:
        return ghost, {}
    caps = dict(zip((i for i, _, _ in partes.tramos(md)), partes.capitulos_de(md)))
    previo = None
    salida.append("")
    for ident, _, _ in partes.tramos(md):
        if ident not in anotadas and (ident in declaradas or declaradas):
            continue  # sin anotaciones, una escena que el .ghost no declara no se inventa (salvo si no declara ninguna)
        if ident in declaradas:
            salida.append(f"sigue {ident}")
        else:
            if caps.get(ident) and caps[ident] != previo:
                salida.append(f'capitulo "{caps[ident]}"')
            salida.append(f'escena {ident} "{caps.get(ident) or f"Escena {ident}"}"')
        previo = caps.get(ident)
        for hecho, cita, sitio in anotadas.get(ident, []):
            salida.append("  " + hecho + (f' | "{cita}"' if cita and "|" not in hecho else ""))
            origen[len(salida)] = sitio
    return "\n".join(salida) + "\n", origen

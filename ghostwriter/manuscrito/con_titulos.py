"""Un texto listo para el lector: cada parte con el título que tiene en el .ghost, en Markdown."""

from __future__ import annotations

from ghostwriter.manuscrito import paginas, partes


def montar(historia, md, poner, nombrar=lambda n, titulo: titulo):
    """[trozo]: el título del libro, los capítulos con ## y las partes con ## o ###. `poner`: el texto de cada una, como
    tiene que salir. `nombrar`: cómo sale el título de la que va en ese puesto, desde el 1."""
    trozos, capitulos = [f"# {historia.titulo}"], partes.capitulos_de(md)
    hay_capitulos, previo = any(capitulos), None
    tramos = partes.tramos(md)
    antes = md[: tramos[0][1]] if tramos else md
    trozos += [poner(prosa) for _, prosa, es_parte in paginas.en_orden(antes) if not es_parte]
    for n, ((ident, desde, hasta), capitulo) in enumerate(zip(tramos, capitulos), 1):
        if capitulo and capitulo != previo:
            trozos.append(f"## {capitulo}")
        previo = capitulo
        titulo = historia.escenas[ident].titulo if ident in historia.escenas else ""
        es_el_del_libro = len(tramos) == 1 and titulo == historia.titulo
        if titulo and titulo != capitulo and not es_el_del_libro:
            trozos.append(f"{'###' if hay_capitulos else '##'} {nombrar(n, titulo)}")
        trozos.append(poner(md[desde:hasta]))
    return trozos


def juntar(trozos):
    return "\n\n".join(trozo.strip() for trozo in trozos if trozo.strip()) + "\n"

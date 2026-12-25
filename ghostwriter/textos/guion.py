"""Un guion: si quien habla está en la escena, y cómo sale al publicarlo.

Sin IA. Los personajes, los lugares y los secretos los mira el núcleo, igual que en una novela.
"""

from __future__ import annotations

import re

from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import anotaciones, dialogos, partes
from ghostwriter.manuscrito.avisos import Aviso, del_texto

QUIEN_HABLA = "quién habla"  # habla alguien que no existe o que no está
SIN_ENCABEZADO = "sin encabezado"
EN_EL_ESCENARIO = "teatro"
DE_DIA, DE_NOCHE = 7, 20  # horas


def comprobar(historia, md):
    """[Aviso]"""
    if not historia.genero.se_representa:
        return []
    leido, salida = anotaciones.en_blanco(md or ""), []
    for parte, desde, hasta in partes.tramos(md or ""):
        if parte in historia.escenas:
            salida += _los_que_hablan(historia, historia.escenas[parte], md, leido, desde, hasta)
            if leido[desde:hasta].strip() and not encabezado(historia.escenas[parte]):
                motivo = "La escena no dice dónde pasa: pon su encabezado, como INT. COCINA – NOCHE"
                salida.append(Aviso(SIN_ENCABEZADO, motivo, [], parte))
    return salida


def _los_que_hablan(historia, escena, md, leido, desde, hasta):
    existen = {llano(nombre): nombre for nombre in historia.personajes}
    estan = {llano(nombre) for nombre in presentes(escena)}
    dichos, posicion = set(), desde
    for renglon in leido[desde:hasta].splitlines(keepends=True):
        [linea, *_] = dialogos.leer(renglon) or [None]
        inicio = posicion + len(renglon) - len(renglon.lstrip())
        posicion += len(renglon)
        if not linea or not linea.quien or llano(linea.quien) in dichos:
            continue
        quien = llano(linea.quien)
        motivo = None
        if quien not in existen:
            motivo = f"Habla {linea.quien}, que no es ningún personaje: añádelo a las fichas, o que lo diga otro"
        elif estan and quien not in estan and not dialogos.DE_LEJOS.search(linea.como):
            motivo = f"Habla {existen[quien]}, y no está en la escena. Si se le oye de lejos, ponlo: «{linea.quien}: (en off)»"
        if motivo:
            dichos.add(quien)
            yield del_texto(QUIEN_HABLA, motivo, escena.id, md, leido, inicio, inicio + len(linea.quien))


def presentes(escena):
    """Quién está: lo que dice el texto o, si no, el plan."""
    del_plan = [pieza.strip(",") for piezas, _ in escena.debe if piezas[0] == "presentes" for pieza in piezas[1:]]
    return [*escena.presentes, *del_plan]


def nombra(texto, historia, escena):
    """Los personajes de los que habla un texto y no están en la escena: por su nombre, o como «su hermana»."""
    estan, dichas = set(presentes(escena)), re.findall(r"\w+", texto or "")
    de_los_suyos = {
        quien
        for quien, es, de_quien, *_ in historia.relaciones
        if de_quien in estan and re.search(rf"\bsus?\s+{re.escape(es.split()[0])}\b", texto or "", re.I)
    }
    return [quien for quien in historia.personajes if quien not in estan and (quien in dichas or quien in de_los_suyos)]


def hace_algo(quien, texto):
    """Si alguna frase empieza por su nombre: «Lola la sigue». En «un cuaderno de María», María no está."""
    return bool(re.search(rf"(?:^|[.!?…]\s+){re.escape(quien)}\s+(?!no está\b)[a-záéíóúñ]", texto or ""))


def en_el_escenario(genero):
    """Si es para un teatro: ahí no hay interiores ni exteriores, y se le puede hablar al público."""
    return EN_EL_ESCENARIO in genero.linaje


# Publicarlo


def encabezado(escena):
    """El suyo o, si no lo tiene, el lugar en el que pasa."""
    donde = escena.lugar[0] if escena.lugar else None
    del_plan = next((piezas[1] for piezas, _ in escena.debe if piezas[0] == "en"), "")
    return escena.encabezado or (donde or del_plan).upper()


def hacer_encabezado(lugar, hora=None, dentro=None):
    """«INT. COCINA – NOCHE». `dentro`: si es un interior; None si da igual, como en el teatro."""
    donde = "" if dentro is None else "INT. " if dentro else "EXT. "
    cuando = "" if hora is None else " – DÍA" if DE_DIA <= hora < DE_NOCHE else " – NOCHE"
    return f"{donde}{lugar.upper()}{cuando}"


def montar(historia, md):
    """[trozo], en Markdown: cada escena con su número y su encabezado; quién habla, en negrita, y debajo lo que dice."""
    trozos = [f"# {historia.titulo}"]
    for n, (parte, texto) in enumerate(partes.partir(anotaciones.limpiar(md)), 1):
        escena = historia.escenas.get(parte)
        trozos.append(f"## {n}. {encabezado(escena) if escena else ''}".rstrip(" ."))
        for linea in dialogos.leer(texto):
            como = [f"({linea.como})"] if linea.como else []
            trozos.append("  \n".join([f"**{linea.quien}**", *como, linea.dice]) if linea.quien else linea.dice)
    return trozos

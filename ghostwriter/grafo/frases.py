"""Los nodos y las aristas, dichos en español y con enlaces.

Una línea de una vista es una lista de trozos: un texto, o un enlace {"t": texto, "ir": nodo}.
"""

from __future__ import annotations

import re

from ghostwriter.grafo.elementos import DICHO, EN_ESCENA
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.vocabulario import AFECTO, CONFIANZA
from ghostwriter.saga import referencias

# Lo que lleva una arista además de sus dos nodos, y cómo se dice
DETALLES = (
    ("para", "a {}"),
    ("oyentes", "a {}"),
    ("dice", "«{}»"),
    ("dura", "{}"),
    ("minimo", "al menos {} después"),
    ("maximo", "como mucho {} después"),
    ("quien", "{}"),
    ("que", "«{}»"),
    ("por", "se lo cuenta {}"),
    ("junto", "junto con {}"),
    ("desde", "desde {}"),
    ("porque", "porque {}"),
)


# Enlaces


def breve(grafo, ident, **extra):
    """Lo que hace falta de un nodo para dibujarlo."""
    x = grafo.nodos[ident]
    return {"id": ident, "tipo": x["tipo"], "nombre": x["nombre"], "capa": x["capa"], **extra}


def ir(grafo, ident, texto=None):
    """Un trozo de texto que lleva a un nodo."""
    return {"t": texto or grafo.nodos[ident]["nombre"], "ir": ident}


def a_escena(grafo, escena, la=False):
    """Enlace a una escena por su número: «escena 8» o, con `la`, «la escena 8»."""
    return ir(grafo, grafo.id_escena(escena), grafo.dicha(escena, la))


def de_clase(grafo, tipo, claves):
    """Enlaces a varios nodos del mismo tipo, por su nombre corto y separados por comas."""
    return con_comas(ir(grafo, f"{tipo}:{clave}", clave) for clave in claves)


def con_comas(trozos):
    return [x for trozo in trozos for x in (", ", trozo)][1:]


def en_fila(trozos, hueco=" "):
    return [x for trozo in trozos for x in (trozo, hueco)]


def miga_libro(grafo, eid):
    n = grafo.libro_de(eid)
    return [ir(grafo, f"libro:{n}")] if n else []


def editar(grafo, escena, linea):
    """Dónde abrir el editor para una línea: [escena, línea] en esta historia, o [escena, línea, archivo] en el
    libro de una saga."""
    if not grafo.saga:
        return [escena, linea]
    libro, en_libro = grafo.saga.mapa.get(linea, (None, None))
    archivo, local = grafo.en_libro(escena)
    return [local, en_libro, archivo] if en_libro else [local, None, archivo]


# Aristas


def decir_sentimiento(arista):
    """Un vínculo en palabras: «simpatía, confianza muy poca»."""
    partes = []
    if arista.get("afecto") is not None:
        partes.append(AFECTO[arista["afecto"]])
    if arista.get("confianza") is not None:
        partes.append(f"confianza {CONFIANZA[arista['confianza']]}")
    return ", ".join(partes)


def linea_arista(grafo, arista, desde=None):
    """La arista como trozos con enlaces: «Clara coge cuaderno · escena 2». Si la dice una escena y se mira desde
    otro nodo, la escena va al final: «Clara sufre "corte en la mano" · escena 19»."""
    de, a, tipo, escena = arista["de"], arista["a"], arista["tipo"], arista.get("escena")
    la_dice_la_escena = grafo.nodos[de]["tipo"] in ("escena", "trasfondo") and tipo in EN_ESCENA and desde != de
    if la_dice_la_escena:
        trozos = [ir(grafo, a), " ", EN_ESCENA[tipo]]
        escena = grafo.nodos[de]["clave"]
    elif tipo == "vínculo":  # «Clara hacia Inés: simpatía, confianza muy poca (porque le ocultó la venta)»
        siente = decir_sentimiento(arista)
        trozos = [ir(grafo, de), " ", "hacia", " ", ir(grafo, a), f": {siente}" if siente else ""]
    else:
        trozos = [ir(grafo, de), " ", DICHO.get(tipo, tipo), " ", ir(grafo, a)]
    detalles = [forma.format(arista[clave]) for clave, forma in DETALLES if arista.get(clave)]
    if detalles:
        trozos.append(" (" + "; ".join(detalles) + ")")
    if la_dice_la_escena or escena is not None and grafo.id_escena(escena) not in (de, a, desde):
        trozos += [" · ", a_escena(grafo, escena)]
    if arista.get("linea") and arista.get("escena") in grafo.libro.escenas:  # la línea exacta, en el editor
        trozos.append({"t": "ver en el texto", "editar": editar(grafo, arista["escena"], arista["linea"])})
    return trozos


def linea_escena(grafo, arista, nodo):
    """Lo que pasa en una escena, en palabras: «Lucía se presenta», «Clara descubre copia»."""
    trozos = linea_arista(grafo, arista, nodo)
    if arista["de"] != nodo or arista["tipo"] not in EN_ESCENA:
        return trozos
    linea = [ir(grafo, arista["a"]), " ", EN_ESCENA[arista["tipo"]]]
    if arista["tipo"] not in trozos:
        return linea
    detalle = trozos[trozos.index(arista["tipo"]) + 1 :]
    return linea + [t for t in detalle if t != " " and not (isinstance(t, dict) and t.get("ir") == arista["a"])]


def solo_lo_que_existe(grafo, trozos, editar=False):
    """Para enseñar en `grafo` una línea de otra versión: los enlaces a nodos que ya no existen se quedan en texto; el
    salto al editor, solo si es de lo de ahora."""
    salida = []
    for trozo in trozos:
        if isinstance(trozo, dict) and "ir" in trozo and trozo["ir"] not in grafo.nodos:
            salida.append(trozo["t"])
        elif not isinstance(trozo, dict) or "editar" not in trozo or editar:
            salida.append(trozo)
    return salida


# Sagas


def otros_nombres(grafo, nodo):
    """«En los libros 6 y 7 se llama Emilio»."""
    if not nodo.get("tambien"):
        return []
    libros_de = grafo.saga.nombrados.get(nodo["clave"], {})
    lineas = []
    for otro in sorted(nodo["tambien"], key=lambda o: libros_de.get(o) or [0]):
        numeros = libros_de.get(otro)
        if numeros:
            libros = "el libro" if len(numeros) == 1 else "los libros"
            lineas.append([f"En {libros} {sintaxis.con_y(map(str, numeros))} se llama {otro}"])
        else:
            lineas.append([f"También se llama {otro}"])
    return lineas


def para_leer(grafo, vista):
    """En una saga, los nombres internos (L2-3, «L2 · I. La llamada») se dicen como los lee el escritor: en una
    escena o capítulo de un libro, sus escenas por su número; las de otros libros, con el título de su libro.
    Cambia la vista (solo lo que se lee: los enlaces siguen apuntando a lo mismo) y devuelve la función que lo hace."""
    propio = _libro_de_la_vista(grafo, vista)
    titulos = grafo.saga.titulos

    def capitulo(m):
        numero = int(m[1])
        return "" if numero == propio else f"«{titulos.get(numero, numero)}» · "

    def leer(texto):
        return referencias.legible(re.sub(r"\bL(\d+) · ", capitulo, texto), titulos, propio)

    for bloque in vista.get("bloques", []):
        for linea in bloque.get("lineas", []):
            linea[:] = [_leer_trozo(trozo, leer) for trozo in linea]
    for clave in ("titulo", "subtitulo"):
        if vista.get(clave):
            vista[clave] = leer(vista[clave])
    for enlace in [*vista.get("migas", []), *vista.get("enlaces", [])]:
        enlace["t"] = leer(enlace["t"])
    if vista.get("escena") and propio:
        vista["subtitulo"] = _subtitulo_de_escena(grafo, vista, propio)
    return leer


def _leer_trozo(trozo, leer):
    if isinstance(trozo, str):
        return leer(trozo)
    return {**trozo, "t": leer(trozo["t"])} if "t" in trozo else trozo


def _libro_de_la_vista(grafo, vista):
    """El número del libro desde el que se mira, o None si se mira la saga entera."""
    if vista.get("escena"):
        return grafo.libro_de(vista["escena"])
    foco = vista.get("foco") or ""
    if not foco and vista.get("vista") == "capitulo" and vista.get("args"):
        foco = f"capitulo:{vista['args']}"
    tipo, _, clave = foco.partition(":")
    if tipo == "libro":
        return int(clave)
    return grafo.libro_del_capitulo(clave) if tipo == "capitulo" else None


def _subtitulo_de_escena(grafo, vista, libro):
    en_libro = referencias.de_escena(vista["escena"])[1]
    subtitulo = f"Escena {en_libro} del libro {libro}, «{grafo.saga.titulos.get(libro)}»"
    m = re.match(r"Escena (.*?)(?: de |$)", vista.get("subtitulo", ""))
    return subtitulo + (f" · {m[1]} de {len(grafo.libro.escenas)} en la saga" if m else "")

"""Las escenas y los nombres que se citan: entender los que escribe el modelo y enlazarlos al grafo."""

from __future__ import annotations

import re

from ghostwriter.grafo.elementos import TIPOS
from ghostwriter.ia.asistente.textos import FRASES, TOPE_REPASO
from ghostwriter.lenguaje import sintaxis
from ghostwriter.saga import referencias

CITA = re.compile(
    r"[\[(]\s*((?:" + "|".join((*TIPOS, "impacto", "historial", "relacion")) + r"):[^\[\]\n]+?)\s*(?:\]|\)(?!\w))"
)
LISTA = r"\d+\w*(?:(?:\s*,\s*|\s+[yeo]\s+)\d+\w*)*"  # «7, 8 y 20»
ESCENAS = re.compile(rf"\bescenas?\s+({LISTA})(?:\s+(?:del\s+libro\s+(\d+)|de\s+«([^»\n]+)»))?", re.I)
CODIGO = re.compile(r"\bL(\d+)-(\d+\w*)")  # la escena de una saga: L2-3


# Entender lo que escribe el modelo


def identificador(novela, que):
    """Lo que escribe el modelo, llevado a un identificador que exista: «Clara», «escena 8», «escena:8»…"""
    que = str(que).strip().strip("[]").strip()
    m = re.fullmatch(r"escena[:\s]+(\S+)(?:\s+del\s+libro\s+(\d+))?", que, re.I)
    if m:
        return f"escena:L{m[2]}-{m[1]}" if m[2] else f"escena:{m[1]}"
    tipo, _, clave = que.partition(":")
    if clave and que not in novela.nodos:  # «personaje:Emilio», que en la saga es el Narrador
        return next((ident for ident in novela.de_tipo(tipo) if clave in novela.nombres(ident)[1:]), que)
    if clave or que in ("historia", "revisar", "lector"):
        return que
    llano = sintaxis.llano(que)
    iguales = [ident for ident in novela.nodos if llano in map(sintaxis.llano, novela.nombres(ident))]
    return iguales[0] if len(iguales) == 1 else que


def como_escena(novela, que):
    """La escena que pide el modelo, por su clave: «8», «escena 8», «escena:8», «3 del libro 2»."""
    sin_palabra = re.sub(r"^\s*(?:la\s+)?escena[:\s]+", "", str(que), flags=re.I)
    return identificador(novela, "escena:" + sin_palabra).partition(":")[2]


def existe(novela, ident):
    """¿Lleva a algún sitio este identificador?"""
    tipo, _, clave = ident.partition(":")
    if tipo in ("impacto", "historial"):
        return clave in novela.nodos
    if tipo == "relacion":
        return all(uno in novela.nodos for uno in clave.split("|"))
    return ident in novela.nodos


# Las escenas que nombra una respuesta


def de_escenas(novela, m):
    """Las escenas de una mención («escenas 7, 8 y 20», «escena 3 del libro 2»): [(número, clave o None)]. None: en
    una saga, no dice de qué libro."""
    numeros, libro, titulo = re.findall(r"\d+\w*", m[1]), m[2], m[3]
    if not novela.es_saga:  # «la escena 3 de «Otro libro»» no es de esta historia
        de_otro = libro or titulo and titulo != novela.nodos["historia"]["nombre"]
        return [(numero, None if de_otro else numero) for numero in numeros]
    libros = {novela.titulo(nodo["id"]): numero for numero, nodo in novela.libros.items()}
    libro = int(libro) if libro else libros.get(titulo)
    if libro is None and not titulo:  # «en el libro 1, en las escenas 7 y 8»: el último libro que ha nombrado
        for por_numero, por_titulo in re.findall(r"\blibro\s+(\d+)|«([^»\n]+)»", m.string[: m.start()], re.I):
            libro = int(por_numero) if por_numero else libros.get(por_titulo, libro)
    return [(numero, f"L{libro}-{numero}" if libro else None) for numero in numeros]


def citadas(novela, texto):
    """Las escenas que nombra la respuesta, en orden."""
    escenas = [ident.partition(":")[2] for ident in CITA.findall(texto) if ident.startswith("escena:")]
    escenas += [clave for m in ESCENAS.finditer(texto) for _, clave in de_escenas(novela, m) if clave]
    escenas += [m[0] for m in CODIGO.finditer(texto) if texto[: m.start()][-1:] != ":"]
    return list(dict.fromkeys(escenas))


def sin_mirar(novela, texto, miradas):
    """Las escenas de las que habla la respuesta sin haberlas mirado: ahí es donde el modelo adorna."""
    nombradas = [escena for escena in citadas(novela, texto) if escena in novela.escenas]
    return [escena for escena in nombradas if escena not in miradas][:TOPE_REPASO]


def inventadas(novela, texto):
    """Lo que nombra la respuesta y no existe: identificadores y números de escena."""
    malas = [ident for ident in CITA.findall(texto) if not existe(novela, ident)]
    for escena in citadas(novela, texto):
        if escena not in novela.escenas and f"escena:{escena}" not in malas:
            malas.append(f"escena {escena}")
    return list(dict.fromkeys(malas))


# Decirlas


def decir_escenas(novela, claves):
    """«las escenas 7 y 8»; en una saga, «la escena 3 del libro 2»."""
    fuera = [clave for clave in claves if clave not in novela.escenas and f"trasfondo:{clave}" in novela.nodos]
    if fuera:
        dentro = [clave for clave in claves if clave not in fuera]
        trasfondos = [f"«{novela.nodos[f'trasfondo:{clave}']['nombre']}»" for clave in fuera]
        return sintaxis.con_y([decir_escenas(novela, dentro), *trasfondos] if dentro else trasfondos)
    if novela.es_saga:
        return sintaxis.con_y(["la escena {1} del libro {0}".format(*referencias.de_escena(clave)) for clave in claves])
    return f"la escena {claves[0]}" if len(claves) == 1 else f"las escenas {sintaxis.con_y(list(claves))}"


def llamar(novela, ident):
    base = ident.partition(":")[2] if ident.startswith(("impacto:", "historial:")) else ident
    if base not in novela.nodos:
        return ident
    nombre, tipo = novela.nombre(base), novela.nodos[base]["tipo"]
    if tipo == "escena":
        return f"escena {nombre}"
    return f"«{nombre}»" if tipo in FRASES else nombre


# Enlazarlas


def trozos(novela, texto):
    """La respuesta por párrafos y, dentro, enlaces al grafo: los identificadores que haya puesto el modelo y, aunque
    no los ponga, las escenas, los personajes y los lugares que nombra. Un enlace es {t: lo que se lee, ir: adónde}."""
    filas = []
    for linea in re.sub(r"\*\*|__|`|^#+ +", "", texto, flags=re.M).splitlines():
        if not linea.strip():
            continue
        con_citas = _enlazar_citas(novela, linea)
        ya = {trozo["ir"] for trozo in con_citas if isinstance(trozo, dict)}
        fila = []
        for trozo in con_citas:
            fila += [trozo] if isinstance(trozo, dict) else _enlazar_nombres(novela, trozo, ya)
        filas.append([trozo for trozo in fila if trozo])
    return filas


def _enlazar_citas(novela, linea):
    """Los identificadores que ha puesto el modelo: «Clara [personaje:Clara]» queda en un solo enlace."""
    fila, desde = [], 0
    for m in CITA.finditer(linea):
        previo = linea[desde : m.start()]
        dicho = ya_dicho(novela, previo.rstrip(" "), m[1])
        if not existe(novela, m[1]):
            fila.append(linea[desde : m.end()])
        elif dicho:
            fila += [previo.rstrip(" ")[: -len(dicho)], {"t": dicho, "ir": m[1]}]
        else:
            fila += [previo, {"t": llamar(novela, m[1]), "ir": m[1]}]
        desde = m.end()
    return [*fila, linea[desde:]]


def ya_dicho(novela, previo, ident):
    """Las palabras de delante que ya nombran a eso mismo («la escena 8», «Clara», «8. Abril»): van en el enlace."""
    if ident not in novela.nodos:
        return ""
    nodo, nombre = novela.nodos[ident], novela.nombre(ident)
    posibles = [nombre, *novela.nombres(ident)]
    if nodo["tipo"] == "escena":
        for m in ESCENAS.finditer(previo):  # «la escena 8 de «Las horas»»
            if m.end() == len(previo) and [clave for _, clave in de_escenas(novela, m)] == [nodo["clave"]]:
                return m[0]
        numero, titulo = nombre.partition(".")[0], novela.titulo(ident)
        posibles = [nombre, f"{numero}, «{titulo}»", numero]
        posibles = [*(f"escena {forma}" for forma in posibles), nombre, f"«{titulo}»", titulo, nodo["clave"], numero]
    for posible in sorted(set(posibles), key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(posible)}$", previo, re.I):
            return previo[len(previo) - len(posible) :]
    return ""


def _enlazar_nombres(novela, texto, ya):
    """Las escenas («escenas 7, 8 y 20»), y la primera vez de cada personaje y lugar, hechos enlaces. `ya`: los que
    tienen enlace en la línea."""
    huecos = [*_huecos_de_escenas(novela, texto)]  # (inicio, fin, identificador, lo que se lee)
    for ident in novela.de_tipo("personaje", "lugar"):
        if ident in ya:
            continue
        nombres = sorted(novela.nombres(ident), key=len, reverse=True)
        m = re.search(rf"(?<!\w)(?:{'|'.join(map(re.escape, nombres))})(?!\w)", texto)
        if m and not any(inicio < m.end() and m.start() < fin for inicio, fin, *_ in huecos):
            huecos.append((m.start(), m.end(), ident, m[0]))
            ya.add(ident)
    trozos, desde = [], 0
    for inicio, fin, ident, dicho in sorted(huecos):
        if inicio >= desde:
            trozos += [texto[desde:inicio], {"t": dicho, "ir": ident}]
            desde = fin
    return [*trozos, texto[desde:]]


def _huecos_de_escenas(novela, texto):
    for m in ESCENAS.finditer(texto):
        escenas = de_escenas(novela, m)
        sitios = [m] if len(escenas) == 1 else re.compile(r"\d+\w*").finditer(texto, m.start(1), m.end(1))
        for sitio, (_, clave) in zip(sitios, escenas):
            if f"escena:{clave}" in novela.nodos:
                yield sitio.start(), sitio.end(), f"escena:{clave}", sitio[0]
    for m in re.finditer(r"(?:\bescena\s+)?" + CODIGO.pattern, texto):  # el código de una saga, dicho para leerlo
        if f"escena:L{m[1]}-{m[2]}" in novela.nodos:
            yield m.start(), m.end(), f"escena:L{m[1]}-{m[2]}", f"escena {m[2]} del libro {m[1]}"

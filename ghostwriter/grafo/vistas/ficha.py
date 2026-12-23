"""Todo lo que se dice de un personaje, lugar, objeto, secreto o hilo."""

from __future__ import annotations

from collections import defaultdict

from ghostwriter.grafo import frases, palabras, tiempo
from ghostwriter.grafo.elementos import CAPAS, TIPOS, ErrorGrafo
from ghostwriter.grafo.vistas import capitulo, escena, historia, libro
from ghostwriter.lenguaje.vocabulario import NOMBRE_PSIQUE
from ghostwriter.nucleo import mentiras

CON_VISTA_PROPIA = {
    "escena": escena.ver,
    "trasfondo": escena.ver,
    "capitulo": capitulo.ver,
    "historia": historia.ver,
    "libro": libro.ver,
}
CAMBIA_DE_SITIO = ("de", "en", "coge", "pasa a", "queda en", "deja", "destruye")


def ver(grafo, ident, filtro):
    if ident not in grafo.nodos or grafo.nodos[ident]["tipo"] == "capa":
        raise ErrorGrafo(f"no hay nada que se llame «{ident}»; búscalo por su nombre")
    nodo = grafo.nodos[ident]
    tipo, clave, nombre = nodo["tipo"], nodo["clave"], nodo["nombre"]
    if tipo in CON_VISTA_PROPIA:
        return CON_VISTA_PROPIA[tipo](grafo, clave, filtro)
    suyas = [
        a
        for a in grafo.aristas
        if ident in (a["de"], a["a"])
        and tiempo.en_periodo(grafo, a.get("escena"), filtro)
        and a["capa"] not in filtro.ocultar
    ]
    datos = DATOS.get(tipo, lambda *_: [])(grafo, nodo, suyas)
    bloques = [{"h": "Ficha", "lineas": frases.otros_nombres(grafo, nodo) + datos}]
    if tipo == "personaje":
        bloques += _por_dentro(grafo, clave)
    bloques.append(_donde_sale(grafo, suyas))
    bloques += _por_capas(grafo, nodo, suyas)
    if tipo == "personaje" and grafo.lectura:
        bloques.append({"h": "Al empezar la última escena", "lineas": _como_acaba(grafo, clave)})
    return {
        "titulo": nombre,
        "subtitulo": TIPOS[tipo].capitalize() + (f" · {clave}" if nombre != clave else ""),
        "bloques": [bloque for bloque in bloques if bloque["lineas"]],
        "_grafo": vecindad(grafo, ident, filtro),
        "migas": [frases.ir(grafo, "historia", grafo.titulo)],
        "foco": ident,
    }


# La ficha, según lo que sea


def _datos_personaje(grafo, nodo, suyas):
    clave = nodo["clave"]
    lineas = [[f"Nace: {nodo['nace']}"]] if nodo.get("nace") else []
    for _, de, cual, valor, hecho in grafo.historia.datos:
        if de == clave:
            desde = f" (desde {grafo.dicha(hecho.escena, True)})" if hecho.escena else ""
            lineas.append([f"{cual}: {valor}{desde}"])
    for a, b, hecho in grafo.historia.identidades:
        if clave in (a, b):
            lineas.append(
                [
                    "Es la misma persona que ",
                    frases.ir(grafo, "personaje:" + (b if clave == a else a)),
                    "; el lector lo descubre en ",
                    frases.a_escena(grafo, hecho.escena, True),
                ]
            )
    muere = next((a["escena"] for a in suyas if a["tipo"] == "muere"), None)
    if muere is not None:
        cuando = tiempo.cuando(grafo, muere)
        lineas.append(["Muere en ", frases.a_escena(grafo, muere, True), f": {cuando}" if cuando else ""])
    return lineas


def _datos_lugar(grafo, nodo, _suyas):
    return [[f"{cual}: {valor}"] for _, de, cual, valor, _ in grafo.historia.datos if de == nodo["clave"]]


def _datos_objeto(grafo, nodo, _suyas):
    return donde_acaba(grafo, nodo["id"])


def _datos_texto(_grafo, nodo, _suyas):
    return [[nodo["nombre"]]]


def _datos_hilo(grafo, nodo, suyas):
    lineas = _datos_texto(grafo, nodo, suyas)
    if not any(a["tipo"] == "cierra" for a in suyas):
        aposta = f". El escritor lo deja así a propósito: {nodo['abierto']}" if nodo.get("abierto") else ""
        obra = "saga" if grafo.saga else "historia"
        lineas.append([f"No se resuelve en esta {obra}: queda abierto{aposta}"])
    return lineas


DATOS = {
    "personaje": _datos_personaje,
    "lugar": _datos_lugar,
    "objeto": _datos_objeto,
    "secreto": _datos_texto,
    "suceso": _datos_texto,
    "hilo": _datos_hilo,
}


def donde_acaba(grafo, ident):
    """Quién tiene un objeto, o dónde está, cuando acaba la historia."""
    pasos = [a for a in grafo.aristas if ident in (a["de"], a["a"]) and a["tipo"] in CAMBIA_DE_SITIO]
    if not pasos:
        return []
    ultimo = max(pasos, key=lambda a: (*_cuando(grafo, a), a["tipo"] == "queda en"))
    en_escena = [frases.a_escena(grafo, ultimo["escena"], True)] if ultimo.get("escena") is not None else []
    if ultimo["tipo"] in ("deja", "destruye"):
        que = "se destruye" if ultimo["tipo"] == "destruye" else "no lo tiene nadie"
        return [[f"Al final: {que}", ", en ", *en_escena]]
    quien = ultimo["de"] if ultimo["tipo"] == "coge" else ultimo["a"]
    dice = "Al final está en " if grafo.nodos[quien]["tipo"] == "lugar" else "Al final lo tiene "
    return [[dice, frases.ir(grafo, quien), *([", desde ", *en_escena] if en_escena else [])]]


def _cuando(grafo, arista):
    """Para ordenar en el orden de la historia y, dentro de una escena, en el que está escrito."""
    return grafo.puesto.get(arista.get("escena"), -1), arista.get("linea", 0)


# Los demás bloques


def _por_dentro(grafo, clave):
    psique = [(tipo, texto) for personaje, tipo, texto, _ in grafo.historia.psique if personaje == clave]
    giros = [giro for giro in grafo.historia.giros if giro[1] == clave]
    return [
        {"h": "Por dentro", "lineas": [[f"{NOMBRE_PSIQUE.get(tipo, tipo)}: {texto}"] for tipo, texto in psique]},
        {
            "h": "Lo que cambia por dentro",
            "lineas": [
                [
                    f"{verbo} su {tipo} «{texto}»" + (f" porque {porque}" if porque else "") + " · ",
                    frases.a_escena(grafo, hecho.escena),
                ]
                for verbo, _, tipo, texto, porque, hecho in giros
            ],
        },
    ]


def _donde_sale(grafo, suyas):
    escenas = sorted({a["escena"] for a in suyas if a.get("escena") in grafo.lectura}, key=grafo.lectura.index)
    cuantas = palabras.cuantos(len(escenas), "escena")
    if not escenas:
        return {"h": "", "lineas": []}
    if not grafo.saga:
        enlaces = [frases.ir(grafo, grafo.id_escena(e), e) for e in escenas]
        return {"h": f"Sale en {cuantas}", "lineas": [frases.en_fila(enlaces)]}
    por_libro = defaultdict(list)  # en una saga, por libros: así se ve su recorrido por la obra
    for e in escenas:
        por_libro[grafo.libro_de(e)].append(frases.ir(grafo, grafo.id_escena(e), grafo.en_libro(e)[1]))
    return {
        "h": f"Sale en {palabras.cuantos(len(por_libro), 'libro')}, {cuantas}",
        "lineas": [
            [
                frases.ir(grafo, f"libro:{numero}"),
                f": {palabras.cuantos(len(enlaces), 'escena')} · ",
                *frases.en_fila(enlaces),
            ]
            for numero, enlaces in por_libro.items()
        ],
    }


def _por_capas(grafo, nodo, suyas):
    if nodo["tipo"] == "personaje":  # en qué escenas está ya se ha dicho
        suyas = [a for a in suyas if a["tipo"] != "está"]
    suyas = sorted(suyas, key=lambda a: _cuando(grafo, a))
    return [
        {"h": titulo, "lineas": [frases.linea_arista(grafo, a, nodo["id"]) for a in suyas if a["capa"] == capa]}
        for capa, titulo in CAPAS.items()
    ]


def _como_acaba(grafo, clave):
    situacion = tiempo.estado(grafo, grafo.lectura[-1])["personajes"]
    final = next((situacion[nombre] for nombre in grafo.nucleo.nombres(clave) if nombre in situacion), {})
    sabe = _sabe_al_final(grafo, clave)
    lineas = []
    if final.get("lleva"):
        lineas.append(["Lleva: ", *frases.de_clase(grafo, "objeto", final["lleva"])])
    if sabe:
        lineas.append(["Sabe: ", *frases.de_clase(grafo, "secreto", sabe)])
    for secreto, version in (final.get("cree") or {}).items():
        if secreto not in sabe:
            dicho = mentiras.decir_version(version, clave)
            lineas.append(["De ", frases.ir(grafo, "secreto:" + secreto, secreto), f" sigue creyendo {dicho}"])
    return lineas


def _sabe_al_final(grafo, clave):
    """Lo que sabía al empezar la última escena de la historia y lo que se entera en ella."""
    ultima = grafo.cronologia[-1]
    sabe = set(tiempo.saber_antes(grafo, ultima).get(clave, ()))
    for verbo, personaje, secreto, oyentes, _ in grafo.historia.escenas[ultima].saberes:
        enterados = [*oyentes, personaje] if verbo == "descubre" else oyentes
        if any(grafo.nucleo.es(quien, clave) for quien in enterados):
            sabe.add(secreto)
    return sorted(sabe)


def vecindad(grafo, centro, filtro):
    """(nodos, aristas) a uno o más pasos del centro, según la profundidad del filtro."""
    idents, borde, aristas = {centro}, {centro}, {}
    for _ in range(filtro.profundidad):
        nuevos = set()
        for a in grafo.aristas:
            if a["de"] in borde or a["a"] in borde:
                aristas[id(a)] = a
                nuevos |= {a["de"], a["a"]}
        borde = nuevos - idents
        idents |= nuevos
    nodos = [frases.breve(grafo, ident, foco=ident == centro) for ident in grafo.nodos if ident in idents]
    return nodos, list(aristas.values())

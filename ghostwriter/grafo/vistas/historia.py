"""La historia (o la saga) entera, vista desde arriba."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from ghostwriter.grafo import compartido, frases, palabras, tiempo
from ghostwriter.grafo.elementos import CAPAS, COMPARTE, EXPLICA_CAPA, TIPOS
from ghostwriter.grafo.vistas import capa as vista_capa
from ghostwriter.lenguaje import sintaxis

MAX_PUENTES = 12


def ver(grafo, _args, filtro):
    capas = _contar_capas(grafo, filtro)
    puentes = _puentes(grafo, capas)
    bloques = [
        {"h": "Capas", "lineas": [_linea_capa(grafo, capa, *contado) for capa, contado in capas.items()]},
        {
            "h": "Puentes entre capas",
            "lineas": [_linea_puente(p) for p in sorted(puentes, key=lambda p: -p["comunes"])[:MAX_PUENTES]],
        },
    ]
    if grafo.saga:
        unen = _lo_que_une_los_libros(grafo)
        bloques.append({"h": "Libros", "lineas": _lineas_libros(grafo, filtro)})
        if unen:
            bloques.append({"h": "Lo que une los libros", "lineas": [_linea_union(grafo, *u) for u in unen]})
        dibujo = _nodos_libro(grafo), [_puente(f"libro:{a}", f"libro:{b}", comunes) for a, b, comunes in unen]
    else:
        bloques.append({"h": "Capítulos", "lineas": lineas_de_capitulos(grafo, grafo.lectura, filtro)})
        dibujo = [_nodo_capa(capa, *contado) for capa, contado in capas.items()], puentes
    return {"titulo": grafo.titulo, "subtitulo": _resumen(grafo), "bloques": bloques, "_grafo": dibujo, "migas": []}


def _resumen(grafo):
    """«19 escenas, 6 personajes, 5 lugares…; 2 cosas sin cerrar»"""
    historia, quedan = grafo.historia, len(grafo.nucleo.abiertos)
    cuentas = [(len(grafo.saga.libros), "libro")] if grafo.saga else []
    cuentas += [
        (len(grafo.lectura), "escena"),
        (len(historia.personajes), "personaje"),
        (len(historia.lugares), "lugar"),
        (len(historia.secretos), "secreto"),
        (len(historia.hilos), "hilo"),
    ]
    dicho = ", ".join(palabras.cuantos(n, que) for n, que in cuentas)
    return dicho + (f"; {palabras.cuantos(quedan, 'cosa')} sin cerrar" if quedan else "")


# Capítulos


def lineas_de_capitulos(grafo, escenas, filtro, titulo_de=None, nombre_de=None):
    """Una línea por capítulo, con enlaces a sus escenas; las que no tienen capítulo, al final."""
    por_capitulo = defaultdict(list)
    for escena in escenas:
        if tiempo.en_periodo(grafo, escena, filtro):
            enlace = frases.ir(grafo, grafo.id_escena(escena), nombre_de(escena) if nombre_de else escena)
            por_capitulo[grafo.historia.escenas[escena].capitulo].append(enlace)
    lineas = []
    for titulo in [*(titulo for titulo, _ in grafo.historia.capitulos), None]:
        if titulo in por_capitulo:
            texto = titulo_de(titulo) if titulo and titulo_de else None
            cabeza = frases.ir(grafo, f"capitulo:{titulo}", texto) if titulo else "Sin capítulo"
            lineas.append([cabeza, ": ", *frases.en_fila(por_capitulo[titulo])])
    return lineas


# Las capas y lo que comparten


def _contar_capas(grafo, filtro):
    """{capa: (nodos, número de aristas)}, en su orden y sin las vacías."""
    nodos, aristas = defaultdict(set), defaultdict(int)
    for a in grafo.aristas:
        if a["capa"] not in filtro.ocultar and tiempo.en_periodo(grafo, a.get("escena"), filtro):
            nodos[a["capa"]] |= {a["de"], a["a"]}
            aristas[a["capa"]] += 1
    return {capa: (nodos[capa], aristas[capa]) for capa in CAPAS if capa in nodos}


def _nodo_capa(capa, nodos, _aristas):
    nombre = f"{CAPAS[capa]} · {palabras.cuantos(len(nodos), 'nodo')}"
    return {"id": f"capa:{capa}", "tipo": "capa", "nombre": nombre, "capa": capa}


def _linea_capa(grafo, capa, nodos, aristas):
    cuantos = f"{palabras.cuantos(len(nodos), 'nodo')}, {palabras.cuantos(aristas, 'arista')}"
    return [frases.ir(grafo, vista_capa.nodo_de_capa(grafo, capa), CAPAS[capa]), f" — {cuantos}. {EXPLICA_CAPA[capa]}"]


def _puentes(grafo, capas):
    """Los pares de capas que comparten nodos."""
    puentes = []
    for a, b in combinations(capas, 2):
        comunes = capas[a][0] & capas[b][0]
        if comunes:
            tipos = {grafo.nodos[ident]["tipo"] for ident in comunes}
            puente = _puente(f"capa:{a}", f"capa:{b}", comunes)
            puente.update(
                {"capa": a, "comunes": len(comunes), "tipos": [nombre for t, nombre in TIPOS.items() if t in tipos]}
            )
            puentes.append(puente)
    return puentes


def _puente(de, a, comunes):
    return {
        "de": de,
        "a": a,
        "tipo": f"comparten {len(comunes)}",
        "capa": "estructura",
        "simetrica": True,
        "peso": len(comunes),
    }


def _linea_puente(puente):
    nombre = lambda ident: CAPAS[ident.partition(":")[2]]
    comunes = palabras.cuantos(puente["comunes"], "nodo")
    return [nombre(puente["de"]), " y ", nombre(puente["a"]), f": {comunes} en común ({', '.join(puente['tipos'])})"]


# Los libros de una saga y lo que comparten: el grafo de grafos entre libros


def _numeros(grafo):
    return [libro.numero for libro in grafo.saga.libros]


def _nodos_libro(grafo):
    nodos = []
    for numero in _numeros(grafo):
        nodo = frases.breve(grafo, f"libro:{numero}")
        cuantas = sum(grafo.libro_de(escena) == numero for escena in grafo.lectura)
        nodos.append({**nodo, "nombre": f"{nodo['nombre']} · {palabras.cuantos(cuantas, 'escena')}"})
    return nodos


def _lineas_libros(grafo, filtro):
    lineas = []
    for numero in _numeros(grafo):
        escenas = [e for e in grafo.lectura if grafo.libro_de(e) == numero and tiempo.en_periodo(grafo, e, filtro)]
        cuantas = f" · {palabras.cuantos(len(escenas), 'escena')}{compartido.decir_mundo(grafo, numero)}"
        lineas.append([frases.ir(grafo, f"libro:{numero}"), cuantas])
    return lineas


def _lo_que_une_los_libros(grafo):
    """[(libro, libro, nodos que salen en los dos)]"""
    salen_en = compartido.nodos_de_libro(grafo)
    pares = [(a, b, salen_en[a] & salen_en[b]) for a, b in combinations(_numeros(grafo), 2)]
    return [par for par in pares if par[2]]


def _linea_union(grafo, uno, otro, comunes):
    fila = [
        frases.ir(grafo, f"libro:{uno}", f"Libro {uno}"),
        " y ",
        frases.ir(grafo, f"libro:{otro}", f"libro {otro}"),
        ": ",
    ]
    grupos = []
    for tipo in COMPARTE:
        suyos = sorted((i for i in comunes if grafo.nodos[i]["tipo"] == tipo), key=sintaxis.llano)
        if suyos:
            plural = "es" if tipo == "lugar" else "s" if len(suyos) > 1 else ""
            grupos.append([f"{TIPOS[tipo]}{plural} ", *frases.con_comas(frases.ir(grafo, i) for i in suyos)])
    for i, grupo in enumerate(grupos):
        fila += (["; "] if i else []) + grupo
    return fila

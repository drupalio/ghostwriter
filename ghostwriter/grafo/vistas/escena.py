"""Una escena: qué pasa, quién está y qué se sabe."""

from __future__ import annotations

from ghostwriter.grafo import frases, tiempo
from ghostwriter.grafo.elementos import ErrorGrafo
from ghostwriter.lenguaje import fechas
from ghostwriter.nucleo import mentiras


def ver(grafo, eid, _filtro):
    eid = str(eid)
    if eid not in grafo.historia.escenas:
        raise ErrorGrafo(f"no hay escena «{eid}»")
    escena, nodo = grafo.historia.escenas[eid], grafo.id_escena(eid)
    suyas = [a for a in grafo.aristas if a.get("escena") == eid or nodo in (a["de"], a["a"])]
    # lo que pasa, sin repetir quién está ni dónde (van arriba)
    pasa = [a for a in suyas if a["capa"] != "estructura" and a["tipo"] not in ("está", "pasa en", "luego")]
    avisos = _avisos(grafo, eid)
    bloques = [
        {"h": "La escena", "lineas": _datos(grafo, escena)},
        {"h": "Qué pasa", "lineas": [frases.linea_escena(grafo, a, nodo) for a in pasa]},
        {"h": "Al empezar la escena", "lineas": _al_empezar(grafo, eid)},
        {"h": "Avisos", "lineas": [[texto] for texto in avisos], "aviso": True},
    ]
    aristas = [a for a in suyas if a["tipo"] != "sigue"]
    nodos = {nodo: frases.breve(grafo, nodo, foco=True)}
    for a in aristas:
        for ident in (a["de"], a["a"]):
            nodos.setdefault(ident, frases.breve(grafo, ident))
    capitulo = [frases.ir(grafo, "capitulo:" + escena.capitulo)] if escena.capitulo else []
    puesto = f"Escena {grafo.nodos[nodo].get('numero', '')} de {len(grafo.lectura)}"
    return {
        "titulo": grafo.nodos[nodo]["nombre"],
        "subtitulo": "Trasfondo" if escena.fuera else puesto,
        "bloques": [bloque for bloque in bloques if bloque["lineas"]],
        "_grafo": (list(nodos.values()), aristas),
        "enlaces": _vecinas(grafo, eid),
        "migas": [frases.ir(grafo, "historia", grafo.titulo), *frases.miga_libro(grafo, eid), *capitulo],
        "escena": eid,
        "prosa": bool(grafo.prosa.get(eid)),
        "avisos": len(avisos),
        "foco": nodo,
    }


def _datos(grafo, escena):
    cuando = tiempo.cuando(grafo, escena.id) or "sin fecha"
    dura = f" · dura {fechas.formato_duracion(escena.dura)}" if escena.dura else ""
    lineas = [["Capítulo: ", frases.ir(grafo, "capitulo:" + escena.capitulo)] if escena.capitulo else ["Sin capítulo"]]
    if escena.lugar:
        lineas.append(["Dónde: ", frases.ir(grafo, "lugar:" + escena.lugar[0])])
    lineas.append([f"Cuándo: {cuando}{dura}"])
    if escena.presentes:
        lineas.append(["Quién está: ", *frases.de_clase(grafo, "personaje", escena.presentes)])
    if escena.fuera:
        lineas.append(["Es un trasfondo: pasó, pero no se cuenta en el libro."])
    return lineas


def _al_empezar(grafo, eid):
    estado = tiempo.estado(grafo, eid)
    lineas = [_situacion(grafo, personaje, x) for personaje, x in estado["personajes"].items()]
    return lineas + (_lector(grafo, estado["lector"]) if estado["lector"] else [])


def _situacion(grafo, personaje, tiene):
    """«Clara: lleva cuaderno; sabe copia; de venta cree otra cosa: …»"""
    otros = grafo.nucleo.nombres(personaje)[1:]
    fila = [frases.ir(grafo, "personaje:" + personaje)]
    fila += [" (también ", *frases.de_clase(grafo, "personaje", otros), "): "] if otros else [": "]
    partes = []
    if tiene.get("muerto"):
        partes.append(["ha muerto (", frases.a_escena(grafo, tiene["muerto"]), ")"])
    if tiene.get("lleva"):
        partes.append(["lleva ", *frases.de_clase(grafo, "objeto", tiene["lleva"])])
    if tiene.get("sufre"):
        partes.append(["sufre " + ", ".join(tiene["sufre"])])
    if tiene.get("sabe"):
        partes.append(["sabe ", *frases.de_clase(grafo, "secreto", tiene["sabe"])])
    for secreto, version in (tiene.get("cree") or {}).items():
        dicho = mentiras.decir_version(version, personaje)
        partes.append(["de ", frases.ir(grafo, "secreto:" + secreto, secreto), f" cree otra cosa: {dicho}"])
    for i, parte in enumerate(partes):
        fila += (["; "] if i else []) + parte
    return fila


def _lector(grafo, lector):
    lineas = [["El lector sabe: ", *(frases.de_clase(grafo, "secreto", lector["sabe"]) or ["nada todavía"])]]
    for secreto, version in lector.get("cree", {}).items():
        lineas.append(
            [
                "Al lector le han contado otra cosa de ",
                frases.ir(grafo, "secreto:" + secreto, secreto),
                f": {mentiras.decir_version(version)}",
            ]
        )
    for a, b in lector.get("mismos", ()):
        lineas.append(
            [
                "El lector ya sabe que ",
                frases.ir(grafo, "personaje:" + a),
                " y ",
                frases.ir(grafo, "personaje:" + b),
                " son la misma persona",
            ]
        )
    if lector["hilos"]:
        lineas.append(["Hilos abiertos: ", *frases.de_clase(grafo, "hilo", lector["hilos"])])
    return lineas


def _avisos(grafo, eid):
    nucleo = grafo.nucleo
    avisos = [choque.regla.motivo for choque in nucleo.conflictos if eid in choque.regla.escenas]
    avisos += [texto for texto, hecho in nucleo.sin_explicar if hecho.escena == eid]
    return avisos + [f"El plan pide que cuente: {texto}" for otra, texto, _ in nucleo.por_escribir if otra == eid]


def _vecinas(grafo, eid):
    if eid not in grafo.lectura:
        return []
    i = grafo.lectura.index(eid)
    enlaces = []
    if i:
        previa = grafo.lectura[i - 1]
        enlaces.append({"t": f"← escena {previa}", "ir": grafo.id_escena(previa)})
    if i + 1 < len(grafo.lectura):
        siguiente = grafo.lectura[i + 1]
        enlaces.append({"t": f"escena {siguiente} →", "ir": grafo.id_escena(siguiente)})
    return enlaces

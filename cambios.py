"""Qué depende de qué y qué ha cambiado, sobre el grafo de grafos.

- impacto: si tocas esta escena (o este personaje, objeto, secreto…), qué escenas hay que releer y por qué.
- revisar: entre una versión guardada y lo de ahora, qué hechos cambiaron, qué escenas releer y qué contradicciones
  aparecen o se resuelven. Nada se corrige solo: es una lista para el escritor.
- historial: cómo cambió lo que la historia dice de un personaje, objeto o escena de versión en versión.

Una arista se compara por lo que dice (quién, qué, a quién, en qué escena y sus detalles), no por su línea ni por su
cita: mover texto o reescribir una frase no cuenta como cambio de los hechos.
"""
from __future__ import annotations

from collections import defaultdict

import grafo as gf

# Lo que solo ordena el libro o se deduce de las fechas: no es un hecho que dependa de nada.
ORDEN = {"contiene", "sigue", "luego"}
# Lo que no forma parte de lo que dice una arista.
FUERA_DE_FIRMA = {"de", "a", "tipo", "capa", "escena", "linea", "cita", "veces", "escenas", "deducida"}
TIEMPO = {"antes de", "durante"}
# Estar en una escena o que pase en un lugar no cambia nada para las escenas de después; lo demás sí: morir, sufrir,
# presentarse, un objeto que cambia de manos, un secreto que se cuenta, un hilo que se abre o un suceso.
NO_CAMBIA = ORDEN | TIEMPO | {"está", "pasa en", "dentro de", "viaje"}
MAX_LINEAS = 40


def firma(a):
    """Lo que dice una arista, sin dónde está escrita."""
    detalle = tuple(sorted((k, str(v)) for k, v in a.items() if k not in FUERA_DE_FIRMA))
    return a["de"], a["a"], a["tipo"], str(a.get("escena")), detalle


def _es_escena(gr, ident):
    return gr.nodos.get(ident, {}).get("tipo") in ("escena", "trasfondo")


def _orden_libro(gr):
    """Para ordenar escenas como se leen; los trasfondos, al final y por fecha."""
    puesto = {e: i for i, e in enumerate(gr.lectura)}
    return lambda e: (puesto.get(e, len(puesto) + gr.puesto.get(e, 0)), str(e))


def dependientes(gr, ident):
    """{escena: [motivos]} con las escenas que hay que releer si cambia algo de `ident`."""
    if ident not in gr.nodos or gr.nodos[ident]["tipo"] in ("capa", "historia", "capitulo"):
        raise gf.ErrorGrafo(f"no hay nada que se llame «{ident}»; búscalo por su nombre")
    motivos = defaultdict(list)

    def anotar(eid, texto):
        if texto not in motivos[eid]:
            motivos[eid].append(texto)

    if _es_escena(gr, ident):
        eid = gr.nodos[ident]["clave"]
        p0 = gr.puesto.get(eid, -1)
        propias = [a for a in gr.aristas if a.get("escena") == eid and a["tipo"] not in NO_CAMBIA]
        # 1. Lo que cambia la escena (alguien muere, un objeto cambia de manos, se cuenta un secreto…) sigue valiendo
        #    después: cuentan las escenas posteriores donde vuelve a salir eso
        #    Si el cambio es de una cosa (objeto, secreto, hilo, suceso), cuenta esa cosa, no quien la toca; si es de
        #    un personaje, cuenta lo que hace después, y si muere, también que vuelva a salir.
        tocados = {}
        for a in propias:
            cosas = [i for i in (a["de"], a["a"]) if gr.nodos[i]["tipo"] in ("objeto", "secreto", "hilo", "suceso")]
            for i in cosas:
                tocados[i] = "todo"
            if not cosas:
                for i in (a["de"], a["a"]):
                    if gr.nodos[i]["tipo"] == "personaje":
                        tocados[i] = "todo" if a["tipo"] == "muere" or tocados.get(i) == "todo" else "sin estar"
        tocados.pop(ident, None)
        for a in gr.aristas:
            otra = a.get("escena")
            if otra is None or otra == eid or gr.puesto.get(otra, -1) <= p0 or a["tipo"] in ORDEN | TIEMPO:
                continue
            if any(tocados.get(i) == "todo" or tocados.get(i) == "sin estar" and a["tipo"] != "está"
                   for i in (a["de"], a["a"])):
                anotar(otra, frase(gr, a))
        # 2. Las escenas que van respecto a esta (tras, durante), en los dos sentidos
        for a in gr.aristas:
            if a["tipo"] in TIEMPO and ident in (a["de"], a["a"]):
                otro = a["a"] if a["de"] == ident else a["de"]
                anotar(gr.nodos[otro]["clave"], f"su fecha va respecto a esta escena ({a['tipo']})")
        # 3. Las reglas: lo que pasa aquí puede causar o impedir lo que pasa en otra escena
        sucesos = {i for i in tocados if gr.nodos[i]["tipo"] == "suceso"}
        for r in gr.aristas:
            if r["capa"] == "trama" and r["tipo"] in ("causa", "puede", "impide") and r["de"] in sucesos:
                for a in gr.aristas:
                    if a["a"] == r["a"] and a["tipo"] in ("ocurre", "evita") and a.get("escena") not in (None, eid):
                        anotar(a["escena"], f"la regla: {gr.nodos[r['de']]['nombre']} {r['tipo']} "
                                            f"{gr.nodos[r['a']]['nombre']}")
    else:
        for a in gr.aristas:
            if ident in (a["de"], a["a"]) and a.get("escena") is not None and a["tipo"] not in ORDEN | TIEMPO:
                anotar(a["escena"], frase(gr, a))
    return dict(motivos)


def frase(gr, a):
    """La arista en pocas palabras, sin la escena: «Julia sale», «Clara descubre copia», «cuaderno pasa a Tomás»."""
    def nombre(i):
        x = gr.nodos[i]
        return "el lector" if x["tipo"] == "lector" else f"«{x['nombre']}»" if x["tipo"] in ("secreto", "hilo", "suceso") \
            else x["nombre"]
    if _es_escena(gr, a["de"]) and a["tipo"] in gf.EN_ESCENA:
        texto = f"{nombre(a['a'])} {gf.EN_ESCENA[a['tipo']]}"
    elif _es_escena(gr, a["a"]):
        texto = f"{nombre(a['de'])} {a['tipo']}"
    elif a["tipo"] == "vínculo":
        texto = f"cambia lo que {nombre(a['de'])} siente por {nombre(a['a'])}"
    else:
        texto = f"{nombre(a['de'])} {gf.DICHO.get(a['tipo'], a['tipo'])} {nombre(a['a'])}"
    return texto if len(texto) <= 70 else texto[:69] + "…"


def _trozos_validos(gr, trozos, editar=False):
    """Los enlaces a nodos que ya no existen se quedan en texto; el salto al editor, solo si es de lo de ahora."""
    salida = []
    for t in trozos:
        if isinstance(t, dict) and ("ir" in t and t["ir"] not in gr.nodos or "editar" in t and not editar):
            if "ir" in t:
                salida.append(t["t"])
            continue
        salida.append(t)
    return salida


def impacto(gr, ident, f):
    """La vista «¿Qué depende de esto?» de un nodo."""
    motivos = dependientes(gr, ident)
    x = gr.nodos[ident]
    orden = _orden_libro(gr)
    bloques, nodos, aristas = [], {ident: gr.breve(ident, foco=True)}, []
    escena = x["clave"] if _es_escena(gr, ident) else None
    if escena is not None:
        propias = sorted([a for a in gr.aristas if a.get("escena") == escena and a["tipo"] not in ORDEN],
                         key=lambda a: a.get("linea", 0))
        if propias:
            bloques.append({"h": "Lo que fija esta escena",
                            "lineas": [gr._linea_escena(a, ident) for a in propias[:MAX_LINEAS]]})
        antes = [a for a in gr.aristas if a["tipo"] in TIEMPO and a["a"] == ident and a["tipo"] == "antes de"]
        if antes:
            bloques.append({"h": "Va después de", "lineas": [[gr.ir(a["de"])] + _detalle_tiempo(a) for a in antes]})
    escenas = sorted((e for e in motivos if gr.en_periodo(e, f)), key=orden)
    despues = [e for e in escenas if escena is None or gr.puesto.get(e, -1) > gr.puesto.get(escena, -1)]
    otras = [e for e in escenas if e not in despues]
    for titulo, lista in (("Relee después" if escena is not None else "Relee", despues),
                          ("Relee también (antes en la historia)", otras)):
        if lista:
            bloques.append({"h": f"{titulo} · {gf._n(len(lista), 'escena')}",
                            "lineas": [[gr.ir(gr.id_escena(e)), ": " + "; ".join(motivos[e][:4]) +
                                        (f" y {len(motivos[e]) - 4} más" if len(motivos[e]) > 4 else "")]
                                       for e in lista]})
    if not escenas:
        bloques.append({"h": "Relee", "lineas": [["Nada depende de esto en otras escenas."]]})
    # el grafo: el nodo, las escenas que dependen y lo que las une
    unidas = {gr.id_escena(e) for e in escenas}
    tocados = set()
    for a in gr.aristas:
        if a["tipo"] in ORDEN:
            continue
        ext = {a["de"], a["a"]}
        if escena is not None and a.get("escena") == escena or ident in ext:
            tocados |= ext - {ident}
            aristas.append(a)
    for a in gr.aristas:
        if a["tipo"] not in ORDEN and a.get("escena") in motivos and ({a["de"], a["a"]} & (tocados | {ident})):
            aristas.append(a)
    for a in aristas:
        for i in (a["de"], a["a"]):
            if i not in nodos and (i in unidas or i in tocados):
                nodos[i] = gr.breve(i)
    aristas = [a for a in aristas if a["de"] in nodos and a["a"] in nodos]
    return {"titulo": f"Si cambias {x['nombre']}",
            "subtitulo": f"{gf._n(len(escenas), 'escena')} que releer" if escenas else "Nada más depende de esto",
            "bloques": bloques, "_grafo": (list(nodos.values()), list({id(a): a for a in aristas}.values())),
            "migas": [gr.ir("historia", gr.titulo), gr.ir(ident)], "foco": ident,
            "escena": escena if escena in gr.libro.escenas else None}


def _detalle_tiempo(a):
    d = [x for x in (a.get("minimo") and f"al menos {a['minimo']}", a.get("maximo") and f"como mucho {a['maximo']}") if x]
    return [f" ({', '.join(d)})"] if d else []


def _diferencias(viejo, nuevo):
    """Las aristas que dicen algo distinto (sin las que solo ordenan) y las escenas cambiadas de fecha o título."""
    fv = {firma(a): a for a in viejo.aristas if a["tipo"] not in ORDEN}
    fn = {firma(a): a for a in nuevo.aristas if a["tipo"] not in ORDEN}
    quitadas = [fv[k] for k in fv if k not in fn]
    nuevas = [fn[k] for k in fn if k not in fv]
    fechas, titulos = [], []
    for e in nuevo.h.escenas:
        if e in viejo.h.escenas:
            if viejo.cuando(e) != nuevo.cuando(e):
                fechas.append((e, viejo.cuando(e), nuevo.cuando(e)))
            if viejo.h.escenas[e].titulo != nuevo.h.escenas[e].titulo:
                titulos.append((e, viejo.h.escenas[e].titulo, nuevo.h.escenas[e].titulo))
    return quitadas, nuevas, fechas, titulos


def revisar(viejo, nuevo, desde, f):
    """Qué cambió entre la versión `viejo` y lo de ahora, qué releer y qué contradicciones aparecen o se van."""
    quitadas, nuevas, fechas, titulos = _diferencias(viejo, nuevo)
    escenas_v, escenas_n = set(viejo.libro.escenas), set(nuevo.libro.escenas)
    tocadas = {a.get("escena") for a in quitadas + nuevas if a.get("escena") is not None}
    tocadas |= {e for e, _, _ in fechas} | (escenas_n - escenas_v)
    orden = _orden_libro(nuevo)
    cambio = []
    for e in sorted(escenas_n - escenas_v, key=orden):
        cambio.append(["+ escena nueva: ", nuevo.ir(nuevo.id_escena(e))])
    for e in sorted(escenas_v - escenas_n, key=_orden_libro(viejo)):
        cambio.append([f"− ya no está la escena {e}. {viejo.h.escenas[e].titulo}"])
    if [e for e in viejo.lectura if e in escenas_n] != [e for e in nuevo.lectura if e in escenas_v]:
        cambio.append(["Cambió el orden de las escenas en el libro"])
    for e, a, b in titulos:
        cambio.append([nuevo.ir(nuevo.id_escena(e)), f": antes se titulaba «{a}»"])
    for e, a, b in fechas:
        cambio.append([nuevo.ir(nuevo.id_escena(e)), f": la fecha pasa de {a or 'sin fecha'} a {b or 'sin fecha'}"])
    clave = lambda a: (orden(a.get("escena")) if a.get("escena") is not None else (-1, ""), a.get("linea", 0))  # noqa: E731
    for signo, gr, lista in (("+ ", nuevo, nuevas), ("− ", viejo, quitadas)):
        for a in sorted(lista, key=clave):
            cambio.append([signo] + _trozos_validos(nuevo, gr._linea_arista(a), editar=gr is nuevo))
    releer = defaultdict(list)
    for e in tocadas:
        if e in nuevo.h.escenas:
            for otra, motivos in dependientes(nuevo, nuevo.id_escena(e)).items():
                if otra not in tocadas:
                    releer[otra].append(f"por la {e}: " + "; ".join(motivos[:2]))
    for a in quitadas:  # algo que ya no está: relee donde se usaba
        if a.get("escena") not in escenas_n:
            for i in (a["de"], a["a"]):
                if i in nuevo.nodos and not _es_escena(nuevo, i):
                    for otra, motivos in dependientes(nuevo, i).items():
                        if otra not in tocadas:
                            releer[otra].append(f"usa {nuevo.nodos[i]['nombre']}")
    avisos_v = {c.regla.motivo for c in viejo.n.conflictos}
    avisos_n = {c.regla.motivo: c for c in nuevo.n.conflictos}
    bloques = [{"h": f"Cambió · {gf._n(len(cambio), 'cosa')}",
                "lineas": cambio[:MAX_LINEAS * 2] + ([[f"… y {len(cambio) - MAX_LINEAS * 2} más"]]
                                                     if len(cambio) > MAX_LINEAS * 2 else [])}]
    if not cambio:
        bloques = [{"h": "Cambió", "lineas": [["Los hechos son los mismos que en esa versión."]]}]
    nuevos = [m for m in avisos_n if m not in avisos_v]
    if nuevos:
        bloques.append({"h": "Contradicciones nuevas", "aviso": True, "lineas": [
            [m + " · "] + sum(([nuevo.ir(nuevo.id_escena(e), f"escena {e}"), " "] for e in avisos_n[m].regla.escenas
                               if nuevo.id_escena(e) in nuevo.nodos), []) for m in nuevos]})
    resueltos = sorted(avisos_v - set(avisos_n))
    if resueltos:
        bloques.append({"h": "Contradicciones resueltas", "lineas": [[m] for m in resueltos]})
    tocadas_libro = sorted((e for e in tocadas if e in nuevo.libro.escenas), key=orden)
    if tocadas_libro:
        bloques.append({"h": "Escenas que cambiaste", "lineas": [
            sum(([nuevo.ir(nuevo.id_escena(e), e), " "] for e in tocadas_libro), [])]})
    lista = sorted((e for e in releer if e in nuevo.libro.escenas or e in nuevo.h.trasfondos), key=orden)
    if lista:
        bloques.append({"h": f"Relee · {gf._n(len(lista), 'escena')}", "lineas": [
            [nuevo.ir(nuevo.id_escena(e)), ": " + "; ".join(sorted(set(releer[e]))[:3])] for e in lista]})
    # el grafo: escenas cambiadas, las que releer y lo que cambió entre ellas
    nodos = {}
    for e in tocadas_libro:
        nodos[nuevo.id_escena(e)] = nuevo.breve(nuevo.id_escena(e), foco=True)
    for e in lista:
        nodos.setdefault(nuevo.id_escena(e), nuevo.breve(nuevo.id_escena(e)))
    aristas = [a for a in nuevas if a["de"] in nuevo.nodos and a["a"] in nuevo.nodos]
    for a in aristas:
        for i in (a["de"], a["a"]):
            nodos.setdefault(i, nuevo.breve(i))
    return {"titulo": "Qué cambió", "subtitulo": f"Desde «{desde}»", "bloques": bloques,
            "_grafo": (list(nodos.values()), aristas), "migas": [nuevo.ir("historia", nuevo.titulo)],
            "cambios": len(cambio), "releer": len(lista), "contradicciones": len(nuevos)}


def historial(ident, versiones, ahora, f):
    """Cómo cambió lo que la historia dice de `ident`, de la versión más vieja a lo de ahora.
    `versiones`: [(título, cuándo, grafo)] de la más vieja a la más nueva."""
    if ident not in ahora.nodos or ahora.nodos[ident]["tipo"] in ("capa", "historia"):
        raise gf.ErrorGrafo(f"no hay nada que se llame «{ident}»; búscalo por su nombre")
    pasos = list(versiones) + [("Ahora", "sin guardar como versión", ahora)]
    bloques, previo = [], None
    for titulo, cuando, gr in pasos:
        suyas = {firma(a): a for a in gr.aristas if ident in (a["de"], a["a"]) and a["tipo"] not in ORDEN}
        if previo is None:
            if ident in gr.nodos:
                lineas = [["Aparece con " + gf._n(len(suyas), "hecho")]]
                bloques.append({"h": f"{titulo} · {cuando}", "lineas": lineas})
        else:
            gp, antes = previo
            mas = [suyas[k] for k in suyas if k not in antes]
            menos = [antes[k] for k in antes if k not in suyas]
            lineas = [["+ "] + _trozos_validos(ahora, gr._linea_arista(a, ident), editar=gr is ahora) for a in mas]
            lineas += [["− "] + _trozos_validos(ahora, gp._linea_arista(a, ident)) for a in menos]
            if ident in gr.nodos and ident not in gp.nodos:
                lineas.insert(0, ["Aparece"])
            if ident in gp.nodos and ident not in gr.nodos:
                lineas.insert(0, ["Desaparece"])
            if lineas:
                bloques.append({"h": f"{titulo} · {cuando}", "lineas": lineas[:MAX_LINEAS]})
        previo = (gr, suyas)
    if not versiones:
        bloques.insert(0, {"h": "Sin versiones", "lineas": [[
            "Aún no hay versiones guardadas: guarda una en Archivo → Versiones y aquí verás cómo cambia."]]})
    elif len(bloques) <= 1:
        bloques.append({"h": "Sin cambios", "lineas": [["No ha cambiado en ninguna versión."]]})
    nodos, aristas = ahora._vecindad(ident, f)
    x = ahora.nodos[ident]
    return {"titulo": f"Historia de {x['nombre']}", "subtitulo": f"En {gf._n(len(versiones), 'versión', 'versiones')}",
            "bloques": list(reversed(bloques)), "_grafo": (nodos, aristas),
            "migas": [ahora.ir("historia", ahora.titulo), ahora.ir(ident)], "foco": ident}

"""El flujo de una historia, como un diagrama de decisiones: qué escena lleva a cuál, y qué otros caminos hay.

- `flujo`: las escenas y las preguntas de la trama, unidas por lo que de verdad las une. Una flecha sale de la escena donde
  alguien se entera de algo y llega a la escena donde lo usa; de donde se coge un objeto a donde se da; de una causa a su
  efecto según las reglas. Si a una escena no la trae nada de eso, la une con la anterior donde sale alguien suyo.
- `caminos`: lo que podría pasar en vez de lo escrito, o además. No se inventa nada: sale de los giros que ya están
  anotados («¿y si Julia no muere?»), de lo que alguien sabe y otro no, de las preguntas sin responder y de las reglas.
  Cada camino se ensaya en el núcleo, que dice qué escenas habría que cambiar.

Aquí no se lee ni se escribe ningún archivo, y no hace falta IA. Las ideas de la IA local son caminos aparte (`de_ia`).
"""
from __future__ import annotations

import hashlib
import json
import re

import ghostwriter as g

GIROS = ("muere", "descubre", "revela", "destruye", "da", "ocurre", "evita")
DE_OBJETO = {"muestra": 0, "destruye": 0, "coge": 1, "usa": 1, "da": 1, "deja": 1}  # verbo -> en qué argumento va
POR_ESCENA = 3  # caminos que se enseñan como mucho de cada escena


def _corta(t, n=70):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0].rstrip(" ,.;:") + "…"


MINUSCULA = set("""el la lo los las un una unos unas a al de del en con por para sin se su sus no ni hay nadie alguien nada algo
todo todos toda todas este esta estos estas ese esa esos esas que quien cuando donde si ya también tampoco""".split())


def _baja(t):
    """Una frase dentro de otra: sin la mayúscula inicial, salvo que empiece por lo que puede ser un nombre."""
    return t[:1].lower() + t[1:] if t.split(" ")[0].lower() in MINUSCULA else t


# ------------------------------------------------------------------ lo escrito

def _hechos(n):
    """[(escena, verbo, argumentos, hecho)] en el orden de lectura; los trasfondos, delante."""
    salida = []
    for v, a, _, f in n.h.sucesos:
        if f.escena is not None:
            salida.append((f.escena, v, list(a), f))
    for e in n.h.escenas.values():
        for v, p, s, oyentes, f in e.saberes:
            salida.append((e.id, v, [p, s, *oyentes], f))
    puesto = {e: i for i, e in enumerate(lectura(n))}
    return sorted(salida, key=lambda x: (puesto.get(x[0], -1), x[3].linea))


def lectura(n):
    return list(n.libro.escenas)


def _motivos(n):
    """{(de, a): [(texto corto, texto largo)]} con lo que une unas escenas con otras, y {hilo: [(verbo, escena)]}."""
    h, une, hilos = n.h, {}, {}
    orden = {e: i for i, e in enumerate(n.orden())}
    uno = lambda p: n.uno.get(p, p)

    def unir(de, a, corto, largo):
        if de != a and (corto, largo) not in une.setdefault((de, a), []):
            une[de, a].append((corto, largo))

    hechos = sorted(_hechos(n), key=lambda x: (orden.get(x[0], -1), x[3].linea))
    aprende, manos, pasa = {}, {}, {}
    for e, v, a, _ in hechos:
        if v in ("menciona", "revela", "soliloquio", "aparte") and len(a) > 1 and (uno(a[0]), a[1]) in aprende:
            unir(aprende[uno(a[0]), a[1]], e, f"{a[0]} ya lo sabe", f"{a[0]} ya sabe que «{h.secretos.get(a[1], a[1])}»")
        if v in ("descubre", "revela"):
            for p in [a[0]] if v == "descubre" else a[2:]:
                aprende.setdefault((uno(p), a[1]), e)
        if v in DE_OBJETO:
            o = a[DE_OBJETO[v]]
            if o in manos:
                unir(manos[o], e, o, f"«{o}» viene de ahí")
            manos[o] = e
        if v in ("ocurre", "evita"):
            quien = a[1] if len(a) > 1 else None
            for causas, efecto, s, _, _ in h.reglas:
                if s == a[0] and (efecto == "impide") == (v == "evita"):
                    for c in causas:
                        for (x, q), donde in list(pasa.items()):
                            if x == c and (quien is None or q in (quien, None)):
                                unir(donde, e, "por eso", f"«{h.posibles[c]}» "
                                     f"{'impide' if efecto == 'impide' else 'lleva a'} «{h.posibles[s]}»")
            if v == "ocurre":
                pasa.setdefault((a[0], quien), e)
        if v in ("abre", "avanza", "cierra"):
            hilos.setdefault(a[0], []).append((v, e))
    return une, hilos


def flujo(n, resueltos=()):
    """{nodos, flechas}: lo escrito. `resueltos`: motivos de avisos que ya explica otro libro de la saga."""
    h, ids = n.h, lectura(n)
    puesto = {e: i for i, e in enumerate(ids)}
    une, hilos = _motivos(n)
    nodos, flechas, usa_fuera = [], [], set()
    giros = {}
    for e, v, a, _ in _hechos(n):
        if v in ("muere", "destruye") or v == "descubre" or v == "revela":
            giros.setdefault(e, []).append(_giro(h, v, a))
    antes = {}  # escena -> de cuáles viene
    luego = {}  # lo que se cuenta después de lo que provoca: no se dibuja, se dice
    for (de, a), motivos in une.items():
        if a not in puesto:
            continue
        if de in puesto and puesto[de] > puesto[a]:
            luego.setdefault(a, []).append({"escena": de, "texto": motivos[0][1]})
            continue
        if de not in puesto:
            usa_fuera.add(de)
        antes.setdefault(a, set()).add(de)
        flechas.append({"de": f"e:{de}", "a": f"e:{a}", "tipo": "porque", "texto": _rotulo(motivos),
                        "largo": "; ".join(x[1] for x in motivos)})
    preguntas, ultimo = [], {}
    for hilo, pasos in hilos.items():
        en_libro = sorted([(v, e) for v, e in pasos if e in puesto], key=lambda x: puesto[x[1]])
        abre = next((e for v, e in en_libro if v == "abre"), None)
        if abre is None:
            continue
        q, previo = f"p:{hilo}", f"p:{hilo}"
        cierra = any(v == "cierra" and puesto[e] >= puesto[abre] for v, e in en_libro)
        preguntas.append((q, hilo, cierra))
        nodos.append({"id": q, "tipo": "pregunta", "texto": h.hilos[hilo], "hilo": hilo, "escena": abre, "abierta": not cierra,
                      "aposta": h.abiertos.get(("hilo", hilo))})
        flechas.append({"de": f"e:{abre}", "a": q, "tipo": "pregunta", "texto": "", "largo": "Aquí se plantea"})
        vistos = {abre}
        for v, e in en_libro:
            if e in vistos and not (v == "cierra" and previo != f"e:{e}"):
                continue
            if e == abre:  # se abre y se cierra en la misma escena: no hace falta flecha
                continue
            vistos.add(e)
            flechas.append({"de": previo, "a": f"e:{e}", "tipo": "pregunta", "texto": "se responde" if v == "cierra" else "avanza",
                            "largo": f"{'Se responde' if v == 'cierra' else 'Avanza'}: {h.hilos[hilo]}"})
            antes.setdefault(e, set()).add(abre)
            previo = f"e:{e}"
        ultimo[hilo] = previo
    sale = {f["de"][2:] for f in flechas if f["de"].startswith("e:")}
    sueltas = [e for e in ids if e not in sale and e != ids[-1]]
    for i, e in enumerate(ids[1:], 1):  # nada la trae: sigue a la última donde sale alguien suyo
        if not antes.get(e):
            gente = set(n.personas(h.escenas[e].presentes))
            de = next((x for x in reversed(ids[:i]) if gente & set(n.personas(h.escenas[x].presentes))), ids[i - 1])
            flechas.append({"de": f"e:{de}", "a": f"e:{e}", "tipo": "sigue", "texto": "", "largo": "Sigue en el libro"})
            sale.add(de)
    for i, e in enumerate(ids[:-1]):  # nada sale de ella: el libro sigue
        if e not in sale:
            flechas.append({"de": f"e:{e}", "a": f"e:{ids[i + 1]}", "tipo": "sigue", "texto": "", "largo": "Sigue en el libro"})
    for e in sorted(usa_fuera, key=n.orden().index):
        nodos.append({"id": f"e:{e}", "tipo": "trasfondo", "escena": e, "texto": h.escenas[e].titulo if e in h.escenas
                      else h.trasfondos[e].titulo, "giros": giros.get(e, [])})
    for e in ids:
        x = h.escenas[e]
        nodos.append({"id": f"e:{e}", "tipo": "giro" if giros.get(e) else "escena", "escena": e, "texto": x.titulo,
                      "capitulo": x.capitulo, "giros": giros.get(e, []), "suelta": e in sueltas,
                      "luego": luego.get(e, [])})
    if ids:
        nodos.append({"id": "fin", "tipo": "fin", "texto": "Fin"})
        flechas.append({"de": f"e:{ids[-1]}", "a": "fin", "tipo": "sigue", "texto": "", "largo": "Acaba el libro"})
    for q, hilo, cierra in preguntas:
        if not cierra:
            en_otro = any(t for t in resueltos if h.hilos[hilo] in t)
            nodos.append({"id": f"x:{hilo}", "tipo": "abierto", "hilo": hilo, "aposta": bool(h.abiertos.get(("hilo", hilo))) or en_otro,
                          "texto": "En otro libro" if en_otro else "Queda para después" if h.abiertos.get(("hilo", hilo))
                          else "Sin responder"})
            flechas.append({"de": ultimo[hilo], "a": f"x:{hilo}", "tipo": "pregunta", "texto": "no", "largo": f"No se responde: {h.hilos[hilo]}"})
    juntas = {}  # dos razones entre las mismas dos cajas son una flecha
    for f in flechas:
        x = juntas.setdefault((f["de"], f["a"]), f)
        if x is not f:
            x["texto"] = f["texto"] or x["texto"]
            x["largo"] += "; " + f["largo"]
    return {"nodos": nodos, "flechas": list(juntas.values())}


def _rotulo(motivos):
    cortos = list(dict.fromkeys(m[0] for m in motivos))
    return _corta(cortos[0], 22) + (f" y {len(cortos) - 1} más" if len(cortos) > 1 else "")


def _giro(h, v, a):
    s = lambda k: h.secretos.get(k, k)
    return {"muere": lambda: f"Muere {a[0]}", "destruye": lambda: f"Se destruye «{a[0]}»",
            "descubre": lambda: f"{a[0]} descubre que «{s(a[1])}»",
            "revela": lambda: f"{a[0]} le cuenta a {g.con_y(a[2:])} que «{s(a[1])}»"}[v]()


# ------------------------------------------------------------------ lo que podría pasar

def _avisos(n):
    """{motivo: [escenas]} con todo lo que el núcleo encuentra mal o sin explicar; delante, las que nombra el motivo."""
    def nombradas(t):
        return [x for x in re.findall(r"\bescena (\w+)", re.sub("«[^»]*»", "", t)) if x in n.libro.escenas]

    salida = {}
    for c in n.conflictos:
        salida[c.regla.motivo] = [e for e in dict.fromkeys([*nombradas(c.regla.motivo), *c.regla.escenas]) if e in n.libro.escenas]
    for t, f in [*n.sin_explicar, *n.abiertos]:
        salida[t] = list(dict.fromkeys([*nombradas(t), *([f.escena] if f.escena in n.libro.escenas else [])]))
    return salida


def ensayar(texto, quita=(), pone=()):
    """El núcleo de la historia sin esas líneas y con esos hechos [(escena, hecho)]. No mueve las demás líneas."""
    lineas = texto.rstrip("\n").split("\n")
    for i in quita:
        lineas[i - 1] = ""
    for escena, hecho in pone:
        lineas += [f"sigue {_nombre(escena)}", "  " + hecho]
    return g.Nucleo(g.leer("\n".join(lineas) + "\n"))


def _nombre(x):
    return x if x.isalnum() else f'"{x}"'


def _id(tipo, *partes):
    return tipo + "-" + hashlib.sha256(json.dumps(partes, ensure_ascii=False).encode()).hexdigest()[:12]


def _si_no(n, e, v, a):
    """La pregunta de un giro escrito, en español, y el hecho contrario si lo hay. None si no es un giro."""
    h = n.h
    s = lambda k: _baja(h.secretos.get(k, k))
    if v == "muere":
        return f"¿Y si {a[0]} no muere?", None
    if v == "destruye":
        return f"¿Y si no se destruye «{a[0]}»?", None
    if v == "descubre":
        return f"¿Y si {a[0]} no se entera aquí de que {s(a[1])}?", None
    if v == "revela":
        return f"¿Y si {a[0]} no le cuenta a {g.con_y(a[2:])} que {s(a[1])}?", None
    if v == "da":
        return f"¿Y si {a[0]} no le da «{a[1]}» a {a[3]}?", None
    quien = f" ({a[1]})" if len(a) > 1 and a[1] not in h.posibles[a[0]] else ""
    if v == "ocurre":
        return f"¿Y si no llega a pasar que {_baja(h.posibles[a[0]])}{quien}?", None
    if v == "evita" and any(x["suceso"] == a[0] for x in n.momentos[n.orden().index(e)]["activos"]):
        return f"¿Y si sigue siendo así: {_baja(h.posibles[a[0]])}{quien}?", None
    if v == "evita":
        return f"¿Y si al final pasa: {_baja(h.posibles[a[0]])}{quien}?", "ocurre " + " ".join(_nombre(x) for x in a[:2])
    return None


def _caminos_de_giros(n, texto, e, antes):
    for escena, v, a, f in _hechos(n):
        if escena != e or v not in GIROS or not (x := _si_no(n, e, v, a)):
            continue
        c = _probar(n, texto, antes, {"id": _id("no", e, v, a), "clase": "giro", "escena": e, "texto": x[0]},
                    quita=[f.linea], pone=[(e, x[1])] if x[1] else [], cambia=(v, a))
        if c and (c["toca"] or c["aqui"] or c["arregla"] or v == "muere"):  # si nada depende de ello, no es un giro
            yield c


def _caminos_de_secretos(n, texto, e, antes, gr):
    """Alguien lo sabe, otro que está delante no: ¿y si se lo cuenta?"""
    h, x = n.h, n.h.escenas[e]
    vivos = [p for p in x.presentes if not n.situacion.get(e, {}).get(p, {}).get("muerto")]
    sabe = {p: set(v) for p, v in gr.saber_antes(e).items()}
    aqui = {}
    for v, p, s, oyentes, _ in x.saberes:
        if v == "descubre":
            sabe.setdefault(p, set()).add(s)
        for o in oyentes:
            sabe.setdefault(o, set()).add(s)
        aqui.setdefault(s, []).append((v, p))
    orden = n.orden()
    despues = orden[orden.index(e) + 1:]
    candidatos = []
    for s in h.secretos:
        for p in vivos:
            if s not in sabe.get(p, ()):
                continue
            for q in vivos:
                if q == p or n.es(p, q) or s in sabe.get(q, ()):
                    continue
                luego = [d for d in despues for v, r, t, oy, _ in h.escenas[d].saberes
                         if t == s and (v == "descubre" and r == q or q in oy)]
                miente = any(v["secreto"] == s and q in v["a"] and orden.index(v["escena"]) <= orden.index(e) for v in n.versiones)
                tienta = any(v in ("menciona", "soliloquio", "aparte") for v, _ in aqui.get(s, ()))
                habla = bool(re.search(rf"\b{re.escape(q)}\b", h.secretos[s]))  # el secreto trata de quien lo escucharía
                peso = 3 * miente + 3 * tienta + 3 * habla + 2 * bool(luego)
                if peso:
                    candidatos.append((peso + (n.uno.get(p, p) == p), p, q, s, luego))
    candidatos.sort(key=lambda c: -c[0])
    vistos = set()
    for peso, p, q, s, luego in candidatos:
        if (q, s) in vistos or len(vistos) == POR_ESCENA:  # basta con que se lo cuente uno
            continue
        vistos.add((q, s))
        c = _probar(n, texto, antes, {"id": _id("cuenta", e, p, q, s), "clase": "secreto", "escena": e,
                                      "texto": f"¿Y si {p} le cuenta a {q} que {_baja(h.secretos[s])}?", "tema": f"{q}·{s}"},
                    pone=[(e, f"revela {_nombre(p)} {_nombre(s)} a {_nombre(q)}")])
        if c:
            c["peso"] += peso
            for d in luego[:1]:
                if not any(t["escena"] == d for t in c["toca"]):
                    _toca(c, d, f"{q} ya lo sabría: esa sorpresa se pierde o hay que cambiarla")
            for v in n.versiones:
                if v["secreto"] == s and q in v["a"] and v["escena"] in despues:
                    _toca(c, v["escena"], f"{v['quien']} ya no podría engañar a {q}")
            yield c


def _caminos_de_reglas(n, texto, e, antes):
    """Lo que tus reglas dicen que debería o podría pasar después de esta escena, y no pasa nunca."""
    h, orden = n.h, n.orden()
    k = orden.index(e)
    ya = {(x["suceso"], x["quien"]) for x in n.momentos[k]["predicciones"]}
    pasa = {a[0] for v, a, _, f in h.sucesos if v in ("ocurre", "evita")}
    for x in n.momentos[k + 1]["predicciones"]:
        if (x["suceso"], x["quien"]) in ya or x["suceso"] in pasa:
            continue
        quien = f" ({x['quien']})" if x["quien"] else ""
        c = _probar(n, texto, antes, {"id": _id("regla", e, x["suceso"], x["quien"]), "clase": "regla", "escena": e,
                                      "texto": f"{'Debería' if x['seguro'] else 'Podría'} pasar: {_baja(h.posibles[x['suceso']])}{quien}"},
                    pone=[(e, "ocurre " + _nombre(x["suceso"]) + (f" {_nombre(x['quien'])}" if x["quien"] else ""))])
        if c:
            c["peso"] += 6 if x["seguro"] else 4
            yield c


def _caminos_de_preguntas(n, texto, e, antes):
    """Al acabar el libro: lo que se quedó sin responder."""
    if e != lectura(n)[-1]:
        return
    _, hilos = _motivos(n)
    for hilo, pasos in hilos.items():
        if any(v == "cierra" for v, _ in pasos) or ("hilo", hilo) in n.h.abiertos:
            continue
        c = _probar(n, texto, antes, {"id": _id("responde", hilo), "clase": "pregunta", "escena": e, "hilo": hilo,
                                      "texto": f"Responder antes de acabar: {n.h.hilos[hilo]}"},
                    pone=[(e, f"cierra {_nombre(hilo)}")])
        if c:
            c["peso"] += 8
            yield c


def _toca(c, escena, motivo):
    x = next((t for t in c["toca"] if t["escena"] == escena), None)
    if x is None:
        c["toca"].append({"escena": escena, "motivos": [motivo]})
    elif motivo not in x["motivos"]:
        x["motivos"].append(motivo)


def _probar(n, texto, antes, c, quita=(), pone=(), cambia=None):
    """El camino con lo que diría el núcleo: qué escenas habría que cambiar, qué arregla y qué deja abierto."""
    try:
        m = ensayar(texto, quita, pone)
    except g.ErrorGhost:
        return None  # lo contrario no se puede ni escribir: no es un camino
    ahora = _avisos(m)
    c.update(toca=[], aqui=[], arregla=[t for t in antes if t not in ahora], peso=0,
             lineas=list(quita), pone=[p for _, p in pone])
    for t, escenas in ahora.items():
        if t in antes:
            continue
        otras = [e for e in escenas if e != c["escena"]]
        if otras:
            _toca(c, otras[0], t)
        else:
            c["aqui"].append(t)
    if cambia and cambia[0] == "muere":
        orden = n.orden()
        c["nota"] = f"{cambia[1][0]} podría volver a salir desde aquí." if orden.index(c["escena"]) < len(orden) - 1 else ""
        c["peso"] += 4
    if cambia and cambia[0] in ("descubre", "revela", "evita"):
        c["peso"] += 1
    c["peso"] += 2 * len(c["toca"]) + len(c["arregla"])
    return c


def caminos(n, texto, e, gr):
    """Los caminos posibles desde una escena, del que más cambia la historia al que menos."""
    antes = _avisos(n)
    todos = [c for hace in (_caminos_de_giros(n, texto, e, antes), _caminos_de_secretos(n, texto, e, antes, gr),
                            _caminos_de_reglas(n, texto, e, antes), _caminos_de_preguntas(n, texto, e, antes)) for c in hace if c]
    puesto = {x: i for i, x in enumerate(lectura(n))}
    for c in todos:
        c["toca"].sort(key=lambda t: puesto.get(t["escena"], -1))
    vistos, salida = set(), []
    for c in sorted(todos, key=lambda c: -c["peso"]):
        if c["texto"] not in vistos:
            vistos.add(c["texto"])
            salida.append(c)
    return salida


def de_ia(futuros, ids):
    """Las ideas que ya dio la IA local, como caminos: cada plazo vuelve a la historia más o menos lejos."""
    salida = []
    for e, x in futuros.items():
        if e not in ids:
            continue
        i = ids.index(e)
        for plazo, salto in (("corto", 1), ("medio", 3), ("largo", None)):
            for o in x["plazos"].get(plazo, []):
                j = None if salto is None else i + salto
                salida.append({"id": _id("ia", e, plazo, o["que"]), "clase": "ia", "escena": e, "texto": o["que"], "plazo": plazo,
                               "peso": o["peso"], "vieja": x.get("vieja", False), "idea": o,
                               "vuelve": ids[j] if j is not None and j < len(ids) else None})
    return salida

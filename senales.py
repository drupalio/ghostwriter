"""Señales entre los libros de una saga: cuando un libro cambia, se enteran los que dependen de lo que cambió.

Funciona como los «signals» de la programación reactiva:

- la señal es cada libro: cambia cuando cambian sus hechos (reescribir una frase no es un cambio);
- cada libro escucha lo que lee de los demás, y nadie lo declara a mano: si en una escena sale el cuaderno, escucha quién
  lo lleva al llegar ahí; si sale Refugio, si vive; si se nombra un secreto, quién lo sabe (`lecturas`);
- el aviso solo salta si ese valor es distinto del que el libro ya conocía (`pulso`). Si el cambio no le afecta, no se
  entera; si se deshace o se arregla, el aviso se retira solo.

Hay dos avisos: un «choque» es una contradicción entre libros y dura hasta que se arregla; un «cambio» es algo que otro
libro usa y ya no es como era: no es un error, y dura hasta que el escritor lo da por visto.

Aquí no se lee ni se escribe ningún archivo: de guardar el estado se ocupa interfaz.py, en .ghostwriter/.
"""
from __future__ import annotations

import re

import saga

DE_OBJETO = {"muestra": 0, "destruye": 0, "coge": 1, "usa": 1, "da": 1, "deja": 1}  # verbo -> en qué argumento va
DE_SECRETO = {"descubre": 1, "menciona": 1, "revela": 1, "version": 1, "soliloquio": 1, "aparte": 1, "lector": 1, "sabe": 1}
DE_HILO = {"abre": 0, "avanza": 0, "cierra": 0}
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre",
         "diciembre")


# ------------------------------------------------------------------ lo que cada libro lee de los demás

def lecturas(unida, nucleo, grafo):
    """({libro: {clave: valor}}, {libro: {clave: [sus escenas donde lo usa]}}). La clave dice qué se lee («vida|Refugio»)
    y el valor, cómo está cada vez que el libro lo usa, sin repetir: [«vive», «muere en 1902»]."""
    h, valores, donde = nucleo.h, {}, {}
    uno = lambda p: nucleo.uno.get(p, p)
    cuando = {}

    def muerte(eid):
        if eid not in cuando:
            cuando[eid] = grafo.cuando(eid) or ""
        return cuando[eid]

    gente = {b.numero: set() for b in unida.libros}
    juntos = {b.numero: set() for b in unida.libros}
    for e in nucleo.orden():
        b = unida.libro_de(e)
        if b in gente:
            aqui = _nombrados(h, h_escena(h, e))["personaje"]
            gente[b] |= aqui
            juntos[b] |= {(p, q) for p in h_escena(h, e).presentes for q in h_escena(h, e).presentes if p != q}

    def leer(libro, clave, valor, escena):
        suyos = valores.setdefault(libro, {}).setdefault(clave, [])
        if not suyos or suyos[-1] != valor:
            suyos.append(valor)
        sitios = donde.setdefault(libro, {}).setdefault(clave, [])
        if escena is not None and escena not in sitios:
            sitios.append(escena)

    for b in unida.libros:
        valores[b.numero], donde[b.numero] = {}, {}
    for eid in nucleo.orden():
        libro = unida.libro_de(eid)
        if libro not in valores:
            continue
        usa, sit = _nombrados(h, h_escena(h, eid)), nucleo.situacion.get(eid, {})
        corta = saga.de_escena(eid)[1]
        for p in sorted(usa["personaje"]):
            x = sit.get(p, {})
            leer(libro, f"vida|{p}", f"muere|{muerte(x['muerto'])}" if x.get("muerto") else "vive", corta)
            leer(libro, f"heridas|{p}", sorted(x.get("sufre", [])), corta)
        for o in sorted(usa["objeto"]):
            leer(libro, f"objeto|{o}", sorted({uno(p) for p, x in sit.items() if o in x.get("lleva", [])}), corta)
        if usa["secreto"]:
            saben = saga._sabe_al_empezar(nucleo, eid)
            for s in sorted(usa["secreto"]):
                quienes = {uno(p) for p, x in saben if x == s and p in gente[libro]}
                if s in nucleo.lector.get(eid, {}).get("sabe", ()):
                    quienes.add("")  # el lector
                leer(libro, f"saber|{s}", sorted(quienes), corta)
                leer(libro, f"secreto|{s}", h.secretos[s], corta)
        for i in sorted(usa["hilo"]) if eid in nucleo.lector else ():
            leer(libro, f"hilo|{i}", i in nucleo.lector[eid]["hilos"], corta)
            leer(libro, f"pregunta|{i}", h.hilos[i], corta)
    for b in unida.libros:
        n, suyos = b.numero, gente[b.numero]
        for p in sorted(suyos):
            nace = h.personajes.get(p)
            if nace:
                leer(n, f"nace|{p}", [nace[0].isoformat(), nace[1].isoformat()], None)
        for x in h.relaciones:
            if x[0] in suyos and x[2] in suyos:
                leer(n, f"relacion|{x[0]}|{x[2]}", x[1], None)
        for p, q in sorted(juntos[n]):
            v = saga._ultimo(h.vinculos, lambda x, p=p, q=q: x[:2] == (p, q), unida, n)
            if v:
                leer(n, f"vinculo|{p}|{q}", dict(sorted(v[2].items())), None)
        for quien, cual in sorted({(x[1], x[2]) for x in h.datos if x[1] in suyos}):
            v = saga._ultimo(h.datos, lambda x, a=quien, c=cual: x[1:3] == (a, c), unida, n)
            if v:
                leer(n, f"dato|{quien}|{cual}", str(v[3]), None)
    for d in donde.values():  # lo que no es de una escena concreta: se mira donde sale su personaje
        for clave in d:
            if not d[clave]:
                d[clave] = d.get("vida|" + clave.split("|")[1], [])[:1]
    return valores, donde


def h_escena(h, eid):
    return h.escenas.get(eid) or h.trasfondos[eid]


def _nombrados(h, e):
    """Los personajes, objetos, secretos e hilos que usa una escena."""
    usa = {"personaje": set(e.presentes), "objeto": set(), "secreto": set(), "hilo": set()}
    for verbo, piezas, _ in e.lineas:
        usa["personaje"] |= {p for p in piezas if p in h.personajes}
        for tipo, verbos, hay in (("objeto", DE_OBJETO, h.objetos), ("secreto", DE_SECRETO, h.secretos),
                                  ("hilo", DE_HILO, h.hilos)):
            i = verbos.get(verbo)
            if i is not None and len(piezas) > i and piezas[i] in hay:
                usa[tipo].add(piezas[i])
    return usa


# ------------------------------------------------------------------ el pulso

def clave_choque(aviso, rutas, titulos):
    """Un choque, sin los números que cambian al mover escenas o libros: es el mismo aunque cambie de escena."""
    texto = saga.ESCENA_SAGA.sub(lambda m: rutas.get(int(m[1]), m[1]), aviso.motivo)
    texto = re.sub(r"\blibro (\d+), «[^»]*»", lambda m: rutas.get(int(m[1]), m[1]), texto)
    texto = re.sub(r"\blibro (\d+) y el (\d+)", lambda m: " ".join(sorted(rutas.get(int(x), x) for x in m.groups())), texto)
    return f"{aviso.clase}|{aviso.tipo}|{texto}"


def pulso(antes, libros, choques, leen, hora):
    """El estado nuevo y lo que hay que avisar.
    antes: el estado anterior (o None la primera vez, que no avisa de nada: es el punto de partida).
    libros: {archivo: huella de sus hechos}. choques: {clave}. leen: {archivo: {clave: valor}}."""
    if not antes:
        return {"libros": dict(libros), "choques": {c: {"por": [], "desde": None} for c in choques},
                "visto": {b: dict(x) for b, x in leen.items()}, "ultimo": {b: dict(x) for b, x in leen.items()},
                "origen": {}}, []
    cambiados = [b for b in libros if antes["libros"].get(b) not in (None, libros[b])]
    nuevo = {"libros": dict(libros), "choques": {}, "visto": {}, "ultimo": {b: dict(x) for b, x in leen.items()}, "origen": {}}
    emite = []
    for c in choques:
        nuevo["choques"][c] = antes["choques"].get(c) or {"por": cambiados, "desde": hora}
        if c not in antes["choques"] and cambiados:
            emite.append({"tipo": "choque", "por": cambiados, "clave": c})
    for b, lee in leen.items():
        if b not in antes["visto"]:  # un libro recién llegado empieza al día
            nuevo["visto"][b] = dict(lee)
            continue
        conocia, ultimo = antes["visto"][b], antes["ultimo"].get(b, {})
        origen = dict(antes["origen"].get(b, {}))
        otros, el_mismo = [x for x in cambiados if x != b], b in cambiados
        visto = {}
        for k in {**conocia, **lee}:
            x, y = lee.get(k), conocia.get(k)
            if x == y or k in origen and x is None and el_mismo:  # como estaba, o el libro ya no lo usa
                origen.pop(k, None)
                y = x
            elif k in origen:
                if x != ultimo.get(k) and otros:  # sigue pendiente, y ha vuelto a cambiar
                    origen[k] = {"por": sorted({*origen[k]["por"], *otros}), "desde": hora}
                    emite.append({"tipo": "cambio", "para": b, "por": otros, "clave": k})
            elif otros and not (el_mismo and (x is None or y is None)):
                origen[k] = {"por": otros, "desde": hora}
                emite.append({"tipo": "cambio", "para": b, "por": otros, "clave": k})
            else:  # lo cambió el propio libro, o el escritor en la pantalla de la saga: ya lo sabe
                y = x
            if y is not None or k in origen:
                visto[k] = y
        nuevo["visto"][b] = visto
        if origen:
            nuevo["origen"][b] = origen
    return nuevo, emite


def dar_por_visto(estado, libro, de=None):
    """El escritor ya lo ha mirado: lo de ahora pasa a ser lo que ese libro conoce. `de`: solo lo que viene de ese libro."""
    origen, visto = estado["origen"].get(libro, {}), estado["visto"].get(libro, {})
    for k in [k for k, x in origen.items() if de is None or de in x["por"]]:
        del origen[k]
        x = estado["ultimo"].get(libro, {}).get(k)
        if x is None:
            visto.pop(k, None)
        else:
            visto[k] = x
    if not origen:
        estado["origen"].pop(libro, None)
    return estado


# ------------------------------------------------------------------ dicho en español

def fecha(t):
    """«1902-09-14 16:00» → «el 14 de septiembre de 1902». Lo que no es una fecha suelta se queda como está."""
    m = re.fullmatch(r"(\d{4})(?:-(\d\d))?(?:-(\d\d))?(?: \d\d:\d\d)?", t or "")
    if not m:
        return t or ""
    if m[3]:
        return f"el {int(m[3])} de {MESES[int(m[2]) - 1]} de {m[1]}"
    return f"en {MESES[int(m[2]) - 1]} de {m[1]}" if m[2] else f"en {m[1]}"


def _periodo(x):
    a, b = x
    if a == b:
        return fecha(a)
    if a[:7] == b[:7]:
        return fecha(a[:7])
    return f"en {a[:4]}" if a[:4] == b[:4] else f"entre {a[:4]} y {b[:4]}"


def _primera_diferencia(antes, ahora):
    """Las listas guardan cómo estaba algo cada vez que el libro lo usa: lo que se cuenta es la primera que cambia."""
    a, b = antes or [], ahora or []
    for i in range(max(len(a), len(b))):
        x, y = a[i] if i < len(a) else None, b[i] if i < len(b) else None
        if x != y:
            return (a[-1] if a else None) if x is None else x, (b[-1] if b else None) if y is None else y
    return None, None


def decir(clave, antes, ahora, h, vinculo=None):
    """Lo que cambió, en una frase para quien escribe el libro que lo usa."""
    tipo, *a = clave.split("|")
    x, y = _primera_diferencia(antes, ahora)
    lista = lambda ns: saga.g.con_y(["el lector" if n == "" else n for n in sorted(ns, key=lambda n: n == "")])
    if tipo == "vida":
        if y == "vive":
            return f"{a[0]} sigue con vida al llegar a este libro; antes ya había muerto"
        cu = fecha((y or "").partition("|")[2])
        if x in (None, "vive"):
            return f"{a[0]} ya ha muerto al llegar a este libro" + (f": muere {cu}" if cu else "")
        ca = fecha(x.partition("|")[2])
        return f"La muerte de {a[0]} cambia de fecha: antes, {ca or 'sin fecha'}; ahora, {cu or 'sin fecha'}"
    if tipo == "heridas":
        return f"{a[0]} llega con: {', '.join(y)}" if y else f"{a[0]} ya no llega con: {', '.join(x or [])}"
    if tipo == "objeto":
        return f"«{a[0]}»: antes lo llevaba {lista(x) if x else 'nadie'}; ahora, {lista(y) if y else 'nadie'}"
    if tipo == "saber":
        que, menos, mas = h.secretos.get(a[0], a[0]), set(x or []) - set(y or []), set(y or []) - set(x or [])
        verbo = lambda ns: "sabe" if len(ns) == 1 else "saben"
        partes = ([f"{lista(menos)} ya no {verbo(menos)}"] if menos else []) + \
                 ([f"{lista(mas)} ya {verbo(mas)}"] if mas else [])
        t = f"{' y '.join(partes)} que «{que}»"
        return t[:1].upper() + t[1:]
    if tipo == "secreto":
        return f"El secreto «{a[0]}» es otro: antes, «{x}»; ahora, «{y}»" if y else f"El secreto «{a[0]}» ya no existe: era «{x}»"
    if tipo == "hilo":
        return f"La pregunta «{h.hilos.get(a[0], a[0])}» " + ("llega abierta a este libro" if y else "ya no llega abierta a este libro")
    if tipo == "pregunta":
        return f"La pregunta «{a[0]}» es otra: antes, «{x}»; ahora, «{y}»"
    if tipo == "nace":
        return f"{a[0]} nace ahora {_periodo(y)}" + (f"; antes, {_periodo(x)}" if x else "") if y \
            else f"Ya no se dice cuándo nace {a[0]}"
    if tipo == "relacion":
        return f"{a[0]} es ahora {y} {a[1]}" + (f"; antes, {x}" if x else "") if y else f"{a[0]} ya no es {x} {a[1]}"
    if tipo == "vinculo":
        di = vinculo or (lambda p, q, v: f"{p} hacia {q}: " + ", ".join(f"{k} {n}" for k, n in v.items()))
        return "Cambia lo que siente: " + di(a[0], a[1], y) if y else f"Ya no se dice lo que {a[0]} siente por {a[1]}"
    if tipo == "dato":
        return f"{a[1][:1].upper()}{a[1][1:]} de {a[0]}: antes, {x or 'sin decir'}; ahora, {y or 'sin decir'}"
    return clave

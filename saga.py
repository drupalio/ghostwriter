"""Sagas: varias historias de Ghostwriter como libros de una misma obra.

Un archivo .saga dice qué historias son sus libros, en qué orden y en qué mundo pasa cada uno:

    saga "Crónicas de Valdemora"
    libro "valdemora.ghost"
    libro "maquinaria.ghost"
    libro "cuentos.ghost" mundo Sueño        # otro mundo: no se compara con los demás
    distinto Clara en 3                      # la Clara del libro 3 es otra persona
    mismo Clara Odette                       # Odette es Clara con otro nombre
    mismo Clara en 2                         # la Clara del libro 2 es la de siempre: que no lo pregunte más

Cada libro sigue siendo su propia historia, con su texto, sus versiones y sus avisos. La saga no copia nada: lee los
libros y, para cada mundo, los une en una sola historia que comprueba el mismo núcleo. Así salen los fallos entre
libros (alguien que muere en el primero y vuelve en el tercero, una edad que no cuadra, un secreto que se cuenta antes
de saberse) sin reglas nuevas.

Al unir:
- las escenas llevan delante su libro: la 5 del libro 2 es la L2-5;
- lo que se declara en varios libros (personajes, lugares, secretos…) cuenta una vez; si dos libros lo declaran
  distinto, vale el primero y se avisa;
- un mismo nombre es el mismo personaje en todos los libros de un mundo, salvo «distinto»;
- lo que un libro posterior da por sabido al empezar (quién sabe qué, quién lleva qué, cómo se llevan dos personajes,
  un dato) no se toma como cierto desde el principio de la saga: se comprueba que es así cuando empieza ese libro.
"""
from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import ghostwriter as g

EXTENSION = ".saga"
# Lo que abre la parte de las escenas de un libro: lo de antes es su teoría.
HISTORIA = {"escena", "capitulo", "trasfondo", "sigue"}
# Órdenes que nombran una escena en su primer argumento.
NOMBRAN_ESCENA = {"escena", "sigue", "trasfondo", "tras", "durante"}
# Lo que se declara con nombre: si dos libros lo declaran, cuenta una vez.
CON_NOMBRE = {"personaje", "lugar", "secreto", "objeto", "hilo", "suceso", "tipo", "propiedad", "estado"}
PRINCIPAL = "principal"
TOKEN = re.compile(r'(\s+|,|#.*|"[^"]*"|[^\s,"#]+)')
SIN_NOMBRES = {"historia", "capitulo", "escena", "trasfondo"}  # lo suyo entre comillas es un título
TRATOS = {"el", "la", "los", "las", "de", "del", "don", "dona", "senor", "senora", "senorita"}  # no distinguen a nadie
DEL_LIBRO = re.compile(r"·L(\d+)\b")  # «Clara·L3»: la Clara del libro 3, que es otra
ESCENA_SAGA = re.compile(r"\bL(\d+)-([^\s,.;:)»\"]+)")


@dataclass
class Libro:
    numero: int
    ruta: str
    mundo: str = PRINCIPAL


@dataclass
class Saga:
    titulo: str
    libros: list = field(default_factory=list)
    distintos: dict = field(default_factory=dict)  # número de libro -> {nombre}
    mismos: dict = field(default_factory=dict)  # otro nombre -> nombre
    seguros: dict = field(default_factory=dict)  # número de libro -> {nombre}: el escritor dice que es el de siempre

    def mundos(self):
        vistos = []
        for b in self.libros:
            if b.mundo not in vistos:
                vistos.append(b.mundo)
        return vistos

    def nombre(self, n):
        """El nombre que vale en la saga: si Odette es Clara y Clara es Ana, Odette es Ana."""
        while n in self.mismos:
            n = self.mismos[n]
        return n

    def en_libro(self, n, numero):
        """Cómo se llama en la saga lo que el libro `numero` llama `n`."""
        return f"{n}·L{numero}" if n in self.distintos.get(numero, ()) else self.nombre(n)


@dataclass
class Unida:
    """Los libros de un mundo unidos en un solo texto de Ghostwriter."""
    saga: Saga
    mundo: str
    texto: str
    mapa: dict  # línea del texto unido -> (número de libro, línea en ese libro)
    libros: list
    titulos: dict  # número de libro -> título
    distintos: list  # [(motivo, [(libro, línea)])]: lo que dos libros declaran distinto
    esperados: list  # [(libro, línea, verbo, args)]: lo que un libro da por hecho al empezar
    nombrados: dict = field(default_factory=dict)  # nombre en la saga -> {cómo lo llama un libro: [números de libro]}

    def libro_de(self, escena):
        x = de_escena(escena)
        return x[0] if x else None


def leer(texto):
    """Lee un archivo .saga."""
    s, numeros = None, set()
    for n, linea in enumerate(texto.splitlines(), 1):
        try:
            piezas = g.trocear(linea)
            if not piezas:
                continue
            verbo, a = piezas[0][0], [p[0] for p in piezas[1:]]
            if verbo == "saga":
                g.exigir(len(a) == 1 and s is None, 'saga "título", una vez y al principio')
                s = Saga(a[0])
                continue
            g.exigir(s is not None, 'la saga empieza por: saga "título"')
            if verbo == "libro":
                g.exigir(len(a) in (1, 3) and piezas[1][1] and (len(a) == 1 or a[1] == "mundo"),
                         'libro "archivo.ghost" [mundo NOMBRE]')
                g.exigir(a[0].endswith(".ghost"), "un libro es una historia .ghost")
                g.exigir(a[0] not in [b.ruta for b in s.libros], f"«{a[0]}» ya es un libro de la saga")
                s.libros.append(Libro(len(s.libros) + 1, a[0], a[2] if len(a) == 3 else PRINCIPAL))
            elif verbo == "distinto":
                g.exigir(len(a) == 3 and a[1] == "en" and a[2].isdecimal(), "distinto NOMBRE en NÚMERO_DE_LIBRO")
                numeros.add((int(a[2]), n))
                s.distintos.setdefault(int(a[2]), set()).add(a[0])
            elif verbo == "mismo" and len(a) == 3:
                g.exigir(a[1] == "en" and a[2].isdecimal(), "mismo NOMBRE en NÚMERO_DE_LIBRO")
                numeros.add((int(a[2]), n))
                s.seguros.setdefault(int(a[2]), set()).add(a[0])
            elif verbo == "mismo":
                g.exigir(len(a) == 2 and a[0] != a[1], "mismo NOMBRE OTRO_NOMBRE")
                g.exigir(a[1] not in s.mismos, f"{a[1]} ya es otro nombre de {s.mismos.get(a[1])}")
                g.exigir(s.nombre(a[0]) != a[1], f"{a[0]} ya es otro nombre de {a[1]}")
                s.mismos[a[1]] = a[0]
            else:
                raise g.ErrorGhost(f"no entiendo «{verbo}»: una saga tiene saga, libro, distinto y mismo")
        except g.ErrorGhost as e:
            raise g.ErrorGhost(f"línea {n}: {e}") from None
    if s is None:
        raise g.ErrorGhost('una saga empieza por: saga "título"')
    if not s.libros:
        raise g.ErrorGhost('la saga no tiene libros: añade libro "archivo.ghost"')
    for num, n in sorted(numeros):
        if not 1 <= num <= len(s.libros):
            raise g.ErrorGhost(f"línea {n}: no hay libro {num}")
    return s


def escribir(titulo, libros):
    """El texto de una saga nueva."""
    titulo = " ".join(str(titulo or "").split()).replace('"', "'")
    if not titulo:
        raise g.ErrorGhost("la saga necesita un título")
    if len(libros) < 2:
        raise g.ErrorGhost("una saga junta al menos dos historias")
    if len(set(libros)) != len(libros):
        raise g.ErrorGhost("cada historia va una vez")
    return f'saga "{titulo}"\n' + "".join(f'libro "{b}"\n' for b in libros)


def ruta_libro(archivo, ruta):
    """La ruta de un libro en la carpeta de historias: en el .saga se escribe desde donde está la saga."""
    return posixpath.normpath(posixpath.join(posixpath.dirname(archivo), ruta))


def _entre(nombre):
    return f'"{nombre}"' if re.search(r'[\s,#"]', nombre) else nombre


def cambiar(texto, accion, **d):
    """El texto de la saga con un cambio de la pantalla: titulo, orden, anadir, quitar, mundo, mismo, separar,
    distinto, igual o seguro. Lo demás (comentarios, espacios, líneas a mano) se queda como estaba."""
    s = leer(texto)
    filas = []  # [línea, orden, argumentos]
    for linea in texto.splitlines():
        piezas = [p[0] for p in g.trocear(linea)]
        filas.append([linea, piezas[0] if piezas else None, piezas[1:]])

    def con_nota(linea, nuevo):
        nota = next((t for t in TOKEN.findall(linea) if t.startswith("#")), "")
        return nuevo + (f"  {nota}" if nota else "")

    def linea_libro(b, mundo):
        return f'libro "{b}"' + ("" if mundo == PRINCIPAL else f" mundo {_entre(mundo)}")

    def renumerar(nuevos):  # {número de antes: número de ahora o None}
        for f in filas:
            if f[1] in ("distinto", "mismo") and len(f[2]) == 3:
                n = nuevos[int(f[2][2])]
                f[0] = None if n is None else con_nota(f[0], f"{f[1]} {_entre(f[2][0])} en {n}")

    def limpio(x, que):
        x = " ".join(str(x or "").split()).replace('"', "'")
        g.exigir(x, que)
        return x
    libros = [i for i, f in enumerate(filas) if f[1] == "libro"]
    numero = d.get("numero")
    if accion in ("quitar", "mundo", "distinto", "igual", "seguro"):
        g.exigir(isinstance(numero, int) and 1 <= numero <= len(libros), f"un libro de la saga: no hay libro {numero}")
    if accion == "titulo":
        fila = next(f for f in filas if f[1] == "saga")
        fila[0] = con_nota(fila[0], f'saga "{limpio(d.get("titulo"), "un título para la saga")}"')
    elif accion == "orden":
        orden = list(d.get("orden") or [])
        g.exigir(sorted(orden) == list(range(1, len(libros) + 1)), "cada libro de la saga una vez, en su orden nuevo")
        lineas = [filas[i][0] for i in libros]
        for i, viejo in zip(libros, orden):
            filas[i][0] = lineas[viejo - 1]
        renumerar({viejo: k for k, viejo in enumerate(orden, 1)})
    elif accion == "anadir":
        ruta = limpio(d.get("ruta"), "un libro que añadir")
        if ruta in [b.ruta for b in s.libros]:
            raise g.ErrorGhost(f"«{ruta}» ya es un libro de la saga")
        filas.insert(libros[-1] + 1, [linea_libro(ruta, s.libros[-1].mundo), "libro", []])
    elif accion == "quitar":
        if len(libros) == 1:
            raise g.ErrorGhost("es el único libro de la saga: añade otro antes de quitarlo")
        filas[libros[numero - 1]][0] = None
        renumerar({n: None if n == numero else n - (n > numero) for n in range(1, len(libros) + 1)})
    elif accion == "mundo":
        fila = filas[libros[numero - 1]]
        fila[0] = con_nota(fila[0], linea_libro(s.libros[numero - 1].ruta, limpio(d.get("mundo") or PRINCIPAL, "")))
    elif accion == "mismo":
        a, b = s.nombre(limpio(d.get("nombre"), "un nombre")), s.nombre(limpio(d.get("otro"), "otro nombre"))
        if a == b:
            raise g.ErrorGhost(f"{d['nombre']} y {d['otro']} ya cuentan como el mismo")
        filas.append([f"mismo {_entre(a)} {_entre(b)}", "mismo", []])
    elif accion == "separar":
        quitar = [f for f in filas if f[1] == "mismo" and len(f[2]) == 2 and f[2][1] == d.get("nombre")]
        g.exigir(quitar, f"un nombre unido a otro: {d.get('nombre')} no lo está")
        for f in quitar:
            f[0] = None
    elif accion == "distinto":
        nombre = limpio(d.get("nombre"), "un nombre")
        if nombre in s.distintos.get(numero, ()):
            raise g.ErrorGhost(f"{nombre} ya es otro en el libro {numero}")
        for f in filas:
            if f[1] == "mismo" and f[2] == [nombre, "en", str(numero)]:  # lo contrario de lo que dijo antes
                f[0] = None
        filas.append([f"distinto {_entre(nombre)} en {numero}", "distinto", []])
    elif accion == "seguro":
        nombre = limpio(d.get("nombre"), "un nombre")
        g.exigir(nombre not in s.distintos.get(numero, ()), f"un nombre sin separar: {nombre} es otro en el libro {numero}")
        if nombre not in s.seguros.get(numero, ()):
            filas.append([f"mismo {_entre(nombre)} en {numero}", "mismo", []])
    elif accion == "igual":
        quitar = [f for f in filas if f[1] == "distinto" and (f[2][0], int(f[2][2])) == (d.get("nombre"), numero)]
        g.exigir(quitar, f"un nombre separado: {d.get('nombre')} no lo está en el libro {numero}")
        for f in quitar:
            f[0] = None
    else:
        raise g.ErrorGhost(f"no sé hacer «{accion}» en una saga")
    nuevo = "\n".join(f[0] for f in filas if f[0] is not None).rstrip("\n") + "\n"
    leer(nuevo)
    return nuevo


# Lo que puede ser lo mismo en varios libros: tipo -> cómo sacarlo de una historia, {nombre: lo que dice de él}
COMPARTE = {"personaje": lambda h: {p: "" for p in h.personajes}, "lugar": lambda h: {x: "" for x in h.lugares},
            "objeto": lambda h: {x: "" for x in h.objetos}, "secreto": lambda h: dict(h.secretos),
            "hilo": lambda h: dict(h.hilos)}


def quien_es_quien(s, historias, mundo=None):
    """{tipo: [fila]}: cada personaje, lugar… de los libros de un mundo, y cómo se llama en cada uno. `historias`:
    {número de libro: su historia leída}. En cada fila, «parecido» es otra que quizá sea la misma con otro nombre."""
    mundo = mundo or s.mundos()[0]
    salida = {}
    for tipo, sacar in COMPARTE.items():
        filas = {}
        for b in s.libros:
            h = historias.get(b.numero)
            if h is None or b.mundo != mundo:
                continue
            for n, dice in sacar(h).items():
                f = filas.setdefault(s.en_libro(n, b.numero), {
                    "id": s.en_libro(n, b.numero), "nombre": DEL_LIBRO.sub("", s.en_libro(n, b.numero)), "dice": dice,
                    "libros": {}, "distinto": b.numero if n in s.distintos.get(b.numero, ()) else None,
                    "parecido": None, "tambien": []})
                f["libros"].setdefault(b.numero, []).append(n)
                if tipo == "personaje":
                    f["tambien"] += [[b.numero, y if n == x else x] for x, y, _ in h.identidades if n in (x, y)]
        filas = list(filas.values())
        nombres = {f["id"]: {f["nombre"]} | {n for ns in f["libros"].values() for n in ns} for f in filas}
        for f in filas:
            if f["distinto"] is None:
                iguales = [o["nombre"] for o in filas if o is not f and o["distinto"] is None
                           and not set(o["libros"]) & set(f["libros"])
                           and any(_parecidos(x, y, tipo) for x in nombres[f["id"]] for y in nombres[o["id"]])]
                f["parecido"] = iguales[0] if len(iguales) == 1 else None
        salida[tipo] = filas
    return salida


CRIATURA, ANCIANO = 5, 100  # con menos o más años que estos, quizá no es quien dice el otro libro
APELLIDO = r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]{2,}"


def tocayos(unida, nucleo, historias, prosas=None):
    """Personajes de libros distintos que se llaman igual y quizá no son la misma persona: [(nombre, libro, motivo,
    escena o None)]. No es un error: es una pregunta para el escritor. Hay dos pistas, y solo si nadie lo ha dicho ya:
    - la edad: un libro lo saca sin decir cuándo nació y, según otro, sería una criatura o pasaría de los cien años;
    - el apellido: en un libro el texto lo llama Rodrigo Peña y en otro, Rodrigo Montealbán.
    `historias`: {número de libro: su historia leída}. `prosas`: {número de libro: su texto sin anotaciones}."""
    s, salida = unida.saga, {}
    donde = {}  # nombre -> [libros donde sale y nadie ha dicho que sea otro]
    for b in unida.libros:
        for p in historias[b.numero].personajes:
            if p not in s.distintos.get(b.numero, ()):
                donde.setdefault(p, []).append(b.numero)
    for p, libros in donde.items():
        if len(libros) < 2:
            continue
        nacen = {n: historias[n].personajes[p] for n in libros if historias[n].personajes[p]}
        for n in libros if nacen else ():
            if n in nacen or p in s.seguros.get(n, ()):
                continue
            dice, (desde, hasta, _) = min(nacen.items())
            for eid in nucleo.orden():
                e = nucleo.h.escenas.get(eid)
                if unida.libro_de(eid) != n or not e or s.nombre(p) not in e.presentes:
                    continue
                dias = nucleo.extremos(nucleo.inicio[eid])
                if not dias:
                    continue
                menos, mas = _anios(hasta, dias[0]), _anios(desde, dias[1])
                if 0 <= mas < CRIATURA or menos > ANCIANO:
                    anios = "no llegaría al año" if mas == 0 else f"tendría {mas if mas < CRIATURA else menos} " + \
                        ("año" if mas == 1 else "años")
                    salida[p, n] = (f"{p} {anios} en la escena {eid}, si nació cuando dice el libro {dice}", eid)
                    break
        suyos = {n: x for n in libros if (x := _apellidos(p, (prosas or {}).get(n)))}
        raros = [n for n in suyos if not suyos[n] & set().union(*(x for m, x in suyos.items() if m != n))]
        for n in raros[1:] if len(raros) == len(suyos) else raros:
            otro = next(m for m in suyos if m != n)
            if p not in s.seguros.get(n, ()):
                salida.setdefault((p, n), (f"En el libro {n} es {p} {min(suyos[n])} y en el libro {otro}, "
                                           f"{p} {min(suyos[otro])}", None))
    return [(p, n, *x) for (p, n), x in salida.items()]


def _anios(nace, minuto):
    d = date.fromordinal(minuto // g.DIA)
    return d.year - nace.year - ((d.month, d.day) < (nace.month, nace.day))


def _apellidos(nombre, prosa):
    """Los apellidos que el texto le pone a un nombre de pila."""
    if not prosa or " " in nombre:
        return set()
    return set(re.findall(rf"(?<!\w){re.escape(nombre)} ({APELLIDO})(?!\w)", prosa))


def _parecidos(a, b, tipo="personaje"):
    """«Tomás» y «Tomas», «Clara» y «Clara Ibarra»: uno es el otro sin tildes o, si es alguien, el otro y algo más
    («Casa» y «Casa de Otilia», en cambio, son dos sitios)."""
    x, y = (set(re.findall(r"\w+", g.llano(n))) - TRATOS for n in (a, b))
    return bool(x and y) and (x == y or tipo == "personaje" and (x <= y or y <= x))


def id_escena(libro, ident):
    return f"L{libro}-{ident}"


def de_escena(ident):
    """(libro, escena en su libro) de una escena de la saga, o None."""
    m = re.fullmatch(r"L(\d+)-(.+)", str(ident or ""))
    return (int(m[1]), m[2]) if m else None


def renombrar(linea, cambios):
    """Cambia nombres. De lo que va entre comillas, solo los que las necesitan («Clara Ibarra»): lo demás es texto."""
    if not cambios or linea.split(None, 1)[:1] and linea.split(None, 1)[0] in SIN_NOMBRES:
        return linea

    def cambio(t):
        n = t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t
        return _entre(cambios[n]) if n in cambios and (n == t or _entre(n) == t) else t
    trozos = TOKEN.findall(linea)
    corte = trozos.index("|") if "|" in trozos else len(trozos)  # lo que sigue es la cita del texto: no se toca
    return "".join([*map(cambio, trozos[:corte]), *trozos[corte:]])


def con_trasfondos(texto, dichos):
    """Un trasfondo, por su título y no por su clave: «ya ha muerto en la celaya» → «… en el trasfondo «Muere
    Rodrigo…»». `dichos`: {clave: cómo decirlo}."""
    if not dichos:
        return texto
    claves = "|".join(map(re.escape, sorted(dichos, key=len, reverse=True)))
    texto = re.sub(rf"\b([Ll]a )?escena ({claves})(?![\w-])|(?<=muere en |uerto en )(la )({claves})(?![\w-])",
                   lambda m: {"L": "El ", "l": "el "}.get((m[1] or m[3] or " ")[0], "") + f"trasfondo {dichos[m[2] or m[4]]}",
                   texto)
    return texto.replace("de el trasfondo", "del trasfondo").replace(" a el trasfondo", " al trasfondo")


def legible(texto, titulos, propio=None, trasfondos=None):
    """«La escena L2-3…» dicho para quien lee: «La escena 3 de «La maquinaria»…», o «La escena 3» en su libro.
    `trasfondos`: los de la saga unida, {clave: Escena}, para decirlos por su título."""
    de = lambda i: int(ESCENA_SAGA.match(i)[1])
    texto = con_trasfondos(texto, {i: f"«{e.titulo}»" + ("" if de(i) == propio else
                                   f" de «{titulos.get(de(i), f'libro {de(i)}')}»")
                                   for i, e in (trasfondos or {}).items() if ESCENA_SAGA.match(i)})
    def cambio(m):
        n = int(m[1])
        if n == propio:
            return m[2]
        return f"{m[2]} de «{titulos.get(n, f'libro {n}')}»"
    texto = DEL_LIBRO.sub(lambda m: "" if int(m[1]) == propio else f" (del libro {m[1]})", texto)
    return ESCENA_SAGA.sub(cambio, texto)


def _es_estado(verbo, a, previo, conviven):
    """¿Esta línea de la teoría de un libro posterior dice cómo están las cosas al empezar ese libro? Lo es si habla
    de algo que ya salió en un libro anterior; si es nuevo (un secreto que solo existe en este libro, o alguien que no
    estaba en los libros donde existía), es teoría."""
    if verbo == "sabe" and len(a) == 2:
        return conviven(a[0], a[1])
    if verbo == "objeto" and len(a) == 3:
        return previo(("objeto", a[0]))
    if verbo == "vinculo" and len(a) > 1:
        return previo(("vinculo", a[0], a[1]))
    return verbo == "dato" and len(a) == 3 and previo(("dato", a[0], a[1]))


def unir(saga, textos, mundo=None):
    """Une los libros de un mundo. `textos`: {ruta del libro: su texto de Ghostwriter, con las anotaciones}."""
    mundo = mundo or saga.mundos()[0]
    if mundo not in saga.mundos():
        raise g.ErrorGhost(f"la saga no tiene el mundo «{mundo}»")
    libros = [b for b in saga.libros if b.mundo == mundo]
    teoria, historia, mapa_t, mapa_h, distintos, esperados = [], [], [], [], [], []
    nombrados = {}
    declarado = {}  # clave -> (piezas, posición en teoria, libro, línea)
    primero = {}  # clave -> primer libro que la declara
    en_escenas = {}  # clave -> primer libro que la toca en una escena (vínculos y datos que cambian)
    vistas, titulos = set(), {}
    anteriores = []  # de cada libro ya unido, (sus personajes, sus secretos)

    def conviven(persona, secreto):
        return any(persona in ps and secreto in ss for ps, ss in anteriores)
    for k, b in enumerate(libros):
        personas, secretos = set(), set()
        def previo(clave, numero=b.numero):
            return primero.get(clave, numero) < numero or en_escenas.get(clave, numero) < numero
        cambios = {n: saga.nombre(n) for n in saga.mismos}
        cambios.update({n: f"{n}·L{b.numero}" for n in saga.distintos.get(b.numero, ())})
        en_historia = False
        titulos[b.numero] = Path(b.ruta).stem
        for i, linea in enumerate(textos[b.ruta].splitlines(), 1):
            try:
                piezas = g.trocear(linea)
            except g.ErrorGhost as e:
                raise g.ErrorGhost(f"{b.ruta}, línea {i}: {e}") from None
            if not piezas:
                continue
            verbo = piezas[0][0]
            if verbo == "historia" and len(piezas) > 1:
                titulos[b.numero] = piezas[1][0]
            if verbo in ("historia", "manuscrito"):
                continue
            if verbo in ("personaje", "lugar", "objeto") and len(piezas) > 1:
                suyo = nombrados.setdefault(saga.en_libro(piezas[1][0], b.numero), {}).setdefault(piezas[1][0], [])
                if b.numero not in suyo:
                    suyo.append(b.numero)
            linea = renombrar(linea, cambios)
            piezas = g.trocear(linea)
            a = [p[0] for p in piezas[1:]]
            if verbo == "mismo" and len(a) == 2 and a[0] == a[1]:
                continue  # la saga ya los tiene por uno
            if verbo in HISTORIA:
                en_historia = True
            if en_historia:
                if verbo in NOMBRAN_ESCENA and a:
                    linea = re.sub(rf'^(\s*{verbo}\s+)("?){re.escape(a[0])}\2(?=[\s,#]|$)',
                                   lambda m: m[1] + m[2] + id_escena(b.numero, a[0]) + m[2], linea, count=1)
                elif verbo == "capitulo" and a:
                    linea = linea.replace(f'"{a[0]}"', f'"L{b.numero} · {a[0]}"', 1)
                elif verbo in ("vinculo", "dato", "cambia") and len(a) > 1:
                    en_escenas.setdefault(("dato" if verbo == "cambia" else verbo, a[0], a[1]), b.numero)
                historia.append(linea)
                mapa_h.append((b.numero, i))
                continue
            if verbo in ("personaje", "secreto") and a:
                (personas if verbo == "personaje" else secretos).add(a[0])
            if k and _es_estado(verbo, a, previo, conviven):
                esperados.append((b.numero, i, verbo, a))
                continue
            if verbo in CON_NOMBRE and a:
                clave = (verbo, a[0])
            elif verbo == "sabe" and len(a) > 2:
                clave = ("sabe", a[0], a[1])
            elif verbo in ("vinculo", "dato") and len(a) > 1:
                clave = (verbo, a[0], a[1])
            else:
                clave = None
            forma = tuple(piezas)
            if clave and clave in declarado:
                antes, pos, lb, li = declarado[clave]
                if verbo in ("hilo", "secreto") and forma != antes and forma[:3] == antes[:3]:
                    # solo cambia el «abierto»: decide el último libro que lo nombra, que es a quien le toca cerrarlo
                    teoria[pos], mapa_t[pos] = linea, (b.numero, i)
                    declarado[clave] = (forma, pos, b.numero, i)
                    continue
                if forma == antes[:len(forma)]:
                    continue  # lo mismo, o menos de lo ya dicho
                if antes == forma[:len(antes)] and verbo in CON_NOMBRE:  # este libro dice más: vale esto
                    teoria[pos], mapa_t[pos] = linea, (b.numero, i)
                    declarado[clave] = (forma, pos, b.numero, i)
                    continue
                que = " ".join(clave[1:])
                distintos.append((f"«{verbo} {que}»: el libro {lb} y el {b.numero} lo declaran distinto; vale lo del "
                                  f"libro {lb}", [(lb, li), (b.numero, i)]))
                continue
            if forma in vistas:
                continue
            vistas.add(forma)
            if clave:
                declarado[clave] = (forma, len(teoria), b.numero, i)
                primero[clave] = b.numero
            teoria.append(linea)
            mapa_t.append((b.numero, i))
        anteriores.append((personas, secretos))
    lineas = [f'historia "{saga.titulo}"'] + teoria + historia
    mapa = {n: x for n, x in enumerate([None] + mapa_t + mapa_h, 1) if x}
    return Unida(saga, mundo, "\n".join(lineas) + "\n", mapa, libros, titulos, distintos, esperados,
                 nombrados)


def leer_unida(unida):
    """La historia unida, con los errores dichos en el libro y la línea donde están."""
    try:
        return g.leer(unida.texto)
    except g.ErrorGhost as e:
        m = re.match(r"línea (\d+): (.*)", str(e), re.S)
        if m and int(m[1]) in unida.mapa:
            libro, linea = unida.mapa[int(m[1])]
            ruta = next(b.ruta for b in unida.libros if b.numero == libro)
            raise g.ErrorGhost(f"al unir la saga, en {ruta} (libro {libro}), línea {linea}: "
                               f"{legible(m[2], unida.titulos, libro)}") from None
        raise g.ErrorGhost(f"al unir la saga: {e}") from None


@dataclass
class Aviso:
    clase: str  # choque | estado | distinto
    tipo: str
    motivo: str  # con las escenas como L2-3: legible() lo pasa a palabras
    sitios: list  # [(libro, línea en ese libro, escena en ese libro o None)]
    escena: str | None = None  # escena de la saga (L2-3) donde mirarlo


SEPARALOS = "Si solo se llaman igual y no son lo mismo, sepáralos en «Quién es quién»"


def quiza_tocayos(a):
    """¿Podría ser que dos libros llamen igual a cosas distintas? Quien vuelve después de morir, una edad que no cuadra
    o dos fichas que no coinciden."""
    libros = {x[0] for x in a.sitios}
    return len(libros) > 1 and (a.clase == "choque" and a.tipo in ("vida", "edad") or a.clase == "distinto" and
                                a.motivo.lstrip("«").split(" ", 1)[0] in COMPARTE)


def _sitios(unida, hechos):
    return [(*unida.mapa[f.linea], (de_escena(f.escena) or (None, None))[1]) for f in hechos if f.linea in unida.mapa]


def _comienzos(unida, nucleo, numero):
    """Dónde empieza un libro en la historia: su primera escena y, si cuenta antes algo en un trasfondo, ese también. Lo
    que el libro da por sabido puede referirse a cualquiera de los dos. Lista vacía si no tiene escenas."""
    suyas = [e for e in nucleo.orden() if unida.libro_de(e) == numero]
    primera = next((e for e in suyas if e in nucleo.libro.escenas), None)
    return [] if primera is None else [primera] + ([suyas[0]] if suyas[0] != primera else [])


def _sabe_al_empezar(nucleo, eid):
    h, orden = nucleo.h, nucleo.orden()
    puesto = {e: i for i, e in enumerate(orden)}
    sabe = {(p, s) for p, s, _ in h.sabidos}
    for e in [*h.escenas.values(), *h.trasfondos.values()]:
        if puesto.get(e.id, len(orden)) < puesto[eid]:
            for verbo, p, s, oyentes, _ in e.saberes:
                sabe |= {(q, s) for q in oyentes + ([p] if verbo == "descubre" else [])}
    if nucleo.pruebas:
        sabe |= {(q, s) for p, s in sabe for q in nucleo.nombres(p)}
    return sabe


def _ultimo(lista, clave, unida, numero):
    """El último valor dicho antes de empezar el libro `numero`: en la teoría o en una escena de un libro anterior."""
    valor = None
    for x in lista:
        f = x[-1]
        libro = unida.libro_de(f.escena)
        if clave(x) and (f.escena is None or libro is not None and libro < numero):
            valor = x
    return valor


def lo_que_ve(nucleo):
    """Lo que un libro avisa por su cuenta: para no repetirlo en la saga."""
    return ({c.regla.motivo for c in nucleo.conflictos} | {t for t, _ in nucleo.sin_explicar} |
            {t for t, _ in nucleo.abiertos})


def resueltos(unida, nucleo, numero, solo):
    """Lo que un libro deja sin explicar o sin cerrar cuando se lee solo, y los demás explican: {motivo}. `solo`: el
    núcleo de ese libro sin los demás."""
    juntos = [("hueco", t, f) for t, f in nucleo.sin_explicar] + [("abierto", t, f) for t, f in nucleo.abiertos]
    sitios = {(clase, *unida.mapa[f.linea]) for clase, _, f in juntos if f.linea in unida.mapa}
    motivos = {legible(t, unida.titulos, numero) for _, t, _ in juntos}
    return {t for clase, lista in (("hueco", solo.sin_explicar), ("abierto", solo.abiertos)) for t, f in lista
            if t not in motivos and (clase, numero, f.linea) not in sitios}


def comprobar(unida, nucleo, solos=None):
    """Lo que solo se ve con los libros juntos. `solos`: {número de libro: lo_que_ve(su núcleo a solas)}, para no
    repetir lo que cada libro ya avisa por su cuenta."""
    avisos = []
    solos = solos or {}

    def nuevo(motivo, sitios):
        """Lo dicen hechos de varios libros, nombra escenas de otro libro, o ese libro solo no lo ve."""
        libros = {x[0] for x in sitios} | {int(m[1]) for m in ESCENA_SAGA.finditer(motivo)}
        if len(libros) != 1:
            return True
        (libro,) = libros
        return libro not in solos or legible(motivo, unida.titulos, libro) not in solos[libro]
    for c in nucleo.conflictos:
        sitios = _sitios(unida, c.hechos)
        if nuevo(c.regla.motivo, sitios):
            avisos.append(Aviso("choque", c.regla.tipo, c.regla.motivo, sitios,
                                c.regla.escenas[0] if c.regla.escenas else None))
    for clase, lista in (("hueco", nucleo.sin_explicar), ("abierto", nucleo.abiertos)):
        for texto, f in lista:
            sitios = _sitios(unida, [f])
            if nuevo(texto, sitios):
                avisos.append(Aviso(clase, "sin explicar" if clase == "hueco" else "abierto", texto, sitios,
                                    f.escena if unida.libro_de(f.escena) else None))
    h = nucleo.h
    for numero, linea, verbo, a in unida.esperados:
        comienzos = _comienzos(unida, nucleo, numero)
        if not comienzos:
            continue
        eid = comienzos[0]
        cab = f"Al empezar el libro {numero}, «{unida.titulos[numero]}»"
        falla = None
        if verbo == "sabe":
            if not any((a[0], a[1]) in _sabe_al_empezar(nucleo, e) for e in comienzos):
                falla = f"{cab}, {a[0]} no sabe «{h.secretos.get(a[1], a[1])}», pero el libro lo da por sabido"
        elif verbo == "objeto":
            quien = [[p for p, x in nucleo.situacion.get(e, {}).items() if a[0] in x.get("lleva", [])] for e in comienzos]
            lleva = quien[0]
            if a[1] == "de" and not any(a[2] in x for x in quien):
                falla = (f"{cab}, " + (f"{lleva[0]} lleva «{a[0]}»" if lleva else f"nadie lleva «{a[0]}»") +
                         f", pero el libro dice que es de {a[2]}")
            elif a[1] == "en" and all(quien):
                falla = f"{cab}, {lleva[0]} lleva «{a[0]}», pero el libro dice que está en {a[2]}"
        elif verbo == "vinculo":
            valores = dict(zip(a[2::2], a[3::2]))
            antes = _ultimo(h.vinculos, lambda x: x[:2] == (a[0], a[1]), unida, numero)
            dif = [f"{k} {antes[2][k]}, no {v}" for k, v in valores.items()
                   if antes and k in antes[2] and str(antes[2][k]) != v]
            if dif:
                falla = f"{cab}, {a[0]} y {a[1]} tienen {', '.join(dif)}"
        elif verbo == "dato":
            antes = _ultimo(h.datos, lambda x: x[1:3] == (a[0], a[1]), unida, numero)
            if antes and antes[3] != a[2]:
                falla = f"{cab}, «{a[1]}» de {a[0]} es «{antes[3]}», pero el libro dice «{a[2]}»"
        if falla:
            avisos.append(Aviso("estado", verbo, falla, [(numero, linea, None)], eid))
    avisos += [Aviso("distinto", "declaración", m, [(*x, None) for x in s]) for m, s in unida.distintos]
    return avisos

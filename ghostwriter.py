#!/usr/bin/env python3
"""Ghostwriter: comprueba la continuidad de una historia descrita en .ghost.

    python ghostwriter.py revisar valdemora.ghost
    python ghostwriter.py estado  valdemora.ghost 5

Salida: 0 = coherente, 1 = hay contradicciones, 2 = archivo no válido o
alguna comprobación sin resolver.
"""
from __future__ import annotations
import argparse
import calendar
import difflib
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import z3

DIA = 1440  # minutos
ORDEN = 1000  # hueco para ordenar lo que ocurre dentro de una misma escena
TIPOS = ("tiempo", "edad", "lugar", "conocimiento", "vida", "dato")
SEMANA = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
PSIQUE = ("rasgo", "deseo", "necesidad", "miedo", "herida", "creencia", "limite")
# Lo que pasa en una escena con los hilos, el lector, los objetos y los cuerpos
SUCESOS = {
    "abre": "abre HILO", "avanza": "avanza HILO", "cierra": "cierra HILO",
    "lector": "lector sabe|pista|necesita|ignora SECRETO", "presenta": "presenta PERSONAJE",
    "muestra": "muestra OBJETO", "destruye": "destruye OBJETO",
    "coge": "coge PERSONAJE OBJETO", "usa": "usa PERSONAJE OBJETO",
    "da": "da PERSONAJE OBJETO a PERSONAJE", "deja": "deja PERSONAJE OBJETO [en LUGAR]",
    "ocurre": "ocurre SUCESO [PERSONAJE]", "evita": "evita SUCESO [PERSONAJE]",
    "muere": "muere PERSONAJE", "sufre": 'sufre PERSONAJE "brazo roto"', "sana": 'sana PERSONAJE "brazo roto"',
}
EFECTOS = ("causa", "puede", "impide")
SALTO = 3  # un vínculo que cambia tanto de golpe pide una explicación


class ErrorGhost(Exception):
    pass


# ---------------------------------------------------------------- lenguaje

@dataclass
class Hecho:
    """Una línea del .ghost, con la frase del manuscrito que la respalda."""
    linea: int
    texto: str
    cita: str | None = None
    escena: str | None = None


@dataclass
class Escena:
    id: str
    titulo: str
    hecho: Hecho
    cuando: tuple | None = None  # (minuto mínimo, minuto máximo, hecho)
    sin_anio: tuple | None = None  # (mes, día, minuto inicial, minuto final, hecho)
    dia: tuple | None = None  # (0 lunes … 6 domingo, hecho)
    dura: int = 0
    lugar: tuple | None = None  # (nombre, hecho)
    presentes: list = field(default_factory=list)
    a_solas: list = field(default_factory=list)  # (verbo, personaje, secreto o None, hecho): soliloquios y apartes
    quienes: dict = field(default_factory=dict)  # personaje -> hecho que lo sitúa aquí
    tras: list = field(default_factory=list)  # (escena, mínimo, máximo, hecho)
    edades: list = field(default_factory=list)  # (personaje, años, hecho)
    saberes: list = field(default_factory=list)  # (verbo, quién, secreto, [a], hecho)
    intencional: dict = field(default_factory=dict)  # tipo -> motivo
    capitulo: str | None = None  # solo agrupa: las comprobaciones van por escena


@dataclass
class Historia:
    titulo: str = "Sin título"
    manuscrito: tuple | None = None
    origen: str | None = None  # el Word del que sale el manuscrito: allí se escribe, aquí se sigue
    personajes: dict = field(default_factory=dict)  # nombre -> (min, max, hecho) | None
    lugares: dict = field(default_factory=dict)  # nombre -> lugar que lo contiene
    viajes: list = field(default_factory=list)  # (a, b, minutos)
    secretos: dict = field(default_factory=dict)
    sabidos: list = field(default_factory=list)  # (personaje, secreto, hecho)
    escenas: dict = field(default_factory=dict)
    pendientes: list = field(default_factory=list)  # (texto, hecho)
    datos: list = field(default_factory=list)  # (dato|cambia, de quién o de qué, cuál, valor, hecho)
    relaciones: list = field(default_factory=list)  # (a, relación, b, hecho)
    psique: list = field(default_factory=list)  # (personaje, tipo, texto, hecho)
    giros: list = field(default_factory=list)  # (supera|contradice, personaje, tipo, texto, porque, hecho)
    emociones: list = field(default_factory=list)  # (personaje, emoción, intensidad, hecho)
    vinculos: list = field(default_factory=list)  # (de, hacia, {afecto, confianza}, porque, hecho)
    hilos: dict = field(default_factory=dict)  # nombre -> promesa o pregunta
    objetos: dict = field(default_factory=dict)  # nombre -> ("persona"|"lugar", quién o dónde) | None
    fichas: dict = field(default_factory=dict)  # (hilo|secreto|objeto, nombre) -> hecho
    abiertos: dict = field(default_factory=dict)  # (hilo|secreto, nombre) -> por qué no se resuelve
    sucesos: list = field(default_factory=list)  # (verbo, [argumentos], porque, hecho)
    posibles: dict = field(default_factory=dict)  # nombre de suceso -> descripción
    reglas: list = field(default_factory=list)  # ([causas], causa|puede|impide, efecto, explicación, hecho)
    capitulos: list = field(default_factory=list)  # (título, hecho), en el orden del libro


def leer_fecha(texto):
    """'2001', '2001-07' o '2001-07-15' -> primer y último día posibles."""
    if not re.fullmatch(r"\d{4}(-\d{2}){0,2}", texto):
        raise ErrorGhost(f"fecha no válida: {texto} (usa AAAA, AAAA-MM o AAAA-MM-DD)")
    p = [int(x) for x in texto.split("-")]
    try:
        if len(p) == 1:
            return date(p[0], 1, 1), date(p[0], 12, 31)
        if len(p) == 2:
            return date(*p, 1), date(*p, calendar.monthrange(*p)[1])
        return date(*p), date(*p)
    except ValueError:
        raise ErrorGhost(f"esa fecha no existe: {texto}") from None


def leer_duracion(texto):
    if not re.fullmatch(r"(\d+d)?(\d+h)?(\d+m)?", texto) or not texto:
        raise ErrorGhost(f"duración no válida: {texto} (ejemplos: 45m, 2h, 1d12h)")
    return sum(int(n) * {"d": DIA, "h": 60, "m": 1}[u]
               for n, u in re.findall(r"(\d+)([dhm])", texto))


def formato_duracion(m):
    partes = [(m // DIA, "d"), (m % DIA // 60, "h"), (m % 60, "m")]
    return " ".join(f"{n}{u}" for n, u in partes if n) or "0m"


def trocear(linea):
    """Separa palabras y "textos"; descarta comentarios y comas."""
    piezas, pos = [], 0
    while pos < len(linea):
        m = re.compile(r'\s+|,|#.*|"([^"]*)"|[^\s,"#]+').match(linea, pos)
        if not m:
            raise ErrorGhost("comillas sin cerrar")
        if m[1] is not None:
            piezas.append((m[1], True))
        elif not m[0].isspace() and m[0] != "," and m[0][0] != "#":
            piezas.append((m[0], False))
        pos = m.end()
    return piezas


def conocido(nombre, tabla, clase):
    if nombre not in tabla:
        parecido = difflib.get_close_matches(nombre, tabla, 1)
        ayuda = f"; ¿querías decir {parecido[0]}?" if parecido else ""
        raise ErrorGhost(f"{clase} sin declarar: {nombre}{ayuda}")
    return nombre


def exigir(condicion, forma):
    if not condicion:
        raise ErrorGhost(f"se esperaba: {forma}")


def nuevo(nombre, tabla, clase):
    if nombre in tabla:
        raise ErrorGhost(f"{clase} repetido: {nombre}")


def leer(texto):
    h, actual, capitulo = Historia(), None, None
    for n, linea in enumerate(texto.splitlines(), 1):
        try:
            piezas = trocear(linea)
            if not piezas:
                continue
            cita = None
            if ("|", False) in piezas:
                corte = piezas.index(("|", False))
                exigir(len(piezas) == corte + 2 and piezas[-1][1], '… | "cita del manuscrito"')
                cita, piezas = piezas[-1][0], piezas[:corte]
                exigir(piezas, "un hecho antes de la cita")
            verbo, a = piezas[0][0], [p[0] for p in piezas[1:]]
            visible = " ".join(f'"{t}"' if q else t for t, q in piezas)
            hecho = Hecho(n, visible, cita, actual.id if actual else None)
            if capitulo and verbo != "escena":
                raise ErrorGhost("después de «capitulo» va una escena")
            if verbo == "capitulo":
                exigir(len(a) == 1 and piezas[1][1], 'capitulo "título"')
                capitulo, hecho.escena = a[0], None
                h.capitulos.append((a[0], hecho))
            elif verbo == "sigue":  # vuelve a una escena ya declarada: así se añaden las anotaciones del texto
                exigir(len(a) == 1, "sigue ESCENA")
                conocido(a[0], h.escenas, "escena")
                actual = h.escenas[a[0]]
            elif verbo == "escena":
                exigir(len(a) == 2, 'escena ID "título"')
                nuevo(a[0], h.escenas, "escena")
                hecho.escena = a[0]
                actual = h.escenas[a[0]] = Escena(a[0], a[1], hecho, capitulo=h.capitulos[-1][0] if h.capitulos else None)
                capitulo = None
            elif verbo == "pendiente":
                exigir(len(a) == 1, 'pendiente "texto"')
                h.pendientes.append((a[0], hecho))
            elif verbo == "relacion":
                exigir(len(a) == 3, 'relacion PERSONAJE "hermana de" PERSONAJE')
                conocido(a[0], h.personajes, "personaje")
                conocido(a[2], h.personajes, "personaje")
                exigir(a[0] != a[2], "dos personajes distintos")
                h.relaciones.append((a[0], a[1], a[2], hecho))
            elif verbo in ("psique", "vinculo", "emocion", "supera", "contradice"):
                leer_interior(h, actual, verbo, a, hecho)
            elif verbo in ("dato", "cambia"):
                leer_dato(h, actual, verbo, a, hecho)
            elif verbo in SUCESOS:
                leer_suceso(h, actual, verbo, a, hecho)
            elif actual is None:
                leer_declaracion(h, verbo, a, hecho)
            else:
                leer_en_escena(h, actual, verbo, a, hecho)
        except ErrorGhost as e:
            raise ErrorGhost(f"línea {n}: {e}") from None
    if capitulo:
        raise ErrorGhost(f"línea {h.capitulos[-1][1].linea}: el capítulo «{capitulo}» no tiene escenas")
    declarada = {x[:3] for x in h.psique}
    for verbo, p, tipo, texto, _, hecho in h.giros:
        if (p, tipo, texto) not in declarada:
            raise ErrorGhost(f'línea {hecho.linea}: falta declarar antes: psique {p} {tipo} "{texto}"')
    for e in h.escenas.values():
        for otra, _, _, hecho in e.tras:
            try:
                conocido(otra, h.escenas, "escena")
            except ErrorGhost as err:
                raise ErrorGhost(f"línea {hecho.linea}: {err}") from None
    return h


def leer_interior(h, escena, verbo, a, hecho):
    """Lo que pasa por dentro: psique, emociones y vínculos."""
    porque = None
    if len(a) > 2 and a[-2] == "porque":
        exigir(verbo in ("vinculo", "contradice", "supera"), f"{verbo} sin «porque»")
        porque, a = a[-1], a[:-2]
    if verbo in ("emocion", "supera", "contradice"):
        exigir(escena, f"«{verbo}» dentro de una escena")
    if verbo == "emocion":
        exigir(len(a) == 3 and a[2] in "12345" and len(a[2]) == 1, 'emocion PERSONAJE "emoción" 1-5')
        h.emociones.append((conocido(a[0], h.personajes, "personaje"), a[1], int(a[2]), hecho))
    elif verbo == "vinculo":
        forma = "vinculo DE HACIA [afecto -3..3] [confianza -3..3] [porque \"motivo\"]"
        exigir(len(a) in (4, 6) and a[0] != a[1], forma)
        valores = dict(zip(a[2::2], a[3::2]))
        exigir(len(valores) == len(a) // 2 - 1 and set(valores) <= {"afecto", "confianza"}
               and all(re.fullmatch(r"-?[0-3]", v) for v in valores.values()), forma)
        h.vinculos.append((conocido(a[0], h.personajes, "personaje"),
                           conocido(a[1], h.personajes, "personaje"),
                           {k: int(v) for k, v in valores.items()}, porque, hecho))
    else:
        exigir(len(a) == 3 and a[1] in PSIQUE, f'{verbo} PERSONAJE {"|".join(PSIQUE)} "texto"')
        conocido(a[0], h.personajes, "personaje")
        if verbo == "psique":
            h.psique.append((*a, hecho))
        else:
            h.giros.append((verbo, *a, porque, hecho))


def llano(texto):
    """Para comparar: sin mayúsculas, tildes ni espacios de más."""
    t = unicodedata.normalize("NFD", " ".join(texto.lower().split()))
    return "".join(c for c in t if not unicodedata.combining(c))


def leer_dato(h, escena, verbo, a, hecho):
    """Lo que no cambia solo: el color de los ojos, un nombre, qué timón lleva el barco."""
    porque = len(a) == 5 and verbo == "cambia" and a[3] == "porque"
    exigir(len(a) == 3 or porque, f'{verbo} PERSONAJE|LUGAR|OBJETO "ojos" "negros"'
                                  + (' [porque "motivo"]' if verbo == "cambia" else ""))
    exigir(verbo == "dato" or escena, "«cambia» dentro de una escena")
    conocido(a[0], {**h.personajes, **h.lugares, **h.objetos}, "personaje, lugar u objeto")
    h.datos.append((verbo, a[0], a[1], a[2], hecho))


def leer_suceso(h, escena, verbo, a, hecho):
    exigir(escena, f"«{verbo}» dentro de una escena")
    forma, porque = SUCESOS[verbo], None
    if len(a) > 2 and a[-2] == "porque":
        exigir(verbo in ("coge", "usa", "da", "deja", "muestra", "ocurre", "evita"), f"{verbo} sin «porque»")
        porque, a = a[-1], a[:-2]
    tablas = {"HILO": (h.hilos, "hilo"), "SECRETO": (h.secretos, "secreto"), "OBJETO": (h.objetos, "objeto"),
              "PERSONAJE": (h.personajes, "personaje"), "LUGAR": (h.lugares, "lugar"),
              "SUCESO": (h.posibles, "suceso")}
    if len(a) == len(forma.split("[")[0].split()) - 1:
        forma = forma.split("[")[0]  # sin la parte opcional
    casillas = forma.replace("[", "").replace("]", "").replace('"brazo roto"', "TEXTO").split()[1:]
    exigir(len(a) == len(casillas), SUCESOS[verbo])
    for valor, c in zip(a, casillas):
        if c in tablas:
            conocido(valor, *tablas[c])
        elif c != "TEXTO":
            exigir(valor in c.split("|"), SUCESOS[verbo])
    h.sucesos.append((verbo, a, porque, hecho))


def leer_declaracion(h, verbo, a, hecho):
    if verbo == "historia":
        exigir(len(a) == 1, 'historia "título"')
        h.titulo = a[0]
    elif verbo == "manuscrito":
        exigir(len(a) == 1 or len(a) == 3 and a[1] == "desde" and a[2].lower().endswith(".docx"),
               'manuscrito "archivo.md" [desde "original.docx"]')
        h.manuscrito = (a[0], hecho)
        h.origen = a[2] if len(a) == 3 else None
    elif verbo == "personaje":
        exigir(len(a) == 1 or len(a) == 3 and a[1] == "nace", "personaje NOMBRE [nace FECHA]")
        nuevo(a[0], h.personajes, "personaje")
        h.personajes[a[0]] = (*leer_fecha(a[2]), hecho) if len(a) == 3 else None
    elif verbo == "lugar":
        exigir(len(a) == 1 or len(a) == 3 and a[1] == "en", "lugar NOMBRE [en LUGAR]")
        nuevo(a[0], h.lugares, "lugar")
        h.lugares[a[0]] = conocido(a[2], h.lugares, "lugar") if len(a) == 3 else None
    elif verbo == "viaje":
        exigir(len(a) == 3, "viaje LUGAR LUGAR DURACIÓN")
        h.viajes.append((conocido(a[0], h.lugares, "lugar"),
                         conocido(a[1], h.lugares, "lugar"), leer_duracion(a[2])))
    elif verbo == "secreto":
        exigir(len(a) == 2 or len(a) == 4 and a[2] == "abierto", 'secreto NOMBRE "descripción" [abierto "motivo"]')
        nuevo(a[0], h.secretos, "secreto")
        h.secretos[a[0]] = a[1]
        h.fichas["secreto", a[0]] = hecho
        if len(a) == 4:
            h.abiertos["secreto", a[0]] = a[3]
    elif verbo == "hilo":
        exigir(len(a) == 2 or len(a) == 4 and a[2] == "abierto", 'hilo NOMBRE "promesa o pregunta" [abierto "motivo"]')
        nuevo(a[0], h.hilos, "hilo")
        h.hilos[a[0]] = a[1]
        h.fichas["hilo", a[0]] = hecho
        if len(a) == 4:
            h.abiertos["hilo", a[0]] = a[3]
    elif verbo == "suceso":
        exigir(len(a) == 2, 'suceso NOMBRE "qué pasa"')
        nuevo(a[0], h.posibles, "suceso")
        h.posibles[a[0]] = a[1]
        h.fichas["suceso", a[0]] = hecho
    elif verbo == "regla":
        i = next((i for i, x in enumerate(a) if x in EFECTOS), 0)
        exigir(i % 2 == 1 and len(a) in (i + 2, i + 3) and all(x == "y" for x in a[1:i:2]),
               'regla SUCESO [y SUCESO…] causa|puede|impide SUCESO ["explicación"]')
        causas = [conocido(x, h.posibles, "suceso") for x in a[:i:2]]
        conocido(a[i + 1], h.posibles, "suceso")
        exigir(a[i + 1] not in causas, "un efecto distinto de sus causas")
        h.reglas.append((causas, a[i], a[i + 1], a[i + 2] if len(a) > i + 2 else None, hecho))
    elif verbo == "objeto":
        exigir(len(a) == 1 or len(a) == 3 and a[1] in ("de", "en"), "objeto NOMBRE [de PERSONAJE | en LUGAR]")
        nuevo(a[0], h.objetos, "objeto")
        h.fichas["objeto", a[0]] = hecho
        h.objetos[a[0]] = None if len(a) == 1 else \
            ("persona", conocido(a[2], h.personajes, "personaje")) if a[1] == "de" else \
            ("lugar", conocido(a[2], h.lugares, "lugar"))
    elif verbo == "sabe":
        exigir(len(a) == 2, "sabe PERSONAJE SECRETO")
        h.sabidos.append((conocido(a[0], h.personajes, "personaje"),
                          conocido(a[1], h.secretos, "secreto"), hecho))
    else:
        raise ErrorGhost(f"no entiendo «{verbo}» fuera de una escena")


def leer_en_escena(h, e, verbo, a, hecho):
    if verbo == "cuando":
        exigir(len(a) in (1, 2) and e.cuando is None and e.sin_anio is None,
               "un solo «cuando FECHA [HH:MM]» por escena")
        m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", a[1]) if len(a) == 2 else None
        if re.fullmatch(r"\d{2}-\d{2}", a[0]):  # «el 18 de noviembre», sin decir el año
            d, _ = leer_fecha("2000-" + a[0])  # bisiesto: admite el 29 de febrero
            exigir(m or len(a) == 1, "cuando MM-DD [HH:MM]")
            t = int(m[1]) * 60 + int(m[2]) if m else None
            e.sin_anio = (d.month, d.day, t or 0, DIA - 1 if t is None else t, hecho)
            return
        d1, d2 = leer_fecha(a[0])
        if len(a) == 2:
            exigir(m and d1 == d2, "cuando AAAA-MM-DD HH:MM")
            t = d1.toordinal() * DIA + int(m[1]) * 60 + int(m[2])
            e.cuando = (t, t, hecho)
        else:
            e.cuando = (d1.toordinal() * DIA, (d2.toordinal() + 1) * DIA - 1, hecho)
    elif verbo == "dia":
        dias = [llano(d) for d in SEMANA]
        exigir(len(a) == 1 and llano(a[0]) in dias and e.dia is None, f'un solo «dia {"|".join(SEMANA)}» por escena')
        e.dia = (dias.index(llano(a[0])), hecho)
    elif verbo == "dura":
        exigir(len(a) == 1, "dura DURACIÓN")
        e.dura = leer_duracion(a[0])
    elif verbo == "en":
        exigir(len(a) == 1 and e.lugar is None, "un solo «en LUGAR» por escena")
        e.lugar = (conocido(a[0], h.lugares, "lugar"), hecho)
    elif verbo == "presentes":
        exigir(a, "presentes PERSONAJE, PERSONAJE…")
        e.presentes += [conocido(p, h.personajes, "personaje") for p in a]
        for p in a:
            e.quienes.setdefault(p, hecho)
    elif verbo == "tras":
        m = re.fullmatch(r"(\S+)(?: al menos (\S+))?(?: como mucho (\S+))?", " ".join(a))
        exigir(m, "tras ESCENA [al menos DURACIÓN] [como mucho DURACIÓN]")
        e.tras.append((m[1], leer_duracion(m[2]) if m[2] else 0,
                       leer_duracion(m[3]) if m[3] else None, hecho))
    elif verbo == "edad":
        exigir(len(a) == 2 and a[1].isdecimal(), "edad PERSONAJE AÑOS")
        e.edades.append((conocido(a[0], h.personajes, "personaje"), int(a[1]), hecho))
    elif verbo in ("descubre", "menciona", "revela"):
        exigir(len(a) == 2 if verbo != "revela" else len(a) > 3 and a[2] == "a",
               "revela PERSONAJE SECRETO a PERSONAJE…" if verbo == "revela"
               else f"{verbo} PERSONAJE SECRETO")
        e.saberes.append((verbo, conocido(a[0], h.personajes, "personaje"),
                          conocido(a[1], h.secretos, "secreto"),
                          [conocido(p, h.personajes, "personaje") for p in a[3:]], hecho))
    elif verbo in ("soliloquio", "aparte"):
        # Habla sola (soliloquio) o lo dice delante de otros sin que lo oigan (aparte): lo que revela
        # lo sabe el lector, pero ningún otro personaje.
        exigir(len(a) in (1, 2), f"{verbo} PERSONAJE [SECRETO]")
        p = conocido(a[0], h.personajes, "personaje")
        s = conocido(a[1], h.secretos, "secreto") if len(a) == 2 else None
        e.a_solas.append((verbo, p, s, hecho))
        if s:
            e.saberes.append((verbo, p, s, [], hecho))
    elif verbo == "intencional":
        exigir(len(a) == 2 and a[0] in TIPOS, f'intencional {"|".join(TIPOS)} "motivo"')
        e.intencional[a[0]] = a[1]
    else:
        raise ErrorGhost(f"no entiendo «{verbo}» dentro de una escena")


# ------------------------------------------------------------------ núcleo

@dataclass
class Regla:
    tipo: str
    formula: object
    hechos: list
    motivo: str
    escenas: tuple = ()
    pista: str = ""


@dataclass
class Conflicto:
    regla: Regla
    hechos: list  # conjunto mínimo de líneas que chocan


def hace_anios(d, n):
    if d.year - n < 1:
        return date.min
    try:
        return d.replace(year=d.year - n)
    except ValueError:  # 29 de febrero
        return d.replace(year=d.year - n, day=28)


class Nucleo:
    """Añade las reglas una a una, en orden de lectura. La que no cabe con las
    anteriores es una contradicción: se informa y se deja fuera."""

    def __init__(self, historia):
        self.h = historia
        self.solver = z3.Solver()
        self.solver.set("timeout", 5000)
        self.aceptadas = {}  # marca -> regla
        self.modelo = None  # última cronología válida encontrada
        self.conflictos, self.intencionales = [], []
        self.sin_explicar, self.sin_resolver = [], []
        self.inicio = {e: z3.Int(f"inicio_{e}") for e in historia.escenas}
        self.nace = {p: z3.Int(f"nace_{p}") for p in historia.personajes}
        self.distancia = self._distancias()
        self.anios = self._anios()
        for v in self.inicio.values():
            self.solver.add(v >= DIA, v < (date.max.toordinal() + 1) * DIA)
        for v in self.nace.values():
            self.solver.add(v >= -200 * 366, v <= date.max.toordinal())
        for regla in self._reglas():
            self._probar(regla)
        self.conflictos.sort(key=lambda c: c.regla.hechos[-1].linea)
        self._buscar_huecos()
        self._buscar_giros()
        self.abiertos = []  # (texto, hecho): lo que el libro aún debe al lector
        self.lector, self.situacion = {}, {}  # escena -> cómo están las cosas al empezarla
        self._seguir_lector()
        self._seguir_estado()
        self._seguir_reglas()

    # -- motor

    def _probar(self, regla):
        marca = z3.Bool(f"r{self.solver.num_scopes()}_{len(self.solver.assertions())}")
        self.solver.add(z3.Implies(marca, regla.formula))
        supuestos = [*self.aceptadas, marca]
        exentas = [(e, self.h.escenas[e].intencional[regla.tipo]) for e in regla.escenas
                   if regla.tipo in self.h.escenas[e].intencional]
        if self.modelo is not None and z3.is_true(self.modelo.eval(regla.formula)):
            r = z3.sat  # la cronología anterior ya cumple esta regla
        else:
            r = self.solver.check(supuestos)
            if r == z3.sat:
                self.modelo = self.solver.model()
        if r == z3.unknown:
            self.sin_resolver.append(regla)
        elif r == z3.unsat:
            hechos = [f for m in self._minimo(marca) for f in self._regla(m, marca, regla).hechos]
            unicos = sorted({f.linea: f for f in hechos}.values(), key=lambda f: f.linea)
            c = Conflicto(regla, unicos)
            if exentas:
                self.intencionales.append((c, *exentas[0]))
            else:
                self.conflictos.append(c)
        elif not exentas:
            self.aceptadas[marca] = regla

    def _regla(self, m, marca, regla):
        return regla if m.eq(marca) else self.aceptadas[m]

    def _minimo(self, marca):
        """Reduce el conflicto hasta que no sobre ninguna regla."""
        nucleo = list(self.solver.unsat_core())
        for m in list(nucleo):
            resto = [x for x in nucleo if not x.eq(m)]
            if not m.eq(marca) and self.solver.check(resto) == z3.unsat:
                nucleo = resto
        return nucleo

    def posible(self, formula):
        """False solo si las reglas aceptadas lo descartan con seguridad."""
        self.solver.push()
        self.solver.add(formula)
        r = self.solver.check(list(self.aceptadas))
        self.solver.pop()
        return r != z3.unsat

    def seguro(self, formula):
        return not self.posible(z3.Not(formula))

    # -- reglas del mundo

    def _distancias(self):
        """Viaje mínimo entre lugares. Un sitio dentro de otro está a 0."""
        ls = self.h.lugares
        d = {(a, b): 0 if a == b else None for a in ls for b in ls}
        tramos = [(a, b, m) for a, b, m in self.h.viajes]
        tramos += [(a, b, 0) for a, b in ls.items() if b]
        for a, b, m in tramos:
            for par in ((a, b), (b, a)):
                d[par] = m if d[par] is None else min(m, d[par])
        for k in ls:
            for a in ls:
                for b in ls:
                    if d[a, k] is not None and d[k, b] is not None:
                        via = d[a, k] + d[k, b]
                        d[a, b] = via if d[a, b] is None else min(via, d[a, b])
        return d

    def _dentro(self, a, b):
        while a:
            if a == b:
                return True
            a = self.h.lugares[a]
        return False

    def _reglas(self):
        for p, nac in self.h.personajes.items():
            if nac:
                yield Regla("edad", z3.And(self.nace[p] >= nac[0].toordinal(),
                                           self.nace[p] <= nac[1].toordinal()),
                            [nac[2]], f"Fecha de nacimiento de {p}")
        for a, tipo, b, hecho in self.h.relaciones:
            r = " ".join(tipo.lower().split())
            if r in ("madre de", "padre de", "hijo de", "hija de"):
                mayor, menor = (a, b) if r in ("madre de", "padre de") else (b, a)
                yield Regla("edad", self.nace[menor] - self.nace[mayor] >= 10 * 365, [hecho],
                            f"Por sus edades, {a} no puede ser {r} {b}",
                            (hecho.escena,) if hecho.escena else (),
                            "corrige las edades o la relación")
        for p, s, hecho in self.h.sabidos:
            yield Regla("conocimiento", self._sabe_desde(p, s) == 0, [hecho],
                        f"{p} sabe «{self.h.secretos[s]}» desde el principio")
        # Primero las fechas: acotan cada escena y ahorran casi todos los pares.
        for e in self.h.escenas.values():
            yield from self._reglas_tiempo(e)
        self.ventanas = self._ventanas()
        previas = []
        for e in self.h.escenas.values():
            yield from self._reglas_edad(e)
            for otra in previas:
                yield from self._reglas_lugar(otra, e)
            yield from self._reglas_saber(e)
            previas.append(e)

        yield from self._reglas_vida()
        yield from self._reglas_datos()

    def _reglas_datos(self):
        """Dos valores distintos de lo mismo piden un cambio contado entre medias."""
        por = {}
        # Dentro de una escena da igual el orden: un cambio explica lo que se dice antes y después en ella.
        cuando = lambda f: self.inicio[f.escena] if f.escena else z3.IntVal(0)
        for x in self.h.datos:
            por.setdefault((x[1], llano(x[2])), []).append(x)
        for (quien, _), lista in por.items():
            cambios = [(cuando(f), llano(v), f) for verbo, _, _, v, f in lista if verbo == "cambia"]
            for i, (verbo, _, cual, v, f) in enumerate(lista):
                t, valor = cuando(f), llano(v)
                for otro, _, _, w, g in lista[:i]:
                    if llano(w) == valor or verbo == otro == "cambia":
                        continue
                    if not cambios and g is not lista[0][4]:
                        continue  # basta con chocar con lo primero que se dijo
                    u = cuando(g)
                    # El último de los dos en la historia necesita un cambio que lleve hasta él.
                    hacia = lambda a, b, meta: z3.Or([z3.And(a <= c, c <= b) for c, x, _ in cambios if x == meta])
                    partes = []
                    if verbo == "dato":
                        partes.append(z3.And(u <= t, hacia(u, t, valor)))
                    else:
                        partes.append(u <= t)
                    if otro == "dato":
                        partes.append(z3.And(t <= u, hacia(t, u, llano(w))))
                    else:
                        partes.append(t <= u)
                    sitio = lambda x: f"en la escena {x.escena}" if x.escena else "en su ficha"
                    yield Regla("dato", z3.Or(partes), [g, f],
                                f"{cual[:1].upper() + cual[1:]} de {quien}: «{w}» {sitio(g)}, pero «{v}» {sitio(f)}",
                                tuple(x.escena for x in (f, g) if x.escena),
                                "corrige uno de los dos · cuenta el cambio · intencional dato")

    def _reglas_vida(self):
        """Nadie está en una escena posterior a su muerte. Los saltos atrás no molestan."""
        muertes = {}
        for verbo, a, _, hecho in self.h.sucesos:
            if verbo == "muere":
                muertes.setdefault(a[0], []).append(hecho)
        for p, hechos in muertes.items():
            m, primera = z3.Int(f"muere|{p}"), hechos[0].escena
            for f in hechos:
                t = self.inicio[f.escena]
                otra = f.escena != primera
                yield Regla("vida", z3.And(m == t, t != self.inicio[primera]) if otra else m == t, [f],
                            f"{p} muere en la escena {f.escena}, pero ya muere en la {primera}", (f.escena,),
                            "quita una de las dos muertes · intencional vida")
            donde = {f.escena for f in hechos}
            for e in self.h.escenas.values():
                if p in e.presentes and e.id not in donde:
                    yield Regla("vida", self.inicio[e.id] <= m, [e.quienes[p]],
                                f"{p} está en la escena {e.id}, pero ya ha muerto en la {primera}",
                                (e.id,), "mueve la escena · quita al personaje · intencional vida")

    def _ventanas(self):
        """Primer y último inicio posible de cada escena, según lo ya aceptado."""
        lineas = {f.linea for r in self.aceptadas.values() for f in r.hechos}
        v = {e: [DIA, (date.max.toordinal() + 1) * DIA] for e in self.h.escenas}
        for e in self.h.escenas.values():
            if e.cuando and e.cuando[2].linea in lineas:
                v[e.id] = list(e.cuando[:2])
        for _ in v:
            antes = str(v)
            for e in self.h.escenas.values():
                for otra, minimo, maximo, hecho in e.tras:
                    if hecho.linea not in lineas:
                        continue
                    a, b, dura = v[otra], v[e.id], self.h.escenas[otra].dura
                    b[0] = max(b[0], a[0] + dura + minimo)
                    a[1] = min(a[1], b[1] - dura - minimo)
                    if maximo is not None:
                        b[1] = min(b[1], a[1] + dura + maximo)
                        a[0] = max(a[0], b[0] - dura - maximo)
            if str(v) == antes:
                break
        return v

    def _anios(self):
        """En qué años buscar las fechas sin año. Si la historia no dice ninguno, basta un siglo
        cualquiera: en cien años salen todas las combinaciones de día y día de la semana."""
        dichos = [date.fromordinal(e.cuando[i] // DIA).year for e in self.h.escenas.values() if e.cuando for i in (0, 1)]
        dichos += [f.year for x in self.h.personajes.values() if x for f in x[:2]]
        edades = [n for e in self.h.escenas.values() for _, n, _ in e.edades]
        largo = sum(x[1] for e in self.h.escenas.values() for x in e.tras) // (365 * DIA)
        margen = 50 + largo + max(edades, default=0)
        return range(max(1, min(dichos, default=1900) - margen), min(9998, max(dichos, default=1900) + margen) + 1)

    def _reglas_tiempo(self, e):
        t = self.inicio[e.id]
        pista = "cambia la fecha · cambia el orden · intencional tiempo"
        if e.cuando:
            a, b, hecho = e.cuando
            yield Regla("tiempo", z3.And(t >= a, t <= b), [hecho],
                        f"La fecha de la escena {e.id} no encaja con el orden de la historia",
                        (e.id,), pista)
        if e.sin_anio:
            mes, dia, m1, m2, hecho = e.sin_anio
            dias = [date(y, mes, dia).toordinal() * DIA for y in self.anios
                    if (mes, dia) != (2, 29) or calendar.isleap(y)]
            yield Regla("tiempo", z3.Or([z3.And(t >= d + m1, t <= d + m2) for d in dias]), [hecho],
                        f"El día de la escena {e.id} no encaja con el orden de la historia", (e.id,), pista)
        if e.dia:
            n, hecho = e.dia
            semana = z3.Int(f"semana_{e.id}")
            desde = (semana * 7 + 1 + n) * DIA  # el 1 de enero del año 1 fue lunes
            yield Regla("tiempo", z3.And(t >= desde, t < desde + DIA), [hecho],
                        f"La escena {e.id} no puede caer en {SEMANA[n]}", (e.id,),
                        "cambia el día de la semana o la fecha · intencional tiempo")
        for otra, minimo, maximo, hecho in e.tras:
            fin = self.inicio[otra] + self.h.escenas[otra].dura
            f = t >= fin + minimo
            if maximo != 0:  # «tras» es después, no a la vez
                f = z3.And(f, t > self.inicio[otra])
            if maximo is not None:
                f = z3.And(f, t <= fin + maximo)
            yield Regla("tiempo", f, [hecho],
                        f"La escena {e.id} no puede ir donde dice respecto a la {otra}",
                        (e.id,), pista)

    def _reglas_edad(self, e):
        t = self.inicio[e.id]
        for p, n, hecho in e.edades:
            b = self.nace[p]
            # Sin fecha fija: cota holgada, para no acusar por un año bisiesto.
            partes = [t + DIA > (b + 365 * n + n // 4 - 2) * DIA,
                      t < (b + 365 * (n + 1) + (n + 1) // 4 + 2) * DIA]
            if e.cuando:
                d1 = date.fromordinal(e.cuando[0] // DIA)
                d2 = date.fromordinal(e.cuando[1] // DIA)
                partes.append(z3.Implies(
                    z3.And(t >= e.cuando[0], t <= e.cuando[1]),
                    z3.And(b <= hace_anios(d2, n).toordinal(),
                           b > hace_anios(d1, n + 1).toordinal())))
            yield Regla("edad", z3.And(partes), [hecho],
                        f"{p} no puede tener {n} años en la escena {e.id}", (e.id,),
                        "corrige la edad · mueve la escena · intencional edad")

    def _reglas_lugar(self, a, b):
        comunes = [p for p in dict.fromkeys(a.presentes) if p in b.presentes]
        if not comunes or not a.lugar or not b.lugar:
            return
        la, lb = a.lugar[0], b.lugar[0]
        if self._dentro(la, lb) or self._dentro(lb, la):
            return
        viaje = self.distancia[la, lb] or 0  # viaje no declarado: solo exige no solaparse
        va, vb = self.ventanas[a.id], self.ventanas[b.id]
        if vb[0] >= va[1] + a.dura + viaje or va[0] >= vb[1] + b.dura + viaje:
            return  # las fechas ya las separan
        ta, tb = self.inicio[a.id], self.inicio[b.id]
        detalle = f"; el viaje dura al menos {formato_duracion(viaje)}" if viaje else ""
        verbo = "no puede" if len(comunes) == 1 else "no pueden"
        yield Regla("lugar", z3.Or(tb >= ta + a.dura + viaje, ta >= tb + b.dura + viaje),
                    [a.lugar[1], b.lugar[1]],
                    f"{' y '.join(comunes)} {verbo} estar en {la} (escena {a.id}) y en {lb} "
                    f"(escena {b.id}){detalle}",
                    (b.id, a.id), "cambia la hora · cambia quién está presente · intencional lugar")

    def _sabe_desde(self, p, s):
        return z3.Int(f"sabe|{p}|{s}")

    def _momento(self, e, i):
        return self.inicio[e.id] * ORDEN + i

    def _reglas_saber(self, e):
        for i, (verbo, p, s, oyentes, hecho) in enumerate(e.saberes, 1):
            k, t = self._sabe_desde(p, s), self._momento(e, i)
            secreto = self.h.secretos[s]
            pista = "mueve la revelación · añade una pista previa · intencional conocimiento"
            if verbo == "descubre":  # descubrir = enterarse por primera vez
                # Que se lo cuenten en esta misma escena también es descubrirlo.
                oido = [j for j, x in enumerate(e.saberes[:i], 1) if x[2] == s and p in x[3]]
                desde = self._momento(e, min(oido, default=i))
                yield Regla("conocimiento", z3.And(k >= desde, k <= t), [hecho],
                            f"{p} descubre «{secreto}» en la escena {e.id}, pero ya lo sabía",
                            (e.id,), pista)
            else:
                yield Regla("conocimiento", k < t, [hecho],
                            f"{p} {'habla para sí de' if verbo == 'soliloquio' else 'dice en un aparte' if verbo == 'aparte' else 'habla de'}"
                            f" «{secreto}» en la escena {e.id} sin saberlo aún",
                            (e.id,), pista)
            for o in oyentes:
                yield Regla("conocimiento", self._sabe_desde(o, s) <= t, [hecho],
                            f"{o} oye «{secreto}» en la escena {e.id}, pero lo descubre después",
                            (e.id,), pista)

    def _buscar_huecos(self):
        """No es contradicción, pero nadie ha contado cómo lo supo."""
        fuentes = {(p, s): None for p, s, _ in self.h.sabidos}
        for e in self.h.escenas.values():
            for i, (verbo, p, s, oyentes, _) in enumerate(e.saberes, 1):
                for quien in oyentes + ([p] if verbo == "descubre" else []):
                    if fuentes.get((quien, s), []) is not None:
                        fuentes.setdefault((quien, s), []).append(self._momento(e, i))
        ya = {c.regla.hechos[0].linea for c in self.conflictos}
        ya |= {f.linea for c in self.conflictos for f in c.hechos}
        for e in self.h.escenas.values():
            for i, (verbo, p, s, _, hecho) in enumerate(e.saberes, 1):
                if verbo == "descubre" or hecho.linea in ya or "conocimiento" in e.intencional:
                    continue
                f = fuentes.get((p, s), [])
                if f is not None and not self.posible(
                        z3.Or([x < self._momento(e, i) for x in f])):
                    solos = [(p not in x.presentes, x.id, v, otro) for x in self.h.escenas.values()
                             for v, otro, t, _ in x.a_solas if t == s and otro != p]
                    solo = min(solos, key=lambda x: x[0], default=None)
                    solo = solo and solo[1:]
                    nadie = (f"; {solo[2]} solo lo dijo {'para sí' if solo[1] == 'soliloquio' else 'en un aparte'}"
                             f" en la escena {solo[0]}, y nadie lo oyó") if solo else ""
                    habla = {"soliloquio": "habla para sí de", "aparte": "dice en un aparte"}.get(verbo, "habla de")
                    self.sin_explicar.append(
                        (f"{p} {habla} «{self.h.secretos[s]}» en la escena {e.id}, "
                         "pero no consta cómo lo supo" + nadie, hecho))
        unir = lambda x: " y ".join(filter(None, [", ".join(x[:-1]), x[-1]]))
        for e in self.h.escenas.values():
            if "conocimiento" in e.intencional:
                continue
            for verbo, p, s, hecho in e.a_solas:
                otros = [o for o in dict.fromkeys(e.presentes) if o != p]
                if verbo == "soliloquio" and otros:
                    self.sin_explicar.append((
                        f"{p} habla para sí en la escena {e.id}, pero {'está' if len(otros) == 1 else 'están'} "
                        f"{unir(otros)}: si los demás no lo oyen, es un aparte", hecho))
                elif verbo == "aparte" and e.presentes and not otros:
                    self.sin_explicar.append((
                        f"{p} dice un aparte en la escena {e.id}, pero no hay nadie más: es un soliloquio", hecho))
                if e.presentes and p not in e.presentes:
                    self.sin_explicar.append((
                        f"{p} habla {'para sí' if verbo == 'soliloquio' else 'en un aparte'} en la escena {e.id}, "
                        "pero no está entre los presentes", hecho))

    def orden(self):
        """Escenas en orden cronológico; donde no se sabe, en el orden del libro."""
        ids = list(self.h.escenas)
        aceptadas = {f.linea for r in self.aceptadas.values() for f in r.hechos}
        antes = {b: {a for a in ids if a != b and self.ventanas[a][1] < self.ventanas[b][0]} for b in ids}
        for e in self.h.escenas.values():
            antes[e.id] |= {o for o, _, _, hecho in e.tras if hecho.linea in aceptadas}
        salida, hechas, quedan = [], set(), ids
        while quedan:
            sig = next((i for i in quedan if antes[i] <= hechas), quedan[0])
            salida.append(sig)
            hechas.add(sig)
            quedan = [i for i in quedan if i != sig]
        self._orden = salida
        return salida

    def _seguir_lector(self):
        """Hilos y secretos en el orden del libro, que es como los vive quien lee."""
        h = self.h
        num = {e: i for i, e in enumerate(h.escenas)}
        hilos = {n: {"abre": [], "avanza": [], "cierra": []} for n in h.hilos}
        sabe, calla, citados, necesita, presenta = {}, set(), [], [], {}
        for e in h.escenas.values():
            for verbo, p, s, _, f in e.saberes:
                citados.append((verbo, p, s, f))
        for verbo, a, _, f in h.sucesos:
            if verbo in ("abre", "avanza", "cierra"):
                hilos[a[0]][verbo].append(f)
            elif verbo == "presenta":
                presenta.setdefault(a[0], f)
            elif verbo == "lector" and a[0] == "sabe":
                sabe.setdefault(a[1], []).append(num[f.escena])
            elif verbo == "lector" and a[0] == "ignora":
                calla.add((f.escena, a[1]))
            elif verbo == "lector" and a[0] == "necesita":
                necesita.append((a[1], f))
        # Si un personaje lo cuenta o lo descubre, el lector se entera, salvo «lector ignora».
        for verbo, _, s, f in citados:
            if verbo != "menciona" and (f.escena, s) not in calla:
                sabe.setdefault(s, []).append(num[f.escena])
        sabe = {s: min(x) for s, x in sabe.items()}
        ids = list(h.escenas)
        aun_no = lambda s, f: sabe.get(s, len(ids)) > num[f.escena]
        luego = lambda s: f"no lo sabe hasta la {ids[sabe[s]]}" if s in sabe else "nadie se lo cuenta"
        for s, f in necesita:
            if aun_no(s, f):
                self.sin_explicar.append((f"Para entender la escena {f.escena}, el lector necesita saber "
                                          f"«{h.secretos[s]}», y {luego(s)}", f))
        for verbo, p, s, f in citados:
            if verbo == "menciona" and s in sabe and aun_no(s, f) and (f.escena, s) not in calla:
                self.sin_explicar.append((f"{p} habla de «{h.secretos[s]}» en la escena {f.escena}, "
                                          f"pero el lector {luego(s)}", f))
        for s, texto in h.secretos.items():
            if s not in sabe and ("secreto", s) not in h.abiertos and ids:
                self.abiertos.append((f"El lector nunca se entera de «{texto}»", h.fichas["secreto", s]))
        for n, x in hilos.items():
            texto = h.hilos[n]
            abre = min((num[f.escena] for f in x["abre"]), default=None)
            for f in x["avanza"] + x["cierra"]:
                if abre is None or num[f.escena] < abre:
                    self.sin_explicar.append((
                        f"La escena {f.escena} {'resuelve' if f in x['cierra'] else 'retoma'} «{texto}», "
                        + ("que nadie ha planteado" if abre is None else f"que no se plantea hasta la {ids[abre]}"), f))
            if ("hilo", n) in h.abiertos or not ids:
                continue
            if not any(x.values()):
                self.abiertos.append((f"El hilo «{texto}» no aparece en ninguna escena", h.fichas["hilo", n]))
            elif abre is not None and max((num[f.escena] for f in x["cierra"]), default=-1) < \
                    max(num[f.escena] for f in x["abre"]):
                ult = max(x["abre"] + x["avanza"], key=lambda f: num[f.escena])
                self.abiertos.append((f"El hilo «{texto}» sigue abierto; se toca por última vez en la escena "
                                      f"{ult.escena}", ult))
        if presenta:  # solo si el autor lleva la cuenta de las presentaciones
            for p in h.personajes:
                sale = next((e for e in h.escenas.values() if p in e.presentes), None)
                if sale and (p not in presenta or num[presenta[p].escena] > num[sale.id]):
                    cuando = f"no se le presenta hasta la {presenta[p].escena}" if p in presenta else "nadie le presenta"
                    self.sin_explicar.append((f"{p} aparece en la escena {sale.id}, pero {cuando}", sale.quienes[p]))
        for e, i in num.items():
            self.lector[e] = {
                "sabe": [s for s in h.secretos if sabe.get(s, len(ids)) < i],
                "hilos": [n for n, x in hilos.items()
                          if max((num[f.escena] for f in x["abre"] if num[f.escena] < i), default=-1)
                          > max((num[f.escena] for f in x["cierra"] if num[f.escena] < i), default=-1)]}

    def _seguir_estado(self):
        """Objetos y cuerpos en orden cronológico. Lo que no encaja se pregunta."""
        h = self.h
        por_escena = {}
        for x in h.sucesos:
            por_escena.setdefault(x[3].escena, []).append(x)
        visto = {}  # objeto -> primera escena del libro en que sale
        for verbo, a, _, f in h.sucesos:
            if verbo in ("muestra", "coge", "da", "deja", "usa", "destruye"):
                visto.setdefault(a[0] if verbo in ("muestra", "destruye") else a[1], (verbo, f))
        tiene = {o: (*x, None) if x else None for o, x in h.objetos.items()}  # (clase, quién, escena)
        sufre, muerto = {p: {} for p in h.personajes}, {}
        def pregunta(f, texto):
            self.sin_explicar.append((texto, f))
        for ident in self._orden:
            e = h.escenas[ident]
            self.situacion[ident] = {p: {
                "lleva": [o for o, x in tiene.items() if x and x[:2] == ("persona", p)],
                "sufre": list(sufre[p]), "muerto": muerto.get(p)} for p in h.personajes}
            for verbo, a, porque, f in por_escena.get(ident, []):
                if verbo == "muere":
                    muerto.setdefault(a[0], ident)
                elif verbo == "sufre":
                    sufre[a[0]][a[1]] = ident
                elif verbo == "sana":
                    if sufre[a[0]].pop(a[1], None) is None:
                        pregunta(f, f"{a[0]} se recupera de «{a[1]}» en la escena {ident}, pero no consta que lo sufriera")
                if verbo not in ("muestra", "coge", "da", "deja", "usa", "destruye"):
                    continue
                quien, o = (None, a[0]) if verbo in ("muestra", "destruye") else a[:2]
                clase, donde, desde = tiene[o] or (None, None, None)
                cuando = f" (escena {desde})" if desde else ""
                falla = None
                if clase == "destruido":
                    falla = f"ya no existe{cuando}"
                elif quien and clase == "persona" and donde != quien and (verbo != "coge" or donde not in e.presentes):
                    falla = f"lo tiene {donde}{cuando}"
                elif quien and clase == "lugar" and e.lugar and not (
                        self._dentro(e.lugar[0], donde) or self._dentro(donde, e.lugar[0])):
                    falla = f"está en {donde}{cuando}"
                elif verbo == "usa" and visto[o][1] is f:
                    falla = "es la primera vez que sale en el libro"
                if falla and not porque:
                    accion = {"muestra": "sale", "destruye": "se destruye"}.get(verbo)
                    pregunta(f, f"«{o}» {accion} en la escena {ident}, pero {falla}" if accion else
                             f"{quien} {verbo} «{o}» en la escena {ident}, pero {falla}")
                if verbo in ("coge", "usa"):
                    tiene[o] = ("persona", quien, ident)
                elif verbo == "da":
                    tiene[o] = ("persona", a[3], ident)
                elif verbo == "deja":
                    sitio = a[3] if len(a) > 3 else e.lugar and e.lugar[0]
                    tiene[o] = ("lugar", sitio, ident) if sitio else None
                elif verbo == "destruye":
                    tiene[o] = ("destruido", None, ident)

    def _buscar_giros(self):
        """Cambios interiores que nada prepara. Avisa, no acusa: la gente cambia."""
        puesto = {e: i for i, e in enumerate(self.orden())}
        cuando = lambda f: (puesto.get(f.escena, -1), f.linea)
        superado = {}
        for verbo, p, tipo, texto, _, f in self.h.giros:
            if verbo == "supera":
                superado.setdefault((p, tipo, texto), []).append(puesto[f.escena])
        for verbo, p, tipo, texto, porque, f in self.h.giros:
            if verbo == "contradice" and not porque and \
                    not any(x <= puesto[f.escena] for x in superado.get((p, tipo, texto), [])):
                nombre = {"limite": "límite"}.get(tipo, tipo)
                self.sin_explicar.append((f"{p} actúa contra su {nombre} «{texto}» en la escena {f.escena}, "
                                          "y nada lo explica", f))
        ultimo = {}
        for a, b, valores, porque, f in sorted(self.h.vinculos, key=lambda v: cuando(v[-1])):
            saltos = []
            for clase, v in valores.items():
                previo = ultimo.get((a, b, clase))
                if previo is not None and abs(v - previo) >= SALTO:
                    saltos.append(f"{'el afecto' if clase == 'afecto' else 'la confianza'} pasa de {previo} a {v}")
                ultimo[a, b, clase] = v
            if saltos and not porque and f.escena:
                self.sin_explicar.append((f"Lo que {a} siente por {b} cambia de golpe en la escena {f.escena}: "
                                          f"{' y '.join(saltos)}, y nada lo explica", f))

    # Reglas del mundo. Un suceso se anota como (nombre, a quién le pasa o None).

    @staticmethod
    def _casan(k, otros):
        """El mismo suceso para la misma persona; sin persona vale para cualquiera."""
        return any(s == k[0] and (q == k[1] or q is None or k[1] is None) for s, q in otros)

    @staticmethod
    def _dadas(causas, quien, hechos):
        return all((c, quien) in hechos or (c, None) in hechos for c in causas)

    def _impedido(self, k, hechos):
        return next((r for r in self.h.reglas if r[1] == "impide" and r[2] == k[0]
                     and self._dadas(r[0], k[1], hechos)), None)

    def _consecuencias(self, activo, espera):
        """Encadena las reglas hacia delante: qué debería y qué podría pasar."""
        pred = {k: {"seguro": x[0], "regla": x[2], "linea": x[1].linea, "paso": 1} for k, x in espera.items()}
        cambio = True
        while cambio:
            cambio = False
            for i, (causas, efecto, s, _, _) in enumerate(self.h.reglas):
                if efecto == "impide":
                    continue
                todo = {**activo, **pred}
                for q in {q for x, q in todo if x in causas}:
                    k = (s, q)
                    usa = [y for c in causas for y in ((c, q), (c, None)) if y in pred]
                    if not usa or self._casan(k, activo) or not self._dadas(causas, q, todo) or self._impedido(k, activo):
                        continue
                    seguro = efecto == "causa" and all(
                        (c, q) in activo or (c, None) in activo or
                        any(y in pred and pred[y]["seguro"] for y in ((c, q), (c, None))) for c in causas)
                    if k not in pred or seguro and not pred[k]["seguro"]:
                        pred[k] = {"seguro": seguro, "regla": i, "linea": pred[usa[0]]["linea"],
                                   "paso": pred[usa[0]]["paso"] + 1}
                        cambio = True
        return [{"suceso": s, "quien": q, **x} for (s, q), x in pred.items()]

    def _seguir_reglas(self):
        h, activo, espera = self.h, {}, {}  # espera: (suceso, quién) -> (seguro, hecho, regla)
        self.momentos = []  # antes de cada escena, en orden cronológico, y al final
        def decir(k):
            return f"«{h.posibles[k[0]]}»" + (f" ({k[1]})" if k[1] else "")
        def foto():
            self.momentos.append({
                "activos": [{"suceso": s, "quien": q, "escena": f.escena} for (s, q), f in activo.items()],
                "predicciones": self._consecuencias(activo, espera)})
        for causas, efecto, s, _, f in h.reglas:
            if efecto == "impide" and any(x[1] == "causa" and x[2] == s and set(causas) <= set(x[0]) for x in h.reglas):
                self.sin_explicar.append((f"Dos reglas se contradicen: lo mismo causa e impide «{h.posibles[s]}»", f))
        por_escena = {}
        for x in h.sucesos:
            if x[0] in ("ocurre", "evita"):
                por_escena.setdefault(x[3].escena, []).append(x)
        for ident in self._orden:
            foto()
            pasa, evitado = {}, set()
            for verbo, a, porque, f in por_escena.get(ident, []):
                k = (a[0], a[1] if len(a) > 1 else None)
                if verbo == "ocurre":
                    pasa[k] = (porque, f)
                else:
                    evitado.add(k)
            for tabla in (activo, espera):
                for k in [k for k in tabla if self._casan(k, evitado)]:
                    del tabla[k]
            antes = dict(activo)
            activo.update({k: f for k, (_, f) in pasa.items()})
            for k, (porque, f) in pasa.items():
                if porque:
                    continue
                freno = self._impedido(k, {**antes, **{x: 1 for x in pasa if x != k}})
                origen = [r for r in h.reglas if r[1] != "impide" and r[2] == k[0]]
                if freno:
                    causas = " y ".join(f"«{h.posibles[c]}»" for c in freno[0])
                    self.sin_explicar.append((f"En la escena {ident} ocurre {decir(k)}, pero lo impide {causas}", f))
                elif origen and not any(self._dadas(r[0], q, activo) for r in origen
                                        for q in ({k[1]} if k[1] else {x[1] for x in activo})):
                    self.sin_explicar.append((f"En la escena {ident} ocurre {decir(k)}, "
                                              "pero no ha pasado nada de lo que lo provoca", f))
            for k in [k for k in espera if self._casan(k, pasa)]:
                del espera[k]
            for i, (causas, efecto, s, _, _) in enumerate(h.reglas):
                if efecto == "impide":
                    continue
                for q in {q for x, q in activo if x in causas}:
                    nuevas = [pasa[y][1] for c in causas for y in ((c, q), (c, None)) if y in pasa]
                    k = (s, q)
                    if nuevas and self._dadas(causas, q, activo) and not self._casan(k, pasa) \
                            and not self._casan(k, evitado) and not self._impedido(k, activo) \
                            and (efecto == "causa" or not (self._casan(k, activo) or espera.get(k, (0,))[0])):
                        espera[k] = (efecto == "causa", nuevas[0], i)
        foto()
        for k, (seguro, f, _) in espera.items():
            if seguro:
                self.abiertos.append((f"Por tus reglas, tras la escena {f.escena} debería pasar {decir(k)}, y no pasa", f))

    # -- estado en un punto de la historia

    def extremos(self, v):
        salida = []
        for sentido in ("minimize", "maximize"):
            o = z3.Optimize()
            o.set("timeout", 5000)
            o.add(self.solver.assertions())
            o.add(list(self.aceptadas))
            getattr(o, sentido)(v)
            if o.check() != z3.sat:
                return None
            salida.append(o.model().eval(v, model_completion=True).as_long())
        return salida

    def estado(self, ident):
        e = self.h.escenas[ident]
        t = self.inicio[ident]
        filas = []
        dias = self.extremos(t)
        # Las escenas "irreales" (sueños, mentiras) no sitúan a nadie.
        antes = [o for o in self.h.escenas.values() if o.lugar and not {"lugar", "vida"} & set(o.intencional)
                 and (o is e or self.seguro(self.inicio[o.id] < t))]
        muertes = {x[1][0]: x[3].escena for x in self.h.sucesos if x[0] == "muere"}
        for p in self.h.personajes:
            m = muertes.get(p)
            if m and m != ident and "vida" not in e.intencional and self.seguro(self.inicio[m] < t):
                filas.append((p, f"murió en la escena {m}", "—", []))
                continue
            if p in e.presentes and e.lugar:
                donde = f"{e.lugar[0]} (en escena)"
            else:
                suyas = [o for o in antes if p in o.presentes and o is not e]
                ult = [o for o in suyas if all(
                    o is x or self.seguro(self.inicio[x.id] <= self.inicio[o.id]) for x in suyas)]
                donde = f"visto por última vez en {ult[0].lugar[0]} (escena {ult[0].id})" \
                    if ult else "desconocido"
            sabe = [s for s in self.h.secretos
                    if self.seguro(self._sabe_desde(p, s) < t * ORDEN)]
            filas.append((p, self._edad(p, dias), donde, sabe))
        return filas

    def _edad(self, p, dias):
        nac = self.extremos(self.nace[p])
        if not nac or not dias or nac[1] - nac[0] > 366 * 5 or nac[0] < 1:
            return "edad desconocida"
        def edad(nacido, dia):
            b, d = date.fromordinal(nacido), date.fromordinal(dia // DIA)
            return d.year - b.year - ((d.month, d.day) < (b.month, b.day))
        lo, hi = edad(nac[1], dias[0]), edad(nac[0], dias[1])
        if hi - lo > 5:
            return "edad desconocida"
        if hi < 0:
            return "aún no ha nacido"
        return f"{lo} años" if lo == hi else f"entre {max(lo, 0)} y {hi} años"


# ------------------------------------------------------------- manuscrito

def citas_perdidas(h, carpeta):
    """Citas que no aparecen literalmente en el manuscrito."""
    if not h.manuscrito:
        return []
    ruta = carpeta / h.manuscrito[0]
    try:
        texto = ruta.read_text(encoding="utf-8")
        texto = re.sub(r"\[\[.*?\]\]", "", re.sub(r"(?m)^[ \t]*::.*$", "", texto))  # sin anotaciones
        limpio = " ".join(texto.split())
    except OSError:
        raise ErrorGhost(f"línea {h.manuscrito[1].linea}: no puedo leer {h.manuscrito[0]}") from None
    hechos = [x[-1] for x in h.pendientes + h.sabidos + h.relaciones + h.psique + h.giros
              + h.emociones + h.vinculos + h.sucesos + h.datos] + list(h.fichas.values())
    hechos += [x[2] for x in h.personajes.values() if x]
    for e in h.escenas.values():
        hechos += [e.hecho] + [x[-1] for x in (e.cuando, e.sin_anio, e.dia, e.lugar) if x]
        hechos += [x[-1] for x in e.tras + e.edades + e.saberes] + list(e.quienes.values())
    return [f for f in hechos if f.cita and " ".join(f.cita.split()) not in limpio]


# ---------------------------------------------------------------- consola

def mostrar_hecho(f, sitio=None):
    donde = f"escena {f.escena}, " if f.escena else ""
    print(f"    {donde}{sitio(f.linea) if sitio else f'línea {f.linea}'}: {f.texto}")
    if f.cita:
        print(f"        «{f.cita}»")


def revisar(h, nombre, carpeta, origen=None, md=None):
    origen = origen or {}
    n = Nucleo(h)
    sitio = lambda l: f"{md}:{origen[l][0]}" if l in origen else f"{nombre}:{l}"
    perdidas = citas_perdidas(h, carpeta)
    print(f"Ghostwriter · {h.titulo} · {len(h.escenas)} escenas\n")
    for c in n.conflictos:
        print(f"✗ {sitio(c.regla.hechos[-1].linea)} [{c.regla.tipo}] {c.regla.motivo}")
        for f in c.hechos:
            mostrar_hecho(f, sitio)
        print(f"    Opciones: {c.regla.pista or 'corrige uno de los hechos'}\n")
    for texto, f in n.sin_explicar:
        print(f"? {sitio(f.linea)} [sin explicar] {texto}")
        mostrar_hecho(f, sitio)
        print()
    for c, escena, motivo in n.intencionales:
        print(f"~ [intencional] {c.regla.motivo}\n    Motivo (escena {escena}): {motivo}\n")
    for texto, f in n.abiertos:
        print(f"… {sitio(f.linea)} [abierto] {texto}\n")
    for texto, f in h.pendientes:
        print(f"… {sitio(f.linea)} [pendiente] {texto}\n")
    for f in perdidas:
        print(f"! {sitio(f.linea)} [cita] no está en el manuscrito: «{f.cita}»\n")
    for r in n.sin_resolver:
        print(f"! {sitio(r.hechos[-1].linea)} [sin resolver] Z3 no pudo decidir: {r.motivo}\n")
    print(f"{len(n.conflictos)} contradicciones · {len(n.sin_explicar)} sin explicar · "
          f"{len(n.intencionales)} intencionales · {len(h.pendientes) + len(n.abiertos)} pendientes")
    if n.conflictos:
        return 1
    if n.sin_resolver:
        return 2
    print("La historia es coherente con los hechos registrados.")
    return 0


def mostrar_estado(h, escena):
    conocido(escena, h.escenas, "escena")
    n = Nucleo(h)
    print(f"Al empezar la escena {escena} · {h.escenas[escena].titulo}\n")
    for p, edad, donde, sabe in n.estado(escena):
        print(f"{p}\n    {edad}\n    {donde}")
        print("    sabe: " + ("; ".join(h.secretos[s] for s in sabe) or "nada que conste") + "\n")
    if n.conflictos:
        print(f"Aviso: hay {len(n.conflictos)} contradicciones sin resolver; "
              "los hechos que chocan se han dejado fuera.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ghostwriter", description="Comprueba la continuidad de una historia.")
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("revisar", help="busca contradicciones").add_argument("archivo")
    est = sub.add_parser("estado", help="muestra qué es cierto al empezar una escena")
    est.add_argument("archivo")
    est.add_argument("escena")
    a = ap.parse_args(argv)
    ruta = Path(a.archivo)
    try:
        texto = ruta.read_text(encoding="utf-8")
        origen, md = {}, None
        m = re.search(r'(?m)^\s*manuscrito\s+"([^"]+)"', texto)
        if m and (ruta.parent / m[1]).is_file():  # las anotaciones escritas dentro del texto cuentan igual
            import anotaciones
            md = m[1]
            texto, origen = anotaciones.combinar(texto, (ruta.parent / md).read_text(encoding="utf-8"))
        h = leer(texto)
        dudosos = sum(l.rstrip().endswith("#?") for l in texto.splitlines())
        if dudosos:
            print(f"Aviso: {dudosos} hechos propuestos por la IA siguen sin aprobar.\n")
        if a.orden == "revisar":
            return revisar(h, ruta.name, ruta.parent, origen, md)
        return mostrar_estado(h, a.escena)
    except (ErrorGhost, OSError) as e:
        print(f"{ruta.name}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

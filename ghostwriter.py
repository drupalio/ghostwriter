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
import itertools
import re
import sys
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path

import z3

DIA = 1440  # minutos
ORDEN = 1000  # hueco para ordenar lo que ocurre dentro de una misma escena
TIPOS = ("tiempo", "edad", "lugar", "conocimiento", "vida", "dato", "ley", "identidad")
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
# Qué nombre va en cada posición de un «debe», para avisar de una errata en el plan antes de escribir.
NOMBRES_DEBE = {"en": ["lugar"], "muere": ["personaje"], "presenta": ["personaje"], "edad": ["personaje"],
                "sufre": ["personaje"], "sana": ["personaje"], "abre": ["hilo"], "avanza": ["hilo"], "cierra": ["hilo"],
                "coge": ["personaje", "objeto"], "usa": ["personaje", "objeto"], "muestra": ["objeto"],
                "destruye": ["objeto"], "descubre": ["personaje", "secreto"], "menciona": ["personaje", "secreto"],
                "revela": ["personaje", "secreto"], "version": ["personaje", "secreto"],
                "mismo": ["personaje", "personaje"]}
# Lo que puede pasar dentro de una escena: lo que un «debe» del plan puede pedir.
EN_ESCENA = set(SUCESOS) | {"cuando", "dia", "dura", "tras", "durante", "en", "presentes", "edad", "descubre", "menciona", "revela",
                            "soliloquio", "aparte", "version", "mismo", "intencional", "psique", "vinculo", "emocion", "supera",
                            "contradice", "dato", "cambia"}
# Un trasfondo es lo que pasó fuera de las páginas: cuenta para el tiempo, los objetos y lo que sabe cada uno, pero el
# lector no lo vive. Por eso no lleva lo que toca al lector ni al plan.
FUERA_NO = {"debe", "abre", "avanza", "cierra", "lector", "presenta", "soliloquio", "aparte", "menciona", "mismo"}
# Tipos: lo que el escritor declara (tipo Color := negro | verde) y los que trae el núcleo.
DOMINIOS = {"Personaje": "personajes", "Lugar": "lugares", "Objeto": "objetos"}
BASICOS = {*DOMINIOS, "Número"}
DECLARA = {"historia", "manuscrito", "personaje", "lugar", "viaje", "secreto", "hilo", "suceso", "regla", "objeto",
           "sabe", "tipo", "propiedad", "estado", "ley", "escena", "capitulo", "sigue", "trasfondo", "pendiente",
           "relacion", "debe"}
RESERVADAS = set(SUCESOS) | EN_ESCENA | DECLARA
# Lo que una ley puede preguntar de una escena. Los sucesos pasan en ella; los estados valen en ella.
EVENTOS_LEY = {"muere": ["personaje"], "coge": ["personaje", "objeto"], "usa": ["personaje", "objeto"],
               "da": ["personaje", "objeto", "personaje"], "deja": ["personaje", "objeto"], "destruye": ["objeto"],
               "muestra": ["objeto"], "descubre": ["personaje", "secreto"], "revela": ["personaje", "secreto"],
               "sufre": ["personaje"], "sana": ["personaje"], "presenta": ["personaje"]}
ESTADOS_LEY = {"presente": ["personaje"], "en": ["personaje", "lugar"], "tiene": ["personaje", "objeto"],
               "sabe": ["personaje", "secreto"], "vivo": ["personaje"], "muerto": ["personaje"]}
COMPARA = {"=": lambda a, b: a == b, "≠": lambda a, b: a != b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
           "≤": lambda a, b: a <= b, "≥": lambda a, b: a >= b}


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
    durante: list = field(default_factory=list)  # (escena, hecho): empieza mientras pasa esa otra
    edades: list = field(default_factory=list)  # (personaje, años, hecho)
    saberes: list = field(default_factory=list)  # (verbo, quién, secreto, [a], hecho)
    versiones: list = field(default_factory=list)  # (quién, secreto, lo que cuenta, [a], hecho): no es la verdad
    intencional: dict = field(default_factory=dict)  # tipo -> motivo
    capitulo: str | None = None  # solo agrupa: las comprobaciones van por escena
    debe: list = field(default_factory=list)  # (piezas, hecho): lo que el plan pide que cuente la escena
    lineas: list = field(default_factory=list)  # (verbo, piezas, hecho): todo lo que se afirma en ella
    fuera: bool = False  # un trasfondo: pasó, pero no está en el libro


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
    trasfondos: dict = field(default_factory=dict)  # nombre -> Escena fuera de las páginas
    tipos: dict = field(default_factory=dict)  # Nombre -> [valores]
    propiedades: dict = field(default_factory=dict)  # nombre -> (dominio, tipo, cambia sola, hecho)
    valores: list = field(default_factory=list)  # (propiedad, de quién, valor, porque, es un cambio, hecho)
    leyes: list = field(default_factory=list)  # Ley
    identidades: list = field(default_factory=list)  # (a, b, hecho): eran la misma persona, y se descubre ahí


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


def _mes(anio, mes, mas):
    t = anio * 12 + mes - 1 + mas
    return t // 12, t % 12 + 1


def leer_periodo(a):
    """Una fecha que puede ser aproximada o abierta -> (primer día, último día):
    «2001-07», «hacia 1990» (1988–1992; «hacia 1990-05» es de abril a junio; «hacia 1990-05-12», tres días antes o
    después), «antes de 1990», «después de 1990», «entre 1988 y 1990»."""
    w = [llano(x) for x in a]
    try:
        if len(a) == 1:
            return leer_fecha(a[0])
        if len(a) == 2 and w[0] == "hacia":
            d1, d2 = leer_fecha(a[1])
            partes = a[1].count("-")
            if partes == 0:
                return date(max(1, d1.year - 2), 1, 1), date(min(9999, d2.year + 2), 12, 31)
            if partes == 1:
                y1, m1 = _mes(d1.year, d1.month, -1)
                y2, m2 = _mes(d2.year, d2.month, 1)
                return date(y1, m1, 1), date(y2, m2, calendar.monthrange(y2, m2)[1])
            return d1 - timedelta(3), d2 + timedelta(3)
        if len(a) == 3 and w[:2] == ["antes", "de"]:
            return date.min, leer_fecha(a[2])[0] - timedelta(1)
        if len(a) == 3 and w[:2] == ["despues", "de"]:
            return leer_fecha(a[2])[1] + timedelta(1), date.max
        if len(a) == 4 and w[0] == "entre" and w[2] == "y":
            d1, d2 = leer_fecha(a[1])[0], leer_fecha(a[3])[1]
            if d1 > d2:
                raise ErrorGhost(f"«entre {a[1]} y {a[3]}»: la primera fecha tiene que ir antes")
            return d1, d2
    except (OverflowError, ValueError):
        raise ErrorGhost(f"esa fecha se sale del calendario: {' '.join(a)}") from None
    raise ErrorGhost(f"fecha no válida: {' '.join(a)} (usa AAAA, AAAA-MM o AAAA-MM-DD, «hacia AAAA», "
                     "«antes de AAAA», «después de AAAA» o «entre AAAA y AAAA»)")


def tomar_periodo(a):
    """Separa una fecha (aproximada o no) del principio de unas palabras: (palabras de la fecha, resto)."""
    largo = {"hacia": 2, "antes": 3, "despues": 3, "entre": 4}.get(llano(a[0]) if a else "", 1)
    return a[:largo], a[largo:]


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


def con_y(xs):
    """«Clara, Tomás e Inés»: con «e» delante de i- o hi- (pero «y hielo»)."""
    xs = list(xs)
    if len(xs) < 2:
        return "".join(xs)
    return f"{', '.join(xs[:-1])} {'e' if re.match(r'h?i(?!e)', llano(xs[-1])) else 'y'} {xs[-1]}"


def conocido(nombre, tabla, clase):
    if nombre not in tabla:
        parecido = difflib.get_close_matches(nombre, tabla, 1)
        ayuda = f"; ¿querías decir {parecido[0]}?" if parecido else ""
        raise ErrorGhost(f"{clase} sin declarar: {nombre}{ayuda}")
    return nombre


def exigir(condicion, forma):
    if not condicion:
        raise ErrorGhost(f"se esperaba: {forma}")


def negar(condicion, motivo):
    """Como exigir, pero el motivo ya es una frase entera."""
    if not condicion:
        raise ErrorGhost(motivo)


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
            if ("|", False) in piezas and piezas[0] != ("tipo", False):  # en «tipo», | separa los valores
                corte = piezas.index(("|", False))
                exigir(len(piezas) == corte + 2 and piezas[-1][1], '… | "cita del manuscrito"')
                cita, piezas = piezas[-1][0], piezas[:corte]
                exigir(piezas, "un hecho antes de la cita")
            verbo, a = piezas[0][0], [p[0] for p in piezas[1:]]
            visible = " ".join(f'"{t}"' if q else t for t, q in piezas)
            hecho = Hecho(n, visible, cita, actual.id if actual else None)
            if capitulo and verbo != "escena":
                raise ErrorGhost("después de «capitulo» va una escena")
            if verbo == "debe":  # el plan: lo que la escena tiene que contar; no es cierto hasta que el texto lo diga
                exigir(actual is not None, "«debe» va dentro de una escena")
                exigir(a and (a[0] in EN_ESCENA or a[0] in h.propiedades) and a[0] != "debe",
                       "debe HECHO, con un hecho de escena: debe muere Andrés")
                tablas = {"personaje": h.personajes, "lugar": h.lugares, "hilo": h.hilos, "secreto": h.secretos,
                          "objeto": h.objetos}
                clases = ["personaje"] * (len(a) - 1) if a[0] == "presentes" else NOMBRES_DEBE.get(a[0], [])
                for i, clase in enumerate(clases, 1):
                    if i < len(a):
                        conocido(a[i], tablas[clase], clase)
                actual.debe.append((tuple(a), hecho))
                continue
            if actual is not None and actual.fuera and verbo in FUERA_NO:
                raise ErrorGhost(f"«{verbo}» no va en un trasfondo: lo que vive el lector va en las escenas")
            if actual is not None and verbo not in ("escena", "sigue", "capitulo", "trasfondo"):
                actual.lineas.append((verbo, tuple(a), hecho))
            if verbo == "capitulo":
                exigir(len(a) == 1 and piezas[1][1], 'capitulo "título"')
                capitulo, hecho.escena = a[0], None
                h.capitulos.append((a[0], hecho))
            elif verbo == "sigue":  # vuelve a una escena ya declarada: así se añaden las anotaciones del texto
                exigir(len(a) == 1, "sigue ESCENA")
                conocido(a[0], h.escenas, "escena")
                actual = h.escenas[a[0]]
            elif verbo == "ley":
                exigir(actual is None, "las leyes van en la teoría, fuera de las escenas")
                leer_ley(h, linea, hecho)
            elif verbo == "trasfondo":
                exigir(len(a) == 2 and piezas[2][1], 'trasfondo NOMBRE "qué pasó"')
                exigir(not a[0].isdecimal(), "un trasfondo se nombra con letras (trasfondo venta …): los números son "
                                             "de las escenas")
                nuevo(a[0], {**h.escenas, **h.trasfondos}, "escena o trasfondo")
                hecho.escena = a[0]
                actual = h.trasfondos[a[0]] = Escena(a[0], a[1], hecho, fuera=True)
            elif verbo == "escena":
                exigir(len(a) == 2, 'escena ID "título"')
                nuevo(a[0], {**h.escenas, **h.trasfondos}, "escena")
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
            elif verbo == "cambia" and a and a[0] in h.propiedades:
                leer_propiedad(h, actual, a[0], a[1:], hecho, cambio=True)
            elif verbo in h.propiedades:
                leer_propiedad(h, actual, verbo, a, hecho)
            elif verbo in ("dato", "cambia"):
                leer_dato(h, actual, verbo, a, hecho)
            elif verbo in SUCESOS:
                leer_suceso(h, actual, verbo, a, hecho)
            elif actual is None:
                negar(verbo not in ("version", "mismo"), f"«{verbo}» va dentro de la escena en la que "
                      + ("se cuenta" if verbo == "version" else "se descubre"))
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
    for e in [*h.escenas.values(), *h.trasfondos.values()]:
        for otra, hecho in [(x[0], x[-1]) for x in e.tras + e.durante]:
            try:
                exigir(otra != e.id, "una escena no puede ir respecto a sí misma")
                conocido(otra, {**h.escenas, **h.trasfondos}, "escena")
            except ErrorGhost as err:
                raise ErrorGhost(f"línea {hecho.linea}: {err}") from None
    for t in h.trasfondos.values():
        if not (t.cuando or t.sin_anio or t.tras or t.durante):
            raise ErrorGhost(f"línea {t.hecho.linea}: el trasfondo «{t.id}» necesita «cuando» o «tras»: pasó en un "
                             "momento")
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


def valor_de(h, tipo, valor):
    """Comprueba que el valor es de su tipo y lo deja escrito siempre igual."""
    if tipo == "Número":
        exigir(re.fullmatch(r"-?\d+([.,]\d+)?", valor), f"un número, no «{valor}»")
        n = float(valor.replace(",", "."))
        return str(int(n)) if n == int(n) else str(n)
    if tipo in DOMINIOS:
        return conocido(valor, getattr(h, DOMINIOS[tipo]), tipo.lower())
    if valor not in h.tipos[tipo]:
        parecido = difflib.get_close_matches(valor, h.tipos[tipo], 1)
        raise ErrorGhost(f"«{valor}» no es {tipo}: {' | '.join(h.tipos[tipo])}"
                         + (f"; ¿querías decir {parecido[0]}?" if parecido else ""))
    return valor


def leer_propiedad(h, escena, prop, a, hecho, cambio=False):
    """ojos Elena castaño · cambia ojos Elena verde porque "lentillas". Una «propiedad» no cambia sola: dos valores
    distintos piden un «cambia» entre medias. Un «estado» cambia cuando la historia lo diga."""
    dominio, tipo, cambia_sola, _ = h.propiedades[prop]
    porque = None
    if len(a) > 2 and a[-2] == "porque":
        porque, a = a[-1], a[:-2]
    a = [x for x in a if x != "="]
    forma = f"{'cambia ' if cambio else ''}{prop} {dominio.upper()} {tipo.upper()}" + (' [porque "motivo"]' if cambio else "")
    exigir(len(a) == 2 and (cambio or not porque), forma)
    exigir(not cambio or escena, "«cambia» dentro de una escena")
    sujeto = conocido(a[0], getattr(h, DOMINIOS[dominio]), dominio.lower())
    valor = valor_de(h, tipo, a[1])
    h.valores.append((prop, sujeto, valor, porque, cambio, hecho))
    if not cambia_sola:  # lo comprueba lo mismo que los «dato»
        h.datos.append(("cambia" if cambio else "dato", sujeto, prop, valor, hecho))


@dataclass
class Ley:
    """ley NOMBRE : ∀ x y, CONDICIÓN → CONCLUSIÓN [antes de DURACIÓN | durante DURACIÓN] ["explicación"]"""
    nombre: str
    variables: dict  # variable -> clase (personaje, objeto, lugar, secreto)
    condicion: list  # [(negada, átomo)]; átomo = (predicado, [argumentos], operador, valor)
    conclusion: tuple  # (negada, átomo)
    modo: str | None  # None, "antes" o "durante"
    plazo: int | None
    explicacion: str | None
    hecho: Hecho


FICHAS_LEY = {"personaje": "personajes", "objeto": "objetos", "lugar": "lugares", "secreto": "secretos"}


def trocear_ley(linea):
    piezas = []
    for m in re.finditer(r'"([^"]*)"|#.*|∀|¬|∧|→|->|=>|>=|<=|!=|≥|≤|≠|[=<>:,]|[^\s"#,:=<>¬∧→≥≤≠!]+', linea):
        if m[0].startswith("#"):
            break
        t = {"->": "→", "=>": "→", ">=": "≥", "<=": "≤", "!=": "≠"}.get(m[0], m[0])
        piezas.append((m[1], True) if m[1] is not None else (t, False))
    return piezas


def leer_ley(h, linea, hecho):
    forma = 'ley NOMBRE : ∀ x y, CONDICIÓN → CONCLUSIÓN [antes de 1d | durante 1d] ["explicación"]'
    p = trocear_ley(linea)[1:]
    explicacion = p.pop()[0] if p and p[-1][1] else None
    t = [x for x, _ in p]
    exigir(t and not p[0][1], forma)
    nombre = t.pop(0)
    exigir(not any(l.nombre == nombre for l in h.leyes), f"ley repetida: {nombre}")
    if t[:1] == [":"]:
        t.pop(0)
    variables = {}
    if t[:1] == ["∀"] or t[:2] == ["para", "todo"]:
        t = t[1:] if t[0] == "∀" else t[2:]
        while t and t[0] != ",":
            v = t.pop(0)
            exigir(re.fullmatch(r"[a-zñ]\w{0,2}", v), "variables cortas y en minúscula (∀ p o, …), y una coma tras ellas")
            variables[v] = None
        exigir(t and variables, forma)
        t.pop(0)
    exigir("→" in t or "entonces" in t, forma)
    i = t.index("→") if "→" in t else t.index("entonces")
    cabeza, cola = t[:i], t[i + 1:]
    modo = plazo = None
    for clave in ("antes", "durante"):
        if clave in cola:
            j = cola.index(clave)
            resto = cola[j + 1:]
            if resto[:1] == ["de"]:
                resto = resto[1:]
            exigir(len(resto) == 1, f"{clave} [de] DURACIÓN, al final")
            modo, plazo, cola = clave, leer_duracion(resto[0]), cola[:j]
    literales, actual = [], []
    for x in cabeza + [None]:
        if x in ("∧", "y", ",", None):
            exigir(actual, forma)
            literales.append(actual)
            actual = []
        else:
            actual.append(x)
    condicion = [leer_literal(h, l, variables) for l in literales]
    conclusion = leer_literal(h, cola, variables)
    negar(modo != "antes" or not conclusion[0], "«antes de» pide que algo pase: no va con ¬")
    negar(modo != "durante" or conclusion[0], "«durante» prohíbe algo un tiempo: va con ¬")
    sin_uso = [v for v, clase in variables.items() if clase is None]
    negar(not sin_uso, f"la variable {', '.join(sin_uso)} no se usa")
    h.leyes.append(Ley(nombre, variables, condicion, conclusion, modo, plazo, explicacion, hecho))


def leer_literal(h, t, variables):
    """[¬] predicado argumentos [operador valor]"""
    negada = bool(t) and t[0] in ("¬", "no")
    t = t[1:] if negada else t
    exigir(t, "un hecho tras «¬»")
    pred, args = t[0], t[1:]
    op = valor = None
    ops = [k for k, x in enumerate(args) if x in COMPARA]
    if ops:
        k = ops[0]
        exigir(k == len(args) - 2, f"{pred} ARGUMENTO {args[k]} VALOR")
        op, valor, args = args[k], args[k + 1], args[:k]
    def poner(arg, clase):
        if arg in variables:
            negar(variables[arg] in (None, clase), f"«{arg}» no puede ser {variables[arg]} y {clase} a la vez")
            variables[arg] = clase
        else:
            conocido(arg, getattr(h, FICHAS_LEY[clase]), clase)
    if pred in h.propiedades or pred == "edad":
        dominio, tipo = (h.propiedades[pred][:2]) if pred != "edad" else ("Personaje", "Número")
        if op is None and len(args) == 2:  # «ojos p verde» es «ojos p = verde»
            op, valor, args = "=", args[1], args[:1]
        exigir(len(args) == 1 and op, f"{pred} {dominio.upper()} [= | < | > | ≤ | ≥ | ≠] VALOR")
        poner(args[0], dominio.lower())
        if tipo in DOMINIOS and valor in variables:
            poner(valor, tipo.lower())
        else:
            valor = valor_de(h, tipo, valor)
            if tipo == "Número":
                valor = float(valor)
            else:
                negar(op in ("=", "≠"), f"{tipo} solo se compara con = o ≠")
        return negada, (pred, args, op, valor)
    negar(op is None, f"«{pred}» no se compara")
    if pred in EVENTOS_LEY or pred in ESTADOS_LEY:
        clases = {**EVENTOS_LEY, **ESTADOS_LEY}[pred]
        exigir(len(args) == len(clases), f"{pred} {' '.join(c.upper() for c in clases)}")
    elif pred in h.posibles:
        clases = ["personaje"] * len(args)
        exigir(len(args) <= 1, f"{pred} [PERSONAJE]")
    else:
        conocido(pred, {**dict.fromkeys(EVENTOS_LEY), **dict.fromkeys(ESTADOS_LEY), **h.posibles,
                        **h.propiedades}, "suceso, estado o propiedad")
    for arg, clase in zip(args, clases):
        poner(arg, clase)
    return negada, (pred, args, None, None)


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
        forma = "personaje NOMBRE [nace FECHA] [PROPIEDAD VALOR…]"
        exigir(a, forma)
        resto, nace = a[1:], None
        if resto[:1] == ["nace"]:
            exigir(len(resto) >= 2, forma)
            nace, resto = tomar_periodo(resto[1:])
        exigir(len(resto) % 2 == 0 and all(x in h.propiedades for x in resto[::2]), forma + " (propiedades declaradas)")
        nuevo(a[0], h.personajes, "personaje")
        h.personajes[a[0]] = (*leer_periodo(nace), hecho) if nace else None
        for prop, valor in zip(resto[::2], resto[1::2]):
            leer_propiedad(h, None, prop, [a[0], valor], hecho)
    elif verbo == "tipo":
        nombre = a[0].rstrip(":") if a else ""
        valores = [x for x in a[1:] if x not in (":=", ":", "|", "=")]
        forma = "tipo Nombre := valor | valor | …"
        exigir(nombre[:1].isupper() and valores, forma + " (con mayúscula, como Color)")
        nuevo(nombre, {**h.tipos, **dict.fromkeys(BASICOS)}, "tipo")
        exigir(len(set(valores)) == len(valores), "valores distintos")
        h.tipos[nombre] = valores
    elif verbo in ("propiedad", "estado"):
        partes = [x.rstrip(":") for x in a if x not in (":", "→", "->")]
        forma = f"{verbo} nombre : Personaje|Lugar|Objeto → Tipo"
        exigir(len(partes) == 3 and partes[1] in DOMINIOS, forma)
        nombre, dominio, tipo = partes
        exigir(nombre not in RESERVADAS, f"«{nombre}» ya es una palabra del lenguaje: elige otro nombre")
        nuevo(nombre, h.propiedades, "propiedad")
        if tipo not in BASICOS:
            conocido(tipo, h.tipos, "tipo")
        h.propiedades[nombre] = (dominio, tipo, verbo == "estado", hecho)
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
        exigir(len(a) == 2 or len(a) >= 4 and a[2] == "desde", "sabe PERSONAJE SECRETO [desde FECHA]")
        p, s = conocido(a[0], h.personajes, "personaje"), conocido(a[1], h.secretos, "secreto")
        if len(a) == 2:  # desde siempre
            h.sabidos.append((p, s, hecho))
            return
        # Desde una fecha: es un trasfondo de una línea, en el que se entera.
        d1, d2 = leer_periodo(a[3:])
        ident = f"sabe-{p}-{s}"
        nuevo(ident, h.trasfondos, "«sabe … desde»")
        hecho.escena = ident
        t = h.trasfondos[ident] = Escena(ident, f"{p} se entera", hecho, fuera=True)
        t.cuando = (d1.toordinal() * DIA, (d2.toordinal() + 1) * DIA - 1, hecho)
        t.saberes.append(("descubre", p, s, [], hecho))
    else:
        raise ErrorGhost(f"no entiendo «{verbo}» fuera de una escena")


def leer_en_escena(h, e, verbo, a, hecho):
    if verbo == "cuando" and a and llano(a[0]) in ("hacia", "antes", "despues", "entre"):
        exigir(e.cuando is None and e.sin_anio is None, "un solo «cuando FECHA [HH:MM]» por escena")
        d1, d2 = leer_periodo(a)
        e.cuando = (d1.toordinal() * DIA, (d2.toordinal() + 1) * DIA - 1, hecho)
    elif verbo == "cuando":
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
    elif verbo == "durante":
        exigir(len(a) == 1, "durante ESCENA")
        e.durante.append((a[0], hecho))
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
        # Habla solo (soliloquio) o lo dice delante de otros sin que lo oigan (aparte): lo que revela
        # lo sabe el lector, pero ningún otro personaje.
        exigir(len(a) in (1, 2), f"{verbo} PERSONAJE [SECRETO]")
        p = conocido(a[0], h.personajes, "personaje")
        s = conocido(a[1], h.secretos, "secreto") if len(a) == 2 else None
        e.a_solas.append((verbo, p, s, hecho))
        if s:
            e.saberes.append((verbo, p, s, [], hecho))
    elif verbo == "version":
        # Lo que alguien cuenta de un secreto y no es la verdad: miente, se equivoca o es un narrador poco fiable.
        exigir(len(a) == 3 or len(a) > 4 and a[3] == "a",
               'version PERSONAJE SECRETO "lo que cuenta" [a PERSONAJE…]; sin «a», se lo cuenta solo al lector')
        p, s = conocido(a[0], h.personajes, "personaje"), conocido(a[1], h.secretos, "secreto")
        oyentes = [conocido(o, h.personajes, "personaje") for o in a[4:]]
        negar(p not in oyentes, f"{p} no puede contarse una versión a sí mismo")
        negar(oyentes or not e.fuera, "en un trasfondo el lector no está: di a quién se lo cuenta")
        negar(llano(a[2]) != llano(h.secretos[s]), "esa versión es la verdad del secreto: usa «revela»")
        e.versiones.append((p, s, a[2], oyentes, hecho))
    elif verbo == "mismo":
        exigir(len(a) == 2, "mismo PERSONAJE PERSONAJE, en la escena en la que se descubre")
        for p in a:
            conocido(p, h.personajes, "personaje")
        negar(a[0] != a[1], "dos nombres distintos de la misma persona")
        h.identidades.append((a[0], a[1], hecho))
    elif verbo == "intencional":
        exigir(len(a) == 2 and a[0] in TIPOS, f'intencional {"|".join(TIPOS)} "motivo"')
        e.intencional[a[0]] = a[1]
    elif verbo in DECLARA:
        raise ErrorGhost(f"«{verbo}» es una ficha y va antes de las escenas y los trasfondos, no dentro de "
                         f"{'un trasfondo' if e.fuera else 'una escena'}")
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


def decir_version(v, p=None):
    """Lo que alguien cree, dicho en corto: ««la robaron» (se lo contó Tomás en la escena 3)». `p`: quien lo cree."""
    de = "es lo que cuenta" if v["quien"] == p else f"se lo contó {v['quien']}"
    return f"«{v['texto']}» ({de}, escena {v['escena']})"


def hace_anios(d, n):
    if d.year - n < 1:
        return date.min
    try:
        return d.replace(year=d.year - n)
    except ValueError:  # 29 de febrero
        return d.replace(year=d.year - n, day=28)


def cumplido(debe, lineas):
    """Si lo que afirma la escena cubre lo que pide el plan. Basta con empezar igual: «coge Clara llave» queda
    cubierto por «coge Clara llave porque "…"». Los presentes se suman: «presentes Clara» lo cubre cualquier línea
    que la ponga en escena."""
    if debe[0] == "mismo":  # da igual a quién se nombre primero
        return any(v == "mismo" and set(a) == set(debe[1:]) for v, a, _ in lineas)
    if debe[0] == "presentes":
        hay = {p for v, a, _ in lineas if v == "presentes" for p in a}
        return set(debe[1:]) <= hay
    return any(((v,) + a)[:len(debe)] == debe for v, a, _ in lineas)


class Nucleo:
    """Añade las reglas una a una, en orden de lectura. La que no cabe con las
    anteriores es una contradicción: se informa y se deja fuera."""

    def __init__(self, historia):
        # El núcleo razona con todo lo que pasó, también fuera de las páginas; «libro» es lo que se lee.
        self.libro = historia
        self.h = historia = replace(historia, escenas={**historia.trasfondos, **historia.escenas})
        self.solver = z3.Solver()
        self.solver.set("timeout", 5000)
        self.aceptadas = {}  # marca -> regla
        self.modelo = None  # última cronología válida encontrada
        self.conflictos, self.intencionales = [], []
        self.sin_explicar, self.sin_resolver = [], []
        self.inicio = {e: z3.Int(f"inicio_{e}") for e in historia.escenas}
        self.nace = {p: z3.Int(f"nace_{p}") for p in historia.personajes}
        self.uno, self.pruebas = self._identidades()
        self.distancia = self._distancias()
        self.anios = self._anios()
        for v in self.inicio.values():
            self.solver.add(v >= DIA, v < (date.max.toordinal() + 1) * DIA)
        for v in self.nace.values():
            self.solver.add(v >= -200 * 366, v <= date.max.toordinal())
        for regla in self._reglas():
            self._probar(regla)
        self.conflictos.sort(key=lambda c: c.regla.hechos[-1].linea)
        self.orden()
        self._seguir_versiones()
        self._buscar_huecos()
        self._buscar_giros()
        self.abiertos = []  # (texto, hecho): lo que el libro aún debe al lector
        self.por_escribir = [(e.id, " ".join(d), f) for e in historia.escenas.values()
                             for d, f in e.debe if not cumplido(d, e.lineas)]  # el plan que el texto aún no cuenta
        self.lector = {}  # escena -> qué sabe y qué cree quien lee, y qué hilos siguen abiertos, al empezarla
        self._seguir_lector()
        self._seguir_estado()
        self._seguir_reglas()
        self._seguir_leyes()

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

    def _identidades(self):
        """Dos nombres que al final son la misma persona. Todo lo que hace una lo ha hecho la otra desde el principio,
        aunque el lector no lo sepa hasta la escena que lo cuenta. Devuelve (nombre -> el primero declarado de los
        suyos, ese primero -> los hechos que lo dicen)."""
        uno = {p: p for p in self.h.personajes}
        for a, b, _ in self.h.identidades:
            x, y = uno[a], uno[b]
            primero = next(p for p in self.h.personajes if p in (x, y))
            uno = {p: primero if r in (x, y) else r for p, r in uno.items()}
        pruebas = {}
        for a, _, f in self.h.identidades:
            pruebas.setdefault(uno[a], []).append(f)
        return uno, pruebas

    def es(self, p, q):
        """¿Son la misma persona?"""
        return p == q or p in self.uno and self.uno[p] == self.uno.get(q)

    def nombres(self, p):
        """Todos los nombres de una persona, el suyo primero."""
        return [p] + [q for q in self.uno if q != p and self.es(p, q)]

    def personas(self, presentes=()):
        """Un nombre por persona: el que lleva en la escena, si está, o el primero que se declaró."""
        return [p for p in self.uno if p == next((q for q in self.nombres(p) if q in presentes), self.uno[p])]

    def _prueba(self, p, q):
        """Los hechos que dicen que p y q son la misma persona (ninguno si son el mismo nombre)."""
        return [] if p == q else self.pruebas[self.uno[p]]

    def _reglas_identidad(self):
        pista = "quita una de las dos · corrige quién es quién · intencional identidad"
        for a, b, hecho in self.h.identidades:
            yield Regla("identidad", self.nace[a] == self.nace[b], [hecho],
                        f"{con_y([a, b])} no pueden ser la misma persona: no nacieron a la vez", (hecho.escena,),
                        "corrige las fechas de nacimiento o quién es quién · intencional identidad")
            yield Regla("identidad", z3.And([self._sabe_desde(a, s) == self._sabe_desde(b, s)
                                             for s in self.h.secretos] or [z3.BoolVal(True)]), [hecho],
                        f"{con_y([a, b])} no pueden ser la misma persona: no saben lo mismo", (hecho.escena,), pista)
        for e in self.h.escenas.values():
            juntos = list(dict.fromkeys(e.presentes))
            for i, p in enumerate(juntos):
                for q in juntos[:i]:
                    # En la escena que lo descubre se admiten los dos nombres: entra uno y sale el otro.
                    if self.es(p, q) and e.id not in {f.escena for f in self._prueba(p, q)}:
                        yield Regla("identidad", z3.BoolVal(False), [*self._prueba(p, q), e.quienes[q], e.quienes[p]],
                                    f"{con_y([q, p])} están a la vez en la escena {e.id}, y son la misma persona",
                                    (e.id,), pista)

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
        yield from self._reglas_identidad()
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
            por.setdefault((self.uno.get(x[1], x[1]), llano(x[2])), []).append(x)
        for lista in por.values():
            cambios = [(cuando(f), llano(v), f) for verbo, _, _, v, f in lista if verbo == "cambia"]
            for i, (verbo, quien, cual, v, f) in enumerate(lista):
                t, valor = cuando(f), llano(v)
                for otro, antes, _, w, g in lista[:i]:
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
                    yield Regla("dato", z3.Or(partes), [*self._prueba(quien, antes), g, f],
                                f"{cual[:1].upper() + cual[1:]} de {antes}: «{w}» {sitio(g)}, pero «{v}» {sitio(f)}"
                                + ("" if quien == antes else f" como {quien}, y son la misma persona"),
                                tuple(x.escena for x in (f, g) if x.escena),
                                "corrige uno de los dos · cuenta el cambio · intencional dato")

    def _reglas_vida(self):
        """Nadie está en una escena posterior a su muerte. Los saltos atrás no molestan."""
        muertes = {}
        for verbo, a, _, hecho in self.h.sucesos:
            if verbo == "muere":
                muertes.setdefault(self.uno[a[0]], []).append((a[0], hecho))
        for persona, hechos in muertes.items():
            m, (p, primero) = z3.Int(f"muere|{persona}"), hechos[0]
            primera = primero.escena
            for q, f in hechos:
                t = self.inicio[f.escena]
                otra = f.escena != primera
                yield Regla("vida", z3.And(m == t, t != self.inicio[primera]) if otra else m == t,
                            [*self._prueba(p, q), f],
                            f"{q} muere en la escena {f.escena}, pero ya muere en la {primera}"
                            + ("" if p == q else f" como {p}"), (f.escena,),
                            "quita una de las dos muertes · intencional vida")
            donde = {f.escena for _, f in hechos}
            for e in self.h.escenas.values():
                q = next((q for q in e.presentes if self.es(p, q)), None)
                if q and e.id not in donde:
                    yield Regla("vida", self.inicio[e.id] <= m, [*self._prueba(p, q), e.quienes[q]],
                                f"{q} está en la escena {e.id}, pero "
                                + (f"ya ha muerto en la {primera}" if p == q else
                                   f"es {p}, y ya ha muerto en la {primera}"),
                                (e.id,), "mueve la escena · quita al personaje · intencional vida" if p == q else
                                "si fingió su muerte, quita «muere» y cuéntala con «version» · intencional vida")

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
                for otra, hecho in e.durante:  # empieza entre el principio y el final de la otra
                    if hecho.linea not in lineas:
                        continue
                    a, b, dura = v[otra], v[e.id], self.h.escenas[otra].dura
                    b[0], b[1] = max(b[0], a[0]), min(b[1], a[1] + dura)
                    a[0], a[1] = max(a[0], b[0] - dura), min(a[1], b[1])
            if str(v) == antes:
                break
        return v

    def _anios(self):
        """En qué años buscar las fechas sin año. Si la historia no dice ninguno, basta un siglo
        cualquiera: en cien años salen todas las combinaciones de día y día de la semana."""
        dichos = [date.fromordinal(e.cuando[i] // DIA).year for e in self.h.escenas.values() if e.cuando for i in (0, 1)]
        dichos += [f.year for x in self.h.personajes.values() if x for f in x[:2]]
        dichos = [y for y in dichos if 1 < y < 9999]  # «antes de» y «después de» no dicen un año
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
        for otra, hecho in e.durante:
            ini = self.inicio[otra]
            yield Regla("tiempo", z3.And(t >= ini, t <= ini + self.h.escenas[otra].dura), [hecho],
                        f"La escena {e.id} no puede pasar durante la {otra}", (e.id,), pista)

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
        dobles = [(p, q) for p in dict.fromkeys(a.presentes) for q in dict.fromkeys(b.presentes)
                  if p != q and self.es(p, q)] if self.pruebas else []
        if not (comunes or dobles) or not a.lugar or not b.lugar:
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
        separadas = z3.Or(tb >= ta + a.dura + viaje, ta >= tb + b.dura + viaje)
        pista = "cambia la hora · cambia quién está presente · intencional lugar"
        if comunes:
            yield Regla("lugar", separadas, [a.lugar[1], b.lugar[1]],
                        f"{' y '.join(comunes)} {verbo} estar en {la} (escena {a.id}) y en {lb} "
                        f"(escena {b.id}){detalle}", (b.id, a.id), pista)
        else:
            p, q = dobles[0]
            yield Regla("lugar", separadas, [*self._prueba(p, q), a.lugar[1], b.lugar[1]],
                        f"{p} está en {la} (escena {a.id}) y {q} en {lb} (escena {b.id}), y son la misma "
                        f"persona{detalle}", (b.id, a.id), pista)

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

    def _fuentes(self):
        """Por cada (persona, secreto), los momentos en que alguien se lo cuenta o lo descubre; None si lo sabe desde
        siempre. Lo que no está aquí, no consta que lo sepa."""
        if getattr(self, "_fuentes_saber", None) is None:
            fuentes = {(self.uno[p], s): None for p, s, _ in self.h.sabidos}
            for e in self.h.escenas.values():
                for i, (verbo, p, s, oyentes, _) in enumerate(e.saberes, 1):
                    for quien in oyentes + ([p] if verbo == "descubre" else []):
                        if fuentes.get((self.uno[quien], s), []) is not None:
                            fuentes.setdefault((self.uno[quien], s), []).append(self._momento(e, i))
            self._fuentes_saber = fuentes
        return self._fuentes_saber

    def _buscar_huecos(self):
        """No es contradicción, pero nadie ha contado cómo lo supo."""
        fuentes = self._fuentes()
        ya = {c.regla.hechos[0].linea for c in self.conflictos}
        ya |= {f.linea for c in self.conflictos for f in c.hechos}
        for e in self.h.escenas.values():
            for i, (verbo, p, s, _, hecho) in enumerate(e.saberes, 1):
                if verbo == "descubre" or hecho.linea in ya or "conocimiento" in e.intencional:
                    continue
                f = fuentes.get((self.uno[p], s), [])
                if f is not None and not self.posible(
                        z3.Or([x < self._momento(e, i) for x in f])):
                    solos = [(p not in x.presentes, x.id, v, otro) for x in self.h.escenas.values()
                             for v, otro, t, _ in x.a_solas if t == s and otro != p]
                    solo = min(solos, key=lambda x: x[0], default=None)
                    solo = solo and solo[1:]
                    nadie = (f"; {solo[2]} solo lo dijo {'para sí' if solo[1] == 'soliloquio' else 'en un aparte'}"
                             f" en la escena {solo[0]}, y nadie lo oyó") if solo else ""
                    oida = self.situacion.get(e.id, {}).get(p, {}).get("cree", {}).get(s)
                    if oida and not nadie:
                        nadie = (f"; solo consta lo que {'cuenta' if oida['quien'] == p else 'le contó ' + oida['quien']}"
                                 f" en la escena {oida['escena']}: «{oida['texto']}»")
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

    def _seguir_versiones(self):
        """Lo que cree cada uno: la última versión que oyó, mientras no sepa la verdad. Quien cuenta una versión y sabe
        la verdad miente; quien no la sabe lo cree así. Lo mismo con el lector, en el orden del libro."""
        h = self.h
        self.versiones = []  # una por línea: quién, qué, a quién, si miente y quién sabe ya la verdad
        self.situacion = {e: {p: {} for p in h.personajes} for e in h.escenas}
        sabe = {(self.uno[p], s) for p, s, _ in h.sabidos}
        cree, dicho = {}, {}  # (persona, secreto) -> versión; (quién, a quién, secreto) -> versión
        for ident in self._orden:
            e = h.escenas[ident]
            for p in h.personajes:
                suyo = {s: v for (q, s), v in cree.items() if q == self.uno[p] and (q, s) not in sabe}
                if suyo:
                    self.situacion[ident][p]["cree"] = suyo
            pasos = [(x[-1].linea, 0, x) for x in e.saberes] + [(x[-1].linea, 1, x) for x in e.versiones]
            for _, clase, x in sorted(pasos, key=lambda y: y[:2]):
                if not clase:
                    verbo, p, s, oyentes, _ = x
                    sabe |= {(self.uno[q], s) for q in oyentes + ([p] if verbo == "descubre" else [])}
                    continue
                p, s, texto, oyentes, f = x
                yo = self.uno[p]
                v = {"quien": p, "secreto": s, "texto": texto, "a": oyentes, "escena": ident, "linea": f.linea,
                     "miente": (yo, s) in sabe, "ya": [o for o in oyentes if (self.uno[o], s) in sabe]}
                self.versiones.append(v)
                for o in oyentes:
                    antes = dicho.get((yo, self.uno[o], s))
                    if antes and llano(antes["texto"]) != llano(texto) and o not in v["ya"] \
                            and "conocimiento" not in e.intencional:
                        self.sin_explicar.append((
                            f"{p} le cuenta a {o} «{texto}» en la escena {ident}, pero en la {antes['escena']} le "
                            f"había contado «{antes['texto']}»", f))
                    dicho[yo, self.uno[o], s] = v
                    cree[self.uno[o], s] = v
                if not v["miente"]:
                    cree[yo, s] = v

    def _seguir_lector(self):
        """Hilos y secretos en el orden del libro, que es como los vive quien lee."""
        h = replace(self.h, escenas=self.libro.escenas)  # el lector solo vive lo que está en el libro
        num = {e: i for i, e in enumerate(h.escenas)}
        hilos = {n: {"abre": [], "avanza": [], "cierra": []} for n in h.hilos}
        sabe, calla, citados, necesita, presenta = {}, set(), [], [], {}
        for e in h.escenas.values():
            for verbo, p, s, _, f in e.saberes:
                citados.append((verbo, p, s, f))
        for verbo, a, _, f in h.sucesos:
            if f.escena not in num:
                continue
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
            mismos = [(a, b) for a, b, f in h.identidades if num[f.escena] < i]
            if mismos:
                self.lector[e]["mismos"] = mismos
            for v in sorted((v for v in self.versiones if num.get(v["escena"], i) < i),
                            key=lambda v: (num[v["escena"]], v["linea"])):
                if sabe.get(v["secreto"], len(ids)) >= i:  # la última versión que ha oído, si aún no sabe la verdad
                    self.lector[e].setdefault("cree", {})[v["secreto"]] = v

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
        sufre, muerto = {p: {} for p in h.personajes}, {}  # por persona: con otro nombre, lo mismo
        def pregunta(f, texto):
            self.sin_explicar.append((texto, f))
        for ident in self._orden:
            e = h.escenas[ident]
            for p in h.personajes:
                self.situacion[ident][p].update({
                    "lleva": [o for o, x in tiene.items() if x and x[0] == "persona" and self.es(x[1], p)],
                    "sufre": list(sufre[self.uno[p]]), "muerto": muerto.get(self.uno[p])})
            for verbo, a, porque, f in por_escena.get(ident, []):
                if verbo == "muere":
                    muerto.setdefault(self.uno[a[0]], ident)
                elif verbo == "sufre":
                    sufre[self.uno[a[0]]][a[1]] = ident
                elif verbo == "sana":
                    if sufre[self.uno[a[0]]].pop(a[1], None) is None:
                        pregunta(f, f"{a[0]} se recupera de «{a[1]}» en la escena {ident}, pero no consta que lo sufriera")
                if verbo not in ("muestra", "coge", "da", "deja", "usa", "destruye"):
                    continue
                quien, o = (None, a[0]) if verbo in ("muestra", "destruye") else a[:2]
                clase, donde, desde = tiene[o] or (None, None, None)
                cuando = f" (escena {desde})" if desde else ""
                falla = None
                if clase == "destruido":
                    falla = f"ya no existe{cuando}"
                elif quien and clase == "persona" and not self.es(donde, quien) and (
                        verbo != "coge" or not any(self.es(donde, x) for x in e.presentes)):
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
        puesto = {e: i for i, e in enumerate(self._orden)}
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

    # Leyes del escritor: cada una se prueba con todos sus valores (∀), escena a escena, en orden cronológico.

    def _leyes_preparar(self):
        """Lo que pasa en cada escena, una vez: (suceso, argumentos…) -> hecho."""
        pasa = {e: {} for e in self.h.escenas}
        for verbo, a, _, f in self.h.sucesos:
            clave = {"da": lambda: (a[0], a[1], a[3]), "deja": lambda: tuple(a[:2]), "sufre": lambda: (a[0],),
                     "sana": lambda: (a[0],), "ocurre": lambda: (a[0], a[1] if len(a) > 1 else None)}.get(
                verbo, lambda: tuple(a))()
            pasa[f.escena].setdefault((verbo, *clave), f)
        for e in self.h.escenas.values():
            for verbo, p, s, _, f in e.saberes:
                if verbo in ("descubre", "revela"):
                    pasa[e.id].setdefault((verbo, p, s), f)
        if self.pruebas:  # lo que hace una persona lo hace con todos sus nombres
            for hechos in pasa.values():
                for clave, f in list(hechos.items()):
                    for otra in itertools.product(*[self.nombres(x) if x in self.uno else [x] for x in clave[1:]]):
                        hechos.setdefault((clave[0], *otra), f)
        return pasa

    def _leyes_valor(self, ident, atomo, b, pasa, cache):
        """(verdad, hecho): verdad es True, False o None si no se puede saber."""
        pred, args, op, valor = atomo
        x = [b.get(a, a) for a in args]
        e = self.h.escenas[ident]
        aqui = pasa[ident]
        if pred in EVENTOS_LEY:
            f = aqui.get((pred, *x))
            return f is not None, f
        if pred in self.h.posibles:
            f = next((g for k, g in aqui.items() if k[:2] == ("ocurre", pred) and (not x or k[2] in (x[0], None))), None)
            return f is not None, f
        sit = self.situacion.get(ident, {})
        esta = next((p for p in e.presentes if self.es(p, x[0])), None) if pred in ("presente", "en") else None
        if pred == "presente":
            return esta is not None, e.quienes.get(esta)
        if pred == "en":
            si = esta is not None and bool(e.lugar) and self._dentro(e.lugar[0], x[1])
            return si, e.lugar[1] if si else None
        if pred == "tiene":
            f = next((g for k, g in aqui.items() if k[0] in ("coge", "usa") and k[1:3] == (x[0], x[1])
                      or k[0] == "da" and k[2:4] == (x[1], x[0])), None)
            return f is not None or x[1] in sit.get(x[0], {}).get("lleva", []), f
        if pred in ("vivo", "muerto"):
            f = aqui.get(("muere", x[0]))
            muerto = f is not None or bool(sit.get(x[0], {}).get("muerto"))
            return muerto == (pred == "muerto"), f
        if pred == "sabe":
            clave = ("sabe", ident, *x)
            if clave not in cache:
                # Como en los huecos: si nada cuenta cómo lo supo, no lo sabe.
                fin = (self.inicio[ident] + 1) * ORDEN
                origen = self._fuentes().get((self.uno[x[0]], x[1]), [])
                k = self._sabe_desde(*x) if origen is None else z3.Or([m < fin for m in origen]) if origen else None
                cond = k < fin if origen is None else k
                cache[clave] = False if cond is None else True if self.seguro(cond) else \
                    False if not self.posible(cond) else None
            return cache[clave], None
        if pred == "edad":
            clave = ("dias", ident)
            if clave not in cache:
                cache[clave] = self.extremos(self.inicio[ident])
            m = re.fullmatch(r"(?:entre (\d+) y )?(\d+) años", self._edad(x[0], cache[clave]))
            if not m:
                return None, None
            lo, hi = int(m[1] or m[2]), int(m[2])
            si = {COMPARA[op](n, valor) for n in range(lo, hi + 1)}
            return (si.pop() if len(si) == 1 else None), None
        # una propiedad o un estado: lo último que se dijo, contando esta escena
        clave = ("rasgos", ident)
        if clave not in cache:
            cache[clave] = self.rasgos(ident, incluida=True)
        tiene = cache[clave].get(x[0], {}).get(pred)
        if tiene is None:
            return None, None
        quiero = b.get(valor, valor)
        tipo = self.h.propiedades[pred][1]
        if tipo == "Número":
            return COMPARA[op](float(tiene), quiero), None
        return COMPARA[op](tiene, quiero), None

    def _leyes_literal(self, ident, lit, b, pasa, cache):
        verdad, f = self._leyes_valor(ident, lit[1], b, pasa, cache)
        return (None if verdad is None else verdad != lit[0]), f

    @staticmethod
    def _leyes_decir(lit, b):
        pred, args, op, valor = lit[1]
        partes = [pred, *[b.get(a, a) for a in args]] + ([op, str(b.get(valor, valor)).removesuffix(".0")] if op else [])
        return ("¬ " if lit[0] else "") + " ".join(partes)

    def _seguir_leyes(self):
        if not self.h.leyes:
            return
        pasa, cache = self._leyes_preparar(), {}
        orden = self._orden
        eventos = set(EVENTOS_LEY) | set(self.h.posibles)
        dominio = {c: list(getattr(self.h, FICHAS_LEY[c])) for c in FICHAS_LEY}
        dominio["personaje"] = [p for p in dominio["personaje"] if self.uno[p] == p]  # cada persona, una vez
        for ley in self.h.leyes:
            nombres = list(ley.variables)
            combinaciones = [{}]
            for v in nombres:
                combinaciones = [{**b, v: x} for b in combinaciones for x in dominio[ley.variables[v]]]
            if len(combinaciones) * len(orden) > 200000:
                self.sin_explicar.append((f"La ley «{ley.nombre}» tiene demasiadas combinaciones para comprobarla",
                                          ley.hecho))
                continue
            # Con un suceso en la condición, la consecuencia «tiene que pasar» después. Pero si la consecuencia es un
            # estado (sabe, tiene, está, una propiedad) y no lleva plazo, tiene que ser verdad ya en ese momento: se
            # comprueba como una invariante.
            al_momento = ley.modo is None and ley.conclusion[1][0] not in eventos
            con_suceso = any(l[1][0] in eventos for l in ley.condicion) and not al_momento
            for b in combinaciones:
                self._probar_ley(ley, b, orden, pasa, cache, con_suceso)

    def _probar_ley(self, ley, b, orden, pasa, cache, con_suceso):
        decir = lambda lit: self._leyes_decir(lit, b)
        si = " y ".join(decir(l) for l in ley.condicion)
        cosa = decir((False, ley.conclusion[1]))  # la conclusión sin su ¬
        por = f"Por la ley «{ley.nombre}»" + (f" ({ley.explicacion})" if ley.explicacion else "")
        desde = None  # escena en que se cumplió la condición, si sigue pidiendo algo
        for ident in orden:
            e = self.h.escenas[ident]
            valores = [self._leyes_literal(ident, l, b, pasa, cache) for l in ley.condicion]
            cumple = all(v is True for v, _ in valores)
            hecho_si = next((f for _, f in valores if f), e.hecho)
            fin, a, z = self.ventanas[ident][0], self.ventanas[ident][0], self.ventanas[ident][1]
            def fuera_de_plazo():
                t0 = self.ventanas[desde][1] + self.h.escenas[desde].dura + ley.plazo
                return a > t0
            def en_plazo():
                return z <= self.ventanas[desde][0] + self.h.escenas[desde].dura + ley.plazo
            if not con_suceso:  # invariante: en cada escena en que vale la condición
                if not cumple:
                    continue
                v, f = self._leyes_literal(ident, ley.conclusion, b, pasa, cache)
                if v is False:
                    self._ley_rota(ley, ident, f or hecho_si,
                                   f"{por}: en la escena {ident} se cumple «{si}», así que "
                                   + (f"no puede ser «{cosa}», y lo es" if ley.conclusion[0]
                                      else f"tendría que ser «{cosa}», y no lo es"))
                continue
            if cumple and desde is None:
                desde = ident
            if desde is None:
                continue
            v, f = self._leyes_literal(ident, ley.conclusion, b, pasa, cache)
            if not ley.conclusion[0]:  # tiene que pasar
                if v is True:
                    desde = None
                elif ley.modo == "antes" and fuera_de_plazo():
                    self._ley_rota(ley, desde, self.h.escenas[desde].hecho,
                                   f"{por}: tras «{si}» en la escena {desde} tenía que pasar «{cosa}» antes de "
                                   f"{formato_duracion(ley.plazo)}, y la escena {ident} ya es después")
                    desde = None
            else:  # no puede pasar
                if ley.modo == "durante" and ident != desde and not en_plazo():
                    if fuera_de_plazo():
                        desde = None
                    continue
                if v is False:
                    self._ley_rota(ley, ident, f or e.hecho,
                                   f"{por}: desde «{si}» en la escena {desde} no puede pasar «{cosa}»"
                                   + ("" if ley.modo is None else f" durante {formato_duracion(ley.plazo)}")
                                   + f", y pasa en la escena {ident}")
        if desde is not None and not ley.conclusion[0]:
            plazo = f" antes de {formato_duracion(ley.plazo)}" if ley.modo == "antes" else ""
            self.abiertos.append((f"{por}: tras «{si}» en la escena {desde} falta que pase «{cosa}»{plazo}",
                                  self.h.escenas[desde].hecho))

    def _ley_rota(self, ley, ident, hecho, texto):
        if "ley" in self.h.escenas[ident].intencional:
            c = Conflicto(Regla("ley", z3.BoolVal(True), [ley.hecho, hecho], texto, (ident,)), [ley.hecho, hecho])
            self.intencionales.append((c, ident, self.h.escenas[ident].intencional["ley"]))
        else:
            self.sin_explicar.append((texto, hecho))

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
        muertes = {self.uno[x[1][0]]: x[3].escena for x in self.h.sucesos if x[0] == "muere"}
        for p in self.h.personajes:
            m = muertes.get(self.uno[p])
            suyos = set(self.nombres(p))
            if m and m != ident and "vida" not in e.intencional and self.seguro(self.inicio[m] < t):
                filas.append((p, f"murió en la escena {m}", "—", []))
                continue
            if suyos & set(e.presentes) and e.lugar:
                donde = f"{e.lugar[0]} (en escena)"
            else:
                suyas = [o for o in antes if suyos & set(o.presentes) and o is not e]
                ult = [o for o in suyas if all(
                    o is x or self.seguro(self.inicio[x.id] <= self.inicio[o.id]) for x in suyas)]
                donde = f"visto por última vez en {ult[0].lugar[0]} (escena {ult[0].id})" \
                    if ult else "desconocido"
            sabe = [s for s in self.h.secretos
                    if self.seguro(self._sabe_desde(p, s) < t * ORDEN)]
            filas.append((p, self._edad(p, dias), donde, sabe))
        return filas

    def rasgos(self, ident, incluida=False):
        """Lo que valen las propiedades y estados al empezar una escena (o al acabarla, con «incluida»): lo de la ficha
        y lo dicho antes."""
        puesto = {e: i for i, e in enumerate(self._orden)}
        dichos = sorted((-1 if f.escena is None else puesto[f.escena], f.linea, prop, quien, valor)
                        for prop, quien, valor, _, _, f in self.h.valores)
        salida = {}
        for pos, _, prop, quien, valor in dichos:
            if pos < puesto[ident] or incluida and pos == puesto[ident]:
                salida.setdefault(quien, {})[prop] = valor
        return salida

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
              + h.emociones + h.vinculos + h.sucesos + h.datos + h.identidades] + list(h.fichas.values())
    hechos += [x[2] for x in h.personajes.values() if x]
    for e in h.escenas.values():
        hechos += [e.hecho] + [x[-1] for x in (e.cuando, e.sin_anio, e.dia, e.lugar) if x]
        hechos += [x[-1] for x in e.tras + e.durante + e.edades + e.saberes + e.versiones] + list(e.quienes.values())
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
    for escena, texto, f in n.por_escribir:
        print(f"… {sitio(f.linea)} [plan] la escena {escena} tiene que contar: {texto}\n")
    for f in perdidas:
        print(f"! {sitio(f.linea)} [cita] no está en el manuscrito: «{f.cita}»\n")
    for r in n.sin_resolver:
        print(f"! {sitio(r.hechos[-1].linea)} [sin resolver] Z3 no pudo decidir: {r.motivo}\n")
    print(f"{len(n.conflictos)} contradicciones · {len(n.sin_explicar)} sin explicar · "
          f"{len(n.intencionales)} intencionales · {len(h.pendientes) + len(n.abiertos) + len(n.por_escribir)} pendientes")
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
    una = n.personas(h.escenas[escena].presentes)
    for p, edad, donde, sabe in n.estado(escena):
        if p not in una:
            continue
        print(f"{' / '.join(n.nombres(p))}\n    {edad}\n    {donde}")
        print("    sabe: " + ("; ".join(h.secretos[s] for s in sabe) or "nada que conste"))
        for v in n.situacion[escena][p].get("cree", {}).values():
            print(f"    cree: {decir_version(v, p)}")
        print()
    if n.conflictos:
        print(f"Aviso: hay {len(n.conflictos)} contradicciones sin resolver; "
              "los hechos que chocan se han dejado fuera.")
    return 0


def exportar_libro(h, ruta, md, a):
    import exportar
    if not md:
        raise ErrorGhost("esta historia no tiene manuscrito")
    carpeta = (ruta.parent / md).parent
    texto = (ruta.parent / md).read_text(encoding="utf-8")

    def imagen(src):  # junto al manuscrito, o donde se ejecuta la orden
        for base in (carpeta, Path.cwd()):
            p = base / src.lstrip("/")
            if p.is_file():
                return p.read_bytes()
        return None

    salida = Path(a.salida) if a.salida else ruta.with_suffix("." + ("docx" if a.como == "word" else "epub"))
    if a.como == "word":
        salida.write_bytes(exportar.a_word(texto, h.titulo))
        print(f"Guardado en {salida}")
        return 0
    try:
        datos, faltan = exportar.a_epub(texto, h.titulo, a.autor, imagen)
    except ValueError as e:
        raise ErrorGhost(str(e))
    salida.write_bytes(datos)
    print(f"Guardado en {salida}")
    for f in faltan:
        print(f"Aviso: la imagen {f} se ha quedado fuera (es de internet, no está o no es PNG, JPEG, GIF ni WebP); va su texto.")
    return 0


def es_paquete_ghost(ruta):
    """Un paquete de GHOST Novel Engine también acaba en .ghost, pero es un ZIP, no una historia de texto."""
    try:
        with open(ruta, "rb") as f:
            return f.read(4) == b"PK\x03\x04"
    except OSError:
        return False


def leer_archivo(ruta):
    """El texto de una historia; si es un paquete ZIP, un error que lo dice en vez de un fallo de codificación."""
    if es_paquete_ghost(ruta):
        raise ErrorGhost("es un paquete de GHOST Novel Engine (un archivo ZIP), no una historia de Ghostwriter; "
                         "para ver lo que contiene, descomprímelo como un ZIP")
    return Path(ruta).read_text(encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ghostwriter", description="Comprueba la continuidad de una historia.")
    sub = ap.add_subparsers(dest="orden", required=True)
    sub.add_parser("revisar", help="busca contradicciones").add_argument("archivo")
    est = sub.add_parser("estado", help="muestra qué es cierto al empezar una escena")
    est.add_argument("archivo")
    est.add_argument("escena")
    exp = sub.add_parser("exportar", help="saca el libro sin anotaciones ni notas, en EPUB (o Word)")
    exp.add_argument("archivo")
    exp.add_argument("--como", choices=["epub", "word"], default="epub")
    exp.add_argument("--autor", default="", help="el nombre que sale en la portada del EPUB")
    exp.add_argument("--salida", help="dónde guardarlo (por defecto, junto a la historia)")
    a = ap.parse_args(argv)
    ruta = Path(a.archivo)
    try:
        texto = leer_archivo(ruta)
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
        if a.orden == "exportar":
            return exportar_libro(h, ruta, md, a)
        return mostrar_estado(h, a.escena)
    except (ErrorGhost, OSError) as e:
        print(f"{ruta.name}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

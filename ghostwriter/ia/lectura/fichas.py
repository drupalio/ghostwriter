"""Personajes, lugares y secretos que salen en un libro."""

from __future__ import annotations

import re
from collections import Counter

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import Historia
from ghostwriter.manuscrito import partes

FICHAS = """Lees una narración y haces la lista de sus elementos. Responde en español.
- personajes: personas que actúan o hablan, por su nombre propio. No incluyas a quien solo se menciona.
- lugares: sitios donde ocurre alguna escena, con nombre corto (Café, Piso, Madrid). «dentro_de» es el
  lugar mayor de la lista que lo contiene, o null.
- secretos: hechos ocultos que algún personaje descubre, ignora o cuenta a otro. Pocos: solo los
  que importan a la trama. «nombre» es una sola palabra; «descripcion» dice el hecho completo."""
TRATAMIENTOS = set(
    "el la don doña sr sra srta señor señora señorita doctor doctora dr dra mr mrs miss sir lady lord capitán padre "
    "madre fray sor tío tía".split()
)
PRONOMBRES = {"yo", "tú", "él", "ella", "nosotros", "ellos", "ellas", "usted", "narrador", "narradora"}
NO_ES_NOMBRE = re.compile(r"(mi|tu|su|nuestr[oa]|el|la|un|una) ", re.IGNORECASE)  # «mi casa» no nombra un sitio
SECRETOS_POR_TROZO, SECRETOS = 2, 10


def lotes(texto, tope=9000):
    """El texto en trozos de escenas enteras que la IA pueda leer de una vez."""
    trozos, actual = [], ""
    for _, escena in partes.partir(texto) or [("", texto)]:
        escena = escena[:tope]
        if actual and len(actual) + len(escena) > tope:
            trozos.append(actual)
            actual = ""
        actual += escena + "\n\n"
    return trozos + [actual] if actual.strip() else trozos


def deducir_fichas(texto, modelo, avance=lambda n: None):
    """Personajes, lugares y secretos. En un libro largo, trozo a trozo, y solo lo que vuelve a salir."""
    trozos = lotes(texto)
    if len(trozos) == 1:
        return _fichas_de(trozos[0], modelo)
    leidas = []
    for n, trozo in enumerate(trozos, 1):
        avance(n)
        leidas.append(_fichas_de(trozo, modelo))
    return _reunir(leidas, texto)


def _fichas_de(texto, modelo):
    respuesta = ollama.pedir(
        FICHAS,
        texto,
        esquemas.obj(
            personajes=esquemas.lista(TXT),
            lugares=esquemas.lista(esquemas.obj(nombre=TXT, dentro_de=esquemas.o_nada(TXT))),
            secretos=esquemas.lista(esquemas.obj(nombre=TXT, descripcion=TXT)),
        ),
        modelo,
    )
    limpio = sintaxis.limpio
    padres = {limpio(lugar["nombre"]): limpio(lugar["dentro_de"] or "") for lugar in respuesta["lugares"]}
    padres.pop("", None)
    historia = Historia()
    historia.personajes = {limpio(nombre): None for nombre in respuesta["personajes"] if limpio(nombre)}
    historia.lugares = _de_fuera_a_dentro(padres)
    historia.secretos = {limpio(s["nombre"]): limpio(s["descripcion"]) for s in respuesta["secretos"]}
    return historia


def _reunir(leidas, texto):
    """Las fichas del libro entero, a partir de las de cada trozo."""
    en_trozos = Counter(nombre for fichas in leidas for nombre in [*fichas.personajes, *fichas.lugares])

    def veces(nombre):
        return len(re.findall(rf"(?<!\w){re.escape(nombre)}(?!\w)", texto, re.IGNORECASE))

    def importa(nombre):
        """Está escrito en el libro (si no, se cuelan los ejemplos de las instrucciones) y vuelve a salir."""
        return veces(nombre) and (en_trozos[nombre] >= 2 or veces(nombre) >= 3)

    personajes = dict.fromkeys(nombre for fichas in leidas for nombre in fichas.personajes)
    padres, secretos = {}, {}
    for fichas in leidas:
        for lugar, padre in fichas.lugares.items():
            padres.setdefault(lugar, padre)  # manda el primer trozo que lo dijo
        for nombre, que in list(fichas.secretos.items())[:SECRETOS_POR_TROZO]:
            secretos.setdefault(nombre, que)
    historia = Historia()
    historia.personajes = dict.fromkeys(unir_nombres(list(filter(importa, personajes)), veces))
    lugares = _sin_repetir(filter(importa, padres))
    historia.lugares = _de_fuera_a_dentro({lugar: padres[lugar] for lugar in padres if lugar in lugares})
    historia.secretos = dict(list(secretos.items())[:SECRETOS])
    return historia


def _sin_repetir(lugares):
    """«casa» y «Casa» son el mismo sitio: se queda el que va con mayúscula."""
    unicos = {}
    for lugar in lugares:
        if not NO_ES_NOMBRE.match(lugar) and (lugar.lower() not in unicos or lugar[0].isupper()):
            unicos[lugar.lower()] = lugar
    return set(unicos.values())


def _de_fuera_a_dentro(padres):
    """{lugar: el que lo contiene o None}, cada uno después del que lo contiene. Si dos se contienen el uno al otro, el
    primero queda suelto."""
    pendientes, lugares = list(padres), {}
    while pendientes:
        listos = (lugar for lugar in pendientes if padres[lugar] not in pendientes or padres[lugar] == lugar)
        lugar = next(listos, pendientes[0])
        pendientes.remove(lugar)
        lugares[lugar] = padres[lugar] if padres[lugar] in lugares else None
    return lugares


def unir_nombres(nombres, veces):
    """«Sr. Utterson», «El Sr. Utterson» y «Utterson» son uno: el nombre que más sale en el libro.
    Un apellido que vale para dos («Bennet» de Jane y de Elizabeth Bennet) se queda aparte."""
    propio = {}
    for nombre in nombres:
        palabras = frozenset(re.findall(r"\w+", nombre.lower())) - TRATAMIENTOS
        if palabras and not palabras <= PRONOMBRES:
            propio[nombre] = palabras
    grupos = []  # [(palabras del nombre más completo, [formas])]
    for nombre in sorted(propio, key=lambda nombre: -len(propio[nombre])):
        suyos = [formas for palabras, formas in grupos if propio[nombre] <= palabras]
        if len(suyos) == 1:
            suyos[0].append(nombre)
        else:
            grupos.append((propio[nombre], [nombre]))
    return [max(formas, key=lambda forma: (veces(forma), -len(forma))) for _, formas in grupos]

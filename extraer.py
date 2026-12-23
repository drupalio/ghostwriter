#!/usr/bin/env python3
"""La IA lee el manuscrito y propone hechos. No decide nada: cada hecho lleva
la frase que lo respalda y queda marcado con «#?» hasta que alguien lo aprueba.

    python extraer.py proponer valdemora.md --base valdemora.ghost   # usa tus fichas
    python extraer.py proponer valdemora.md                   # las deduce
    python extraer.py aprobar  valdemora.propuesta.ghost

Usa Ollama en este equipo: el manuscrito no sale de él.
"""
from __future__ import annotations
import argparse
import json
import time
import math
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

import ghostwriter as g
import word

URL = "http://localhost:11434/api/chat"
# Solo Ollama en este equipo, y sin pasar por los proxies del sistema: con HTTP_PROXY definido, urllib mandaría por
# el proxy hasta las peticiones a localhost, y la novela saldría del equipo.
_RED = urllib.request.build_opener(urllib.request.ProxyHandler({}))
MODELO = "qwen3:8b"
CONTEXTO = 8192  # tokens
MARCA = "#?"


class SinIA(g.ErrorGhost):
    """Ollama no contesta: no tiene sentido seguir."""


class Cortada(g.ErrorGhost):
    """La IA se enrolló y no terminó: se salta lo que fuera y se sigue."""


def _o(f, defecto, fuera, que):
    """Lo que devuelva f, o `defecto` si la respuesta llega cortada: una escena no tira el libro."""
    try:
        return f()
    except Cortada:
        fuera.append(f"{que}: la IA no dio una respuesta completa")
        return defecto


ESPERAS = (5, 10, 20, 30, None)


def _llamar(instrucciones, texto, modelo, tope, temperatura=0, **mas):
    cuerpo = {"model": modelo, "stream": False, "think": False,
              "options": {"temperature": temperatura, "seed": 1, "num_ctx": CONTEXTO + tope - 3000 if tope > 3000 else CONTEXTO,
                          "num_predict": tope},
              "messages": [{"role": "system", "content": instrucciones},
                           {"role": "user", "content": texto}], **mas}
    if len(instrucciones + texto) / 2.5 > CONTEXTO - 3000:
        raise g.ErrorGhost("el texto es demasiado largo para leerlo de una vez; divídelo")
    return _enviar(cuerpo)


def charlar(mensajes, modelo, tope, temperatura=0.0, formato=None, semilla=1, herramientas=None,
            pensar=False):
    """Una conversación ya hecha (sistema, usuario, asistente…) con el modelo local. El contexto crece si hace falta:
    8192 tokens, como el resto, mientras quepa (así Ollama no recarga el modelo), y si no, hasta 32768."""
    largo = sum(len(m.get("content") or "") for m in mensajes) / 2.5 + tope + 500
    if herramientas:  # sus descripciones también ocupan
        largo += len(json.dumps(herramientas, ensure_ascii=False)) / 2.5
    contexto = next((c for c in (CONTEXTO, 16384, 32768) if largo <= c), None)
    if contexto is None:
        raise g.ErrorGhost("la conversación es demasiado larga para el modelo")
    cuerpo = {"model": modelo, "stream": False, "think": pensar, "messages": mensajes,
              "options": {"temperature": temperatura, "seed": semilla, "num_ctx": contexto, "num_predict": tope}}
    if formato is not None:
        cuerpo["format"] = formato
    if herramientas:
        cuerpo["tools"] = herramientas
    return _enviar(cuerpo)


def _enviar(cuerpo):
    peticion = urllib.request.Request(URL, json.dumps(cuerpo).encode(),
                                      {"Content-Type": "application/json"})
    for espera in ESPERAS:  # Ollama se reinicia solo al actualizarse: se le da un minuto para volver
        try:
            with _RED.open(peticion, timeout=600) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code < 500 or espera is None:
                raise g.ErrorGhost(f"Ollama: {e.read().decode(errors='replace')}") from None
        except OSError as e:
            if espera is None:
                raise SinIA(f"no puedo hablar con Ollama ({e}); ¿está abierto?") from None
        time.sleep(espera)


def comprobar_ia(modelo):
    """Antes de una lectura larga: ¿está Ollama abierto y tiene el modelo?"""
    try:
        with _RED.open(URL.replace("/api/chat", "/api/tags"), timeout=3) as r:
            nombres = {m["name"] for m in json.load(r).get("models", [])}
    except (OSError, ValueError):
        raise g.ErrorGhost("La IA no está disponible: abre Ollama (ollama.com) y vuelve a intentarlo.") from None
    if modelo not in nombres and f"{modelo}:latest" not in nombres:
        raise g.ErrorGhost(f"Falta el modelo de IA. Abre la Terminal y escribe: ollama pull {modelo}")


def pedir(instrucciones, texto, esquema, modelo, pensar=False):
    datos = _llamar(instrucciones, texto, modelo, 3000, format=esquema, think=pensar)
    if datos.get("done_reason") != "stop":  # casi siempre, una lista que se repite: otra vez, con algo de azar
        datos = _llamar(instrucciones, texto, modelo, 3000, temperatura=0.4, format=esquema, think=pensar)
    if datos.get("done_reason") != "stop":
        raise Cortada("la respuesta de la IA quedó cortada")
    return json.loads(datos["message"]["content"])


def sondear(pregunta, contexto, opciones, modelo, instrucciones=None):
    """Por cada orden de las opciones, el logaritmo de la probabilidad que el modelo da a cada una."""
    n, vueltas = len(opciones), []
    for giro in range(n):
        orden = [(i + giro) % n for i in range(n)]
        carta = "\n".join(f"{chr(65 + j)}) {opciones[i]}" for j, i in enumerate(orden))
        d = _llamar(instrucciones or ELIGE, f"{contexto}\n\n{pregunta}\n{carta}", modelo, 1, logprobs=True, top_logprobs=20)
        if not d.get("logprobs"):
            raise g.ErrorGhost("esta versión de Ollama no da probabilidades; actualízala")
        vistas = {x["token"].strip(): x["logprob"] for x in reversed(d["logprobs"][0]["top_logprobs"])}
        vueltas.append([vistas.get(chr(65 + orden.index(i)), -40) for i in range(n)])
    return vueltas


def pesar(vueltas, calma):
    """Pesos que suman 1. Rotar las opciones anula la ventaja de la posición; `calma` rebaja el exceso de seguridad."""
    medias = [sum(v) / len(v) / calma for v in zip(*vueltas)]
    e = [math.exp(m - max(medias)) for m in medias]
    return [x / sum(e) for x in e]


# ---------------------------------------------------------------- esquemas

TXT = {"type": "string"}


def obj(**campos):
    return {"type": "object", "properties": campos, "required": list(campos)}


def lista(de):
    return {"type": "array", "items": de}


def o_nada(de):
    return {"anyOf": [de, {"type": "null"}]}


def uno_de(valores):
    return {"type": "string", "enum": list(valores)}


FICHAS = """Lees una narración y haces la lista de sus elementos. Responde en español.
- personajes: personas que actúan o hablan, por su nombre propio. No incluyas a quien solo se menciona.
- lugares: sitios donde ocurre alguna escena, con nombre corto (Café, Piso, Madrid). «dentro_de» es el
  lugar mayor de la lista que lo contiene, o null.
- secretos: hechos ocultos que algún personaje descubre, ignora o cuenta a otro. Pocos: solo los
  que importan a la trama. «nombre» es una sola palabra; «descripcion» dice el hecho completo."""


def _lotes(texto, tope=9000):
    """El texto en trozos de escenas enteras que la IA pueda leer de una vez."""
    trozos, actual = [], ""
    for _, escena in partir(texto) or [("", texto)]:
        escena = escena[:tope]
        if actual and len(actual) + len(escena) > tope:
            trozos.append(actual)
            actual = ""
        actual += escena + "\n\n"
    return trozos + [actual] if actual.strip() else trozos


def deducir_fichas(texto, modelo, avance=None):
    """Personajes, lugares y secretos. En un libro largo, trozo a trozo, y solo lo que vuelve a salir."""
    trozos = _lotes(texto)
    if len(trozos) == 1:
        return _fichas_de(trozos[0], modelo)
    vistos, secretos, h = {}, {}, g.Historia()
    for n, t in enumerate(trozos, 1):
        if avance:
            avance(n)
        f = _fichas_de(t, modelo)
        for k in [*f.personajes, *f.lugares]:
            vistos[k] = vistos.get(k, 0) + 1
        for k, v in list(f.secretos.items())[:2]:
            secretos.setdefault(k, v)
        for l, p in f.lugares.items():
            h.lugares.setdefault(l, p)
        h.personajes.update(f.personajes)
    veces = lambda k: len(re.findall(rf"(?<!\w){re.escape(k)}(?!\w)", texto, re.IGNORECASE))
    # Solo lo que está escrito en el libro: los ejemplos de las instrucciones se cuelan si no («Madrid» en Londres).
    importa = lambda k: veces(k) and (vistos[k] >= 2 or veces(k) >= 3)
    h.personajes = dict.fromkeys(unir_nombres([k for k in h.personajes if importa(k)], veces))
    unico = {}
    for k in h.lugares:  # «casa» y «Casa» son el mismo sitio; «mi casa» no es un nombre
        if importa(k) and not re.match(r"(mi|tu|su|nuestr[oa]|el|la|un|una) ", k, re.IGNORECASE):
            if k.lower() not in unico or k[0].isupper():
                unico[k.lower()] = k
    lugares = {k: (p if p in h.lugares and p != k and importa(p) and p in unico.values() else None)
               for k, p in h.lugares.items() if k in unico.values()}
    h.lugares = {}
    while len(h.lugares) < len(lugares):  # primero el lugar que contiene, luego el contenido
        listos = [k for k, p in lugares.items() if k not in h.lugares and (p is None or p in h.lugares)]
        for k in listos or [k for k in lugares if k not in h.lugares][:1]:
            h.lugares[k] = lugares[k] if lugares[k] in h.lugares else None
    h.secretos = dict(list(secretos.items())[:10])
    return h


TRATAMIENTOS = {"el", "la", "don", "doña", "sr", "sra", "srta", "señor", "señora", "señorita", "doctor", "doctora", "dr",
                "dra", "mr", "mrs", "miss", "sir", "lady", "lord", "capitán", "padre", "madre", "fray", "sor", "tío", "tía"}
PRONOMBRES = {"yo", "tú", "él", "ella", "nosotros", "ellos", "ellas", "usted", "narrador", "narradora"}


def unir_nombres(nombres, veces):
    """«Sr. Utterson», «El Sr. Utterson» y «Utterson» son uno: el nombre que más sale en el libro.
    Un apellido que vale para dos («Bennet» de Jane y de Elizabeth Bennet) se queda aparte."""
    nucleo = {n: frozenset(w for w in re.findall(r"\w+", n.lower()) if w not in TRATAMIENTOS) for n in nombres}
    nucleo = {n: k for n, k in nucleo.items() if k and not k <= PRONOMBRES}
    grupos = []
    for n in sorted(nucleo, key=lambda n: -len(nucleo[n])):
        dentro = [gr for gr in grupos if nucleo[n] <= gr[0] or nucleo[n] >= gr[0]]
        if len(dentro) == 1:
            dentro[0][1].append(n)
        else:
            grupos.append((nucleo[n], [n]))
    return [max(formas, key=lambda f: (veces(f), -len(f))) for _, formas in grupos]


def _fichas_de(texto, modelo):
    r = pedir(FICHAS, texto, obj(personajes=lista(TXT),
                                 lugares=lista(obj(nombre=TXT, dentro_de=o_nada(TXT))),
                                 secretos=lista(obj(nombre=TXT, descripcion=TXT))), modelo)
    h = g.Historia()
    h.personajes = {limpio(p): None for p in r["personajes"] if limpio(p)}
    nombres = [limpio(l["nombre"]) for l in r["lugares"]]
    padres = {limpio(l["nombre"]): limpio(l["dentro_de"] or "") for l in r["lugares"]}
    pendientes = [n for n in dict.fromkeys(nombres) if n]
    while pendientes:  # primero el lugar que contiene, luego el contenido
        n = next((x for x in pendientes if padres[x] not in pendientes or padres[x] == x), None)
        n = n or pendientes[0]
        h.lugares[n] = padres[n] if padres[n] in h.lugares else None
        pendientes.remove(n)
    h.secretos = {limpio(s["nombre"]): limpio(s["descripcion"]) for s in r["secretos"]}
    return h


def limpio(s):
    return " ".join(s.replace('"', "'").split())


ESCENA = """Lees UNA escena de una novela y anotas los hechos que el texto afirma.
Anota todos los que estén; si algo no está, null o lista vacía. No inventes.
Cada «cita» es un trozo corto copiado LETRA POR LETRA del texto de la escena, no de estas listas.

- lugar: sitio de la lista donde ocurre la acción. El texto puede nombrarlo de otra forma o en
  minúscula («llegó al café» es Café). Primero copia en «cita» las palabras que lo indican. Si se
  menciona más de un sitio, el lugar es donde están los personajes, no el que recuerdan o sueñan.
- presentes: todos los personajes que están físicamente en la escena, actúen o no. No cuentes a
  quien solo se nombra, se recuerda o se sueña.
- fecha: solo si el texto da un año o una fecha. «valor» es AAAA, AAAA-MM o AAAA-MM-DD.
  «hora» es HH:MM de 24 horas («las diez de la noche» es 22:00), o null.
- edades: cada edad que el texto da a un personaje en ese momento, en cifras. «Sopló treinta velas»
  es 30. Si «mañana cumple 30», hoy tiene 29.
- saberes: cada vez que un personaje se entera de un secreto de la lista o habla de él.
    revela   = «personaje» se lo cuenta a «oyentes». Si alguien lo cuenta, la acción es revela.
    descubre = «personaje» se entera por primera vez.
    menciona = «personaje» habla o piensa en ello y ya lo sabía. No cuenta como revelar.
- titulo: de dos a cuatro palabras."""


def leer_escena(ident, texto, h, modelo, pensar):
    quien = uno_de(h.personajes)
    esquema = obj(
        lugar=o_nada(obj(cita=TXT, nombre=uno_de(h.lugares))) if h.lugares else {"type": "null"},
        presentes={**lista(quien), "maxItems": len(h.personajes)},  # con tope: si no, a veces no acaba
        fecha=o_nada(obj(cita=TXT, valor=TXT, hora=o_nada(TXT))),
        edades={**lista(obj(cita=TXT, personaje=quien, anios={"type": "integer"})), "maxItems": 6},
        saberes={**lista(obj(cita=TXT, personaje=quien, secreto=uno_de(h.secretos),
                             accion=uno_de(["revela", "descubre", "menciona"]),
                             oyentes={**lista(quien), "maxItems": 6})), "maxItems": 6}
        if h.secretos else {"type": "array", "maxItems": 0},
        titulo=TXT)
    contexto = ("Personajes: " + ", ".join(h.personajes) +
                "\nLugares: " + ", ".join(f"{l} (en {p})" if p else l for l, p in h.lugares.items()) +
                "\nSecretos:\n" + "\n".join(f"- {s}: {d}" for s, d in h.secretos.items()))
    r = pedir(ESCENA + "\n\n" + contexto, f"ESCENA {ident}\n\n{texto}", esquema, modelo, pensar)
    return a_lineas(r, texto)


_UNIDADES = "cero un dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete " \
            "dieciocho diecinueve veinte veintiun veintidós veintitrés veinticuatro veinticinco veintiséis veintisiete " \
            "veintiocho veintinueve".split()
_DECENAS = {30: "treinta", 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa"}


def _dice_numero(cita, n):
    """¿La cita dice esa edad, en cifras o en letras? «Nací en el año de 18**» no es tener 18 años."""
    c = cita.lower()
    if re.search(rf"(?<!año de )(?<!año )\b{n}\b(?![*\d])", c):
        return True
    if not 0 < n <= 120:
        return False
    if n < 30:
        palabra = _UNIDADES[n]
    elif n % 10 == 0:
        palabra = _DECENAS.get(n, "cien" if n == 100 else "")
    elif n < 100:
        palabra = f"{_DECENAS[n // 10 * 10]} y {_UNIDADES[n % 10]}"
    else:
        return False
    return bool(palabra) and re.search(rf"\b{palabra}", c) is not None


def nombre(s):
    return s if re.fullmatch(r"[\w-]+", s) else f'"{s}"'


def a_lineas(r, texto):
    """Convierte la respuesta en líneas .ghost. Lo que no se puede respaldar se aparta."""
    plano = " ".join(texto.split())
    lineas, descartes = [], []

    def anadir(linea, cita):
        c = " ".join(cita.split()).strip("«»\"“”'… ")
        if '"' in c:
            c = max(c.split('"'), key=len).strip()
        hallada = c and re.search(re.escape(c), plano, re.IGNORECASE)
        if hallada:
            lineas.append(f'{linea} | "{hallada[0]}"')
        else:
            descartes.append(f"{linea} (cita que no está en el texto: {limpio(cita)})")

    if r["fecha"] and r["fecha"]["valor"][:1].isdigit():
        f, hora = re.sub(r"(-00)+$", "", r["fecha"]["valor"]), r["fecha"]["hora"]
        try:
            d1, d2 = g.leer_fecha(f)
            con_hora = d1 == d2 and hora and re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", hora)
            anadir(f"cuando {f}" + (f" {hora}" if con_hora else ""), r["fecha"]["cita"])
        except g.ErrorGhost as e:
            descartes.append(str(e))
    if r["lugar"]:
        anadir(f"en {nombre(r['lugar']['nombre'])}", r["lugar"]["cita"])
    presentes = list(dict.fromkeys(r["presentes"]))
    if presentes:
        lineas.append("presentes " + ", ".join(map(nombre, presentes)))
    for e in r["edades"]:
        if _dice_numero(e["cita"], e["anios"]):
            anadir(f"edad {nombre(e['personaje'])} {e['anios']}", e["cita"])
        else:
            descartes.append(f"edad {nombre(e['personaje'])} {e['anios']} (la cita no dice ese número)")
    for s in r["saberes"]:
        base = f"{nombre(s['personaje'])} {nombre(s['secreto'])}"
        oyentes = [o for o in dict.fromkeys(s["oyentes"]) if o != s["personaje"]]
        if s["accion"] == "revela" and oyentes:
            anadir(f"revela {base} a {', '.join(map(nombre, oyentes))}", s["cita"])
        elif s["accion"] == "revela":
            anadir(f"menciona {base}", s["cita"])
        else:
            anadir(f"{s['accion']} {base}", s["cita"])
    return limpio(r["titulo"]), list(dict.fromkeys(lineas)), descartes


# ----------------------------------------------------------------- órdenes

def tramos(texto):
    """(escena, inicio, fin) de cada escena: marcadas con **1.**, con un título ## o
    separadas por *** o ---."""
    titulo = re.match(r"\s*# .*(\n|\Z)", texto)
    desde = titulo.end() if titulo else 0
    marcas = list(re.compile(r"(?m)^\*\*(\d+)\.\*\*").finditer(texto, desde))
    if marcas:
        finales = [m.start() for m in marcas[1:]] + [len(texto)]
        capitulo = re.compile(r"(?m)^#{2,} .*$")  # el título de un capítulo no es parte de la escena anterior
        finales = [min([f, *(c.start() for c in capitulo.finditer(texto, m.end(), f))]) for m, f in zip(marcas, finales)]
        cortes = [(m[1], m.end(), f) for m, f in zip(marcas, finales)]
    else:
        cortes, a = [], desde
        for m in re.compile(r"(?m)^(?:[ \t]*(?:\*[ \t]*){3,}|-{3,}|#{2,} .*)$").finditer(texto, desde):
            cortes.append((None, a, m.start()))
            a = m.end()
        cortes = [c for c in [*cortes, (None, a, len(texto))] if texto[c[1]:c[2]].strip()]
        cortes = [(str(i), a, b) for i, (_, a, b) in enumerate(cortes, 1)]
    salida = []
    for ident, a, b in cortes:
        t = texto[a:b]
        a += len(t) - len(t.lstrip())
        salida.append((ident, a, a + len(t.strip())))
    return salida


def partir(texto):
    return [(i, texto[a:b]) for i, a, b in tramos(texto)]


def numerado(texto):
    return bool(re.search(r"(?m)^\*\*\d+\.\*\*", texto))


def capitulos_de(texto):
    """El capítulo de cada escena: el último título ## que la precede, o "" si no hay."""
    titulos = [(m.start(), m[0].lstrip("#").strip()) for m in re.finditer(r"(?m)^#{2,} .*$", texto)]
    return [next((t for i, t in reversed(titulos) if i < a), "") for _, a, _ in tramos(texto)]


def recomponer(texto, escenas):
    """Vuelve a montar el manuscrito con estas escenas [(capítulo, prosa)], en este orden y en su estilo:
    un título ## al empezar cada capítulo y, entre escenas del mismo, el separador de siempre."""
    titulo = re.match(r"\s*# .*(\n|\Z)", texto)
    cabeza = titulo[0].strip() if titulo else ""
    primera = next((n for n, _, _ in tramos(texto)), "1")
    raya = "---" if re.search(r"(?m)^-{3,}$", texto) else "***"
    return _montar(cabeza, escenas, int(primera) if numerado(texto) else None, raya)


def _montar(cabeza, escenas, numero=None, raya="***"):
    partes, previo, tras_titulo = [cabeza] if cabeza else [], None, True
    for i, (capitulo, prosa) in enumerate(escenas):
        if capitulo and capitulo != previo:
            partes.append(f"## {capitulo}")
            tras_titulo = True
        if numero is not None:
            partes.append(f"**{numero + i}.** {prosa}")
        else:
            partes += [prosa] if tras_titulo else [raya, prosa]
        previo, tras_titulo = capitulo, False
    return "\n\n".join(partes) + "\n"


# ------------------------------------------------ importar un libro por capítulos

NUMERO = r"(?:[IVXLCDM]+|\d+|primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|sext[oa]|s[ée]ptim[oa]|octav[oa]|noven[oa]|" \
         r"d[ée]cim[oa]|[uú]ltim[oa]|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen)"
CAPITULO = re.compile(rf"^(?:(?:cap[ií]tulo|chapter|letter|carta)\s+{NUMERO}\b.{{0,200}}|(?:ep[ií]logo|epilogue|pr[óo]logo)\b.{{0,60}})$",
                      re.IGNORECASE)
# «IV», «IV. El regreso» o «IV =El regreso=», pero no una frase inglesa que empieza por «I»
SOLO_NUMERO = re.compile(r"^(?:[IVXLC]+(?:\.?|\. .{1,80}| =.{1,80})|(?:Ep[ií]logo|EP[IÍ]LOGO|Epilogue|EPILOGUE))$")
LARGO = 9000  # caracteres: lo que la IA lee de una vez con holgura


def _trozos(parrafo, tope=2000):
    """Un párrafo que no cabe en una escena, en trozos de frases enteras."""
    if len(parrafo) <= LARGO:
        return [parrafo]
    trozos = [""]
    for frase in re.split(r"(?<=[.!?»”])\s+(?=\S)", parrafo):
        if trozos[-1] and len(trozos[-1]) + len(frase) > tope:
            trozos.append("")
        trozos[-1] += (" " if trozos[-1] else "") + frase
    return trozos


def importar(texto):
    """De un libro en texto corrido a [(título, prosa)], partido por capítulos. Los muy largos, en varias partes."""
    texto = texto.replace("\r\n", "\n").lstrip("\ufeff")
    if m := re.search(r"\*\*\* ?START OF.*?\*\*\*", texto, re.DOTALL):  # avisos de Project Gutenberg
        fin = re.search(r"\*\*\* ?END OF", texto)
        texto = texto[m.end():fin.start() if fin else None]
    parrafos = [p.strip("\n") for p in re.split(r"\n[ \t]*\n", texto) if p.strip()]
    corto = lambda p: " ".join(p.split()).strip("_=[] ")

    def cortar(patron, por_linea):
        cortes = []
        for i, p in enumerate(parrafos):
            t = corto(p.split("\n")[0] if por_linea else p)
            if patron.match(t) and not re.search(r"\.{4}|\s{2}\d+$", p):
                cortes.append((i, corto(p) if len(p) < 400 else t))
        capitulos = []
        for (i, t), (j, _) in zip(cortes, cortes[1:] + [(len(parrafos), "")]):
            cuerpo = parrafos[i + 1:j]
            if sum(map(len, cuerpo)) >= 400:  # menos es una línea del índice o la portada de una parte
                capitulos.append((t, cuerpo))
        return capitulos

    capitulos = cortar(CAPITULO, True)
    romanos = cortar(SOLO_NUMERO, False)
    if len(romanos) > len(capitulos):
        capitulos = romanos
    if not capitulos:
        titulos = re.compile(r"^(?=.*[A-ZÁÉÍÓÚÑ]{3})[^a-záéíóúñ]{6,120}$")
        capitulos = cortar(titulos, False) or [("", parrafos)]
    return repartir(capitulos)


def desde_word(ruta):
    """(título, [(capítulo, título, prosa)]) de un .docx, con las escenas muy largas en varias partes."""
    titulo, capitulos, con_titulos = word.leer(ruta)
    if con_titulos:
        return titulo, repartir(capitulos)
    return titulo, importar("\n\n".join(capitulos[0][1]))


def repartir(capitulos):
    """[(capítulo, [párrafos])] -> [(capítulo, título, prosa)]. Un separador (* * *) empieza otra escena del mismo
    capítulo, y las escenas que la IA no puede leer de una vez se parten."""
    salida = []
    for titulo, cuerpo in capitulos:
        partes, actual = [], []
        for p in [f for p in cuerpo for f in _trozos(p)]:
            if word.SEPARADOR.fullmatch(p) or re.fullmatch(r"[\s*\-–—]+", p):
                if actual:
                    partes.append(actual)
                actual = []
                continue
            p = re.sub(r"(?m)^(#|\*{3}|-{3}|\*\*\d)", r" \1", " ".join(p.split()) if not p.startswith("    ") else p.strip())
            if actual and sum(map(len, actual)) + len(p) > LARGO:
                partes.append(actual)
                actual = []
            actual.append(p)
        partes = [x for x in [*partes, actual] if x]
        for n, x in enumerate(partes, 1):
            nombre = titulo[:120] + (f" ({n} de {len(partes)})" if len(partes) > 1 and titulo else "")
            salida.append((titulo[:120], nombre, "\n\n".join(x)))
    return salida


def _tejas(texto):
    p = re.findall(r"\w+", texto.lower())
    return {tuple(p[i:i + 3]) for i in range(max(1, len(p) - 2))}


def emparejar(viejas, nuevas):
    """Para cada escena nueva, el índice de la vieja de la que viene, o None si es nueva.
    Escenas: [(título, texto)]. Se empareja por el texto, así que mover o insertar capítulos no descoloca nada."""
    salida = [None] * len(nuevas)
    libres = set(range(len(viejas)))
    for j, (_, t) in enumerate(nuevas):  # primero, las que no han cambiado
        i = next((i for i in sorted(libres) if viejas[i][1] == t), None)
        if i is not None:
            salida[j] = i
            libres.discard(i)
    tv = {i: _tejas(viejas[i][1]) for i in libres}
    pares = []
    for j, (titulo, t) in enumerate(nuevas):
        if salida[j] is not None:
            continue
        tn = _tejas(t)
        for i in libres:
            parecido = len(tn & tv[i]) / (len(tn | tv[i]) or 1)
            mismo = titulo and titulo == viejas[i][0]
            if parecido >= 0.3 or mismo and parecido >= 0.05:
                pares.append((parecido + (0.3 if mismo else 0) - 0.01 * abs(i - j) / (len(nuevas) or 1), i, j))
    for _, i, j in sorted(pares, reverse=True):
        if i in libres and salida[j] is None:
            salida[j] = i
            libres.discard(i)
    return salida


def a_manuscrito(nombre, escenas):
    """[(capítulo, título, prosa)] -> manuscrito .md: un ## por capítulo y *** entre sus escenas."""
    return _montar(f"# {nombre}", [(c, p) for c, _, p in escenas])


RELACIONES = """Lees fragmentos de una novela y anotas las relaciones entre sus personajes.
Solo las que el texto afirma: parentesco, pareja, amistad, enemistad, trabajo. Coincidir en una
escena o hablar no es una relación. Si no hay ninguna, lista vacía.
- «cita»: unas pocas palabras seguidas, copiadas LETRA POR LETRA, que demuestran la relación.
- «tipo»: cómo se lee entre los dos nombres, en minúscula: «madre de», «hermano de», «jefa de»,
  «enemigo de». Ejemplo: personaje Ana, tipo «madre de», con Luis significa que Ana es la madre.

Personajes: """


def _raiz(tipo):
    return tipo.split()[0].lower().rstrip("aeos")  # hermana, hermano -> herman


def _respaldada(x, tipo, grupo):
    """La cita nombra la relación y su párrafo nombra a los dos. Mejor pocas que falsas."""
    if not re.search(r"\s(de|del|con|a)$", tipo) or x["personaje"] == x["con"]:
        return None
    c = max(" ".join(x["cita"].split()).strip("«»\"“”'… ").split('"'), key=len).strip()
    for parrafo in re.split(r"\n\s*\n", grupo):
        plano = " ".join(parrafo.split())
        hallada = c and re.search(re.escape(c), plano, re.IGNORECASE)
        if hallada and _raiz(tipo) in hallada[0].lower() and \
                all(re.search(rf"\b{re.escape(p)}\b", plano) for p in (x["personaje"], x["con"])):
            return hallada[0]
    return None


def buscar_relaciones(texto, personajes, modelo, avance=None):
    grupos = [""]
    for _, prosa in partir(texto):
        if grupos[-1] and len(grupos[-1]) + len(prosa) > 8000:
            grupos.append("")
        grupos[-1] += prosa + "\n\n"
    quien = uno_de(personajes)
    esquema = obj(relaciones={**lista(obj(cita=TXT, personaje=quien, tipo=TXT, con=quien)), "maxItems": 12})
    lineas, descartes = [], []
    for n, grupo in enumerate(grupos, 1):
        if avance:
            avance(n, len(grupos))
        for x in _o(lambda: pedir(RELACIONES + ", ".join(personajes), grupo, esquema, modelo)["relaciones"], [],
                    descartes, f"parte {n} de {len(grupos)}"):
            tipo = limpio(x["tipo"])
            hallada = _respaldada(x, tipo, grupo)
            linea = f'relacion {nombre(x["personaje"])} "{tipo}" {nombre(x["con"])}'
            if hallada:
                lineas.append(f'{linea} | "{hallada}"')
            else:
                descartes.append(linea)
    return lineas, descartes


# Solo emociones: al pedirle también miedos, heridas o creencias, el modelo local
# rellenaba todas las casillas con generalidades. La psique la decide el autor.
EMOCIONES = """Lees UNA escena de una novela y anotas la emoción principal de cada personaje.
Solo si el texto la muestra con un gesto, una reacción, unas palabras o porque la nombra. Si un
personaje no muestra ninguna, no lo incluyas. Es normal que la lista quede vacía.
Fíjate bien en QUIÉN hace o dice cada cosa: el gesto de uno no es la emoción del otro.
- «cita»: unas pocas palabras seguidas copiadas LETRA POR LETRA donde se nota.
- «personaje»: quien la siente.
- «emocion»: una palabra, un sustantivo («miedo», «alivio», «rabia»).
- «intensidad»: 1 apenas se nota, 3 clara, 5 lo desborda.

Personajes presentes: """


def buscar_emociones(texto, presentes, modelo):
    esquema = obj(emociones={**lista(obj(cita=TXT, personaje=uno_de(presentes), emocion=TXT,
                                         intensidad={"type": "integer", "enum": [1, 2, 3, 4, 5]})),
                             "maxItems": len(presentes)})
    plano, lineas, descartes, vistos = " ".join(texto.split()), [], [], set()
    for x in _o(lambda: pedir(EMOCIONES + ", ".join(presentes), texto, esquema, modelo)["emociones"], [], descartes, "emociones"):
        emocion = limpio(x["emocion"]).lower()
        linea = f'emocion {nombre(x["personaje"])} "{emocion}" {x["intensidad"]}'
        c = max(" ".join(x["cita"].split()).strip("«»\"“”'… ").split('"'), key=len).strip()
        hallada = c and re.search(re.escape(c), plano, re.IGNORECASE)
        if hallada and emocion and x["personaje"] not in vistos:
            vistos.add(x["personaje"])
            lineas.append(f'{linea} | "{hallada[0]}"')
        else:
            descartes.append(linea)
    return lineas, descartes


# Trama. El modelo local acierta al entender, pero falla al ser exhaustivo o prudente:
# dejado a su aire llama herida a «llegó al café». Por eso el código busca en qué escenas
# mirar y comprueba cada palabra, y la IA solo decide lo que exige comprender.
MUERTE = r"\b(mur[iíe]|muer[eta]|falle[cz]|mat[óao]|ahog|ejecut|asesin|expir|sin vida|cad[áa]ver)"
PARTE = (r"(muñeca|brazo|pierna|mano|dedo|tobillo|rodilla|cabeza|frente|ceja|costilla|hombro|espalda|pecho|nariz|"
         r"ojo|cara|labio|pie|cuello|clavícula|cadera)(e?s)?\b")
# «rompió el arco contra la rodilla» no es una herida; «se rompió la rodilla», sí.
HERIDA = (rf"\b(se|le|me) (\w+ )?(romp|parti|fractur|abri|cort|quem|torci|dislo|clav)\w* (\w+ )?(el|la|los|las|un|una|dos) {PARTE}|"
          rf"\b{PARTE} (rot|herid|vendad|quebrad|fracturad)|\b(her[ií]d|hiri|hirió|sangra|sangró|desangr|fiebre|enferm|desmay|"
          r"coje|cojo|(tos|escup|vomit)\w* sangre|dispar\w* (a|contra) )")
ACCION = {
    "coge": r"\b(cog|arrebat|recog|encontr|sac[óoa]|tom[óoa]|guard|agarr|rob[óoa]|quit[óoa]|se llev|recib)",
    "da": r"\b(entreg|dio|dieron|da\b|regal|pas[óo]|prest|dev[ou]lv|devuelv|tendi|ofrec|puso en)",
    "deja": r"\b(dej|tir|solt|abandon|perdi|lanz|arroj|enterr|vend)",
    "destruye": r"\b(romp|rot[ao]|quem|destru|destroz|hizo añicos|rasg)",
}

CUERPOS = """Lees UNA escena de una novela y anotas lo que le pasa al cuerpo de los personajes EN ESTA escena.
- muertes: solo si el personaje muere de verdad en esta escena o se dice que acaba de morir. No cuentan las
  frases hechas («se moría de risa», «está muerto para mí»), los miedos, los recuerdos ni los entierros.
- heridas: solo si se hiere, se rompe algo o enferma. «que» son dos o tres palabras: «muñeca rota». No cuentan
  las emociones, el cansancio ni los objetos rotos.
Es normal que no haya nada: entonces, listas vacías.
«cita»: unas pocas palabras seguidas copiadas LETRA POR LETRA que lo demuestran.

Personajes: """

OBJETOS = """Clasificas palabras sacadas de una novela, según cómo se usan en ella. Para cada palabra, «clase»:
- objeto: una cosa que una persona puede coger y llevar en la mano (un arma, una llave, un libro, un instrumento).
- mueble: cosa grande o fija: puerta, mesa, coche, escalera, ventana.
- lugar: sitio, edificio, habitación o paisaje.
- persona: persona, familiar, oficio o animal.
- cuerpo: parte del cuerpo.
- otro: tiempo, sentimiento, sonido, idea, acción, comida, material.
Clasifica todas, en el mismo orden."""

MANOS = """Lees UNA escena de una novela y dices qué hace cada personaje con estos objetos: {}.
«accion»: coge = lo toma, lo encuentra, lo saca o se lo guarda; usa = lo utiliza para algo; da = se lo entrega
a otro («receptor» es quien lo recibe); deja = lo suelta, lo tira o lo pierde; destruye = se rompe o se quema;
nada = solo se ve, se menciona o lo lleva encima.
«personaje»: quien hace la acción, aunque la frase diga solo «él» o «ella».
«cita»: la frase completa donde ocurre, copiada LETRA POR LETRA.

Personajes: """

HILOS = """Di qué hilos deja abiertos ese trozo, en dos listas. Si de alguna no hay nada claro, déjala vacía.
- planes: lo que alguien trama, promete, teme o quiere conseguir y todavía no ha pasado. La pregunta empieza por ¿Logrará,
  ¿Hará o ¿Cumplirá.
- misterios: algo raro que nadie explica, o un secreto que alguien calla. La pregunta empieza por ¿Quién, ¿Qué o ¿Por qué.
  No son misterios: qué significa una palabra, quién es alguien a quien el trozo ya describe, cómo es un sitio ni qué
  siente alguien.
En cada uno:
- cita: primero, las ocho primeras palabras de la frase del trozo que lo plantea, copiadas letra por letra.
- pregunta: corta y concreta, con los nombres propios. No des por hecho nada que el trozo no diga."""

# Todo lo que se pregunta sobre una escena empieza igual, con la escena delante: así el modelo la lee una sola vez.
LECTOR = "Lees un trozo de una novela y contestas a lo que se te pide sobre él. Usa solo lo que dice el texto."

RESPONDE = """Decides si una escena responde a una pregunta. Usa solo lo que dice la escena.
«respuesta»: la respuesta que da la escena, en una frase, o «no lo dice».
«veredicto»: sí = la escena da la respuesta concreta; a medias = solo la insinúa; no = no la da."""


ESCOGE = """Un lector acaba de leer estos momentos de una novela, en orden. Cada uno lleva la pregunta que plantea.
Elige las preguntas que sostienen la intriga: las que un buen final no podría dejar sin responder. Como mucho {}.
Si varias preguntan por lo mismo, elige solo la más clara. No elijas las que preguntan por un detalle, por algo que se
arregla solo o por algo que el momento ya cuenta."""


def _corta(cita):
    """La primera frase basta si la cita se alarga."""
    return re.split(r"(?<=[.!?…])\s", cita)[0] if len(cita) > 90 else cita


def _mejor(cita, plano, respuesta):
    """La frase de la escena que más se parece a la respuesta; si ninguna, la cita dada."""
    clave = {w[:5] for w in re.findall(r"\w{4,}", respuesta.lower())}
    frases = [f.split('"')[0].strip("—«» ") for f in re.split(r"(?<=[.!?…])\s", plano)]
    parecido = lambda f: len(clave & {w[:5] for w in re.findall(r"\w{4,}", f.lower())})
    mejor = max(frases, key=parecido)
    return mejor if parecido(mejor) > parecido(_corta(cita)) else _corta(cita)


def _citada(cita, plano):
    c = max(" ".join((cita or "").split()).strip("«»\"“”'… ").split('"'), key=len).strip()
    m = re.search(re.escape(c), plano, re.IGNORECASE) if len(c) > 3 else None
    return m[0] if m else None


def _nucleo(objeto):
    """Forma comparable: sin artículos ni plural."""
    p = [x for x in re.findall(r"\w+", objeto.lower()) if x not in ("el", "la", "los", "las", "un", "una", "su", "de", "del")]
    return tuple(re.sub(r"(?<=[aeiouáéíóú])s$", "", x) for x in p)


def _nombra(objeto, texto):
    """La frase del texto donde sale el objeto, o None."""
    n = _nucleo(objeto)
    for f in re.split(r"(?<=[.!?…;])\s+|\n+", texto):
        f = " ".join(f.split()).strip("—«»\" ")
        limpia = re.sub(r"\bsobre (?=(el|la|los|las|un|una|su|sus|mi|tu|todo|ell)\b)", "", f, flags=re.IGNORECASE)
        if n and set(n) <= set(_nucleo(limpia)):  # «sobre la mesa» no es un sobre
            return f.split('"')[0]
    return None


COLOR = {"negr": "negro", "azabache": "negro", "azul": "azul", "verd": "verde", "gris": "gris", "castañ": "castaño", "pard": "pardo",
         "marr": "marrón", "avellana": "avellana", "miel": "miel", "rubi": "rubio", "dorad": "rubio", "moren": "moreno",
         "pelirroj": "pelirrojo", "rojiz": "pelirrojo", "roj": "rojo", "blanc": "blanco", "cano": "blanco"}
_COLOR = r"(?:(?:negr|castañ|pard|rubi|dorad|moren|pelirroj|rojiz|roj|blanc|canos|can)[oa]s?|azul(?:es)?|verdes?|gris(?:es)?|" \
         r"marr[oó]n(?:es)?|azabache|avellana|miel)"
RASGO = re.compile(rf"\b(ojos|cabellos?|cabellera|melena|pelo|barba|bigotes?)(?:,? (?!y\b|con\b|de\b|en\b)\w+){{0,2}}?,?"
                   rf"(?: de color| de un| de)? ({_COLOR})\b(?!-)(?! de (?:ira|rabia|llorar|sangre))", re.IGNORECASE)
RASGOS = """Lees un trozo de novela con una descripción marcada entre «» y dices de quién es ese rasgo físico.
Si el trozo no lo deja claro, es de otra persona. Responde solo con la letra."""
RASGOS2 = """Lees un trozo de novela con una descripción marcada entre «» y dices de quién es ese rasgo físico.
- pista: primero, las palabras del trozo que dicen de quién se habla.
- de: el personaje de la lista. Si es de alguien que no está en la lista o no queda claro, «otro»."""


def buscar_rasgos(texto, personajes, modelo):
    """Color de ojos y de pelo: el patrón encuentra la descripción y la IA solo dice de quién es.
    Ante la duda calla: solo valen los personajes nombrados cerca y si dos preguntas distintas coinciden."""
    plano, lineas = limpio(texto), []
    for m in RASGO.finditer(plano):
        cual = re.sub(r"cabell.*|melena", "pelo", m[1].lower()).rstrip("s")
        color = next(v for k, v in COLOR.items() if m[2].lower().startswith(k))
        if cual == "ojo" and color in ("rojo", "blanco", "moreno"):
            continue  # ojos de haber llorado o en blanco
        trozo = f"{plano[max(0, m.start() - 700):m.start()]}«{m[0]}»{plano[m.end():m.end() + 250]}"
        cerca = [p for p in personajes if re.search(rf"\b{re.escape(p.split()[0])}\b", trozo)][:8]
        if not cerca:
            continue
        pesos = pesar(sondear("¿De quién es el rasgo marcado?", trozo, [*cerca, "otra persona o no se sabe"], modelo, RASGOS), 1)
        quien = max(range(len(cerca)), key=pesos.__getitem__)
        if pesos[quien] < 0.9 or _o(lambda: pedir(RASGOS2, f"Personajes: {', '.join(personajes)}\n\n{trozo}",
                                       obj(pista=TXT, de=uno_de([*personajes, "otro"])), modelo)["de"], "", [], "") != cerca[quien]:
            continue
        cita = plano[max(0, m.start() - 30):m.end() + 20].partition(" ")[2].rpartition(" ")[0]
        linea = f'dato {nombre(cerca[quien])} "color de {"los ojos" if cual == "ojo" else cual}" "{color}"'
        if not any(x.startswith(linea) for x in lineas):
            lineas.append(f'{linea} | "{cita}"')
    return lineas


def buscar_cuerpos(texto, personajes, modelo):
    if not re.search(MUERTE + "|" + HERIDA, texto, re.IGNORECASE):
        return [], []
    quien, plano, lineas, fuera, muertos = uno_de(personajes), " ".join(texto.split()), [], [], set()
    r = _o(lambda: pedir(CUERPOS + ", ".join(personajes), texto, obj(
        muertes={**lista(obj(cita=TXT, personaje=quien)), "maxItems": 4},
        heridas={**lista(obj(cita=TXT, personaje=quien, que=TXT)), "maxItems": 4}), modelo),
           {"muertes": [], "heridas": []}, fuera, "muertes y heridas")
    for x in r["muertes"]:
        c, l = _citada(x["cita"], plano), f'muere {nombre(x["personaje"])}'
        if c and re.search(MUERTE, c, re.IGNORECASE):
            if x["personaje"] not in muertos:
                lineas.append(f'{l} | "{c}"')
            muertos.add(x["personaje"])
        else:
            fuera.append(l)
    heridos = set()
    for x in r["heridas"]:
        c, que = _citada(x["cita"], plano), limpio(x["que"]).lower()
        l = f'sufre {nombre(x["personaje"])} "{que}"'
        if c and que and re.search(HERIDA, c, re.IGNORECASE) \
                and x["personaje"] not in muertos | heridos:
            heridos.add(x["personaje"])
            lineas.append(f'{l} | "{c}"')
        else:
            fuera.append(l)
    return lineas, fuera


def buscar_objetos(escenas, personajes, lugares, modelo, tope=20):
    """Objetos que salen en dos escenas o más: con una sola no hay nada que seguir.
    El código reúne los nombres repetidos y la IA solo dice cuáles son objetos."""
    vetados = {p for x in [*personajes, *lugares] for p in _nucleo(x)}
    donde, forma = {}, {}
    for i, t in escenas:
        for m in re.finditer(r"\b(?:el|la|los|las|un|una|unos|unas|su|sus|mi|mis|tu|tus|del|al|aquel|aquella|es[ea]|est[ea]) "
                             r"([a-záéíóúñü]{3,})", t, re.IGNORECASE):
            n = _nucleo(m[1])
            if n and n[0] not in vetados and m[1].islower() and _nombra(m[1], t):
                donde.setdefault(n, [])
                forma.setdefault(n, m[1])
    for n in donde:
        donde[n] = [i for i, t in escenas if _nombra(forma[n], t)]
    dudosos = sorted((n for n in donde if len(donde[n]) > 1), key=lambda n: -len(donde[n]))
    salida = {}
    for j in range(0, len(dudosos), 25):
        tanda = [forma[n] for n in dudosos[j:j + 25]]
        muestra = "\n".join(f"{p}: {_nombra(p, next(t for _, t in escenas if _nombra(p, t)))}" for p in tanda)
        clases = _o(lambda: pedir(OBJETOS, muestra, obj(**{p: uno_de(["objeto", "mueble", "lugar", "persona", "cuerpo", "otro"])
                                                          for p in tanda}), modelo), {}, [], "")
        for p in tanda:
            if clases.get(p) == "objeto" and len(salida) < tope:
                salida[p] = donde[_nucleo(p)]
    return salida


def buscar_manos(texto, objetos, personajes, modelo):
    """Qué pasa con esos objetos en una escena. Si la frase no lo dice claro, solo «se ve»."""
    plano, quien, lineas = " ".join(texto.split()), uno_de(personajes), []
    r = _o(lambda: pedir(MANOS.format(", ".join(objetos)) + ", ".join(personajes), texto, obj(acciones={**lista(obj(
        cita=TXT, objeto=uno_de(objetos), accion=uno_de([*ACCION, "usa", "nada"]), personaje=quien,
        receptor=o_nada(quien))), "maxItems": 2 * len(objetos) + 2}), modelo), {"acciones": []}, [], "")
    for x in r["acciones"]:
        o, v, p = x["objeto"], x["accion"], nombre(x["personaje"])
        c = _citada(x["cita"], plano)
        # se usa algo si la frase dice «con la llave», no si «con» habla de otra cosa
        dice = ACCION.get(v, r"\bcon (\w+ ){0,2}" + re.escape(o.split()[-1][:5]))
        if not c or v == "nada" or not re.search(dice, c, re.IGNORECASE) or not _nombra(o, c):
            continue
        if v != "usa" and re.search(r"\bhab[ií]an? (\w+ )?" + ACCION[v][2:], c, re.IGNORECASE):
            continue  # «había quemado las cartas» no ocurre ahora
        breve = _nombra(o, c)
        c = breve if re.search(dice, breve, re.IGNORECASE) and _citada(breve, plano) else c
        if v == "da":
            if x["receptor"] in (None, x["personaje"]):
                continue
            l = f'da {p} {nombre(o)} a {nombre(x["receptor"])}'
        else:
            l = f"destruye {nombre(o)}" if v == "destruye" else f"{v} {p} {nombre(o)}"
            if v == "coge" and re.search(r"\b(quit[óoa]|rob[óoa]|arrebat)", c, re.IGNORECASE):
                l += ' porque "se lo quita a otro"'
        if not any(y.startswith(l + " |") for y in lineas):
            lineas.append(f'{l} | "{c}"')
    dichos = " ".join(l.split(" | ")[0] for l in lineas)
    return lineas + [f'muestra {nombre(o)} | "{_nombra(o, texto)}"' for o in objetos if nombre(o) not in dichos]


def _situar(cita, plano):
    """La frase de donde sale una cita. Si la IA no la copió exacta, la que comparte casi todas sus palabras."""
    if c := _citada(cita, plano):
        desde = plano.index(c)
        return c + (re.split(r"(?<=[.!?…])\s", plano[desde + len(c):].split('"')[0])[0] if c[-1] not in ".!?…" else "")
    clave, mejor = _palabras(cita), (0, None)
    for f in re.split(r"(?<=[.!?…])\s", plano):
        f = f.split('"')[0].strip("—«» ")
        mejor = max(mejor, (len(clave & _palabras(f)) / max(len(clave), 1), f), key=lambda x: x[0])
    return mejor[1] if mejor[0] >= .7 and len(clave) > 2 else None


def _responde(pregunta, prosa, modelo):
    """La respuesta que da la escena, o None si no la da del todo."""
    v = _o(lambda: pedir(LECTOR, f"TROZO:\n{prosa}\n\nPREGUNTA: {pregunta}\n\n{RESPONDE}",
                         obj(respuesta=TXT, veredicto=uno_de(["sí", "a medias", "no"])), modelo),
           {"respuesta": "", "veredicto": "no"}, [], "")
    vacia = re.search(r"\bno (lo |se )?(dice|sabe|explica)|^(alguien|una persona|un desconocido)\b", v["respuesta"], re.IGNORECASE)
    return v["respuesta"] if v["veredicto"] == "sí" and not vacia else None


def _sondeo(pregunta, prosa, modelo):
    """Pesos de: la escena da la respuesta, da una pista, no la da."""
    return pesar(sondear("¿La escena responde a la pregunta? Contesta solo con la letra.", f"TROZO:\n{prosa}\n\nPREGUNTA: {pregunta}",
                         ["sí, da la respuesta concreta", "solo da una pista", "no la responde"], modelo, LECTOR), 1)


def _candidatas(pregunta, cita, despues, tope=8):
    """Las escenas posteriores que más hablan de lo mismo: cuanto más rara la palabra, más cuenta."""
    clave, raices = _palabras(pregunta + " " + cita), {i: _palabras(t) for i, t in despues}
    peso = {w: 1 / n for w in clave if (n := sum(w in r for r in raices.values()))}
    puntos = {i: sum(p for w, p in peso.items() if w in r) for i, r in raices.items()}
    return set(sorted((i for i in puntos if puntos[i]), key=puntos.get, reverse=True)[:tope])


def _cerrar(hilos, escenas, modelo, avance):
    """{pregunta: (escena, cita)}. Recorre el libro una vez y en cada escena prueba los hilos aún abiertos: así el modelo
    lee cada escena una sola vez."""
    orden, cierres = [i for i, _ in escenas], {}
    # La pregunta sola no basta: «¿quién es el hombre sin rostro?» necesita saber que salía en una fotografía.
    completa = {p: f"{p} (Se plantea antes, cuando se cuenta: «{_corta(c)}»)" for p, _, c in hilos}
    donde = {p: _candidatas(p, c, escenas[orden.index(i) + 1:]) for p, i, c in hilos}
    for n, (i, prosa) in enumerate(escenas):
        avance(n)
        dudas = [p for p in donde if i in donde[p] and p not in cierres and _sondeo(completa[p], prosa, modelo)[2] < .1]
        for p in dudas:
            if r := _responde(completa[p], prosa, modelo):
                cierres[p] = i, _mejor("", " ".join(prosa.split()), r + " " + p)
    return cierres


def buscar_hilos(escenas, modelo, avance=lambda i: None):
    """[(pregunta, escena que abre, cita, escena que cierra o None, cita)]. La IA propone de más y luego juzga una a una
    si es una intriga o un detalle: propone mal, pero juzga bien. Lee las escenas sueltas, porque si ve la respuesta en
    la siguiente ya no propone la pregunta."""
    salida, fuera = [], []
    for n, (i, prosa) in enumerate(escenas):
        avance(n)
        plano = " ".join(prosa.split())
        r = _o(lambda: pedir(LECTOR, f"TROZO:\n{prosa}\n\n{HILOS}", obj(**{k: {**lista(obj(cita=TXT, pregunta=TXT)), "maxItems": 2}
                                                                               for k in ("planes", "misterios")}), modelo),
               {"planes": [], "misterios": []}, fuera, f"hilos de la escena {i}")
        for x in r["planes"] + r["misterios"]:
            p, cita = limpio(x["pregunta"]).replace(" en el trozo", ""), _situar(x["cita"], plano)
            floja = re.search(r"\b(planean?|significa)\b", p)  # «¿qué significa…?» casi siempre es vocabulario
            if not cita or not p.endswith("?") or floja or any(parecidas(p, y[0]) for y in salida):
                fuera.append(f'hilo "{p}"')
                continue
            if not _palabras(cita) & _palabras(p):
                cita = _mejor(cita, plano, p)
            intriga = pesar(sondear("¿Qué es esa pregunta para quien lee la novela? Contesta solo con la letra.",
                                    f"TROZO:\n{prosa}\n\nPREGUNTA: {p}",
                                    ["una intriga que la historia tendrá que resolver más adelante",
                                     "un detalle, una curiosidad o algo que ya se entiende"], modelo, LECTOR), 1)[0]
            if intriga < .9 or _sondeo(p, prosa, modelo)[0] > .5 and _responde(p, prosa, modelo):
                fuera.append(f'hilo "{p}"')
                continue
            salida.append((p, i, cita))
    cierres = _cerrar(salida, escenas, modelo, lambda n: avance(len(escenas) + n))
    # Si el libro lo responde más adelante, era un hilo. De los demás, solo los que sostienen la intriga.
    quedan, respuestas = set(), set()
    for p, _, _ in salida:
        if p in cierres and cierres[p] not in respuestas:
            respuestas.add(cierres[p])
            quedan.add(p)
    sueltos = [x for x in salida if x[0] not in cierres]
    for k in range(0, len(sueltos), 12):
        quedan |= _escoger(sueltos[k:k + 12], modelo)
    fuera += [f'hilo "{x[0]}"' for x in salida if x[0] not in quedan]
    return [(*x, *cierres.get(x[0], (None, None))) for x in salida if x[0] in quedan], fuera


def _escoger(hilos, modelo):
    """De cada tres preguntas sin respuesta, la que más importa."""
    tope = max(1, round(len(hilos) / 3))
    lista_ = "\n".join(f"{n}. [escena {i}] «{_corta(c)}» {p}" for n, (p, i, c) in enumerate(hilos, 1))
    r = _o(lambda: pedir(ESCOGE.format(tope), lista_, obj(elegidas={
        **lista(obj(numero=uno_de([str(n + 1) for n in range(len(hilos))]))), "maxItems": tope}), modelo), {"elegidas": []}, [], "")
    return {hilos[int(x["numero"]) - 1][0] for x in r["elegidas"]}


def _palabras(pregunta):
    return {w[:5] for w in re.findall(r"\w{4,}", pregunta.lower())}


def parecidas(a, b):
    a, b = _palabras(a), _palabras(b)
    return bool(a and b) and len(a & b) >= .7 * min(len(a), len(b))


def _apodo(pregunta, personajes, usados):
    """Nombre corto para un hilo: su última palabra con sustancia."""
    vetadas = {p.lower() for x in personajes for p in re.findall(r"\w+", x)} | {"quién", "quien", "sobre", "entre", "desde"}
    ps = [w for w in re.findall(r"\w{4,}", pregunta.lower()) if w not in vetadas] or ["hilo"]
    base, n = ps[-1], 2
    while base in usados:
        base, n = f"{ps[-1]}{n}", n + 1
    return base


def buscar_trama(escenas, personajes, lugares, modelo, avance=lambda i, t: None):
    """(fichas, {escena: [hechos]}, descartes): hilos, objetos, heridas y muertes."""
    total = 3 * len(escenas) + 1
    hilos, fuera = buscar_hilos(escenas, modelo, lambda i: avance(i + 1, total))
    avance(2 * len(escenas) + 1, total)
    objetos = buscar_objetos(escenas, personajes, lugares, modelo)
    fichas, por_escena = [], {i: [] for i, _ in escenas}
    usados = set()
    for pregunta, abre, ca, cierra, cc in hilos:
        n = _apodo(pregunta, personajes, usados)
        usados.add(n)
        fichas.append(f'hilo {nombre(n)} "{pregunta}"')
        por_escena[abre].append(f'abre {nombre(n)} | "{ca}"')
        if cierra:
            por_escena[cierra].append(f'cierra {nombre(n)} | "{cc}"')
    fichas += [f"objeto {nombre(o)}" for o in objetos]
    for n, (i, texto) in enumerate(escenas, 2 * len(escenas) + 1):
        avance(n, total)
        lineas, x = buscar_cuerpos(texto, personajes, modelo)
        fuera += x
        suyos = [o for o, donde in objetos.items() if i in donde]
        por_escena[i] += lineas + buscar_rasgos(texto, personajes, modelo) + (buscar_manos(texto, suyos, personajes, modelo) if suyos else [])
    return fichas, por_escena, fuera


ELIGE = """Eres lector editorial. Lees una novela a medias y dices cuál de las opciones es más probable que ocurra,
según lo que ha pasado, cómo son los personajes y lo que está en juego. Responde solo con la letra."""

FUTURO = """Ayudas a un novelista a pensar qué podría pasar después. Lees su historia hasta donde va y propones
consecuencias de lo que YA ha ocurrido. Responde en español.
Para cada plazo, 4 propuestas muy distintas entre sí:
- corto: en la escena siguiente. La reacción inmediata a lo último que ha pasado.
- medio: unas escenas después. Lo que se complica por culpa de eso.
- largo: hacia el final del libro. Cómo queda alguien o qué se resuelve.
En cada una:
- cita: primero, copia literal de una frase del texto que deja algo pendiente. Usa citas distintas.
- quien: el personaje que actúa.
- porque: por qué eso traería consecuencias, en menos de 15 palabras. Solo con lo que dice el texto: no inventes hechos pasados.
- que: la consecuencia, empezando por el nombre de «quien», en menos de 15 palabras y en presente («Ana huye», no «Ana huyó»). Una acción que cambie la
  historia: alguien descubre, confiesa, traiciona, huye, ataca, pierde o decide algo. No valen gestos, miradas ni sentimientos.
Usa solo personajes que ya existen. Los muertos no actúan. No repitas lo que ya ha pasado."""

# El modelo se cree demasiado seguro: 8 reparte los pesos para que se puedan comparar. No es una probabilidad
# calibrada: miden lo previsible, no lo que hará el autor.
CALMA = 8
# Gestos y estados de ánimo: no hacen avanzar la historia.
FLOJO = r"\bse (siente|sienta|queda (mirando|en silencio|quiet)|muestra)|\bmira (a|al|hacia|fijamente)\b|\bobserva\b"

PLAZOS = {"corto": "¿Qué es más probable que pase en la escena siguiente?",
          "medio": "¿Qué es más probable que pase unas escenas más adelante?",
          "largo": "¿Qué es más probable que haya pasado al final del libro?"}


def hilos_abiertos(h, ids):
    estado = {a[0]: v for v, a, _, f in h.sucesos if v in ("abre", "cierra") and f.escena in ids}
    return [n for n, v in estado.items() if v == "abre" and n in h.hilos]


def contexto_hasta(h, escenas, muertos=(), mundo="", tope=9000):
    """Lo que la IA necesita saber en un momento: fichas, cabos sueltos y las escenas, enteras las últimas."""
    ids, partes = [i for i, _ in escenas], []
    vale = lambda f: f.escena is None or f.escena in ids
    muertos = [*muertos, *(a[0] for v, a, _, f in h.sucesos if v == "muere" and f.escena in ids)]
    gente = []
    for p in h.personajes:
        dentro = [f"{t}: {x}" for q, t, x, f in h.psique if q == p and vale(f)]
        gente.append(p + (" (ha muerto)" if p in muertos else "") + (f" ({'; '.join(dentro)})" if dentro else ""))
    partes.append("PERSONAJES: " + ", ".join(gente))
    lazos = [f"{a} es {t} {b}" for a, t, b, f in h.relaciones if vale(f)]
    if lazos:
        partes.append("RELACIONES: " + "; ".join(lazos))
    abiertos = [h.hilos[n] for n in hilos_abiertos(h, ids)]
    if abiertos:
        partes.append("PREGUNTAS SIN RESPONDER: " + " ".join(abiertos))
    if mundo:
        partes.append(mundo[:2000])
    enteras, queda = [], tope - sum(map(len, partes))
    for i, t in reversed(escenas):
        if len(t) > queda:
            if not enteras:
                enteras.append((i, t[-queda:]))  # una sola escena enorme: su final
            break
        enteras.append((i, t))
        queda -= len(t)
    antes = [h.escenas[i].titulo for i in ids[:len(ids) - len(enteras)] if i in h.escenas]
    if antes:
        partes.append("ANTES: " + "; ".join(antes)[-1500:])
    return "\n".join(partes) + "\n\n" + "\n\n".join(f"[Escena {i}] {t}" for i, t in reversed(enteras)), muertos


HECHOS = """Lees una idea para una escena de novela y dices dos cosas.
- emocion: la que sentiría {}, en una sola palabra, un sustantivo. Piensa en lo que le pasa y en lo que hace.
- intensidad: 1 apenas se nota, 3 normal, 5 fuera de sí. Lo habitual es 2, 3 o 4.
- acciones: qué hace alguien con estos objetos: {}. Solo si la idea lo dice; si no, lista vacía. «da» es entregarlo
  a otro, y «a» es quien lo recibe. «coge» es quedárselo. «usa» es servirse de él. «deja» es soltarlo, perderlo o venderlo. «destruye» es acabar con él."""

SUPONE = """Lees una idea para una escena y una afirmación. ¿Al terminar esa escena la afirmación sería cierta?
sí = la idea lo dice o lo implica claramente. casi = se intenta, se busca, se teme, se sospecha o se insinúa.
no = no tiene que ver."""

DANO = HERIDA + r"|\b(hier|golpe|apuñal|enferm|dispar|atac|agred|empuj|envenen)"
CUENTA = r"\b(confies|revel|cuent|admit|dice|explic|reconoc)"
AVERIGUA = r"\b(descubr|averigu|se entera|encuentr|deduce|comprend|comprueb)"


def buscar_hechos(idea, h, vivos, abiertos, modelo):
    """Los hechos, en lenguaje .ghost, que supondría escribir esa idea. El código busca candidatos y la IA los juzga."""
    donde = {p: m.start() for p in vivos if (m := re.search(rf"\b{re.escape(p)}\b", idea, re.IGNORECASE))}
    gente = sorted(donde, key=donde.get)
    nombres = {w[:5] for p in h.personajes for w in re.findall(r"\w{4,}", p.lower())}
    clave = _palabras(idea) - nombres
    toca = lambda texto: clave & (_palabras(texto) - nombres)
    dice = lambda patron: re.search(patron, idea, re.IGNORECASE)

    def supone(afirmacion):
        return pedir(SUPONE, f"IDEA: {idea}\nAFIRMACIÓN: {afirmacion}", obj(veredicto=uno_de(["sí", "casi", "no"])),
                     modelo)["veredicto"]

    salida = [f"presentes {', '.join(map(nombre, gente))}"] if gente else []
    muertos = [p for p in gente if supone(f"{p} ha muerto") == "sí"] if dice(MUERTE) else []
    salida += [f"muere {nombre(p)}" for p in muertos]
    if dice(DANO):
        salida += [f'sufre {nombre(p)} "herida"' for p in gente
                   if p not in muertos and supone(f"{p} ha recibido una herida en su cuerpo") == "sí"]
    for s, texto in h.secretos.items():
        if not toca(texto) or not gente:
            continue
        if dice(CUENTA) and len(gente) > 1 and supone(f"{gente[1]} sabe esto porque se lo ha dicho {gente[0]}: {texto}") == "sí":
            salida.append(f"revela {nombre(gente[0])} {nombre(s)} a {nombre(gente[1])}")
        elif dice(AVERIGUA) and supone(f"{gente[0]} se ha enterado de esto: {texto}") == "sí":
            salida.append(f"descubre {nombre(gente[0])} {nombre(s)}")
    for n in abiertos:
        if toca(h.hilos[n]):
            v = pedir(RESPONDE, f"PREGUNTA: {h.hilos[n]}\n\nESCENA: {idea}.",
                      obj(respuesta=TXT, veredicto=uno_de(["sí", "a medias", "no"])), modelo)["veredicto"]
            salida += [f"{'cierra' if v == 'sí' else 'avanza'} {nombre(n)}"] if v != "no" else []
    salida += [f"ocurre {nombre(s)}" for s, texto in h.posibles.items() if toca(texto) and supone(texto) == "sí"]
    if not gente:
        return salida

    objetos, quien = [o for o in h.objetos if _nombra(o, idea)], uno_de(gente)
    accion = obj(hecho=uno_de([*ACCION, "usa"]), personaje=quien, objeto=uno_de(objetos or ["-"]), a=o_nada(quien))
    r = pedir(HECHOS.format(gente[0], ", ".join(objetos) or "ninguno"), idea, obj(
        emocion=TXT, intensidad=uno_de("12345"), acciones=lista(accion)), modelo)
    for x in r["acciones"] if objetos else []:
        v, p, o = x["hecho"], nombre(x["personaje"]), nombre(x["objeto"])
        if not dice(ACCION.get(v, r"\b(us|emple|apuñal|amenaz|con (el|la|su|un|una))\b|\bapuñal")) or v == "da" and x["a"] in (None, x["personaje"]):
            continue
        l = f"destruye {o}" if v == "destruye" else f"{v} {p} {o}" + (f" a {nombre(x['a'])}" if v == "da" else "")
        salida += [l] if l not in salida else []
    siente = limpio(r["emocion"]).lower().rstrip(".")
    if siente and len(siente) < 30 and gente[0] not in muertos:
        salida.append(f'emocion {nombre(gente[0])} "{siente}" {r["intensidad"]}')
    return salida


def buscar_futuros(h, escenas, modelo, mundo="", avance=lambda i, t: None):
    """{plazo: [{que, porque, cita, escena, peso}]}, de más a menos probable, y lo descartado."""
    anotadas = {f.escena for v, _, _, f in h.sucesos if v == "muere"}
    sin_anotar = []
    for i, t in escenas:  # quien muere en el texto tampoco actúa, aunque el autor no lo haya apuntado
        if i not in anotadas and h.personajes and re.search(MUERTE, t, re.IGNORECASE):
            sin_anotar += [g.trocear(l)[1][0] for l in buscar_cuerpos(t, list(h.personajes), modelo)[0]
                           if l.startswith("muere ")]
    contexto, muertos = contexto_hasta(h, escenas, sin_anotar, mundo)
    vivos = [p for p in h.personajes if p not in muertos]
    if not vivos:
        raise g.ErrorGhost("no queda ningún personaje que pueda actuar")
    abiertos = hilos_abiertos(h, planos := {i: " ".join(t.split()) for i, t in escenas})
    sabido = set(re.findall(r"\w+", contexto.lower()))
    una = lista(obj(cita=TXT, quien=uno_de(vivos), porque=TXT, que=TXT))
    avance(1, 4)
    r = pedir(FUTURO, contexto, obj(**{p: una for p in PLAZOS}), modelo)
    salida, fuera, vistas = {}, [], []

    def cribar(propuestas):
        buenas = []
        for x in propuestas[:6]:
            que = limpio(x["que"]).rstrip(".")
            escena, cita = next(((i, c) for i in reversed(planos) if (c := _citada(x["cita"], planos[i]))), (None, None))
            ajenos = [w for w in re.findall(r"(?<=\s)[A-ZÁÉÍÓÚÑ]\w+", que) if w.lower() not in sabido]
            actua_muerto = any(re.match(rf"(don |doña )?{re.escape(m)}\b", que, re.IGNORECASE) for m in muertos)
            if not que or not cita or re.search(FLOJO, que) or ajenos or actua_muerto or any(parecidas(que, v) for v in vistas):
                fuera.append(que)
                continue
            vistas.append(que)
            buenas.append({"que": que, "cita": _corta(cita), "escena": escena})
        return buenas

    for n, (plazo, pregunta) in enumerate(PLAZOS.items(), 2):
        avance(n, 4)
        buenas = cribar(r[plazo])
        if len(buenas) < 3:
            otra = pedir(FUTURO, f"{contexto}\n\nPropón solo para el plazo {plazo}. Ya están propuestas, busca otras "
                         "que no se parezcan:\n- " + "\n- ".join(vistas), obj(**{plazo: una}), modelo)
            buenas += cribar(otra[plazo])
        buenas = buenas[:4]
        if len(buenas) > 1:
            pesos = pesar(sondear(pregunta, contexto, [x["que"] for x in buenas], modelo), CALMA)
        else:
            pesos = [1.0] * len(buenas)
        orden = sorted(zip(pesos, buenas), key=lambda x: -x[0])[:3]
        total = sum(p for p, _ in orden) or 1
        salida[plazo] = [{**x, "peso": p / total, "hechos": buscar_hechos(x["que"], h, vivos, abiertos, modelo)}
                         for p, x in orden]
    return salida, fuera


def cabecera(h, manuscrito, base):
    if base:  # las fichas del autor se copian tal cual, ya aprobadas
        antes = re.split(r"(?m)^\s*escena\b", base)[0]
        return [l for l in antes.splitlines() if not l.strip().startswith("manuscrito")] + \
               [f'manuscrito "{manuscrito}"', ""]
    s = [f'manuscrito "{manuscrito}"', ""]
    s += [f"personaje {nombre(p)}  {MARCA}" for p in h.personajes]
    s += [f"lugar {nombre(l)}" + (f" en {nombre(p)}" if p else "") + f"  {MARCA}"
          for l, p in h.lugares.items()]
    s += [f'secreto {nombre(k)} "{d}"  {MARCA}' for k, d in h.secretos.items()]
    return s + [""]


def proponer(ruta, base, modelo, pensar, avance=None):
    texto = ruta.read_text(encoding="utf-8")
    contenido = base.read_text(encoding="utf-8") if base else None
    h = g.leer(contenido) if contenido else None
    escenas, previo = partir(texto), (0 if h and h.personajes else len(_lotes(texto)))
    salida = cabecera(h, ruta.name, contenido) if previo == 0 else []
    if previo:  # sin fichas, o con unas que aún no tienen personajes: las deduce la IA
        f = deducir_fichas(texto, modelo, avance and (lambda n: avance(n, previo + len(escenas))))
        if h:
            nuevos = g.Historia()
            nuevos.lugares = {k: v for k, v in f.lugares.items() if k not in h.lugares}
            nuevos.secretos = {k: v for k, v in f.secretos.items() if k not in h.secretos}
            nuevos.personajes = f.personajes
            h.personajes.update(f.personajes); h.lugares.update(nuevos.lugares); h.secretos.update(nuevos.secretos)
            salida = cabecera(h, ruta.name, contenido)[:-1] + cabecera(nuevos, ruta.name, None)[2:]
        else:
            h, salida = f, cabecera(f, ruta.name, None)
    if not h.personajes:
        raise g.ErrorGhost("no he encontrado ningún personaje")
    descartes = []
    for n, (ident, escena) in enumerate(escenas, 1):
        if avance:
            avance(previo + n, previo + len(escenas))
        try:
            titulo, lineas, fuera = leer_escena(ident, escena, h, modelo, pensar)
        except SinIA:
            raise
        except g.ErrorGhost as e:  # una escena que falla no tira lo ya leído
            titulo, lineas, fuera = f"Escena {ident}", [], [f"no la pude leer ({e}); prueba «Buscar hechos con IA» en ella"]
        salida += [f'escena {ident} "{titulo}"'] + [f"  {l}  {MARCA}" for l in lineas] + [""]
        descartes += [f"escena {ident}: {d}" for d in fuera]
        print(f"escena {ident}: {len(lineas)} hechos", file=sys.stderr, flush=True)
    final = "\n".join(salida)
    g.leer(final)  # nunca se entrega una propuesta que no se pueda leer
    return final, descartes


def aprobar(ruta, preguntar=input):
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    total = sum(l.rstrip().endswith(MARCA) for l in lineas)
    hechos, i, seguir = 0, 0, True
    escena = ""
    while i < len(lineas):
        l = lineas[i]
        if l.startswith("escena "):
            escena = l
        if seguir and l.rstrip().endswith(MARCA):
            propuesta = l.rstrip()[:-len(MARCA)].rstrip()
            hechos += 1
            r = preguntar(f"\n[{hechos}/{total}] {escena}\n{propuesta}\n"
                          "  (s)í, (n)o, (e)ditar, (q) guardar y salir: ").strip().lower()
            if r == "s":
                lineas[i] = propuesta
            elif r == "n":
                del lineas[i]
                continue
            elif r == "e":
                sangria = re.match(r"\s*", l)[0]
                lineas[i] = sangria + preguntar("  nueva línea: ").strip()
            elif r == "q":
                seguir = False
            else:
                hechos -= 1
                continue
        i += 1
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    g.leer("\n".join(lineas))
    return sum(l.rstrip().endswith(MARCA) for l in lineas)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="extraer", description="Propone hechos a partir de un manuscrito.")
    sub = ap.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("proponer")
    p.add_argument("manuscrito", type=Path)
    p.add_argument("--base", type=Path, help=".ghost con tus personajes, lugares y secretos")
    p.add_argument("--modelo", default=MODELO)
    p.add_argument("--pensar", action="store_true", help="más lento, a veces más preciso")
    sub.add_parser("aprobar").add_argument("propuesta", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.orden == "aprobar":
            quedan = aprobar(a.propuesta)
            print(f"\nGuardado. Quedan {quedan} hechos sin aprobar.")
            return 0
        final, descartes = proponer(a.manuscrito, a.base, a.modelo, a.pensar)
        destino = a.manuscrito.with_suffix(".propuesta.ghost")
        if destino.exists():
            raise g.ErrorGhost(f"{destino.name} ya existe; bórralo o renómbralo para no perder lo aprobado")
        destino.write_text(final, encoding="utf-8")
        for d in descartes:
            print(f"descartado, {d}")
        print(f"Propuesta en {destino.name}. Ahora: extraer.py aprobar {destino.name}")
        return 0
    except (g.ErrorGhost, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

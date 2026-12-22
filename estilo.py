"""Estilo, sin IA: lo que delata una prosa escrita en serie.

No dice si un texto es bueno. Señala, con su cita literal, lo que un lector nota sin saber por qué: palabras que se
repiten a poca distancia, frases hechas (sobre todo las que repiten los modelos de lenguaje), frases todas del mismo
largo, demasiados adverbios en -mente, verbos de habla rebuscados y fórmulas que vuelven escena tras escena.
Todo sale de contar; el mismo texto da siempre lo mismo.
"""
from __future__ import annotations

import re
import statistics
from collections import Counter

import anotaciones

# Frases hechas de la prosa generada: casi nunca aportan nada y el lector las reconoce.
CLICHES = [
    "un escalofrío le recorrió", "un escalofrío recorrió", "no pudo evitar", "sin poder evitarlo",
    "un nudo en la garganta", "el corazón le latía con fuerza", "el corazón le dio un vuelco", "sus miradas se cruzaron",
    "sus ojos se encontraron", "dejó escapar un suspiro", "soltó un suspiro", "una mezcla de", "algo en su interior",
    "en lo más profundo de su ser", "como si el tiempo se hubiera detenido", "el tiempo pareció detenerse",
    "el silencio se hizo", "un silencio sepulcral", "silencio ensordecedor", "torbellino de emociones",
    "nada volvería a ser igual", "algo había cambiado", "en ese preciso instante", "en ese preciso momento",
    "con una determinación renovada", "una sonrisa se dibujó", "esbozó una sonrisa", "una chispa de",
    "el peso de sus palabras", "flotaba en el aire", "quedó suspendid", "un tapiz de", "danza de sombras",
    "testamento de", "era un recordatorio", "no era solo", "no eran solo", "no es solo", "no son solo", "en el fondo, sabía", "y, por primera vez",
    "como un mantra", "cargado de significado", "un mar de", "una oleada de", "el eco de sus palabras",
    "más allá de las palabras", "palpable", "inquebrantable", "susurro del viento", "aire se volvió",
]
# Recursos normales que cansan si se repiten: se señalan desde la segunda vez en el libro.
MULETILLAS = [
    "respiró hondo", "contuvo el aliento", "tragó saliva", "frunció el ceño", "se encogió de hombros",
    "asintió lentamente", "negó con la cabeza", "se mordió el labio", "apretó los puños", "cerró los ojos",
    "sintió que", "se dio cuenta de que", "de repente", "de pronto", "en silencio", "por un momento",
    "por un instante", "sin decir nada",
]
VERBOS_HABLA = ["susurró", "murmuró", "espetó", "masculló", "exclamó", "inquirió", "sentenció", "replicó",
                "musitó", "balbuceó", "farfulló", "bramó", "siseó", "gruñó", "vociferó", "terció"]
VACIAS = set("""a al algo alguien algún alguna algunas algunos allí ante antes aquel aquella aquello aquí así aun aunque
cada casi como con contra cual cuando de del desde donde dos durante el ella ellas ello ellos en entonces entre era
eran es esa esas ese eso esos esta estaba estaban estas este esto estos fue fueron ha había habían han hasta hay la
las le les lo los más me mi mientras mismo mucho muy nada ni no nos o otra otro para pero poco por porque que qué
quien se sea ser si sí sin sino sobre su sus también tan tanto te tenía tenían tiene todo todos tras tu un una uno
unos y ya yo él""".split()) | set("""sabía sabían hacía hacían quería querían podía podían tenía tenían había
estaba estaban decía decían dijo dijeron puso pusieron hacer decir estar tener poder saber querer tiempo vez veces
momento cosas cosa mismo misma después luego mientras siempre nunca todavía otra otras otros dentro fuera encima
debajo delante detrás lunes martes miércoles jueves viernes sábado domingo enero febrero marzo abril mayo junio julio
hacia desde agosto septiembre octubre noviembre diciembre cinco cuatro siete nueve ocho doce quince veinte treinta cuarenta
cincuenta sesenta setenta ochenta noventa cientos ciento mil""".split())
PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")


def prosa(texto):
    """Lo que lee el lector, sin títulos ni separadores."""
    t = anotaciones.limpiar(texto)
    t = re.sub(r"^\s*(#.*|\*\s*\*\s*\*|\*\*[^*\s]+\.\*\*)\s*$", "", t, flags=re.M)
    return re.sub(r"\*\*[^*\s]+\.\*\*\s*", "", t)


def narracion(texto):
    """El texto con lo que dicen los personajes en blanco (mismo largo, para que las posiciones sigan valiendo): las
    réplicas tras la raya y lo que va entre comillas. Quedan los incisos del narrador («—dijo Marcos—»)."""
    partes = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("—"):
            trozos = linea.split("—")
            linea = "—".join(" " * len(x) if k % 2 else x for k, x in enumerate(trozos))
        partes.append(re.sub(r"«[^»]*»|“[^”]*”", lambda m: " " * len(m[0]), linea))
    return "\n".join(partes)


def frases(texto):
    """Frases, partiendo por . ? ! … aunque vayan dentro de un diálogo."""
    trozos = re.split(r"(?<=[.?!…])\s+(?=[—«“A-ZÁÉÍÓÚÑ¿¡])", " ".join(texto.split()))
    return [f for f in trozos if PALABRA.search(f)]


def _cita(texto, inicio, fin, margen=40):
    a, z = max(0, inicio - margen), min(len(texto), fin + margen)
    return ("…" if a else "") + " ".join(texto[a:z].split()) + ("…" if z < len(texto) else "")


def _dialogo(texto):
    """Palabras en boca de personajes: las líneas de raya (sin los incisos) y lo que va entre comillas."""
    dichas = 0
    for linea in texto.split("\n"):
        l = linea.strip()
        if l.startswith("—"):
            dichas += sum(len(PALABRA.findall(x)) for x in l[1:].split("—")[0::2])
        else:
            dichas += sum(len(PALABRA.findall(x)) for x in re.findall(r"«([^»]*)»|“([^”]*)”", l) for x in x)
    return dichas


def revisar(texto, nombres=(), libro=None):
    """Lo que estorba en una escena. «nombres» (personajes, lugares) no cuentan como repetición. «libro», si se da,
    es el texto de todas las escenas: así una muletilla se cuenta en el libro entero."""
    t = prosa(texto)
    hallazgos = []
    def pon(tipo, motivo, cita):
        hallazgos.append({"tipo": tipo, "motivo": motivo, "cita": cita})
    bajo = t.lower()
    propios = {p.lower() for n in nombres for p in PALABRA.findall(n)}

    for c in CLICHES:
        for m in re.finditer(rf"(?<!\w){re.escape(c)}", bajo):
            pon("frase hecha", f"«{c}» es una frase hecha: di lo concreto que pasa", _cita(t, m.start(), m.end()))
    todo = (libro or texto).lower()
    for c in MULETILLAS:
        veces = len(re.findall(rf"(?<!\w){re.escape(c)}(?!\w)", prosa(todo) if libro else bajo))
        m = re.search(rf"(?<!\w){re.escape(c)}(?!\w)", bajo)
        if m and veces >= 2:
            donde = "en el libro" if libro else "en la escena"
            pon("muletilla", f"«{c}» sale {veces} veces {donde}", _cita(t, m.start(), m.end()))

    # La misma palabra con contenido muy cerca de sí misma, en la narración (en un diálogo, repetir es hablar):
    # dos veces en 12 palabras o tres en 50.
    palabras = [(m.group().lower(), m.start(), m.end()) for m in PALABRA.finditer(t)]
    narra = narracion(t)
    vistas, avisadas = {}, set()
    for k, m in enumerate(PALABRA.finditer(narra)):
        p = m.group().lower()
        raiz = re.sub(r"(as|os|es|a|o|s)$", "", p)  # sin género ni número: «testamento» y «testamentos»
        if len(p) < 5 or p in VACIAS or p in propios or raiz in avisadas:
            continue
        antes = [x for x in vistas.get(raiz, []) if k - x[0] <= 50]
        cerca = antes and k - antes[-1][0] <= 12
        if cerca or len(antes) >= 2:
            desde = antes[-1] if cerca else antes[0]
            cuantas = "dos veces en" if cerca else f"{len(antes) + 1} veces en"
            pon("repetición", f"«{p}» sale {cuantas} {k - desde[0] + 1} palabras", _cita(t, desde[1], m.end(), 15))
            avisadas.add(raiz)
        vistas[raiz] = antes + [(k, m.start())]

    fs = frases(t)
    largos = [len(PALABRA.findall(f)) for f in fs]
    if len(largos) >= 8:
        media = statistics.mean(largos)
        variacion = statistics.pstdev(largos) / media if media else 0
        if variacion < 0.35:
            pon("ritmo", f"Las frases miden casi lo mismo (media {media:.0f} palabras): alterna cortas y largas",
                " ".join(fs[:2]))
    contadas = frases(narra)
    for k in range(len(contadas) - 2):
        inicio = [PALABRA.findall(f)[0].lower() if PALABRA.findall(f) else "" for f in contadas[k:k + 3]]
        if inicio[0] and len(set(inicio)) == 1 and inicio[0] not in ("y",):
            pon("ritmo", f"Tres frases seguidas del narrador empiezan por «{inicio[0]}»", " ".join(contadas[k:k + 3]))
            break

    mentes = [m for m in PALABRA.finditer(t) if m.group().lower().endswith("mente") and len(m.group()) > 7]
    total = len(palabras) or 1
    if len(mentes) >= 3 and len(mentes) / total > 0.008:
        pon("adverbios", f"{len(mentes)} adverbios en -mente en {total} palabras: deja el verbo solo o busca uno más "
            "preciso", ", ".join(dict.fromkeys(m.group() for m in mentes)))
    for f in fs:
        dos = [w for w in PALABRA.findall(f) if w.lower().endswith("mente") and len(w) > 7]
        if len(dos) >= 2:
            pon("adverbios", "Dos adverbios en -mente en la misma frase", f)
            break

    for m in re.finditer(r"(?<!\w)(como (ya )?(sabes|sabe usted|sabéis|saben ustedes|te dije|te he dicho)|"
                         r"ya sabes que|recuerda que)(?!\w)", bajo):
        if t[m.start():m.end()] not in narra[m.start():m.end()]:  # en boca de un personaje
            pon("diálogo", f"«{m.group()}»: un personaje le cuenta al otro lo que los dos ya saben, para el lector",
                _cita(t, m.start(), m.end()))
            break

    rebuscados = [m for v in VERBOS_HABLA for m in re.finditer(rf"(?<!\w){v}(?!\w)", bajo)]
    if len(rebuscados) >= 3:
        pon("diálogo", f"{len(rebuscados)} verbos de habla rebuscados: «dijo» no se nota, «{rebuscados[0].group()}» sí",
            ", ".join(dict.fromkeys(m.group() for m in rebuscados)))

    dichas = _dialogo(t)
    medida = {"palabras": len(palabras), "frases": len(fs), "dialogo": round(dichas / total, 2),
              "media_frase": round(statistics.mean(largos), 1) if largos else 0}
    return hallazgos, medida


def ecos(escenas, nombres=()):
    """Fórmulas de 4 palabras que vuelven en 3 escenas o más: el tic que solo se ve leyendo el libro entero.
    «escenas» es {id: texto}."""
    propios = {p.lower() for n in nombres for p in PALABRA.findall(n)}
    donde, textos = {}, {}
    for ident, texto in escenas.items():
        palabras = textos[ident] = [p.lower() for p in PALABRA.findall(prosa(texto))]
        vistos = set()
        for k in range(len(palabras) - 3):
            g = tuple(palabras[k:k + 4])
            utiles = [p for p in g if p not in VACIAS and p not in propios]
            if len(utiles) >= 2 and g not in vistos:
                vistos.add(g)
                donde.setdefault(g, []).append(ident)
    veces = {g: e for g, e in donde.items() if len(e) >= 3}
    # Trozos seguidos que vuelven en las mismas escenas son una sola fórmula, la más larga.
    salida, dichas = [], set()
    for ident, palabras in textos.items():
        k = 0
        while k < len(palabras) - 3:
            e = veces.get(tuple(palabras[k:k + 4]))
            if not e or e[0] != ident:
                k += 1
                continue
            j = k
            while j + 1 < len(palabras) - 3 and veces.get(tuple(palabras[j + 1:j + 5])) == e:
                j += 1
            frase = " ".join(palabras[k:j + 4])
            if frase not in dichas:
                dichas.add(frase)
                salida.append({"tipo": "eco", "motivo": f"«{frase}» vuelve en {len(e)} escenas", "escenas": e})
            k = j + 4
    return sorted(salida, key=lambda x: -len(x["escenas"]))[:15]


def informe(escenas, nombres=()):
    """El libro entero: por escena, sus hallazgos y medidas; y los ecos entre escenas."""
    libro = "\n\n".join(escenas.values())
    por = {}
    for ident, texto in escenas.items():
        h, m = revisar(texto, nombres, libro)
        por[ident] = {"hallazgos": h, "medida": m}
    palabras = sum(x["medida"]["palabras"] for x in por.values()) or 1
    dialogo = sum(x["medida"]["dialogo"] * x["medida"]["palabras"] for x in por.values()) / palabras
    cuenta = Counter(h["tipo"] for x in por.values() for h in x["hallazgos"])
    return {"escenas": por, "ecos": ecos(escenas, nombres),
            "resumen": {"palabras": palabras, "dialogo": round(dialogo, 2), "hallazgos": dict(cuenta)}}

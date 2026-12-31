"""Lo que estorba en la prosa, medido sin IA: tópicos, muletillas, repeticiones y ecos."""

from __future__ import annotations

import re
import statistics

from ghostwriter.manuscrito.prosa import PALABRA, frases, lo_que_narra, narracion, prosa

# Frases hechas de la prosa generada: casi nunca aportan nada y el lector las reconoce.
CLICHES = [
    "un escalofrío le recorrió",
    "un escalofrío recorrió",
    "no pudo evitar",
    "sin poder evitarlo",
    "un nudo en la garganta",
    "el corazón le latía con fuerza",
    "el corazón le dio un vuelco",
    "sus miradas se cruzaron",
    "sus ojos se encontraron",
    "dejó escapar un suspiro",
    "soltó un suspiro",
    "una mezcla de",
    "algo en su interior",
    "en lo más profundo de su ser",
    "como si el tiempo se hubiera detenido",
    "el tiempo pareció detenerse",
    "el silencio se hizo",
    "un silencio sepulcral",
    "silencio ensordecedor",
    "torbellino de emociones",
    "nada volvería a ser igual",
    "algo había cambiado",
    "en ese preciso instante",
    "en ese preciso momento",
    "con una determinación renovada",
    "una sonrisa se dibujó",
    "esbozó una sonrisa",
    "una chispa de",
    "el peso de sus palabras",
    "flotaba en el aire",
    "quedó suspendid",
    "un tapiz de",
    "danza de sombras",
    "testamento de",
    "era un recordatorio",
    "no era solo",
    "no eran solo",
    "no es solo",
    "no son solo",
    "en el fondo, sabía",
    "y, por primera vez",
    "como un mantra",
    "cargado de significado",
    "un mar de",
    "una oleada de",
    "el eco de sus palabras",
    "más allá de las palabras",
    "palpable",
    "inquebrantable",
    "susurro del viento",
    "aire se volvió",
]
# Recursos normales que cansan si se repiten: se señalan desde la segunda vez en el libro.
LARGAS = 15  # palabras de media: con menos, al ritmo le falta una frase larga, y no una corta
DE_UNO_EN_UNO = re.compile(r"\b(\w+) (?:a|por|tras) (?=(\1)\b)", re.IGNORECASE)  # «barrio a barrio»
MULETILLAS = [
    "respiró hondo",
    "contuvo el aliento",
    "tragó saliva",
    "frunció el ceño",
    "se encogió de hombros",
    "asintió lentamente",
    "negó con la cabeza",
    "se mordió el labio",
    "apretó los puños",
    "cerró los ojos",
    "sintió que",
    "se dio cuenta de que",
    "de repente",
    "de pronto",
    "en silencio",
    "por un momento",
    "por un instante",
    "sin decir nada",
    "esto sugiere",
    "esto indica",
    "esto muestra",
    "esto significa",
    "esto implica",
    "esto demuestra",
    "lo que sugiere",
    "lo que indica",
    "lo que refuerza",
]
VERBOS_HABLA = [
    "susurró",
    "murmuró",
    "espetó",
    "masculló",
    "exclamó",
    "inquirió",
    "sentenció",
    "replicó",
    "musitó",
    "balbuceó",
    "farfulló",
    "bramó",
    "siseó",
    "gruñó",
    "vociferó",
    "terció",
]
# Lo que hace el cuerpo mientras se habla: ojos que recorren, dedos que rozan, mandíbulas que se tensan. En la novela de ejemplo sale en
# 8 frases por cada mil palabras; en las que escribe un modelo local, en 15
CUERPO = re.compile(
    r"\b(?:manos?|dedos?|nudillos|mandíbula|ojos|mirada|vista|cabeza|hombros?|labios|boca|garganta|rostro|cara|respiración|aliento|voz|"
    r"pecho|puños?|espalda|cejas|dientes|palmas?|pulso|barbilla|mentón|pulmones|ceño|mejillas?|sudor)\b",
    re.IGNORECASE,
)
GESTOS = "gestos"
UN_GESTO_CADA, SIEMPRE_CABEN = 100, 3  # palabras; y los que caben en una escena muy corta
VACIAS = set(
    """a al algo alguien algún alguna algunas algunos allí ante antes aquel aquella aquello aquí así aun aunque
cada casi como con contra cual cuando de del desde donde dos durante el ella ellas ello ellos en entonces entre era
eran es esa esas ese eso esos esta estaba estaban estas este esto estos fue fueron ha había habían han hasta hay la
las le les lo los más me mi mientras mismo mucho muy nada ni no nos o otra otro para pero poco por porque que qué
quien se sea ser si sí sin sino sobre su sus también tan tanto te tenía tenían tiene todo todos tras tu un una uno
unos y ya yo él""".split()
) | set(
    """sabía sabían hacía hacían quería querían podía podían tenía tenían había
estaba estaban decía decían dijo dijeron puso pusieron hacer decir estar tener poder saber querer tiempo vez veces
momento cosas cosa mismo misma después luego mientras siempre nunca todavía otra otras otros dentro fuera encima
debajo delante detrás lunes martes miércoles jueves viernes sábado domingo enero febrero marzo abril mayo junio julio
hacia desde agosto septiembre octubre noviembre diciembre cinco cuatro siete nueve ocho doce quince veinte treinta cuarenta
cincuenta sesenta setenta ochenta noventa cientos ciento mil""".split()
)
LO_QUE_YA_SABEN = re.compile(
    r"(?<!\w)(como (ya )?(sabes|sabe usted|sabéis|saben ustedes|te dije|te he dicho)|ya sabes que|recuerda que)(?!\w)"
)


def _entera(expresion):
    """La expresión, sin que sea parte de otra palabra."""
    return rf"(?<!\w){re.escape(expresion)}(?!\w)"


def _palabras_de(nombres):
    return {palabra.lower() for nombre in nombres for palabra in PALABRA.findall(nombre)}


def _sin_repetir(encontradas):
    return ", ".join(dict.fromkeys(m.group() for m in encontradas))


class Escena:
    """El texto de una escena, preparado para las comprobaciones de abajo."""

    def __init__(self, texto, nombres, libro):
        self.texto = prosa(texto)
        self.minusculas = self.texto.lower()
        self.narracion = narracion(self.texto)
        self.nombres = _palabras_de(nombres)
        self.palabras = len(PALABRA.findall(self.texto))
        self.frases = frases(self.texto)
        self.largos = [len(PALABRA.findall(frase)) for frase in self.frases]
        self.libro = prosa(libro.lower()) if libro else None  # el texto de todas las escenas, si se da

    def cita(self, inicio, fin, margen=40):
        a, z = max(0, inicio - margen), min(len(self.texto), fin + margen)
        trozo = " ".join(self.texto[a:z].split())
        return ("…" if a else "") + trozo + ("…" if z < len(self.texto) else "")

    def en_dialogo(self):
        """Palabras en boca de personajes: las líneas de raya (sin los incisos) y lo que va entre comillas."""
        dichas = 0
        for linea in self.texto.split("\n"):
            linea = linea.strip()
            if linea.startswith("—"):
                trozos = linea[1:].split("—")[0::2]
            else:
                trozos = [trozo for par in re.findall(r"«([^»]*)»|“([^”]*)”", linea) for trozo in par]
            dichas += sum(len(PALABRA.findall(trozo)) for trozo in trozos)
        return dichas

    def medida(self):
        return {
            "palabras": self.palabras,
            "frases": len(self.frases),
            "dialogo": round(self.en_dialogo() / (self.palabras or 1), 2),
            "media_frase": round(statistics.mean(self.largos), 1) if self.largos else 0,
        }


# Las comprobaciones: cada una mira la escena y da lo que encuentra, como (motivo, cita).


def _frases_hechas(escena):
    for cliche in CLICHES:
        for m in re.finditer(rf"(?<!\w){re.escape(cliche)}", escena.minusculas):
            yield f"«{cliche}» es una frase hecha: di lo concreto que pasa", escena.cita(m.start(), m.end())


def _muletillas(escena):
    """Se cuentan en el libro entero, si se da."""
    donde = "en la escena" if escena.libro is None else "en el libro"
    for muletilla in MULETILLAS:
        aqui = re.search(_entera(muletilla), escena.minusculas)
        if not aqui:
            continue
        todo = escena.minusculas if escena.libro is None else escena.libro
        veces = len(re.findall(_entera(muletilla), todo))
        if veces >= 2:
            yield f"«{muletilla}» sale {veces} veces {donde}", escena.cita(aqui.start(), aqui.end())


def _repeticiones(escena):
    """La misma palabra con contenido muy cerca de sí misma, en la narración (en un diálogo, repetir es hablar): dos
    veces en 12 palabras o tres en 50. «Barrio a barrio» y «tramo por tramo» se dicen así."""
    vistas, avisadas = {}, set()
    se_dicen_asi = {m.start(2) for m in DE_UNO_EN_UNO.finditer(escena.narracion)}
    for lugar, m in enumerate(PALABRA.finditer(escena.narracion)):
        palabra = m.group().lower()
        raiz = re.sub(r"(as|os|es|a|o|s)$", "", palabra)  # sin género ni número: «testamento» y «testamentos»
        if (
            len(palabra) < 5
            or palabra in VACIAS
            or palabra in escena.nombres
            or raiz in avisadas
            or m.start() in se_dicen_asi
        ):
            continue
        antes = [vista for vista in vistas.get(raiz, []) if lugar - vista[0] <= 50]
        cerca = antes and lugar - antes[-1][0] <= 12
        if cerca or len(antes) >= 2:
            primera, inicio = antes[-1] if cerca else antes[0]
            veces = "dos veces" if cerca else f"{len(antes) + 1} veces"
            avisadas.add(raiz)
            yield (
                f"«{palabra}» sale {veces} en {lugar - primera + 1} palabras",
                escena.cita(inicio, m.end(), margen=15),
            )
        vistas[raiz] = [*antes, (lugar, m.start())]


def _ritmo(escena):
    if len(escena.largos) >= 8:
        media = statistics.mean(escena.largos)
        if media and statistics.pstdev(escena.largos) / media < 0.35:
            motivo = f"Las frases miden casi lo mismo (media {media:.0f} palabras): alterna cortas y largas"
            if media < LARGAS:
                yield motivo, " ".join(escena.frases[:2])
            else:
                yield f"{motivo}. Empieza por partir esta, y que un trozo sea muy corto", max(escena.frases, key=len)
    contadas = frases(escena.narracion)
    for tres in zip(contadas, contadas[1:], contadas[2:]):
        empiezan = {PALABRA.search(frase).group().lower() for frase in tres}
        if len(empiezan) == 1 and empiezan != {"y"}:
            yield f"Tres frases seguidas del narrador empiezan por «{empiezan.pop()}»", " ".join(tres)
            return


def _adverbios(escena):
    en_mente = [m for m in PALABRA.finditer(escena.texto) if _es_adverbio(m.group())]
    if len(en_mente) >= 3 and len(en_mente) / escena.palabras > 0.008:
        yield (
            f"{len(en_mente)} adverbios en -mente en {escena.palabras} palabras: deja el verbo solo o busca uno más "
            "preciso",
            _sin_repetir(en_mente),
        )
    for frase in escena.frases:
        if sum(map(_es_adverbio, PALABRA.findall(frase))) >= 2:
            yield "Dos adverbios en -mente en la misma frase", frase
            return


def _es_adverbio(palabra):
    """Las que acaban en -mente, menos «mente» y las más cortas, como «demente»."""
    return palabra.lower().endswith("mente") and len(palabra) > 7


def _dialogo(escena):
    for m in LO_QUE_YA_SABEN.finditer(escena.minusculas):
        en_boca_de_alguien = escena.texto[m.start() : m.end()] not in escena.narracion[m.start() : m.end()]
        if en_boca_de_alguien:
            yield (
                f"«{m.group()}»: un personaje le cuenta al otro lo que los dos ya saben, para el lector",
                escena.cita(m.start(), m.end()),
            )
            break
    rebuscados = [m for verbo in VERBOS_HABLA for m in re.finditer(_entera(verbo), escena.minusculas)]
    if len(rebuscados) >= 3:
        yield (
            f"{len(rebuscados)} verbos de habla rebuscados: «dijo» no se nota, «{rebuscados[0].group()}» sí",
            _sin_repetir(rebuscados),
        )


def _gestos(escena):
    """Los que pasan de la cuenta. Se señalan los más cortos, «Lázaro levantó la cabeza.», que son solo eso: los largos cuentan algo más. Los
    que van pegados a lo que alguien dice no se pueden quitar sin quitarlo también."""
    hechos = [(frase, narrada) for frase, narrada in lo_que_narra(escena.texto) if CUERPO.search(narrada)]
    sobran = len(hechos) - max(SIEMPRE_CABEN, round(escena.palabras / UN_GESTO_CADA))
    if sobran <= 1:
        return
    sueltos = sorted(
        (frase for frase, _ in hechos if frase[0].isupper() and "—" not in frase and "«" not in frase), key=len
    )
    for frase in sueltos[:sobran]:
        yield (
            f"{len(hechos)} frases de esta escena hablan de ojos, manos, voces o caras: esta sobra, o que haga algo que cambie algo",
            frase,
        )


COMPROBACIONES = {
    "frase hecha": _frases_hechas,
    "muletilla": _muletillas,
    "repetición": _repeticiones,
    "ritmo": _ritmo,
    "adverbios": _adverbios,
    "diálogo": _dialogo,
    GESTOS: _gestos,
}
COMO_SUENA = COMPROBACIONES.keys() - {
    GESTOS
}  # una frase que suena mal se dice mejor; un gesto que sobra se puede quitar


def revisar(texto, nombres=(), libro=None):
    """Lo que estorba en una escena, y sus medidas. «nombres» (personajes, lugares) no cuentan como repetición.
    «libro», si se da, es el texto de todas las escenas: así una muletilla se cuenta en el libro entero."""
    escena = Escena(texto, nombres, libro)
    hallazgos = [
        {"tipo": tipo, "motivo": motivo, "cita": cita}
        for tipo, comprobar in COMPROBACIONES.items()
        for motivo, cita in comprobar(escena)
    ]
    return hallazgos, escena.medida()


def ecos(escenas, nombres=()):
    """Fórmulas de 4 palabras que vuelven en 3 escenas o más: el tic que solo se ve leyendo el libro entero.
    «escenas» es {id: texto}."""
    textos = {ident: [p.lower() for p in PALABRA.findall(prosa(texto))] for ident, texto in escenas.items()}
    vuelven = _que_vuelven(textos, _palabras_de(nombres))
    salida, dichas = [], set()
    for ident, palabras in textos.items():
        k = 0
        while k < len(palabras) - 3:
            donde = vuelven.get(tuple(palabras[k : k + 4]))
            if not donde or donde[0] != ident:
                k += 1
                continue
            # Trozos seguidos que vuelven en las mismas escenas son una sola fórmula, la más larga.
            fin = k
            while fin + 1 < len(palabras) - 3 and vuelven.get(tuple(palabras[fin + 1 : fin + 5])) == donde:
                fin += 1
            formula = " ".join(palabras[k : fin + 4])
            if formula not in dichas:
                dichas.add(formula)
                salida.append(
                    {"tipo": "eco", "motivo": f"«{formula}» vuelve en {len(donde)} escenas", "escenas": donde}
                )
            k = fin + 4
    return sorted(salida, key=lambda eco: -len(eco["escenas"]))[:15]


def _que_vuelven(textos, propios):
    """{cuatro palabras seguidas: las escenas donde salen}, si son tres o más y al menos dos dicen algo."""
    donde = {}
    for ident, palabras in textos.items():
        seguidas = dict.fromkeys(tuple(palabras[k : k + 4]) for k in range(len(palabras) - 3))
        for cuatro in seguidas:
            if sum(p not in VACIAS and p not in propios for p in cuatro) >= 2:
                donde.setdefault(cuatro, []).append(ident)
    return {cuatro: donde_sale for cuatro, donde_sale in donde.items() if len(donde_sale) >= 3}

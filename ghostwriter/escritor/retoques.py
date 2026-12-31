"""Limpiar, partir y corregir la prosa que escribe el modelo."""

from __future__ import annotations

import re

from ghostwriter.arnes.texto import ESTRUCTURA
from ghostwriter.lenguaje import frases
from ghostwriter.manuscrito.dialogos import COMO, NOMBRE
from ghostwriter.revision import estilo
from ghostwriter.revision.misterios import EN_EL_AIRE, SIN_RESPONDER
from ghostwriter.revision.ortografia import ERRATA

FIN_DE_FRASE = re.compile(r"(?<=[.!?…])\s+(?=[¿¡«\"A-ZÁÉÍÓÚÑ]|—\s*[¿¡«\"A-ZÁÉÍÓÚÑ])")  # «—¿Qué? —dijo» es una
NUMERO_DE_PASO = re.compile(r"\d{1,2}[.)]")
DE_PASO = re.compile(r"\s*(?:\d{1,2}[.)]\s+)+")  # también «4. 4. », que se le escapa al modelo
DE_LISTA = re.compile(r"(?:[-•]|\d{1,2}[.)])\s+")
DE_QUIEN = re.compile(rf"{NOMBRE}:\s+(?:{COMO}\s+)?")  # «MARTA: », en un guion
ACABA = re.compile(r"[.!?…][\"»”)\]—]*\s*$")
ACABADA = re.compile(r"(?s)(?:.*[.!?…][\"»”)\]—]*(?=\s))?")  # hasta la última frase entera
RAYA_PEGADA = re.compile(r"^(—[^—]*[^—\s])— (?=[a-záéíóúñ])")  # la que abre «—dijo»
CON_QUIEN = re.compile(r"^—[^—]+—[a-záéíóúñ]")  # la que dice quién habla: «—No —responde»
UN_INCISO = re.compile(r"^—[^—¿¡]+—[.,;:]$")  # entera del narrador, en medio de lo que dice alguien
CIERRA = re.compile(r"[—»][.,]$")  # lo que dice el narrador, «—dijo él—. Y vete», o lo que se cita
CON_REPLICA = 3  # rayas: «—Vete —dijo él—.»; con menos, la frase es solo del narrador
SIN_ABRIR = re.compile(r"^([^—]*\w[»”)]?)—[.,;:]\s*")  # «Miró la tela—. Faltaban sacos»: falta la réplica que abría
INCISO = re.compile(r"\s*—([a-záéíóúñ][^—]*?)[.,]?—?[.,]?$")  # «—dijo él»
SIN_SEGUIR = re.compile(
    r"^(—.*\s—(?P<inciso>[a-záéíóúñ][^—]*))—\.$"
)  # «—Que la abran —dijo Mateo—.», y no dice nada más
RAYA_DE_MAS = re.compile(r"^(—[^—]*[.!?…])—\.?$")  # la que cierra lo que ya ha acabado: «—¿Luis?—.»
# Un verbo, a ojo: sin él, «Su padre, Anselmo» no es una frase. «En la mercería» acaba igual que «vivía», pero lleva artículo
DICE_ALGO = re.compile(
    r"\w(?:ó|aron|ieron|aba|aban|ábamos|íamos|amos|imos)\b|(?<!\bla )(?<!\buna )(?<!\bsu )(?<!\bmi )\b\w+(?:ía|ían)\b"
    r"|\b(?:es|son|era|eran|fue|fueron|tuvo|tiene|tienen|hizo|hubo|hay|vive|viven|da|dan|ha|han|dio|vino|puso|quiso|dijo|está|están)\b",
    re.I,
)
SIN_MAYUSCULA = re.compile(r"(?m)^[a-záéíóúüñ](?=[a-záéíóúüñ]* )")  # un párrafo que empieza en minúscula
QUIEN_HACE = re.compile(r"(?P<quien>[A-ZÁÉÍÓÚÑ]\w+) (?P<que>(?:(?:no|ya|se|le|les|lo|la|los|las) )*\w+)")
EXPLICA = re.compile(  # «, a quienes…», «, la cual…»
    r"\s*(?:(?:a|de|con|en|por|para)\s+)?(?:l[ao]s?\s+|el\s+)?(?:que|quien(?:es)?|cual(?:es)?|cuy[oa]s?|donde)\b", re.I
)
APUNTA_ATRAS = re.compile(r"(?:Est[eao]s?|Es[eao]s?|Dich[oa]s?)\b")  # «Por eso» no: suele valer para la de antes
SIN_SINONIMOS = ". No la cambies por otra que no sea exacta: junta las dos frases, o quítala donde se entienda"
VARIOS_PASOS = 3  # líneas seguidas: con menos puede ser otra cosa
CASI_TODAS = 0.75
COPIA = 8  # palabras seguidas iguales: ya no es casualidad
A_MEDIAS = 4  # letras: con menos, «mar» sería un trozo de «marea»
NO_ACABAN_ASI = "bcfghkmpqtv"  # las palabras en español
CERCA = 4  # frases: a esa distancia, la misma dos veces es un eco
SEPARADOR = re.compile(r"[*_=·~-]{3,}")
TITULO = re.compile(r"(?i)(escena|cap[ií]tulo)\s+[\dIVXLC]+\b")


OTRO_ALFABETO = re.compile(
    r"(?<=[a-zà-ÿ])[\u0370-\u1dff\u2c00-\ud7ff]+", re.I
)  # pegado a una palabra: se le ha escapado
ENTRE_COMILLAS = re.compile(r"«[^»]*»")
MARCA = re.compile(r"\s*\[(?:[\d,; y]+|propio)\]")  # las citas de un ensayo: [1]


def en_frases(prosa):
    """La prosa partida en frases: [(párrafo, frase)], sin perder los párrafos. El «1.» de un paso va con su frase."""
    salida = []
    for n, parrafo in enumerate(prosa.split("\n")):
        frases = [frase for frase in FIN_DE_FRASE.split(parrafo.strip()) if frase]
        if len(frases) > 1 and NUMERO_DE_PASO.fullmatch(frases[0]):
            frases[:2] = [f"{frases[0]} {frases[1]}"]
        salida += [(n, frase) for frase in frases]
    return salida


def sustituir(prosa, cambios):
    """La prosa con las frases {índice: nueva} cambiadas, párrafos incluidos. Un paso sigue siendo un paso, y si se quita
    uno, los demás se numeran otra vez."""
    parrafos, frases, sin_su_raya = [[] for _ in prosa.split("\n")], en_frases(prosa), None
    for indice, (parrafo, frase) in enumerate(frases):
        nueva, marca = cambios.get(indice, frase), DE_LISTA.match(frase)
        narra = nueva != frase and _lo_hace_alguien_de_aqui(nueva.lstrip("—"), frases)
        if narra and nueva.count("—") == 1:
            nueva = nueva.lstrip("—")
        if sin_su_raya == parrafo and nueva and not nueva.startswith("—"):
            nueva = f"—{nueva}"
        lleva = " ".join(parrafos[parrafo])
        sigue_hablando = not frase.startswith("—") and (lleva.endswith("—.") or _acaba_hablando(lleva))
        if sigue_hablando and nueva.startswith("—"):  # la raya ya la abrió: «—No subió —dijo—. Se quedó en el andén.»
            nueva = nueva[1:].lstrip()
        if not lleva and nueva and not narra and _pierde_la_raya(nueva, frase):
            nueva = f"—{nueva}"
        abria = _acaba_hablando(frase) and not lleva
        sin_su_raya = parrafo if not nueva and (abria or sin_su_raya == parrafo) else None
        if marca and nueva and not DE_LISTA.match(nueva):
            nueva = marca[0] + nueva
        habla = DE_QUIEN.match(frase)
        if habla and nueva and not DE_QUIEN.match(nueva):
            nueva = habla[0] + nueva
        if nueva != frase:
            nueva = _coser(nueva, frase, parrafos[parrafo], [otra for n, otra in frases if n == parrafo])
        # Sin su punto se pega a la siguiente: «un poco de levadura La harina es…»
        parrafos[parrafo].append(con_punto(nueva) if ACABA.search(frase) else nueva)
    quedan = [_abrir(" ".join(filter(None, frases))) for frases in parrafos if any(frases) or not frases]
    return numerar(_sin_huecos("\n".join(quedan)))


def _acaba_hablando(texto):
    """Si al acabar habla el personaje y no el narrador: «—No —dijo él—. Ven.», y no «—No —dijo él. Se fue.»"""
    return texto.startswith("—") and texto.count("—") % 2 == 1


def _lo_hace_alguien_de_aqui(nueva, frases):
    """«Inés cerró el bolso», si Inés está ahí haciendo cosas: lo cuenta el narrador. De quien está delante no se habla así."""
    dice = QUIEN_HACE.match(nueva)
    if not dice or not DICE_ALGO.search(dice["que"]):
        return False
    suyas = [QUIEN_HACE.match(frase) for _, frase in frases]
    return any(una and una["quien"] == dice["quien"] and DICE_ALGO.search(una["que"]) for una in suyas)


def _pierde_la_raya(nueva, frase):
    """De «—No es solo eso, Mateo.» a «Eso es solo una parte, Mateo.»: sigue diciéndolo él."""
    if not frase.startswith("—") or nueva[0] in "—«":
        return False
    return frase.count("—") == 1 or bool(CON_QUIEN.match(f"—{nueva}"))


def _abrir(parrafo):
    """Si se ha ido la réplica con la que empezaba, lo que queda del narrador es una frase suya, y lo que se dice va detrás y con
    su raya: si no, no se sabe quién habla. Y si se ha ido la que venía detrás, el narrador no cierra su raya."""
    acaba = SIN_SEGUIR.match(parrafo)
    if acaba and DICE_ALGO.search(acaba["inciso"]):  # «—Fui a la casa —la de siempre—.» está bien
        parrafo = f"{acaba[1]}."
    suelta = SIN_ABRIR.match(parrafo)
    if not suelta:
        return parrafo
    dicho = parrafo[suelta.end() :]
    return f"{suelta[1]}." + (f"\n\n—{dicho[0].upper()}{dicho[1:]}" if dicho else "")


def _coser(nueva, frase, antes, parrafo):
    """Una frase cambiada, en el sitio de la que había. Un modelo pequeño vuelve a poner delante la réplica de antes, dice otra vez
    quién habla o se deja la raya y las comillas que cerraba la suya, y entonces ya no se sabe quién dice qué. `antes`: las que ya
    están puestas en su párrafo; se corrigen aquí si hace falta."""
    ultima = next((n for n in range(len(antes) - 1, -1, -1) if antes[n]), None)
    cierra = CIERRA.search(frase)
    solo_cierra = cierra and frase.count(cierra[0][0]) == 1 and (cierra[0][0] == "—" or "«" not in frase)
    if not nueva:
        if solo_cierra and ultima is not None:
            antes[ultima] = antes[ultima].rstrip(".,") + cierra[0]
        return nueva
    if ultima is not None and _replica(nueva) and _replica(nueva) == _replica(antes[ultima]) != _replica(frase):
        antes[ultima] = ""
    inciso = INCISO.search(nueva)
    if inciso and not INCISO.search(frase) and any(inciso[1] in otra for otra in parrafo if otra != frase):
        nueva = con_punto(nueva[: inciso.start()])
    if cierra and cierra[0][0] == "»":
        se_deja_algo = "»" not in nueva
    else:
        se_deja_algo = cierra and not CIERRA.search(nueva) and (frase.count("—") < CON_REPLICA or "—" in nueva[1:])
    return nueva.rstrip(".,—" if cierra[0][0] == "—" else ".,") + cierra[0] if se_deja_algo else nueva


def _replica(frase):
    """Lo que dice el personaje, sin quién lo dice: de «—No sé —dijo Ana», «No sé»."""
    return frase[1:].partition("—")[0].strip(" .,") if frase.startswith("—") else ""


def ya_dicha(nueva, prosa, frase):
    """Si lo que se pone en lugar de una frase ya está en otra parte del texto. Tres palabras pueden ser casualidad."""
    seguidas = [" ".join(re.findall(r"\w+", texto.lower())) for texto in (nueva, prosa.replace(frase, "·", 1))]
    return seguidas[0].count(" ") >= 3 and f" {seguidas[0]} " in f" {seguidas[1]} "


def numerar(texto):
    """Los pasos desde el 1 y seguidos, aunque el modelo los haya numerado mal o siga la cuenta de la parte anterior.
    Una frase entre dos pasos no corta la cuenta; un «1.» detrás de ella, sí: son otros pasos. Un número suelto no es un
    paso: en una novela, un párrafo puede empezar por «15.»."""
    lineas, va, seguido = texto.split("\n"), 0, False
    if sum(bool(DE_PASO.match(linea)) for linea in lineas) < 2:
        return texto
    for i, linea in enumerate(lineas):
        if paso := DE_PASO.match(linea):
            otra_lista = not seguido and re.match(r"\s*1[.)]\s", linea)
            va = 1 if otra_lista else va + 1
            lineas[i] = f"{va}. {linea[paso.end() :]}"
        seguido = bool(paso) or (seguido and not linea.strip())
    return "\n".join(lineas)


def en_pasos(texto):
    """Con su número delante, si el modelo ha puesto cada paso en su línea y se lo ha dejado. Un párrafo no es un paso."""
    if any(DE_LISTA.match(linea.strip()) for linea in texto.split("\n")):
        return texto
    trozos = texto.split("\n\n")
    for i, trozo in enumerate(trozos):
        lineas = [linea.strip() for linea in trozo.split("\n") if linea.strip()]
        if len(lineas) >= VARIOS_PASOS:
            trozos[i] = "\n".join(f"{n}. {linea}" for n, linea in enumerate(lineas, 1))
    return "\n\n".join(trozos)


def sin_su_numero(texto, parte):
    """Sin el número de la parte, si el modelo la empieza con él: en la 3, «3. Los zorros…», y no hay más pasos."""
    pasos = [linea for linea in texto.split("\n") if DE_PASO.match(linea)]
    suyo = re.compile(rf"{re.escape(str(parte))}[.)]\s+")
    return suyo.sub("", texto, count=1) if len(pasos) == 1 and suyo.match(texto) else texto


def sin_ecos(prosa):
    """Sin las frases que ya se han dicho tal cual: el modelo a veces se queda en bucle. Una corta solo sobra si está
    cerca de la otra, o si se repite junto con su vecina. En un diálogo, repetir es hablar: hace falta que se repita lo
    que dicen los dos, y que no sea «—¿Qué? —Nada.». Unos pasos se repiten («Deja reposar la masa»), pero no dos veces
    seguidas. De dos frases seguidas que dicen casi lo mismo, basta la que dice más; y la que empieza con otra de poco antes,
    entera, se queda con lo que añade."""
    dichas = [
        (frase, tuple(re.findall(r"\w+", DE_PASO.sub("", frase, count=1).lower()))) for _, frase in en_frases(prosa)
    ]
    # Dos frases seguidas; si son «No. No.» no cuentan
    parejas = [una + ("·",) + otra if len(una + otra) > 3 else None for (_, una), (_, otra) in zip(dichas, dichas[1:])]
    puestas, sobran = {}, {}
    for indice, (frase, palabras) in enumerate(dichas):
        antes = puestas.get(palabras)
        if antes is not None and DE_PASO.match(frase):
            if indice - antes == 1:
                sobran[indice] = ""
        elif antes is not None:
            habla = frase.startswith("—")
            suyas = [pareja for pareja in parejas[max(indice - 1, 0) : indice + 1] if pareja]
            de_dos = any(p in parejas[: indice - 1] and (not habla or len(p) > COPIA) for p in suyas)
            un_eco = not habla and len(palabras) >= 3 and indice - antes <= CERCA
            if de_dos or un_eco or len(palabras) >= COPIA:
                sobran[indice] = ""
        puestas[palabras] = indice
    for indice, ((una, suyas), (otra, de_otra)) in enumerate(zip(dichas, dichas[1:])):
        de_corrido = not any(DE_PASO.match(frase) or frase.startswith("—") for frase in (una, otra))
        if de_corrido and not {indice, indice + 1} & set(sobran) and _dicen_casi_lo_mismo(suyas, de_otra):
            sobran[indice if len(suyas) < len(de_otra) else indice + 1] = ""
    for indice, (frase, _) in enumerate(dichas):
        de_antes = [otra for otra, suyas in dichas[max(indice - CERCA, 0) : indice] if len(suyas) >= COPIA]
        calcada = next((otra for otra in de_antes if empieza_por(frase, otra)), None)
        if calcada and indice not in sobran and not DE_PASO.match(frase):
            sobran[indice] = lo_que_anade(frase, calcada)
    return sustituir(prosa, sobran) if sobran else prosa


def empieza_por(frase, otra):
    """Si la frase vuelve a decir la otra, entera, y sigue. En un diálogo, repetir es hablar."""
    suyas, de_otra = (re.findall(r"\w+", una.lower()) for una in (frase, otra))
    return bool(de_otra) and suyas[: len(de_otra)] == de_otra != suyas and "—" not in (frase[0], otra[0])


def lo_que_anade(frase, otra):
    """Lo que dice de más una frase que empieza por otra: de «Tomó el plano; suspiró», «Suspiró». Nada, si solo no se sostiene."""
    acaban = list(re.finditer(r"\w+", frase))[len(re.findall(r"\w+", otra)) - 1].end()
    queda = re.sub(r"^(?:y|e)\s+", "", frase[acaban:].lstrip(" ,;:."))
    return queda[0].upper() + queda[1:] if queda and _se_sostiene(queda) else ""


def _dicen_casi_lo_mismo(una, otra):
    """Ocho palabras seguidas iguales, casi todas las de la más corta están en la otra y no cambia ninguna cifra."""
    una_de_mas, otra_de_mas = set(una) - set(otra), set(otra) - set(una)
    comunes, menos = len(set(una) & set(otra)), min(len(set(una)), len(set(otra)))
    if comunes < CASI_TODAS * menos or any(palabra.isdigit() for palabra in una_de_mas | otra_de_mas):
        return False
    return bool(set(_trozos(una)) & set(_trozos(otra)))


def palabra_a_medias(frase, prosa):
    """Si trae un trozo de una palabra del texto: «la horm ya no es». Le pasa al modelo cuando se le pide no repetirla."""
    del_texto = set(re.findall(r"\w+", prosa.lower()))
    return any(
        len(palabra) >= A_MEDIAS and palabra[-1] not in "aeiouáéíóú" and entera.startswith(palabra)
        for palabra in set(re.findall(r"\w+", frase.lower())) - del_texto
        for entera in del_texto
        if len(entera) > len(palabra) + 1
    )


def cortadas(prosa):
    """Las frases con una palabra que se quedó a la mitad: «dice la horm ya no es». Solo las que no dejan duda."""
    palabras = set(re.findall(r"\w+", prosa.lower()))
    rotas = {
        palabra
        for palabra in palabras
        if len(palabra) >= A_MEDIAS
        and palabra[-1] in NO_ACABAN_ASI
        and any(entera.startswith(palabra) and entera != palabra for entera in palabras)
    }
    return [frase for _, frase in en_frases(prosa) if rotas & set(re.findall(r"\w+", frase.lower()))]


def sin_cabo(prosa):
    """Sin la última frase, si se quedó a medias."""
    return prosa if ACABA.search(prosa) else prosa[: ACABADA.match(prosa).end()].rstrip()


def _con_su_raya(parrafo):
    """Un párrafo del modelo, con cada voz que irrumpe en la narración en su propia línea y la raya en su sitio: escribe
    «Se paró. —Ven— dijo.» donde va «—Ven —dijo.» en otra línea. Tras una frase con raya solo se corta si la nueva dice
    quién habla: si no, puede ser del mismo."""
    lineas = [[]]
    for frase in FIN_DE_FRASE.split(parrafo):
        frase = RAYA_DE_MAS.sub(r"\1", RAYA_PEGADA.sub(r"\1 —", frase))
        seguido = " ".join(lineas[-1])
        # «—Usted conoce cada nota. —Julián puso la foto delante—. Dígame si lo vendió.» lo dice todo el mismo
        un_inciso = _acaba_hablando(seguido) and UN_INCISO.match(frase)
        if (
            frase.startswith("—")
            and seguido
            and not un_inciso
            and ("—" not in lineas[-1][-1] or CON_QUIEN.match(frase))
        ):
            lineas.append([])
        lineas[-1].append(frase)
    return "\n\n".join(_abrir(" ".join(frases)) for frases in lineas)


def _sin_huecos(texto):
    return re.sub(r"\n{3,}", "\n\n", texto).strip()


# Encontrar la frase de la que habla un aviso


def localizar(prosa, cita, motivo=""):
    """Los índices (en en_frases(prosa)) de las frases que toca una cita: un trozo literal, con «…» en los bordes, o
    una lista de palabras sueltas («lentamente, finalmente»). Vacío si no se encuentra."""
    seguidas = [" ".join(MARCA.sub("", frase).split()) for _, frase in en_frases(prosa)]
    buscado = " ".join(
        MARCA.sub("", cita or "").strip().strip("….").strip().split()
    )  # el punto se lo puede haber puesto el programa
    if not buscado:
        return []
    donde = " ".join(seguidas).find(buscado)
    if donde >= 0:
        return _que_toca(seguidas, donde, donde + len(buscado), motivo)
    palabras = [palabra.strip() for palabra in buscado.split(",") if palabra.strip()]
    if len(palabras) > 1 and all(len(palabra.split()) <= 3 for palabra in palabras):
        alguna = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, palabras))})(?!\w)", re.I)
        return [indice for indice, frase in enumerate(seguidas) if alguna.search(frase)]
    return []


def _que_toca(seguidas, desde, hasta, motivo):
    """Las frases que ocupan ese trozo. Las citas llevan algo de contexto: una vecina solo cuenta si entra buena parte
    de ella. Si el motivo dice qué falla («andén» sale dos veces), solo las que lo contienen."""
    solape, inicio = {}, 0
    for indice, frase in enumerate(seguidas):
        solape[indice] = min(inicio + len(frase), hasta) - max(inicio, desde)
        inicio += len(frase) + 1
    tocadas = [indice for indice, letras in solape.items() if letras > 0]
    dichas = [dicha.lower() for dicha in re.findall(r"«([^»]{2,60})»", motivo or "")]
    return (
        [indice for indice in tocadas if any(dicha in seguidas[indice].lower() for dicha in dichas)]
        or [indice for indice in tocadas if solape[indice] >= min(len(seguidas[indice]) * 0.6, 30)]
        or [max(solape, key=solape.get)]
    )


# Copias de otra escena


def copiadas(prosa, otras):
    """Las frases de la prosa que entran en ocho palabras seguidas iguales a las de otra escena: [(frase, escena)]. Lo que va
    entre comillas no cuenta: el título de un documento sale igual cada vez que se cita."""
    dichas = {}
    for escena, texto in otras.items():
        for trozo in _trozos(_sin_lo_citado(texto)):
            dichas.setdefault(trozo, escena)
    todas = [frase for _, frase in en_frases(prosa)]
    palabras = [(palabra, n) for n, frase in enumerate(todas) for palabra in _sin_lo_citado(frase)]
    halladas = {}  # el trozo puede ocupar varias frases cortas
    for i, trozo in enumerate(_trozos([palabra for palabra, _ in palabras])):
        if trozo in dichas:
            for _, n in palabras[i : i + COPIA]:
                halladas.setdefault(n, dichas[trozo])
    return [(todas[n], escena) for n, escena in sorted(halladas.items())]


def _sin_lo_citado(texto):
    return re.findall(r"\w+|«»", ENTRE_COMILLAS.sub("«»", texto).lower())


def repetidas(prosa):
    """Las frases que vuelven a decir, con ocho palabras seguidas iguales, lo que ya ha dicho otra de antes."""
    dichas, salida = set(), []
    for _, frase in en_frases(prosa):
        suyos = set(_trozos(re.findall(r"\w+", frase.lower())))
        if suyos & dichas:
            salida.append(frase)
        dichas |= suyos
    return salida


def sin_repetidas(prosa, frases):
    """La prosa sin esas frases. La única que lleva una cita se queda: sin ella, no se sabría de dónde sale."""
    todas, sobran = [frase for _, frase in en_frases(prosa)], {}
    for n in reversed([n for n, frase in enumerate(todas) if frase in frases]):
        quedan = " ".join(frase for otra, frase in enumerate(todas) if otra != n and otra not in sobran)
        if all(marca in quedan for marca in re.findall(r"\[[^\]]+\]", todas[n])):
            sobran[n] = ""
    return sustituir(prosa, sobran) if sobran else prosa


def _trozos(palabras):
    """Todas las tiras de ocho palabras seguidas, en orden."""
    return [" ".join(palabras[i : i + COPIA]) for i in range(len(palabras) - COPIA + 1)]


# Hablar con el modelo


def para_el_modelo(hallazgo, historia):
    """Un hallazgo de la revisión dicho para el que escribe: sin la sintaxis de las anotaciones (que acabaría copiada
    en la prosa), y con la cita como sitio que arreglar cuando el arreglo cabe en esa frase."""
    tipo, motivo, cita = hallazgo.get("tipo"), hallazgo.get("motivo", ""), hallazgo.get("cita") or None
    hecho = re.search(r"«([^»]+)»", motivo)
    if tipo in ("sin anotar", "se adelanta") and hecho:
        sobra = hecho[1] if tipo == "se adelanta" else frases.de_linea(hecho[1], historia)
        motivo = (
            f"Esta frase cuenta algo que no toca en esta escena ({sobra}): que no "
            "lo cuente, como mucho que lo insinúe; si sobra, devuélvela vacía."
        )
    elif tipo == "auditor" and hecho:
        falta = frases.de_linea(hecho[1], historia)
        motivo, cita = f"La escena tiene que contar esto y no queda claro: {falta}.", None
    elif tipo == SIN_RESPONDER and hecho:
        *_, sabido = re.findall(r"«([^»]+)»", motivo)  # la respuesta, si el plan la da
        motivo, cita = f"Al acabar la escena se tiene que saber esto, y no queda claro: {sabido}", None
    elif tipo == EN_EL_AIRE and hecho:
        motivo = (
            f"Esta frase plantea un misterio que el libro no va a resolver ({hecho[1]}): cuéntalo sin él, sin «alguien» y sin dar a "
            "entender que hay alguien detrás; si sobra, devuélvela vacía."
        )
    elif tipo == "repetición":  # si no, la piedra acaba siendo «el mineral», y la atracción, «el magnetismo»
        motivo += SIN_SINONIMOS
    return {"motivo": motivo, "cita": cita, "se_queda": tipo in (*estilo.COMO_SUENA, ERRATA)}


def limpiar_prosa(texto):
    """Solo la prosa: fuera títulos, números de escena, separadores, anotaciones, negritas y el razonamiento."""
    texto = re.sub(r"(?s)<think>.*?</think>", "", texto or "")
    texto = re.sub(r"\[\[[^\]]*\]\]", "", texto)
    texto = "\n".join(linea.rstrip() for linea in texto.strip().split("\n") if not _no_es_prosa(linea.strip()))
    texto = re.sub(r"\*\*(.+?)\*\*", r"\1", OTRO_ALFABETO.sub("", texto))
    texto = re.sub(r"(?<=\S)[ \t]{2,}", " ", re.sub(r"(?m)^— +(?=[\w¿¡«])", "—", texto))
    texto = "\n".join(linea.replace("*", "") if linea.count("*") % 2 else linea for linea in texto.split("\n"))
    texto = SIN_MAYUSCULA.sub(lambda m: m[0].upper(), _sin_dobles(_con_e_y_con_u(texto)))
    return _sin_huecos("\n".join(map(_con_su_raya, texto.split("\n"))))


def dialogo_aparte(prosa):
    """Cada réplica, en su párrafo. Con un solo salto de línea, al verla o al exportarla se pegaba a la frase de antes."""
    lineas = prosa.split("\n")
    salida = lineas[:1]
    for antes, linea in zip(lineas, lineas[1:]):
        if antes.strip() and linea.strip() and (antes.startswith("—") or linea.startswith("—")):
            salida.append("")
        salida.append(linea)
    return "\n".join(salida)


def con_punto(frase):
    """La frase, acabada: con su punto si no lo llevaba."""
    frase = frase.strip()
    return frase if not frase or ACABA.search(frase) else f"{frase.rstrip(' ,;:')}."


def se_echaria_en_falta(prosa, indice):
    """Si la frase siguiente la señala: sin la primera, «Esta atracción ocurre gracias a la gravedad» no se sabe cuál es."""
    todas = en_frases(prosa)
    return indice + 1 < len(todas) and bool(APUNTA_ATRAS.match(todas[indice + 1][1]))


def sin_la_cola(frase):
    """La frase sin lo último que se le ha pegado, cada vez más corta: «Murió en Jaén, donde vivió siempre.» → «Murió en
    Jaén.». Es donde un modelo pequeño añade lo que se inventa."""
    comas = [m.start() for m in re.finditer(r",?\s[ye](?=\s)|[,;:](?=\s)", frase)]
    return [con_punto(frase[:coma]) for coma in reversed(comas) if _se_sostiene(frase[:coma])]


def _se_sostiene(trozo):
    """Si tiene su verbo: «Las nietas, a quienes enseñó a coser» no lo tiene, porque ese es de la explicación."""
    return any(DICE_ALGO.search(parte) for parte in re.split(r"[,;:]\s", trozo) if not EXPLICA.match(parte))


def _con_e_y_con_u(texto):
    """«Vive en Lugo e imparte talleres», «plata u oro»: al modelo se le olvida."""
    texto = re.sub(r"\by (?=(?:[iIíÍ]|[hH][iIíÍ])(?![aeo]))", "e ", texto)
    return re.sub(r"\bo (?=[hH]?[oOóÓ])", "u ", texto)


def _sin_dobles(texto):
    """«Tengo que que esto llegue»: al cambiar media frase, se queda la palabra de antes."""
    return re.sub(r"\b(que|de|del|la|el|los|las|un|una|en|con|por|su|sus|se|a|y) \1\b", r"\1", texto)


def _no_es_prosa(linea):
    return bool(
        linea.startswith("::")
        or ESTRUCTURA.match(linea)
        or SEPARADOR.fullmatch(linea.replace(" ", ""))
        or (TITULO.match(linea) and len(linea) < 80)
    )

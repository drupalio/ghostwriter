"""La prosa en números: ritmo, claridad, vocabulario y sonido. Sin IA: es contar.

Un número no dice si está bien: dice dónde mirar. Por eso cada medida de una escena va con la del texto entero, y lo que
se señala lleva su frase. Los tópicos, las muletillas y las repeticiones los busca `estilo.py`.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter, defaultdict

from ghostwriter.manuscrito.prosa import PALABRA, frases, prosa
from ghostwriter.revision.estilo import VACIAS, Escena
from ghostwriter.verso.rima import CONSONANTE, como_suena, riman
from ghostwriter.verso.silabas import ATONAS, es_adverbio, silabas

POR_MINUTO = 230  # palabras que lee un adulto en silencio
VENTANA = 100  # palabras: la variedad se mira de cien en cien, para que no dependa de lo largo que sea el texto
# Escala INFLESZ (Barrio-Cantalejo, 2008) del índice de Szigriszt-Pazos: de qué valor en adelante, cómo se lee
CLARIDAD = ((80, "muy fácil"), (65, "bastante fácil"), (55, "normal"), (40, "algo difícil"), (0, "muy difícil"))
GERUNDIO = re.compile(r"(?:ando|iendo|yendo)(?:me|te|se|nos|os|l[aeo]s?)*$")
NO_SON_GERUNDIOS = {"cuando", "blando", "bando", "mando", "fernando", "comando", "contrabando", "estupendo"}
# Verbos que valen para todo: a menudo hay uno más preciso
COMODINES = set(
    """es son era eran fue fueron ser está están estaba estaban estuvo hay había hubo tiene tienen tenía tenían tuvo
    hace hacen hacía hacían hizo hicieron pone ponen puso pusieron da dan daba dio dieron""".split()
)
LARGA = 40  # palabras: una frase así hay que leerla dos veces
CERCA = 9  # palabras: a esta distancia, dos que riman se oyen
RAICES = re.compile(r"(as|os|es|a|o|s)$")  # sin género ni número: «sombra» y «sombras» son la misma


def analizar(textos, ident, nombres=()):
    """`textos`: {escena: su texto}. Las medidas de una y, al lado, las del texto entero."""
    aqui, todo = textos[ident], "\n\n".join(textos.values())
    return {
        "medidas": _medidas(aqui, nombres),
        "de_todo": _medidas(todo, nombres),
        "frases": [{"palabras": largo, "cita": frase} for frase, largo in _con_su_largo(aqui)],
        "mas_usadas": mas_usadas(aqui, nombres),
        "sonido": _sonido(aqui),
        "escenas": [_resumen(una, texto) for una, texto in textos.items()],
    }


def _con_su_largo(texto):
    """[(frase, sus palabras)]. Un diálogo y lo que le sigue en otro párrafo no son la misma frase."""
    parrafos = re.split(r"\n\s*\n", prosa(texto))
    return [(frase, len(PALABRA.findall(frase))) for parrafo in parrafos for frase in frases(parrafo)]


def _medidas(texto, nombres):
    escena = Escena(texto, nombres, None)
    palabras = [palabra.lower() for palabra in PALABRA.findall(escena.texto)]
    largos = [largo for _, largo in _con_su_largo(texto)]
    cuantas = len(palabras) or 1
    mil = lambda van: round(1000 * van / cuantas, 1)
    media = statistics.mean(largos) if largos else 0
    claridad = _claridad(palabras, len(largos))
    return {
        "palabras": len(palabras),
        "minutos": round(len(palabras) / POR_MINUTO, 1),
        "frases": len(largos),
        "media_frase": round(media, 1),
        # cuánto cambian de largo las frases: por debajo de 0,35 suena a tambor
        "variacion": round(statistics.pstdev(largos) / media, 2) if media else 0,
        "largas": sum(largo >= LARGA for largo in largos),
        "claridad": claridad,
        "se_lee": next(dice for desde, dice in CLARIDAD if (claridad or 0) >= desde) if largos else None,
        "dialogo": round(100 * escena.en_dialogo() / cuantas),
        "distintas": _variedad(palabras),
        "mente": mil(sum(map(es_adverbio, palabras))),
        "gerundios": mil(sum(map(_es_gerundio, palabras))),
        "comodines": mil(sum(palabra in COMODINES for palabra in palabras)),
    }


def _claridad(palabras, frases_que_hay):
    """El índice de Szigriszt-Pazos, de 0 (muy difícil) a 100."""
    if not palabras or not frases_que_hay:
        return None
    de_silabas = sum(len(silabas(palabra)) for palabra in palabras)
    indice = 206.835 - 62.3 * de_silabas / len(palabras) - len(palabras) / frases_que_hay
    return max(0, min(100, round(indice)))


def _variedad(palabras):
    """Cuántas palabras distintas hay de cada cien; None si no llega a cien."""
    if len(palabras) < VENTANA:
        return None
    trozos = [palabras[desde : desde + VENTANA] for desde in range(0, len(palabras) - VENTANA + 1, VENTANA // 2)]
    return round(statistics.mean(len(set(trozo)) for trozo in trozos))


def _es_gerundio(palabra):
    return bool(GERUNDIO.search(palabra)) and palabra not in NO_SON_GERUNDIOS


def mas_usadas(texto, nombres):
    """Las doce palabras con contenido que más salen, si salen más de una vez."""
    propias = {palabra.lower() for nombre in nombres for palabra in PALABRA.findall(nombre)}
    veces, escritas = Counter(), defaultdict(Counter)
    for palabra in PALABRA.findall(prosa(texto).lower()):
        if len(palabra) > 3 and palabra not in VACIAS | COMODINES | propias | ATONAS:
            raiz = RAICES.sub("", palabra)
            veces[raiz] += 1
            escritas[raiz][palabra] += 1
    return [
        {"palabra": escritas[raiz].most_common(1)[0][0], "veces": cuantas}
        for raiz, cuantas in veces.most_common(12)
        if cuantas > 1
    ]


def _resumen(ident, texto):
    medidas = _medidas(texto, ())
    return {"escena": ident, **{cual: medidas[cual] for cual in ("palabras", "media_frase", "claridad", "dialogo")}}


# Cómo suena: rimas sin querer y sílabas que tropiezan


def _sonido(texto):
    return [{"motivo": motivo, "cita": frase} for frase, _ in _con_su_largo(texto) for motivo in _tropiezos(frase)]


def _tropiezos(frase):
    dichas = [palabra.lower() for palabra in PALABRA.findall(frase)]
    rimas = _rimas_sin_querer(dichas)
    if rimas:
        yield f"Riman sin querer: {', '.join(f'«{palabra}»' for palabra in rimas)}"
    for una, otra in zip(dichas, dichas[1:]):
        if una != otra and len(silabas(una)) > 1 and len(silabas(otra)) > 1 and silabas(una)[-1] == silabas(otra)[0]:
            yield f"Tropieza al leerlo en voz alta: «{una} {otra}»"


def _rimas_sin_querer(dichas):
    """Tres palabras muy cerca con la misma rima. Dos es lo normal: media lengua acaba en -ado o en -aba."""
    grupos = defaultdict(list)
    for lugar, palabra in enumerate(dichas):
        if len(palabra) > 3 and palabra not in ATONAS:
            grupos[como_suena(palabra)].append((lugar, palabra))
    for grupo in grupos.values():
        for primera, _, ultima in zip(grupo, grupo[1:], grupo[2:]):
            distintas = list(dict.fromkeys(palabra for lugar, palabra in grupo if primera[0] <= lugar <= ultima[0]))
            if ultima[0] - primera[0] <= CERCA and len(distintas) > 2 and riman(*distintas[:2]) == CONSONANTE:
                return distintas
    return []

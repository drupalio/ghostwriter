"""Las imágenes que vuelven de escena en escena con otras palabras: «dejó la hoja sobre la mesa», «puso la hoja en la mesa».

Los ecos de `estilo.py` son trozos iguales. Aquí basta con que dos palabras se junten en una frase del narrador, y que pase
en muchas escenas. Se mide sin IA: en una novela escrita por un modelo local salían 117 frases así; en las dos de ejemplo, ninguna.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations

from ghostwriter.manuscrito.prosa import PALABRA, lo_que_narra, lo_que_se_dice, narracion, prosa
from ghostwriter.revision.estilo import VACIAS

GASTADA, CANSA = 3, 5  # escenas en las que ya ha salido
A_LA_VEZ = 10  # las que se le recuerdan a quien escribe
DE_CADA_PALABRA = 2  # si no, todas serían de la misma hoja
CORTA, RAIZ = 4, 5  # letras: las palabras que cuentan, y con cuántas se reconocen «deslizó» y «deslizar»
PEGADAS = 2  # palabras de distancia: «libro de guardias»
LO_DICEN = 2  # escenas en las que un personaje lo llama así
ULTIMAS, EN_CASI_TODAS = 4, 3  # de las cuatro últimas escenas, en tres
DE_SIEMPRE = 12  # las que se le dicen a quien escribe
ES_UN_VERBO = re.compile(r"(?:ó|[aá]ndo(?:se|lo|la)?|[ié]ndo(?:se|lo|la)?|aban?|ían?|aron|ieron|[aei]r)$")
NOMBRE_PROPIO = re.compile(r"(?<=[\w,;:'\"-] )[A-ZÁÉÍÓÚÑ]\w+")  # con mayúscula sin empezar la frase: «Ferrán», «Madrid»
PLURAL = re.compile(r"(?:es|s)$")
NO_DICEN = VACIAS | set("llevaba llevaban quedó quedaron volvió volvieron años parecía parecían".split())
DE_RELLENO = set(
    """frente adelante atrás vista paso pasos lado espacio punto medio parte manera forma centro fondo hizo tres nuevo nueva solo apenas
    bajo""".split()
)


@dataclass
class Imagen:
    palabras: tuple = ()  # las dos, como se escribieron la última vez
    escenas: dict = field(default_factory=dict)  # en cuáles ha salido: {escena: si iban pegadas}


def gastadas(prosas, historia):
    """{pareja: Imagen}, de la que más vuelve a la que menos. `prosas`: {escena: texto}."""
    vistas = {}
    for escena, texto in prosas.items():
        for frase, raices in _del_narrador(texto, historia):
            for pareja in combinations(sorted(raices), 2):
                imagen = vistas.setdefault(pareja, Imagen())
                primera, segunda = sorted(raices[raiz] for raiz in pareja)
                imagen.palabras = primera[1], segunda[1]
                imagen.escenas[escena] = segunda[0] - primera[0] <= PEGADAS or _es_de(primera[1], segunda[1], frase)
    objetos, nombres = set(_raices(" ".join(historia.objetos))), _como_se_llaman(prosas)
    vuelven = {
        pareja: imagen
        for pareja, imagen in vistas.items()
        if len(imagen.escenas) >= GASTADA
        and not (objetos & set(pareja) and _es_su_nombre(imagen))
        and not objetos >= set(pareja)  # el billete está en la maleta: eso no es una imagen
        and pareja not in nombres
    }
    return dict(sorted(vuelven.items(), key=lambda una: -len(una[1].escenas)))


def _es_su_nombre(imagen):
    """El «libro de guardias» se llama así: siempre van juntas. «La hoja sobre la mesa» es otra cosa."""
    return sum(imagen.escenas.values()) > len(imagen.escenas) / 2


def _es_de(una, otra, frase):
    """«El papel de la venta» es un nombre, aunque haya dos palabras en medio. «La hoja sobre la mesa», no."""
    return bool(re.search(rf"\b{una} del? (?:las?|los|el)? ?{otra}\b", frase, re.IGNORECASE))


def _como_se_llaman(prosas):
    """Las parejas que los personajes dicen en voz alta, juntas y en más de una escena: «galería norte», «informe técnico». Es como se
    llaman las cosas, y para no repetirlo escribía «el túnel del norte». Un gesto («los nudillos blancos») no lo dice nadie."""
    dichas = {}
    for escena, texto in prosas.items():
        for trozo in re.split(r"[.!?…,;:\n]", lo_que_se_dice(prosa(texto))):
            for (una, (n, _)), (otra, (m, _)) in combinations(sorted(_raices(trozo).items()), 2):
                if abs(n - m) <= PEGADAS:
                    dichas.setdefault((una, otra), set()).add(escena)
    return {pareja for pareja, escenas in dichas.items() if len(escenas) >= LO_DICEN}


def recordar(imagenes):
    """Las más vistas, para decírselas a quien escribe: [«hoja» y «mesa», …]."""
    veces, salida = Counter(), []
    for pareja, imagen in imagenes.items():
        if len(salida) < A_LA_VEZ and all(veces[raiz] < DE_CADA_PALABRA for raiz in pareja):
            veces.update(pareja)
            salida.append(decir(imagen))
    return salida


def de_siempre(prosas, historia):
    """Las palabras sueltas que salen en casi todas las últimas de `prosas`: «dedos», «madera», «nudillos». Un modelo local vuelve a ellas
    pase lo que pase. Los verbos no: sin «miró» no se cuenta nada."""
    ultimas, veces, dichas = list(prosas.values())[-ULTIMAS:], Counter(), {}
    de_que_va = [
        *historia.secretos.values(),
        *historia.hilos.values(),
    ]  # en un libro sobre un derrumbe, «derrumbe» tiene que salir
    del_libro = set(_raices(" ".join([*historia.personajes, *historia.lugares, *historia.objetos, *de_que_va])))
    del_libro |= {raiz for pareja in _como_se_llaman(prosas) for raiz in pareja}
    for texto in ultimas:
        suyas = {
            raiz: palabra
            for raiz, (_, palabra) in _raices(narracion(prosa(texto))).items()
            if raiz not in del_libro and palabra not in DE_RELLENO and not ES_UN_VERBO.search(palabra)
        }
        veces.update(suyas.keys())
        dichas.update(suyas)
    return [dichas[raiz] for raiz, cuantas in veces.most_common() if cuantas >= EN_CASI_TODAS][:DE_SIEMPRE]


def sin_las_de(palabras, texto):
    """Las que no hacen falta para contar un texto: si en la escena se rompe una mesa, «mesa» tiene que salir."""
    return [palabra for palabra in palabras if not sale_en(palabra, texto)]


def sale_en(que, texto):
    """Si un texto nombra una cosa, en singular o en plural."""
    return bool(set(_raices(que.replace("_", " "))) & set(_raices(texto)))


def lo_que_describe(imagen, descripciones):
    """La descripción de la que salen sus dos palabras: «cuero» y «marrón» no son una imagen gastada, son cómo es la maleta."""
    suyas = set(_raices(" ".join(imagen.palabras)))
    return next((una for una in descripciones if suyas <= set(_raices(una))), None)


def muy_vistas(prosas, historia):
    """Las que ya cansan en el libro entero, para que las vea el autor."""
    return [imagen for imagen in gastadas(prosas, historia).values() if len(imagen.escenas) >= CANSA][:A_LA_VEZ]


def decir(imagen):
    return f"«{imagen.palabras[0]}» y «{imagen.palabras[1]}»"


def que_vuelven(texto, imagenes, historia):
    """[(frase, Imagen)]: las frases de una escena que repiten una imagen gastada, con la más vista de las suyas."""
    salida = []
    for frase, raices in _del_narrador(texto, historia):
        suyas = [imagenes[pareja] for pareja in combinations(sorted(raices), 2) if pareja in imagenes]
        if suyas:
            salida.append((frase, max(suyas, key=lambda imagen: len(imagen.escenas))))
    return salida


def _del_narrador(texto, historia):
    """[(frase, sus raíces)], sin lo que dicen los personajes ni los nombres propios."""
    nombres = set(_raices(" ".join([*historia.personajes, *historia.lugares])))
    for frase, narrada in lo_que_narra(texto):
        de_aqui = nombres | set(_raices(" ".join(NOMBRE_PROPIO.findall(narrada))))
        yield frase, {raiz: donde for raiz, donde in _raices(narrada).items() if raiz not in de_aqui}


def _raices(texto):
    """{raíz: (en qué puesto, la palabra)}"""
    return {
        PLURAL.sub("", palabra)[:RAIZ]: (n, palabra)
        for n, palabra in enumerate(PALABRA.findall(texto.lower()))
        if len(palabra) >= CORTA and palabra not in NO_DICEN
    }

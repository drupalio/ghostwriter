"""Un verso a medida. Un modelo pequeño no sabe contar sílabas ni rimar; proponer, sí. Así que propone muchos, cada vez
con otro comienzo, y el motor se queda con los que miden, riman y no repiten. De esos, el modelo tira los que no son
español (juzgar se le da mejor que escribir) y elige.

La rima no se le pide: se le impone. Antes de escribir escoge con qué palabra acabar, de las del diccionario, y la
gramática de la respuesta no le deja cerrar el verso con otra.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from ghostwriter.escritor.poema import textos
from ghostwriter.ia.esquemas import lista, obj, uno_de
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.verso import diccionario
from ghostwriter.verso.medida import ajustar
from ghostwriter.verso.rima import CONSONANTE, como_suena
from ghostwriter.verso.silabas import PALABRA, acentos, silabas

INTENTOS, BASTAN = 30, 4  # cuántos versos se le piden, y con cuántos buenos es suficiente
SE_OFRECEN, SE_ESCOGEN = 60, 15  # palabras que riman
POCAS = 4  # si las corrientes son menos, valen también las raras
# Las que tiene que haber para abrir una rima, y las de más por cada verso que después rime con ella
PARA_ABRIR, POR_CADA_UNO = 6, 3
EN_ASONANTE = 4  # veces más: hay muchas más donde elegir
COMIENZOS = tuple(
    """a al algo alguien antes aquel aquella así aún ayer bajo cada casi como con cuando de del desde después detrás donde
    el ella en entre era es esa ese esta está este fuera ha hace hacia hasta hay hoy la las le lo los luego mañana más me
    mi mientras mira nadie ni no nos nunca otra otro para pero por porque que queda quedan sabe se si sin sobre solo son
    su sus también tan te tiene toda todo tras tu un una unas unos va vuelve y ya yo""".split()
)
DISTINTOS = 12  # comienzos que se le ofrecen en cada intento
RECIENTES = 6  # versos que no pueden empezar igual que el nuevo
EN_SINGULAR = frozenset("el la un una este esta ese esa aquel aquella del al".split())
PALABRA_SUELTA = "[A-ZÁÉÍÓÚÑa-záéíóúñü][a-záéíóúñü]{0,11}"
FIN = "[.,;:?!]?"


@dataclass
class Hueco:
    """El sitio de un verso en el poema."""

    silabas: int
    encargo: str  # de qué va el poema
    guion: str  # de qué habla cada parte, con la suya señalada
    antes: list  # los versos que lleva
    despues: list = field(default_factory=list)  # los que siguen, si ya están
    con: str | None = None  # la palabra con la que tiene que rimar
    rima: str = CONSONANTE
    por_rimar: int = 0  # cuántos versos tendrán que rimar después con este
    cual: str = "el verso que sigue"
    peticion: str = ""  # lo que ha pedido el autor, si es un cambio
    viejo: str = ""  # el que había, que no vale otra vez

    @property
    def finales(self):
        return {_ultima(verso) for verso in [*self.antes, *self.despues]}

    def ya_acaba(self, palabra):
        """Si un verso acaba con ella o con su plural: «ruina» y «ruinas» no hacen dos rimas."""
        return _sin_ese(palabra) in map(_sin_ese, self.finales)


class TallerDelVerso:
    def __init__(self, modelo, azar, papel):
        """`papel`: quién es el modelo y cómo son sus versos. `bastan`: con cuántos buenos deja de pedir."""
        self.modelo, self.azar, self.papel, self.bastan = modelo, random.Random(azar), papel, BASTAN

    def hacer(self, hueco):
        """El mejor verso que encuentra para ese hueco. Si ninguno cumple, el que menos falla."""
        pedido = _pedido(hueco)
        finales = self._con_que_acabar(hueco, pedido)
        buenos, raros, casi = [], [], []
        vistos = {_solo_palabras(verso) for verso in [*hueco.antes, *hueco.despues, hueco.viejo]}
        conocidas = {palabra.lower() for palabra in PALABRA.findall(pedido)}
        for intento in range(INTENTOS):
            final = finales[intento % len(finales)] if finales else None
            verso = self._proponer(hueco, pedido, final)
            if not verso or _solo_palabras(verso) in vistos or not se_lee(verso, conocidas):
                continue
            vistos.add(_solo_palabras(verso))
            medido, licencia = ajustar(verso, hueco.silabas)
            if licencia is None or not _acaba_bien(verso, hueco):
                casi.append((_ultima(verso) in hueco.finales, abs(medido.silabas - hueco.silabas), verso))
                continue
            se_dice = _concuerda(verso) and self.modelo.bien_dicho(verso)
            (buenos if se_dice else raros).append((_lo_que_repite(verso, hueco) + bool(licencia), verso))
            if sum(not pega for pega, _ in buenos) >= self.bastan:
                break
        if buenos or raros:
            return self._elegir(hueco, buenos or raros)
        return min(casi)[-1] if casi else None

    def _con_que_acabar(self, hueco, pedido):
        """Las palabras con las que puede acabar, de la que mejor viene a la peor; ninguna si puede acabar en cualquiera."""
        if hueco.con:
            comunes, *otras = diccionario.rimas(hueco.con, hueco.rima)
        elif hueco.por_rimar and hueco.rima == CONSONANTE:  # abre una rima: que sea de las que tienen compañeras
            ya_suenan = {_sin_ese(como_suena(final)) for final in hueco.finales}
            comunes, otras = diccionario.con_muchas_rimas(_hacen_falta(hueco)), []
            comunes = [palabra for palabra in comunes if _sin_ese(como_suena(palabra)) not in ya_suenan]
        else:
            return []
        libres = [
            palabra for palabra in comunes if not hueco.ya_acaba(palabra) and len(silabas(palabra)) < hueco.silabas
        ]
        if len(libres) < POCAS:
            libres += [palabra for grupo in otras for palabra in grupo if not hueco.ya_acaba(palabra)][:SE_OFRECEN]
        if len(libres) > SE_OFRECEN:
            libres = self.azar.sample(libres, SE_OFRECEN)
        if len(libres) <= SE_ESCOGEN:
            return libres
        pide = pedido + textos.QUE_RIMA.format(palabras=", ".join(libres), cuantas=SE_ESCOGEN)
        esquema = obj(palabras={**lista(uno_de(libres), SE_ESCOGEN), "minItems": SE_ESCOGEN})
        elegidas = self.modelo.datos(self._mensajes(pide), esquema, 300, 0.3, self._semilla()).get("palabras")
        return list(dict.fromkeys(elegidas or libres[:SE_ESCOGEN]))

    def _proponer(self, hueco, pedido, final):
        recientes = {verso.split()[0].lower()[:4] for verso in [*hueco.antes[-RECIENTES:], *hueco.despues[:2]]}
        comienzos = self._comienzos([uno for uno in COMIENZOS if uno[:4] not in recientes])
        pide = pedido + (textos.CON_RIMA.format(final=final) if final else "")
        esquema = obj(verso={"type": "string", "pattern": _gramatica(hueco.silabas, comienzos, final)})
        dicho = self.modelo.datos(self._mensajes(pide), esquema, 80, 1.0, self._semilla()).get("verso")
        return " ".join(str(dicho or "").split())

    def _comienzos(self, valen):
        """Unos cuantos, cada uno con su letra: si varios empiezan por «a», el modelo siempre va por ahí."""
        por_letra = {uno[0]: uno for uno in self.azar.sample(valen, len(valen))}
        return self.azar.sample(list(por_letra.values()), min(DISTINTOS, len(por_letra)))

    def _elegir(self, hueco, buenos):
        """Entre los que menos se repiten, el que mejor sigue."""
        buenos.sort(key=lambda bueno: bueno[0])
        tope = buenos[0][0] + (len(buenos) < 3)
        mejores = [verso for pega, verso in buenos if pega <= tope][:BASTAN]
        if len(mejores) == 1:
            return mejores[0]
        lleva = "\n".join(hueco.antes[-6:]) or "(es el primer verso)"
        sigue = "\n\nDespués viene:\n" + "\n".join(hueco.despues[:2]) if hueco.despues else ""
        contexto = f"DE QUÉ HABLA:\n{hueco.guion}\n\nPOEMA:\n{lleva}{sigue}"
        pregunta = (
            f"¿Qué verso sigue mejor{f' y hace lo que pide el autor ({hueco.peticion})' if hueco.peticion else ''}?"
        )
        return mejores[self.modelo.cual(pregunta, contexto, mejores, textos.ELIGE)]

    def _mensajes(self, pide):
        return [{"role": "system", "content": self.papel}, {"role": "user", "content": pide}]

    def _semilla(self):
        return self.azar.randrange(1, 10**6)


def _pedido(hueco):
    pide = textos.LO_QUE_PIDE.format(peticion=hueco.peticion) if hueco.peticion else ""
    return _sin_peticion(hueco) + pide


def _sin_peticion(hueco):
    return textos.UN_VERSO.format(
        encargo=hueco.encargo,
        guion=hueco.guion,
        antes="\n".join(hueco.antes) or "(nada: este es el primer verso)",
        despues="\nLo que viene detrás de este verso:\n" + "\n".join(hueco.despues) + "\n" if hueco.despues else "",
        cual=hueco.cual,
        silabas=hueco.silabas,
        palabras=max(2, round(hueco.silabas / 1.9)),
    )


def _gramatica(mide, comienzos, final):
    """Lo único que el modelo puede contestar: un comienzo, unas cuantas palabras y, si hay que rimar, la que toca."""
    por_llenar = mide - (len(silabas(final)) if final else 0)
    pocas, muchas = max(0, round(por_llenar / 2.6) - 2), max(1, round(por_llenar / 1.4) - (2 if final else 1))
    acaba = f" {final}" if final else ""
    return f"^({'|'.join(comienzos)}) ({PALABRA_SUELTA},? ){{{pocas},{muchas}}}{PALABRA_SUELTA}{acaba}{FIN}$"


def _solo_palabras(verso):
    return " ".join(PALABRA.findall(llano(verso)))


def _ultima(verso):
    return PALABRA.findall(verso)[-1].lower()


def se_lee(verso, conocidas):
    """Todas sus palabras existen, o ya estaban en lo que ha contado el autor. Al modelo se le pegan: «porla ventana»."""
    dichas = PALABRA.findall(verso)
    return bool(dichas) and all(
        not acentos(palabra) or diccionario.existe(palabra) or palabra.lower() in conocidas for palabra in dichas
    )


def _concuerda(verso):
    """Si no hay un artículo en singular delante de un plural: «a la ruinas». Alguno bueno se pierde («la miras»), y no
    importa: hay más donde elegir."""
    palabras = [palabra.lower() for palabra in PALABRA.findall(verso)]
    return not any(
        antes in EN_SINGULAR and palabra.endswith("s") and acentos(palabra) and diccionario.existe(_sin_ese(palabra))
        for antes, palabra in zip(palabras, palabras[1:])
    )


def _sin_ese(palabra):
    return palabra[:-1] if palabra.endswith("s") else palabra


def _acaba_bien(verso, hueco):
    ultima = _ultima(verso)
    if ultima in hueco.finales or not acentos(ultima):
        return False
    if hueco.con or not hueco.por_rimar or hueco.rima == CONSONANTE:
        return True
    return len(diccionario.rimas(ultima, hueco.rima)[0]) >= EN_ASONANTE * _hacen_falta(hueco)


def _hacen_falta(hueco):
    return PARA_ABRIR + POR_CADA_UNO * hueco.por_rimar


def _lo_que_repite(verso, hueco):
    """Cuántas de sus palabras con peso ya están en el poema."""
    return len(_con_peso([verso]) & _con_peso([*hueco.antes, *hueco.despues]))


def _con_peso(versos):
    return {
        llano(palabra)
        for verso in versos
        for palabra in PALABRA.findall(verso)
        if acentos(palabra) and len(palabra) > 2
    }

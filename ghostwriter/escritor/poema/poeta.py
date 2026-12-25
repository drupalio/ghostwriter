"""Escribe un poema: primero un borrador libre, que es donde el modelo tiene hilo, y después cada verso a su medida.

En verso libre basta con el borrador: no hay nada que medir.
"""

from __future__ import annotations

import re

from ghostwriter.catalogo.piezas import CORTAR, ESCRIBIR, FRASEAR
from ghostwriter.escritor import encargo
from ghostwriter.escritor.poema import textos
from ghostwriter.escritor.poema.taller_del_verso import COMIENZOS, Hueco, TallerDelVerso
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje import instrucciones, sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.versos import LIBRE
from ghostwriter.manuscrito import anotaciones, versos
from ghostwriter.verso import formas
from ghostwriter.verso.rima import ultima_palabra

SEGUIDOS = 6  # versos: un poema sin estrofas se piensa de pocos en pocos
POR_TRAMO = 4
EN_VERSO_LIBRE = 10  # sílabas, más o menos
NO_ES_DEL_POEMA = re.compile(r"^\s*(#|```|\*\*.*\*\*\s*$|-{3,}|\*{3,}|(aquí|este es|título|poema)\b.*:)", re.I)
CASI_TODO = 0.6  # si hay que cambiar más versos que esto, se escribe entero
OTRO_LARGO = (  # lo que dice el autor, sin tildes -> por cuánto se multiplican los versos
    (re.compile(r"mas (?:corto|breve)|acort|recort|resum|demasiado largo"), 0.6),
    (re.compile(r"mas largo|alarg|a[ñn]ad|demasiado corto|otra estrofa"), 1.5),
)


class Poeta:
    CIERRA_ESTROFAS = False  # si la frase tiene que acabar con la estrofa, y no puede seguir en la de después

    def __init__(self, modelo, parte, decir, semilla):
        self.modelo, self.decir, self.semilla = modelo, decir, semilla
        historia, escena = parte.historia, parte.historia.escenas[parte.escena]
        self.titulo, self.forma, self.cuantos = escena.titulo, escena.forma, parte.versos
        self.plan = encargo.bloque(parte.ghost, parte.escena)
        otros = [otro.titulo for otro in historia.escenas.values() if otro is not escena]
        self.peticion = ""
        self.finales = set()  # los puestos de los versos que acaban su frase, si CIERRA_ESTROFAS
        self.genero = (historia.genero if self.forma else historia.genero.con("forma", LIBRE)).en(escena)
        self.encargo = self.de_que_va()
        if otros:
            self.encargo += self.genero.decir(f"\nEs parte de «{historia.titulo}», con otras escenas: ") + ", ".join(
                otros[:12]
            )
        self.papel = textos.ESCRIBE.format(reglas=" ".join(instrucciones.reglas(self.genero, FRASEAR)))
        self.taller = TallerDelVerso(modelo, semilla, self.papel)

    def de_que_va(self):
        """El encargo, contado al modelo."""
        de_que_va = self.plan.get("que_pasa")
        return self.genero.decir(f"La escena se titula «{self.titulo}».") + (
            f" Va de esto: {de_que_va}" if de_que_va else ""
        )

    def escribir(self):
        if self.forma is None:
            pide = instrucciones.con_reglas(textos.LIBREMENTE, self.genero, ESCRIBIR, CORTAR)
            return self._en_verso_libre(pide.format(encargo=self.encargo, versos=self.cuantos))
        pide = formas.para_escribir(self.forma, None if self.forma.una_basta else self.cuantos)
        self.decir("Pensando el poema, todavía sin medir…")
        return self._a_medida(pide, self._borrador(pide))

    def cambiar(self, texto, peticion):
        """El poema, con lo que pide el autor. Solo se tocan los versos que hacen falta."""
        suyos = versos.de_un_poema(texto, 0, len(texto))
        if not suyos:
            raise ErrorGhost("no queda ningún verso que cambiar: pide otra versión")
        dichos = [linea.texto for linea in suyos]
        self.peticion = peticion.rstrip(" .")
        cuantos = round(len(dichos) * self._cuanto_cambia())
        if self.forma is None:
            return self._cambiar_en_verso_libre(_en_estrofas(suyos), cuantos, len(dichos))
        pide = formas.para_escribir(self.forma, cuantos)
        otras_estrofas = len(dichos) != sum(map(len, pide))
        cambios = {} if otras_estrofas else self._que_versos(dichos)
        if not cambios or len(cambios) > CASI_TODO * len(dichos):
            self.decir("Para eso hay que volver a escribirlo entero.")
            # con el poema delante no sabe acortarlo: copia el principio y se deja el final
            return self._a_medida(pide, self._borrador(pide, _en_estrofas(suyos) if cuantos >= len(dichos) else ""))
        self.decir(f"Cambio {_nombrar(cambios)}; lo demás se queda como está.")
        guion = [cambios.get(n, dicho) for n, dicho in enumerate(dichos)]
        return self._a_medida(pide, guion, dichos, cambios)

    def _mensajes(self, pedido):
        return [{"role": "system", "content": self.papel}, {"role": "user", "content": pedido}]

    def _cuanto_cambia(self):
        return next((por for lo_dice, por in OTRO_LARGO if lo_dice.search(sintaxis.llano(self.peticion))), 1)

    # Con forma

    def _borrador(self, pide, estaba=""):
        """Lo que dice cada verso, sin medida. Si el modelo no lo acaba, con el encargo basta."""
        dichos = self._por_estrofas([len(una) for una in pide], pide[0][0].silabas, estaba)
        return [verso for estrofa in dichos for verso in estrofa]

    def _por_estrofas(self, largos, silabas, estaba=""):
        """Un poema sin medir con las estrofas justas, o [] si el modelo no lo acaba."""
        claves = [self._se_llama(n) for n in range(len(largos))]
        esquema = obj(**{clave: {**lista(TXT, largo), "minItems": largo} for clave, largo in zip(claves, largos)})
        cuantos = f"{largos[0]} versos"
        if len(largos) > 1:
            cuantos = f"{len(largos)} estrofas, de {', '.join(map(str, largos))} versos"
        pide = instrucciones.con_reglas(textos.BORRADOR, self.genero, ESCRIBIR)
        pedido = pide.format(encargo=self.encargo, cuantos=cuantos, palabras=max(2, round(silabas / 1.6)))
        if self.peticion:
            pedido += textos.ASI_ESTABA.format(poema=estaba) if estaba else ""
            pedido += textos.LO_QUE_PIDE.format(peticion=self.peticion)
        datos = self.modelo.datos(self._mensajes(pedido), esquema, 60 * sum(largos) + 200, 0.8, self.semilla + 1)
        dichos = [[str(verso).strip() for verso in datos.get(clave) or []] for clave in claves]
        return dichos if [len(estrofa) for estrofa in dichos] == largos else []

    def _se_llama(self, n):
        """Cómo se le nombra al modelo la estrofa de ese puesto."""
        return f"estrofa_{n + 1}"

    def _a_medida(self, pide, borrador, viejos=(), cambian=None):
        """El poema con sus versos medidos. `viejos`: los que ya tenía, si solo `cambian` algunos."""
        uno_a_uno = [uno for estrofa in pide for uno in estrofa]
        tramos = _tramos(pide)
        if self.CIERRA_ESTROFAS:
            self.finales = {sum(map(len, pide[: k + 1])) - 1 for k in range(len(pide))}
        faltan = range(len(uno_a_uno)) if cambian is None else sorted(cambian)
        escritos = [None if n in faltan else viejos[n] for n in range(len(uno_a_uno))]
        for n in faltan:
            viejo = viejos[n] if viejos else ""
            self._escribir_uno(n, uno_a_uno, escritos, self._guion(borrador, tramos, n), viejo)
        for n in self._los_que_fallan(escritos, faltan):  # con el poema entero delante, a veces sale
            antes, escritos[n] = escritos[n], None
            self.decir(f"El verso {n + 1} no cumple; pruebo otra vez.")
            self._escribir_uno(n, uno_a_uno, escritos, self._guion(borrador, tramos, n), antes)
            if n in self._los_que_fallan(escritos, [n]):
                escritos[n] = antes
        escritos = self._puntuar(escritos)
        salida, n = [], 0
        for estrofa in pide:
            salida.append("\n".join(escritos[n : n + len(estrofa)]))
            n += len(estrofa)
        return "\n\n".join(salida)

    def _escribir_uno(self, n, pide, escritos, guion, viejo):
        """Pone el verso `n`. `viejo`: el que había y no vale."""
        suyo = pide[n]
        suelto = suyo.rima == formas.SUELTO
        con = [k for k, otro in enumerate(pide) if not suelto and k != n and otro.rima == suyo.rima]
        ya = next((escritos[k] for k in con if escritos[k]), None)
        hueco = Hueco(
            suyo.silabas,
            self.encargo,
            guion,
            [verso for verso in escritos[:n] if verso],
            [verso for verso in escritos[n + 1 :] if verso],
            ultima_palabra(ya) if ya else None,
            self.forma.rima,
            0 if ya else len(con),
            self._cual_es(n, len(pide)),
            self.peticion,
            viejo,
        )
        verso = self.taller.hacer(hueco)
        if verso is None:
            raise ErrorGhost("el modelo no ha dado ningún verso que se entienda: vuelve a intentarlo")
        escritos[n] = verso
        self.decir(f"{n + 1} de {len(pide)}: {verso}")

    def _cual_es(self, n, cuantos):
        if n == cuantos - 1:
            return self.genero.decir("el último verso, el que cierra la escena")
        return "el último verso de la estrofa: la frase acaba en él" if n in self.finales else "el verso que sigue"

    def _guion(self, borrador, tramos, n):
        """El borrador, por partes y con la del verso `n` señalada."""
        if not borrador:
            return "(lo que dice el encargo)"
        lineas = []
        for k, (desde, hasta) in enumerate(tramos, 1):
            aqui = "   ← la que escribes ahora" if desde <= n < hasta and len(tramos) > 1 else ""
            lineas.append(f"{k}. {' / '.join(borrador[desde:hasta])}{aqui}")
        return "\n".join(lineas)

    def _los_que_fallan(self, escritos, entre):
        fallos = formas.repasar(escritos, self.forma).fallos
        return sorted({fallo.verso for fallo in fallos if fallo.verso in entre})

    def _que_versos(self, dichos):
        """{verso: lo que diría ahora}, de los que hay que tocar para hacer lo que pide el autor."""
        poema = "\n".join(f"{n}. {dicho}" for n, dicho in enumerate(dichos, 1))
        pedido = textos.QUE_VERSOS.format(poema=poema, peticion=self.peticion)
        numero = {"type": "integer", "minimum": 1, "maximum": len(dichos)}
        esquema = obj(cambios=lista(obj(verso=numero, diria=TXT), len(dichos)))
        cambios = self.modelo.datos(self._mensajes(pedido), esquema, 60 * len(dichos) + 200).get("cambios") or []
        return {uno["verso"] - 1: uno["diria"] for uno in cambios if 1 <= uno["verso"] <= len(dichos)}

    def _puntuar(self, dichos):
        """Cada verso llega con su mayúscula y su coma, sin saber cómo seguía: se ponen al final, con todo delante."""
        salida, empieza = [], True
        for n, (verso, sigue) in enumerate(zip(dichos, [*dichos[1:], None])):
            suyo = _sin_puntuar(verso)
            if empieza:
                suyo = suyo[0].upper() + suyo[1:]
            ahi_acaba = sigue is None or n in self.finales
            final = verso[-1] if verso[-1] in "?!" else "." if ahi_acaba else self._como_acaba(verso, sigue)
            salida.append(suyo + final)
            empieza = final in (*".?!",)
        return salida

    def _como_acaba(self, verso, sigue):
        contexto = f"VERSO: {_sin_puntuar(verso)}\nSIGUIENTE: {_sin_puntuar(sigue)}"
        finales = list(textos.FINALES)
        return finales[
            self.modelo.cual("¿Cómo acaba el verso?", contexto, list(textos.FINALES.values()), textos.COMO_ACABA)
        ]

    # En verso libre

    def _cambiar_en_verso_libre(self, poema, cuantos, eran):
        if cuantos >= eran:
            pedido = textos.CAMBIA_ENTERO.format(encargo=self.encargo, poema=poema, peticion=self.peticion)
            return self._en_verso_libre(pedido)
        self.decir(f"Lo escribo otra vez, con {cuantos} versos.")
        largos = [min(POR_TRAMO, cuantos - desde) for desde in range(0, cuantos, POR_TRAMO)]
        return "\n\n".join("\n".join(estrofa) for estrofa in self._por_estrofas(largos, EN_VERSO_LIBRE))

    def _en_verso_libre(self, pedido):
        self.decir("Escribiéndolo en verso libre…")
        dicho = self.modelo.texto(self._mensajes(pedido), max(600, 40 * self.cuantos), semilla=self.semilla + 1)
        return _limpio(dicho, self.titulo)


def _tramos(pide):
    """[(desde, hasta)]: las estrofas, y las muy largas, de cuatro en cuatro versos."""
    salida, n = [], 0
    for estrofa in pide:
        paso = POR_TRAMO if len(estrofa) > SEGUIDOS else len(estrofa)
        for desde in range(0, len(estrofa), paso):
            salida.append((n + desde, n + min(desde + paso, len(estrofa))))
        n += len(estrofa)
    return salida


def _en_estrofas(lineas):
    trozos = {}
    for linea in lineas:
        trozos.setdefault(linea.estrofa, []).append(linea.texto)
    return "\n\n".join("\n".join(trozo) for trozo in trozos.values())


def _limpio(dicho, titulo):
    """Lo que ha escrito el modelo, sin el título ni los comentarios que a veces pone."""
    lineas = [linea.strip() for linea in anotaciones.limpiar(dicho).strip().split("\n")]
    lineas = ["" if NO_ES_DEL_POEMA.match(linea) or linea.strip(' .«»"') == titulo else linea for linea in lineas]
    lineas = [re.sub(r"[*_]{1,3}", "", linea).strip() for linea in lineas]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)).strip()


def _sin_puntuar(verso):
    verso = verso.rstrip(" .,;:?!")
    return verso[0].lower() + verso[1:] if verso.split()[0].lower() in COMIENZOS else verso


def _nombrar(cuales):
    numeros = [str(n + 1) for n in sorted(cuales)]
    return f"el verso {numeros[0]}" if len(numeros) == 1 else f"los versos {', '.join(numeros[:-1])} y {numeros[-1]}"

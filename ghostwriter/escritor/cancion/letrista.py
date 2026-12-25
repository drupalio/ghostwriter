"""Escribe la letra de una canción: es un poema en el que la segunda estrofa se repite detrás de las demás.

Lo normal es pedírsela al modelo entera. Verso a verso, con su medida, tarda cincuenta veces más y pierde el hilo: solo se
hace si el autor pide una forma. Lo que dice el estribillo ya lo ha aprobado en el plan, así que el borrador no lo cambia.
"""

from __future__ import annotations

import re
from collections import Counter

from ghostwriter.catalogo.piezas import ESCRIBIR
from ghostwriter.escritor.cancion import textos
from ghostwriter.escritor.cancion.traduccion import lleva_estribillo
from ghostwriter.escritor.poema.poeta import Poeta
from ghostwriter.ia.esquemas import TXT, lista, obj
from ghostwriter.lenguaje import instrucciones
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.lenguaje.sintaxis import llano
from ghostwriter.manuscrito import estribillo

SU_PUESTO = 1  # detrás de la primera estrofa
ESTRIBILLO = "estribillo"
INTENTOS, VALE = 4, 1  # cuántas letras se le piden, y cuántos versos repetidos se le pasan
CASI_IGUAL, MISMO_COMIENZO = 0.7, 2  # palabras que comparten dos versos, y cuántos pueden empezar igual
DOS, POR_ESTROFA = 2, 4  # las estrofas que hay como poco, y los versos de cada una


class Letrista(Poeta):
    CIERRA_ESTROFAS = True  # detrás de cada una viene el estribillo: una frase a medias no se entendería

    def de_que_va(self):
        cuenta = super().de_que_va()
        if not self._con_estribillo():
            return cuenta
        dice = self.plan.get("estribillo")
        return (
            f"{cuenta}\nEs para cantarla. El estribillo es la segunda estrofa, y se canta otra vez detrás de cada una de las "
            f"demás{f'. Dice esto: {dice}' if dice else '.'}"
        )

    def escribir(self):
        letra = super().escribir() if self.forma else self._entera()
        return estribillo.poner(letra, SU_PUESTO if self._con_estribillo() else None)

    def _entera(self):
        """La letra sin medir. Cada estrofa va en su campo: así el estribillo está siempre, y está donde tiene que estar."""
        self.decir("Escribiendo la letra…")
        cuantas = max(DOS, round(self.cuantos / POR_ESTROFA) - self._con_estribillo())
        claves = [self._se_llama(n) for n in range(cuantas + self._con_estribillo())]
        esquema = obj(**{clave: _versos_de(clave) for clave in claves})
        pide = instrucciones.con_reglas(textos.LETRA, self.genero, ESCRIBIR).format(
            encargo=self.encargo,
            cuantas=f"{cuantas} estrofas{' y el estribillo' if self._con_estribillo() else ''}",
            versos=POR_ESTROFA,
            quien_canta=textos.QUIEN_CANTA if self._con_estribillo() else "",
        )
        letras = []
        for intento in range(INTENTOS):
            semilla = 10 * self.semilla + intento
            dice = self.modelo.datos(self._mensajes(pide), esquema, 80 * self.cuantos + 300, 0.8, semilla)
            estrofas = [list(dict.fromkeys(filter(None, map(_un_verso, dice.get(clave) or [])))) for clave in claves]
            if all(estrofas):
                letras.append((_cuanto_repite(estrofas), intento, estrofas))
                if letras[-1][0] <= VALE:
                    break
        if not letras:
            raise ErrorGhost("el modelo no ha acabado la letra: vuelve a intentarlo")
        return "\n\n".join("\n".join(versos) for versos in min(letras)[-1])

    def cambiar(self, texto, peticion):
        """El modelo no ve las etiquetas: se quitan antes y se vuelven a poner donde estaban."""
        return estribillo.poner(super().cambiar(texto, peticion), estribillo.cual(texto))

    def _se_llama(self, n):
        if not self._con_estribillo() or n < SU_PUESTO:
            return super()._se_llama(n)
        return ESTRIBILLO if n == SU_PUESTO else super()._se_llama(n - 1)  # las demás se cuentan sin él

    def _por_estrofas(self, largos, silabas, estaba=""):
        dichos = super()._por_estrofas(largos, silabas, estaba)
        dice = self.plan.get("estribillo")
        if self.forma and dichos[SU_PUESTO:] and dice and self._con_estribillo() and not self.peticion:
            dichos[SU_PUESTO] = _en_trozos(dice, largos[SU_PUESTO])
        return dichos

    def _con_estribillo(self):
        """Hace falta que su forma tenga estrofas: un romance es todo seguido."""
        return lleva_estribillo(self.genero) and (self.forma is None or self.forma.sigue == "estrofa")


def _versos_de(clave):
    """Un estribillo puede tener dos versos; con menos no se canta."""
    return {**lista(TXT, POR_ESTROFA), "minItems": DOS if clave == ESTRIBILLO else POR_ESTROFA}


def _un_verso(dicho):
    """Sin asteriscos ni la coma de más del final, y con mayúscula."""
    verso = re.sub(r"[*_\n]+", " ", str(dicho)).strip().rstrip(",;")
    return verso[:1].upper() + verso[1:]


def _cuanto_repite(estrofas):
    """Los versos que dicen casi lo mismo que otro de antes, y los que empiezan como ya empezaban varios."""
    dichos = [re.findall(r"\w+", llano(verso)) for versos in estrofas for verso in versos]
    repetidos = sum(any(_se_parecen(verso, otro) for otro in dichos[:n]) for n, verso in enumerate(dichos))
    comienzos = Counter(tuple(verso[:2]) for verso in dichos)
    return repetidos + sum(max(0, veces - MISMO_COMIENZO) for veces in comienzos.values())


def _se_parecen(uno, otro):
    comunes = set(uno) & set(otro)
    return len(comunes) >= max(DOS, CASI_IGUAL * min(len(set(uno)), len(set(otro))))


def _en_trozos(dice, cuantos):
    """La frase del plan, repartida entre los versos que tiene el estribillo."""
    palabras = dice.split()
    cortes = [round(len(palabras) * n / cuantos) for n in range(cuantos + 1)]
    return [" ".join(palabras[desde:hasta]) for desde, hasta in zip(cortes, cortes[1:])]

"""«Remedio se dio la vuelta», y es Remedios: al modelo se le cae a veces la última letra de un nombre, o la tilde."""

from __future__ import annotations

import re

from ghostwriter.escritor import retoques
from ghostwriter.lenguaje import sintaxis

LETRAS = 4  # con menos, quitarle una da otra palabra: «Ana», «Luz»
CON_MAYUSCULA = re.compile(r"\b[A-ZÁÉÍÓÚÑ]\w+")
EN_MITAD = re.compile(r"[\wáéíóúñ,;] $")
QUE_HACE = re.compile(r" (?:(?:no|ya|se|le|les|lo|la|los|las) )*(?!hay\b|hubo\b)\w+")


def con_todas_sus_letras(prosa, nombres):
    """La prosa, con los nombres de la historia como se escriben en ella."""
    de_la_historia = {parte for nombre in nombres for parte in re.findall(r"\w+", nombre) if len(parte) >= LETRAS}
    como_es = {sintaxis.llano(nombre)[:-1]: nombre for nombre in de_la_historia}
    como_es.update({sintaxis.llano(nombre): nombre for nombre in de_la_historia})

    def arregla(m):
        es = como_es.get(sintaxis.llano(m[0]))
        return es if es and m[0] not in de_la_historia and _es_alguien(m) else m[0]

    return CON_MAYUSCULA.sub(arregla, prosa)


def _es_alguien(m):
    """En mitad de una frase, la mayúscula lo dice; al empezarla, que haga algo: «Tomas la carta» no es Tomás."""
    if EN_MITAD.search(m.string[: m.start()]):
        return True
    hace = QUE_HACE.match(m.string, m.end())
    return bool(hace and retoques.DICE_ALGO.search(hace[0]))

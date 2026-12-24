"""Lo que se le pide al modelo que escribe un poema."""

from __future__ import annotations

import json

from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de
from ghostwriter.lenguaje.versos import LIBRE
from ghostwriter.verso import formas

NOMBRES = {LIBRE: "verso libre", **{clave: forma.nombre for clave, forma in formas.FORMAS.items()}}
PLAN = obj(titulo=TXT, poemas=lista(obj(titulo=TXT, forma=uno_de(NOMBRES), de_que_va=TXT)))
EJEMPLO = {
    "titulo": "La casa de abajo",
    "poemas": [
        {
            "titulo": "Las llaves",
            "forma": LIBRE,
            "de_que_va": "Quien habla vuelve a la casa de su abuela para entregar las llaves al comprador. Mira el "
            "gancho de la pared donde colgaban, la silla junto al fogón y un vaso boca abajo. Al salir, cierra "
            "despacio, como si alguien durmiera dentro.",
        }
    ],
}
PLANEA = f"""Eres un poeta que piensa un poema, o un libro de poemas, antes de escribirlo. Devuelve el plan en JSON. Un
comprobador lo revisará; cumple estas reglas:
- «titulo» de cada poema: de una a cinco palabras, con una cosa concreta. No «Reflexiones» ni «El paso del tiempo».
- «de_que_va»: dos o tres frases con una situación: quién habla, dónde está, qué tres cosas ve, toca u oye, y qué ha
  cambiado al final. El sentimiento no se nombra: se nota en lo que hace y en lo que mira.
- Las cosas son sencillas y tienen nombre: un vaso, una escalera, un autobús. Nada de «alma», «esencia» ni «infinito».
- «forma»: la que pida el autor; si no pide ninguna, {LIBRE}, que es sin medida ni rima. Si te deja escoger: el haiku
  es un instante, el romance y la copla cuentan algo y el soneto le da la vuelta a una idea al final.
- En un libro de varios poemas, cada uno mira otra cosa: no repitas la situación ni las imágenes.

Las formas que hay:
{chr(10).join(f"- {clave}: {NOMBRES[clave]}" + (f". {formas.FORMAS[clave].dice}" if clave in formas.FORMAS else "") for clave in NOMBRES)}

Ejemplo:
{json.dumps(EJEMPLO, ensure_ascii=False)}"""


def encargar(idea):
    """El encargo, contado al que planea. Las formas que ya haya elegido el autor las pone `asentar`."""
    lineas = [f"El título del libro: «{idea.titulo}»."] if idea.titulo else []
    lineas += [f"El encargo: {idea.texto}", "Un solo poema." if idea.escenas == 1 else f"Son {idea.escenas} poemas."]
    if idea.peticiones:
        lineas += ["El autor pide, además:", *(f"- {peticion}" for peticion in idea.peticiones)]
    return "\n".join([*lineas, "", "Escribe el plan."])


# Escribir

ESCRIBE = """Eres un poeta que escribe en español. Tus versos son claros y concretos: cosas que se ven, se tocan o se
oyen, dichas con palabras corrientes y en su orden natural, como quien habla en voz baja. Nada de «alma», «eterno»,
«infinito», «susurro» ni «silencio». El sentimiento no se nombra: se nota."""
BORRADOR = """{encargo}

Escribe el poema, sin rima ni medida: {cuantos}.
- Es una sola cosa contada de principio a fin, no una lista: quien habla mira, hace o recuerda algo, y al final algo ha
  cambiado.
- Cada verso es corto, de unas {palabras} palabras, y dice algo nuevo. Una frase puede ocupar dos o tres versos.
- No empieces varios versos igual ni repitas palabras.
Devuelve JSON, con cada verso en su estrofa."""
LIBREMENTE = """{encargo}

Escribe el poema en verso libre: sin rima y sin contar sílabas, de unos {versos} versos en total.
- Es una sola cosa contada de principio a fin, no una lista: quien habla mira, hace o recuerda algo, y al final algo ha
  cambiado sin que nadie lo explique.
- Cada verso se corta donde uno respira o donde el corte sorprende. Una frase puede ocupar varios.
- Agrúpalos en estrofas, con una línea en blanco entre ellas.
- No empieces varios versos igual, no repitas palabras y no acabes con una moraleja.
Devuelve solo el poema, sin título, sin comentarios y sin Markdown."""
CAMBIA_ENTERO = """{encargo}

El poema, tal como está:

{poema}

El autor lo ha leído y pide esto: {peticion}.

Reescríbelo con ese cambio. Lo demás, como estaba. Devuelve solo el poema, sin título y sin comentarios."""
QUE_VERSOS = """El poema, con sus versos numerados:

{poema}

El autor pide esto: {peticion}

¿Qué versos hay que volver a escribir para eso, y qué dirían ahora? Solo los necesarios; si pide un cambio de todo el
poema, todos. Lo que dirían, en una frase corta, concreta y distinta de la de antes, sin contar sílabas."""
ASI_ESTABA = "\n\nAntes el poema era este. Que siga contando lo mismo, salvo lo que cambie el autor:\n{poema}\n"
LO_QUE_PIDE = "\nLo que ha pedido el autor es lo que más importa: {peticion}."
UN_VERSO = """{encargo}

De qué habla cada parte del poema:
{guion}

Lo que llevas escrito:
{antes}
{despues}
Escribe {cual}. Mide {silabas} sílabas: unas {palabras} palabras. Que siga la frase de antes o empiece otra, que cuente
algo nuevo y que se entienda."""
CON_RIMA = "\nTiene que acabar en la palabra «{final}», y que sea lo natural en esa frase."
QUE_RIMA = """

El verso que sigue tiene que acabar en una de estas palabras:
{palabras}

Elige las {cuantas} que mejor vengan para seguir lo que cuenta el poema, de la mejor a la peor."""
ELIGE = """Eres editor de poesía. Te dan un poema a medio escribir y varias maneras de seguirlo. Dices cuál sigue mejor: la
que se entiende, está bien escrita y suena natural. Responde solo con la letra."""
COMO_ACABA = """Corriges la puntuación de un poema. Te dan un verso y el que le sigue, y dices cómo se puntúa el final del
primero. Responde solo con la letra."""
FINALES = {
    "": "sin nada: la frase sigue en el verso siguiente",
    ",": "con una coma: el verso siguiente añade otra cosa a la misma frase",
    ".": "con un punto: ahí acaba la frase y empieza otra",
}

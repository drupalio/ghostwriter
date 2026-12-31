"""Los nombres que inventa la IA, bien escritos: «Eustakio», «Ines».

Preguntarle si un nombre está bien no sirve: contesta que habrá quien se llame así. Sí sabe decir cómo se escribe, y si lo que
dice suena igual es el mismo nombre, y no otro. Medido con `pruebas/medir_nombres.py`: Gemma 4 corrige 21 de 24, sin tocar
ninguno de los 73 que estaban bien, y Qwen 3 solo ve un par.
"""

from __future__ import annotations

import re

from ghostwriter.escritor.novela.nombres import TITULOS, fichas_de, plano
from ghostwriter.ia.esquemas import TXT, obj

ESCRIBE = """Eres del registro civil. Te dan un nombre o un apellido tal como lo ha escrito alguien, y pones cómo se escribe de verdad: con sus
tildes, y con la b o la v, la c, la s o la z, la g o la j, la c, la q o la k y la h que lleva. Que suene igual: no lo cambies por otro.
Los que son de otra lengua (Kevin, Eneko, Xoán) o inventados se quedan como están. Ejemplos: «Rrosa» es «Rosa»; «Balerio», «Valerio»;
«Marselo», «Marcelo»; «Enriketa», «Enriqueta»; «Vera», «Vera»; «Kaleb», «Kaleb». En JSON."""
LETRAS = 3  # las siglas y las iniciales no se miran
# Lo que se escribe distinto y suena igual, aquí o en América. En orden: la «c» de «ce» ya no es la de «ca»
SUENA = tuple(
    (re.compile(letras), sonido)
    for letras, sonido in (
        (r"qu(?=[ei])|k|c(?=[^eih]|$)", "k"),
        (r"c(?=[ei])|z", "s"),
        (r"g(?=[ei])", "j"),
        (r"gu(?=[ei])", "g"),
        (r"v", "b"),
        (r"(?<!c)h", ""),
        (r"ll", "y"),
        (r"y(?![aeiou])", "i"),
        (r"(.)\1", r"\1"),
    )
)


def mal_escritos(plan, idea, modelo):
    """{como lo puso: como es}, de los nombres y apellidos del plan. Los que ha escrito el autor no se tocan."""
    suyos = set(re.findall(r"\w+", idea))
    fichas = [*fichas_de(plan, "personajes"), *fichas_de(plan, "ausentes")]
    partes = {parte for ficha in fichas for parte in re.findall(r"\w+", str(ficha.get("nombre") or ""))}
    miran = [p for p in sorted(partes - suyos) if p[:1].isupper() and len(p) >= LETRAS and p.casefold() not in TITULOS]
    dichos = {nombre: como_se_escribe(nombre, modelo) for nombre in miran}
    return {nombre: es for nombre, es in dichos.items() if es != nombre}


def como_se_escribe(nombre, modelo):
    mensajes = [{"role": "system", "content": ESCRIBE}, {"role": "user", "content": f"NOMBRE: {nombre}"}]
    dicho = str(modelo.datos(mensajes, obj(nombre=TXT), 30).get("nombre") or "").strip()
    return dicho if dicho.isalpha() and dicho[:1].isupper() and suena(dicho) == suena(nombre) else nombre


def suena(nombre):
    """Lo mismo para «Balentina» y «Valentina»."""
    letras = "ñ".join(plano(trozo) for trozo in nombre.casefold().split("ñ"))
    for escrito, sonido in SUENA:
        letras = escrito.sub(sonido, letras)
    return letras

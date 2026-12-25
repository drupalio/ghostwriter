"""Lo que se le pide al modelo que escribe la letra de una canción."""

from __future__ import annotations

import json

from ghostwriter.escritor.poema.textos import NOMBRES
from ghostwriter.ia.esquemas import TXT, lista, obj, uno_de
from ghostwriter.lenguaje.versos import LIBRE

PLAN = obj(titulo=TXT, poemas=lista(obj(titulo=TXT, forma=uno_de(NOMBRES), de_que_va=TXT, estribillo=TXT)))
EJEMPLO = {
    "titulo": "El último autobús",
    "poemas": [
        {
            "titulo": "El último autobús",
            "forma": LIBRE,
            "de_que_va": "Quien canta espera de noche en la parada a alguien que dijo que vendría. Primero cuenta los coches, "
            "después se le enfría el café, y al final sube él solo y se sienta al lado de la ventana.",
            "estribillo": "Si vienes, que sea ahora: todavía te guardo el sitio de al lado.",
        }
    ],
}
PLANEA = f"""Eres un letrista que piensa una canción, o varias, antes de escribirlas. Devuelve el plan en JSON. Un comprobador lo
revisará; cumple estas reglas:
- «poemas»: las canciones, una por una. El «titulo» de cada una, de una a cinco palabras.
- «de_que_va»: dos o tres frases con lo que pasa en ella: quién canta, a quién se lo canta, qué hace o qué recuerda, y qué ha
  cambiado al final. El sentimiento no se nombra: se nota en lo que hace.
- «estribillo»: una o dos frases sencillas, como las canta quien canta: dice «yo» y le habla a alguien de «tú».
- «forma»: la que pida el autor; si no pide ninguna, {LIBRE}.
{{reglas}}

Las formas que hay: {", ".join(f"{clave} ({nombre})" if clave == LIBRE else clave for clave, nombre in NOMBRES.items())}.

Ejemplo, de otra canción:
{json.dumps(EJEMPLO, ensure_ascii=False)}"""

LETRA = """{encargo}

Escribe la letra entera: {cuantas}, de {versos} versos cada una.
- Los versos, cortos y de largo parecido: unas seis o siete palabras cada uno.
- El segundo y el cuarto de cada estrofa riman entre sí, con una palabra que venga a cuento. Si la rima obliga a decir algo
  raro, mejor sin ella.
- Cada estrofa acaba su frase. Ninguna repite un verso de otra, y no empiezan todos los versos igual.
{quien_canta}{reglas}
Devuelve JSON, con cada verso en su estrofa."""
# Un corrido lo cuenta un testigo: esto es de las que llevan estribillo
QUIEN_CANTA = """- Canta quien lo vive: «yo», no «la mujer» ni «el hombre». El estribillo no se copia en las estrofas.
"""

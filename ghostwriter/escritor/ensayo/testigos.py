"""Quién dice lo que un documento cuenta que dijo alguien: «Señala que se pierde más agua» no trae el nombre, está más arriba.

El modelo lo busca y el programa comprueba que ese nombre está en el documento. Si no, se cita el documento, como siempre.
"""

from __future__ import annotations

from ghostwriter.fuentes import documentos, literal, notas
from ghostwriter.ia.esquemas import TXT, obj
from ghostwriter.lenguaje import sintaxis

ANTES = 700  # letras del documento que se leen por delante de la frase
LARGO = 12  # palabras: más no es un nombre
QUIEN_LO_DICE = """Te doy un trozo de un documento y una frase suya, que cuenta lo que dijo alguien. ¿Quién lo dice?
Copia del trozo su nombre, con el cargo si lo pone: «el portavoz, don Luis Rey». Si es un grupo, el grupo: «la asociación de
comerciantes». Si el trozo no lo dice, deja «quien» en blanco."""
ESQUEMA = obj(quien=TXT)


def poner(lista, historia, carpeta, modelo):
    """La lista de notas {fuente, texto}, con `quien` en las que cuentan lo que dijo alguien."""
    return [{**nota, **_quien(nota, historia, carpeta, modelo)} for nota in lista]


def _quien(nota, historia, carpeta, modelo):
    if nota.get("quien") or not notas.solo_lo_dice_alguien(nota["texto"]):
        return {}
    documento = documentos.leer(carpeta, historia.fuentes[nota["fuente"]].archivo)
    donde = literal.tramo(nota["texto"], documento)
    if not donde:
        return {}
    trozo = documento.texto[max(0, donde[0] - ANTES) : donde[1]]
    mensajes = [
        {"role": "system", "content": QUIEN_LO_DICE},
        {"role": "user", "content": f"TROZO\n{trozo}\n\nFRASE\n«{nota['texto']}»"},
    ]
    dicho = sintaxis.limpio(str(modelo.datos(mensajes, ESQUEMA).get("quien") or "")).strip(" .,:;«»")
    if not dicho or len(dicho.split()) > LARGO or literal.buscar(dicho, documento) is None:
        return {}
    primera, _, resto = dicho.partition(" ")
    return {"quien": f"{primera.lower()} {resto}".strip() if primera.lower() in notas.EN_MINUSCULA else dicho}

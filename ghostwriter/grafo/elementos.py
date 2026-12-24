"""Las capas del grafo, sus tipos de nodo y sus errores."""

from __future__ import annotations

from datetime import date

from ghostwriter.lenguaje.fechas import DIA

CAPAS = {
    "estructura": "Estructura",
    "tiempo": "Tiempo",
    "espacio": "Lugares",
    "personajes": "Personajes",
    "objetos": "Objetos",
    "saber": "Quién sabe qué",
    "trama": "Trama y causas",
}
EXPLICA_CAPA = {
    "estructura": "Capítulos y escenas, en el orden del libro.",
    "tiempo": "Qué escena va antes de cuál cuando pasa la historia, no cuando se lee.",
    "espacio": "Lugares, qué está dentro de qué, cuánto se tarda entre ellos y dónde pasa cada escena.",
    "personajes": "Parentescos, vínculos, en qué escenas sale cada uno y qué nombres son de la misma persona.",
    "objetos": "De quién es cada cosa y por qué manos pasa.",
    "saber": "Quién sabe cada secreto y desde dónde, y quién cuenta otra cosa; también el lector.",
    "trama": "Hilos que se abren y se cierran, sucesos, las reglas que los encadenan y los temas del libro.",
}
CASA = {
    "historia": "estructura",
    "libro": "estructura",
    "capitulo": "estructura",
    "escena": "estructura",
    "trasfondo": "tiempo",
    "personaje": "personajes",
    "lugar": "espacio",
    "objeto": "objetos",
    "secreto": "saber",
    "lector": "saber",
    "hilo": "trama",
    "suceso": "trama",
    "institucion": "personajes",
    "tema": "trama",
}
TIPOS = {
    "historia": "historia",
    "libro": "libro",
    "capitulo": "capítulo",
    "escena": "escena",
    "trasfondo": "trasfondo",
    "personaje": "personaje",
    "lugar": "lugar",
    "objeto": "objeto",
    "secreto": "secreto",
    "lector": "lector",
    "hilo": "hilo",
    "suceso": "suceso",
    "institucion": "institución",
    "tema": "tema",
    "capa": "capa",
}
VISTAS = ("historia", "capa", "libro", "capitulo", "escena", "ficha", "relacion", "impacto")
# Lo que une dos libros de una saga: los nodos que salen en los dos.
COMPARTE = ("personaje", "lugar", "objeto", "secreto", "hilo", "suceso", "institucion", "tema")
FORMATOS = ("mermaid", "dot", "graphml", "jsonld", "json", "texto")
SIN_LIMITE = (date.max.toordinal() + 1) * DIA
# Lo que hace una escena a un nodo, dicho desde el nodo: «Clara sale», «el hilo se abre»
EN_ESCENA = {
    "está": "sale",
    "muere": "muere",
    "sufre": "sufre",
    "sana": "se cura de",
    "presenta": "se presenta",
    "abre": "se abre",
    "avanza": "avanza",
    "cierra": "se cierra",
    "ocurre": "pasa",
    "evita": "se evita",
    "muestra": "sale",
    "destruye": "se destruye",
    "soliloquio": "habla para sí",
    "aparte": "dice un aparte",
    "pasa en": "es donde pasa la escena",
    "la cuenta": "cuenta la escena",
    "trata de": "es de lo que trata la escena",
}
DICHO = {"soliloquio": "habla para sí de", "aparte": "dice en un aparte", "se entera": "se entera de"}


class ErrorGrafo(Exception):
    pass

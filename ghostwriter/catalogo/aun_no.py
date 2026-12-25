"""Lo que un autor puede pedir y todavía no se sabe escribir. Está aquí para decirlo, en vez de hacerlo pasar por otra
cosa: una carta no es un ensayo. Cuando una entre en el árbol, se quita de esta lista.
"""

from __future__ import annotations

AUN_NO = {  # clave -> (cómo se le dice, qué es)
    "carta": ("una carta", "Carta, correo, solicitud o reclamación a una persona o a una institución"),
    "manual": ("unas instrucciones", "Manual, receta o instrucciones paso a paso"),
    "articulo": ("un artículo", "Artículo de blog o de revista, columna de opinión"),
    "noticia": ("una noticia", "Noticia, crónica o reportaje para un periódico"),
    "tesis": ("una tesis", "Tesis, trabajo de fin de carrera o de máster"),
    "discurso": ("un discurso", "Discurso, brindis o palabras para leer en voz alta ante gente"),
    "guion": ("un guion", "Guion de cine, de vídeo o de pódcast, u obra de teatro"),
    "cancion": ("una canción", "Letra de una canción"),
    "anuncio": ("un texto para vender", "Anuncio, publicidad, texto para una web o para redes sociales"),
    "contrato": ("un contrato", "Contrato, reglamento o documento legal"),
    "biografia": ("una biografía", "Biografía, memorias o diario: la vida real de alguien"),
}

"""Cómo sale cada género: lo que lee el lector, en Markdown, y de ahí a Word y a EPUB."""

from __future__ import annotations

from ghostwriter.fuentes import publicar
from ghostwriter.manuscrito import anotaciones, con_titulos, epub, escribir_word, versos


def publicable(historia, md, carpeta):
    """El texto sin anotaciones. Un ensayo, con sus notas al pie y su bibliografía; un poema, con cada verso en su línea.
    `carpeta`: donde está el .ghost."""
    if historia.genero.argumenta:
        return publicar.publicar(historia, md, carpeta)
    if historia.genero.versifica:
        return con_titulos.juntar(con_titulos.montar(historia, md, versos.para_leer))
    return anotaciones.limpiar(md)


def a_word(historia, texto):
    if historia.genero.cuenta:
        return escribir_word.a_word(texto, historia.titulo)
    return escribir_word.publicado_a_word(texto, historia.titulo, historia.genero.versifica)


def a_epub(historia, texto, autor, leer_imagen):
    """(los datos del libro, las imágenes que no se pudieron meter)."""
    if historia.genero.cuenta:
        return epub.a_epub(texto, historia.titulo, autor, leer_imagen)
    return epub.publicado_a_epub(texto, historia.titulo, autor, leer_imagen, historia.genero.versifica)

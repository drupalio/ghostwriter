"""Cómo sale cada género: lo que lee el lector, en Markdown, y de ahí a Word y a EPUB."""

from __future__ import annotations

from ghostwriter.fuentes import publicar
from ghostwriter.manuscrito import anotaciones, con_titulos, epub, escribir_word, versos
from ghostwriter.textos import firmas, guion


def publicable(historia, md, carpeta):
    """El texto sin anotaciones. Un ensayo, con sus notas al pie y su bibliografía; un poema y una carta, con cada renglón
    en su línea; un contrato, con quiénes lo firman. `carpeta`: donde está el .ghost."""
    if historia.genero.argumenta:
        return publicar.publicar(historia, md, carpeta)
    if historia.genero.se_representa:
        return con_titulos.juntar(guion.montar(historia, md))
    if historia.genero.se_firma:
        titulo, *clausulas = con_titulos.montar(historia, md, versos.para_leer, firmas.con_su_numero)
        return con_titulos.juntar([titulo, *firmas.quienes(historia), *clausulas, *firmas.al_final(historia)])
    if historia.genero.versifica or historia.genero.informa:
        titulo, *resto = con_titulos.montar(historia, md, versos.para_leer)
        return con_titulos.juntar([titulo, *resto] if historia.genero.con_titulo else resto)
    return anotaciones.limpiar(md)


def a_word(historia, texto):
    if historia.genero.se_representa:
        return escribir_word.guion_a_word(texto, historia.titulo)
    if historia.genero.cuenta:
        return escribir_word.a_word(texto, historia.titulo)
    titulo = historia.titulo if historia.genero.con_titulo else ""
    return escribir_word.publicado_a_word(texto, titulo, historia.genero.versifica)


def a_epub(historia, texto, autor, leer_imagen):
    """(los datos del libro, las imágenes que no se pudieron meter)."""
    if historia.genero.cuenta and not historia.genero.se_representa:
        return epub.a_epub(texto, historia.titulo, autor, leer_imagen)
    return epub.publicado_a_epub(texto, historia.titulo, autor, leer_imagen, historia.genero.versifica)

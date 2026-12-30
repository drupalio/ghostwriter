"""Lo que hay en los documentos y no le conviene a la tesis. Las notas se eligieron para darle la razón: esto, al revés."""

from __future__ import annotations

from ghostwriter.escritor.adversario.textos import EN_CONTRA
from ghostwriter.escritor.ensayo import testigos
from ghostwriter.escritor.subrayado import los_que_mas_tienen_que_ver, subrayar, trozos_de

TROZOS = 8  # los que se leen: los que más tienen que ver
COMO_MUCHO = 8  # frases


def en_contra(historia, carpeta, notas, modelo, decir):
    """[{fuente, texto, quien}]: frases copiadas de los documentos que no están entre las notas."""
    defiende = historia.tesis or historia.titulo
    trozos = los_que_mas_tienen_que_ver(defiende, trozos_de(historia, carpeta), TROZOS)
    halladas = subrayar(defiende, trozos, modelo, decir, EN_CONTRA, COMO_MUCHO)
    ya = {nota["texto"] for nota in notas}
    nuevas = [frase for frase in halladas if frase["texto"] not in ya][:COMO_MUCHO]
    return testigos.poner(nuevas, historia, carpeta, modelo)

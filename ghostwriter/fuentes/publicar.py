"""Un ensayo, listo para quien lo lee: cada sección con su título, cada cita con su nota al pie y la bibliografía."""

from __future__ import annotations

import re

from ghostwriter.fuentes import documentos, literal
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, notas_al_pie, paginas, partes

CITA = re.compile(r"\s*\[\[\s*cita\b([^\]]*)\]\]")


def publicar(historia, md, carpeta):
    """El ensayo en Markdown, con las notas como [^1]. `carpeta`: donde está el .ghost."""
    notas = _Notas(historia, carpeta)
    trozos, capitulos = [f"# {historia.titulo}"], partes.capitulos_de(md)
    hay_capitulos, previo = any(capitulos), None
    tramos = partes.tramos(md)
    antes = md[: tramos[0][1]] if tramos else md
    trozos += [notas.poner(prosa) for _, prosa, es_parte in paginas.en_orden(antes) if not es_parte]
    for (ident, desde, hasta), capitulo in zip(tramos, capitulos):
        if capitulo and capitulo != previo:
            trozos.append(f"## {capitulo}")
        previo = capitulo
        titulo = historia.escenas[ident].titulo if ident in historia.escenas else ""
        if titulo and titulo != capitulo:
            trozos.append(f"{'###' if hay_capitulos else '##'} {titulo}")
        trozos.append(notas.poner(md[desde:hasta]))
    if notas.citadas:
        trozos.append("## Bibliografía")
        trozos.append("\n".join(f"- {referencia}" for referencia in notas.bibliografia()))
        trozos.append(notas_al_pie.montar(notas.dicen))
    return "\n\n".join(trozo.strip() for trozo in trozos if trozo.strip()) + "\n"


class _Notas:
    """Las notas al pie que van saliendo, numeradas de corrido."""

    def __init__(self, historia, carpeta):
        self.historia, self.carpeta = historia, carpeta
        self.dicen = []  # lo que dice cada una
        self.citadas = {}  # nota -> el número de la llamada donde sale entera
        self.fuentes = set()

    def poner(self, prosa):
        """El texto de una parte, con sus citas como llamadas y sin las demás anotaciones."""
        return anotaciones.limpiar(CITA.sub(self._llamada, prosa)).strip()

    def _llamada(self, m):
        nombres = [pieza for pieza, _ in sintaxis.trocear(m[1]) if pieza in self.historia.notas]
        if not nombres:
            return ""
        self.dicen.append("; ".join(self._dice(nombre) for nombre in nombres) + ".")
        return f"[^{len(self.dicen)}]"

    def _dice(self, nombre):
        if nombre in self.citadas:
            return f"véase la nota {self.citadas[nombre]}"
        self.citadas[nombre] = len(self.dicen) + 1
        nota = self.historia.notas[nombre]
        self.fuentes.add(nota.fuente)
        fuente = self.historia.fuentes[nota.fuente]
        pagina = self._pagina(nota, fuente)
        donde = f", p. {pagina}" if pagina else ""
        return f"{fuente.como_se_cita.rstrip('.')}{donde}: «{_por_dentro(nota.texto)}»"

    def _pagina(self, nota, fuente):
        try:
            return literal.pagina(nota.texto, documentos.leer(self.carpeta, fuente.archivo))
        except (ErrorGhost, OSError):
            return None  # ya hay un aviso de que no se puede leer

    def bibliografia(self):
        referencias = {self.historia.fuentes[fuente].como_se_cita.rstrip(".") + "." for fuente in self.fuentes}
        return sorted(referencias, key=sintaxis.llano)


def _por_dentro(texto):
    """Unas comillas dentro de otras: «dijo “basta”». Y sin el punto final, que va fuera."""
    return texto.replace("«", "“").replace("»", "”").rstrip(".")

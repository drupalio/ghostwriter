"""Lo que un ensayo afirma, comprobado contra sus documentos y sin IA.

Lo que se puede asegurar: que cada nota está tal cual en su documento, que cada cifra del texto sale en lo que se cita al
lado y que cada idea lleva su apoyo. Lo que no: si la nota apoya de verdad la frase. Eso es una opinión y la da el
auditor (revision/auditor_de_fuentes.py), solo como aviso.
"""

from __future__ import annotations

import re

from ghostwriter.fuentes import cifras, documentos, literal, notas
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.manuscrito import anotaciones, partes
from ghostwriter.manuscrito.avisos import Aviso, en_que_frase, sitio

# FALSO: no es verdad que lo diga. SIN_FUENTE: no se sabe quién lo dice. SUELTO: sobra o falta algo.
FALSO, SIN_FUENTE, SUELTO = "falso", "sin_fuente", "suelto"
ENTRE_COMILLAS = re.compile(r"«([^»]+)»|“([^”]+)”|\"([^\"\n]+)\"")
DE_CITA = 5  # palabras: unas comillas más cortas suelen ser un título o una palabra dicha con retintín
ANOTADO = re.compile(r"\[\[\s*(cita|propio)\b([^\]]*)\]\]")


def comprobar(historia, md, carpeta):
    """[Aviso], los más graves primero. `carpeta`: donde está el .ghost."""
    if not historia.genero.argumenta:
        return []
    avisos = _Respaldo(historia, md or "", carpeta).avisos()
    return sorted(avisos, key=lambda aviso: (FALSO, SIN_FUENTE, SUELTO).index(aviso.clase))


class _Respaldo:
    def __init__(self, historia, md, carpeta):
        self.historia, self.md = historia, md
        self.documentos, self.ilegibles = {}, {}
        for nombre, fuente in historia.fuentes.items():
            try:
                self.documentos[nombre] = documentos.leer(carpeta, fuente.archivo)
            except (ErrorGhost, OSError) as e:
                self.ilegibles[nombre] = str(e)

    def avisos(self):
        yield from self._de_las_fuentes()
        yield from self._de_las_notas()
        yield from self._de_las_ideas()
        yield from self._de_las_objeciones()
        for parte, desde, hasta in partes.tramos(self.md):
            for m in re.finditer(r"(?:.+\n?)+", self.md[desde:hasta]):
                yield from _Parrafo(self, parte, m[0], desde + m.start()).avisos()

    def _de_las_fuentes(self):
        con_notas = {nota.fuente for nota in self.historia.notas.values()}
        for nombre, fuente in self.historia.fuentes.items():
            if nombre in self.ilegibles:
                yield Aviso(FALSO, f"La fuente «{nombre}» no se puede leer: {self.ilegibles[nombre]}", [fuente.hecho])
            elif nombre not in con_notas:
                yield Aviso(SUELTO, f"De la fuente «{nombre}» no se ha copiado ninguna nota", [fuente.hecho])

    def _de_las_notas(self):
        for nombre, nota in self.historia.notas.items():
            documento = self.documentos.get(nota.fuente)
            if documento and literal.buscar(nota.texto, documento) is None:
                yield Aviso(
                    FALSO, f"La nota [{nombre}] no está en «{nota.fuente}» tal como está escrita: cópiala otra vez",
                    [nota.hecho],
                )  # fmt: skip

    def _de_las_ideas(self):
        if self.historia.genero.defiende and self.historia.ideas and not self.historia.tesis:
            yield Aviso(SUELTO, "Falta la tesis: qué defiende el texto")
        usadas = set()
        for parte in self.historia.escenas.values():
            citadas = {nota for verbo, args, _ in parte.lineas if verbo == "cita" for nota in args}
            for verbo, args, hecho in parte.lineas:
                if verbo == "sostiene":
                    usadas.add(args[0])
                    notas = self.historia.ideas[args[0]].notas
                    if notas and not citadas & set(notas):
                        yield Aviso(
                            SIN_FUENTE, f"La escena {parte.id} sostiene «{self.historia.ideas[args[0]].texto}» sin "
                            f"citar ninguna de sus notas ({_nombres(notas)})", [hecho], parte.id,
                        )  # fmt: skip
            usadas |= {piezas[1] for piezas, _ in parte.debe if piezas[0] == "sostiene"}
        for nombre, idea in self.historia.ideas.items():
            if not idea.notas and not idea.propia:
                yield Aviso(
                    SIN_FUENTE, f"La idea «{idea.texto}» no se apoya en ninguna nota: dale una, o márcala como propia",
                    [idea.hecho],
                )  # fmt: skip
            if nombre not in usadas and self.historia.escenas:
                yield Aviso(SUELTO, f"La idea «{idea.texto}» no sale en ninguna escena", [idea.hecho])

    def _de_las_objeciones(self):
        """Las que el autor ha querido contestar, y ninguna parte lo hace ni lo tiene previsto."""
        partes = self.historia.escenas.values()
        dicho = {(verbo, *args) for parte in partes for verbo, args, _ in parte.lineas}
        dicho |= {piezas for parte in partes for piezas, _ in parte.debe}
        for nombre, objecion in self.historia.objeciones.items():
            if self.historia.escenas and ("contesta", nombre) not in dicho:
                yield Aviso(SUELTO, f"Ninguna escena contesta a esta objeción: «{objecion.texto}»", [objecion.hecho])


class _Parrafo:
    """Un párrafo del texto, con lo que se cita en él."""

    def __init__(self, respaldo, parte, escrito, inicio):
        self.respaldo, self.parte, self.inicio = respaldo, parte, inicio
        self.notas, self.propio = [], False
        self.citas = []  # (dónde está la cita, sus notas)
        for m in ANOTADO.finditer(escrito):
            if m[1] == "propio":
                self.propio = True
            else:
                nombres = [pieza for pieza, _ in sintaxis.trocear(m[2])]
                suyas = [respaldo.historia.notas[n] for n in nombres if n in respaldo.historia.notas]
                self.notas += suyas
                self.citas.append((m.start(), suyas))
        # lo que no lee el lector, en blanco: así las posiciones siguen valiendo
        self.texto = anotaciones.en_blanco(escrito)

    def avisos(self):
        if self.propio:
            return
        yield from self._comillas()
        yield from self._sin_decir_quien()
        fuera = ENTRE_COMILLAS.sub(lambda m: anotaciones.tapar(m) if _es_cita(m) else m[0], self.texto)
        halladas = cifras.en(fuera)
        if self.notas:
            yield from self._cifras_citadas(halladas)
        else:
            yield from self._dicho_por_nadie()
            datos = [cifra for cifra in halladas if cifra.es_dato]
            if datos:
                cuales = sintaxis.con_y(f"«{cifra.escrita}»" for cifra in datos)
                que = "El dato" if len(datos) == 1 else "Los datos"
                yield self._aviso(SIN_FUENTE, f"{que} {cuales} no {'dice' if len(datos) == 1 else 'dicen'} de "
                                  "dónde sale" + ("n" if len(datos) > 1 else ""), datos[0])  # fmt: skip

    def _comillas(self):
        """Lo que va entre comillas tiene que estar en algún documento, si no es el título de uno."""
        titulos = {sintaxis.llano(fuente.como_se_cita) for fuente in self.respaldo.historia.fuentes.values()}
        for m in filter(_es_cita, ENTRE_COMILLAS.finditer(self.texto)):
            dicho = m[1] or m[2] or m[3]
            if sintaxis.llano(dicho) in titulos:
                continue
            if not any(literal.buscar(dicho, documento) is not None for documento in self.respaldo.documentos.values()):
                yield self._aviso(FALSO, f"Las palabras «{dicho}» no están en ninguna fuente", m)

    def _dicho_por_nadie(self):
        """En un párrafo sin citas, lo que se pone en boca de un documento."""
        for m in re.finditer(r"[^.!?…]+[.!?…]*", self.texto):
            if notas.se_lo_atribuye_a_un_documento(m[0]):
                yield self._aviso(SIN_FUENTE, "Dices que lo dice un documento, y no lo citas: pon la cita o quítalo", m)

    def _sin_decir_quien(self):
        """Lo que una persona dice en un documento no se puede dar por probado: hay que decir que lo dice alguien."""
        for donde, suyas in self.citas:
            de_oidas = [nota for nota in suyas if notas.solo_lo_dice_alguien(nota.texto)]
            frase = en_que_frase(self.texto, max(0, donde - 1))
            if not frase or len(de_oidas) < len(suyas) or notas.LO_ATRIBUYE.search(frase) or not de_oidas:
                continue
            fuente = self.respaldo.historia.fuentes[de_oidas[0].fuente].como_se_cita
            desde = self.texto.rfind(frase, 0, donde)
            motivo = f"Esto lo dice {de_oidas[0].quien or 'alguien'} en «{fuente}», y el texto lo da por probado: di quién lo dice"
            yield Aviso(
                SIN_FUENTE, motivo, [], self.parte, frase,
                sitio(self.respaldo.md, self.inicio + max(0, desde), self.inicio + donde),
            )  # fmt: skip

    def _cifras_citadas(self, halladas):
        """Una cifra junto a una cita tiene que salir en ella."""
        documentos_de = self.respaldo.documentos
        en_las_notas = frozenset().union(*(cifras.valores_de(nota.texto) for nota in self.notas))
        for cifra in halladas:
            if not (cifra.es_dato or cifra.es_fecha) or cifra.valores & en_las_notas:
                continue
            fuentes = list(dict.fromkeys(nota.fuente for nota in self.notas))
            referencias = " ".join(" ".join(self.respaldo.historia.fuentes[fuente][:2]) for fuente in fuentes)
            if cifra.es_fecha and cifra.valores & cifras.valores_de(referencias):
                continue
            leidos = [documentos_de[fuente].texto for fuente in fuentes if fuente in documentos_de]
            if any(cifra.valores & cifras.valores_de(texto) for texto in leidos):
                yield self._aviso(
                    SIN_FUENTE, f"«{cifra.escrita}» está en la fuente, pero no en la frase que citas: copia también "
                    "como nota la que lo dice", cifra,
                )  # fmt: skip
            else:
                yield self._aviso(FALSO, f"«{cifra.escrita}» no sale en lo que citas ({_nombres(fuentes)})", cifra)

    def _aviso(self, clase, motivo, donde):
        desde, hasta = donde.span() if isinstance(donde, re.Match) else (donde.desde, donde.hasta)
        donde = sitio(self.respaldo.md, self.inicio + desde, self.inicio + hasta)
        return Aviso(clase, motivo, [], self.parte, en_que_frase(self.texto, desde), donde)


def _es_cita(m):
    return len((m[1] or m[2] or m[3]).split()) >= DE_CITA


def _nombres(nombres):
    return sintaxis.con_y(f"[{nombre}]" for nombre in nombres)

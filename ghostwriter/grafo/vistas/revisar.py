"""Qué ha cambiado desde una versión y qué hay que releer."""

from __future__ import annotations

from collections import defaultdict

from ghostwriter.grafo import dependencias, frases, palabras, tiempo
from ghostwriter.grafo.dependencias import ORDEN

MAX_LINEAS = 40


def revisar(viejo, nuevo, desde, _filtro):
    """Qué cambió entre la versión `viejo` y lo de ahora, qué releer y qué contradicciones aparecen o se van."""
    return _Revision(viejo, nuevo).vista(desde)


class _Revision:
    def __init__(self, viejo, nuevo):
        self.viejo, self.nuevo = viejo, nuevo
        self.orden = dependencias.orden_del_libro(nuevo)
        self._comparar_aristas()
        self._comparar_escenas()
        self.tocadas = {a["escena"] for a in self.quitadas + self.anadidas if a.get("escena") is not None}
        self.tocadas |= {escena for escena, _, _ in self.fechas} | self.escenas_nuevas
        self.releer = self._que_releer()

    # Qué es distinto

    def _comparar_aristas(self):
        """Las aristas que dicen algo distinto (sin las que solo ordenan)."""
        antes = {dependencias.firma(a): a for a in self.viejo.aristas if a["tipo"] not in ORDEN}
        ahora = {dependencias.firma(a): a for a in self.nuevo.aristas if a["tipo"] not in ORDEN}
        self.quitadas = [a for firma, a in antes.items() if firma not in ahora]
        self.anadidas = [a for firma, a in ahora.items() if firma not in antes]

    def _comparar_escenas(self):
        antes, ahora = self.viejo.historia.escenas, self.nuevo.historia.escenas
        self.fechas, self.titulos = [], []  # (escena, antes, ahora)
        for escena in ahora:
            if escena not in antes:
                continue
            fecha_antes, fecha_ahora = tiempo.cuando(self.viejo, escena), tiempo.cuando(self.nuevo, escena)
            if fecha_antes != fecha_ahora:
                self.fechas.append((escena, fecha_antes, fecha_ahora))
            if antes[escena].titulo != ahora[escena].titulo:
                self.titulos.append((escena, antes[escena].titulo, ahora[escena].titulo))
        self.escenas_nuevas = set(self.nuevo.lectura) - set(self.viejo.lectura)
        self.escenas_quitadas = set(self.viejo.lectura) - set(self.nuevo.lectura)

    def _que_releer(self):
        """{escena: [motivos]} de las que no se han tocado y dependen de algo que sí."""
        releer = defaultdict(list)
        for escena in self.tocadas & set(self.nuevo.historia.escenas):
            for otra, motivos in dependencias.dependientes(self.nuevo, self.nuevo.id_escena(escena)).items():
                releer[otra].append(f"por la {escena}: " + "; ".join(motivos[:2]))
        for arista in self.quitadas:  # algo que ya no está: relee donde se usaba
            if arista.get("escena") in self.nuevo.libro.escenas:
                continue
            for ident in (arista["de"], arista["a"]):
                if ident in self.nuevo.nodos and not dependencias.es_escena(self.nuevo, ident):
                    for otra in dependencias.dependientes(self.nuevo, ident):
                        releer[otra].append(f"usa {self.nuevo.nodos[ident]['nombre']}")
        return {escena: motivos for escena, motivos in releer.items() if escena not in self.tocadas}

    # Cómo se cuenta

    def vista(self, desde):
        cambios = self._cambios()
        antes = {choque.regla.motivo for choque in self.viejo.nucleo.conflictos}
        ahora = {choque.regla.motivo: choque.regla.escenas for choque in self.nuevo.nucleo.conflictos}
        contradicciones = [motivo for motivo in ahora if motivo not in antes]
        tocadas = sorted((e for e in self.tocadas if e in self.nuevo.libro.escenas), key=self.orden)
        releer = sorted(self.releer, key=self.orden)
        bloques = [
            self._bloque_cambios(cambios),
            {
                "h": "Contradicciones nuevas",
                "aviso": True,
                "lineas": [self._contradiccion(motivo, ahora[motivo]) for motivo in contradicciones],
            },
            {"h": "Contradicciones resueltas", "lineas": [[motivo] for motivo in sorted(antes - set(ahora))]},
            {
                "h": "Escenas que cambiaste",
                "lineas": [frases.en_fila(self._enlace(e, e) for e in tocadas)] if tocadas else [],
            },
            {
                "h": f"Relee · {palabras.cuantos(len(releer), 'escena')}",
                "lineas": [
                    [self._enlace(escena), ": " + "; ".join(sorted(set(self.releer[escena]))[:3])] for escena in releer
                ],
            },
        ]
        return {
            "titulo": "Qué cambió",
            "subtitulo": f"Desde «{desde}»",
            "bloques": [bloque for bloque in bloques if bloque["lineas"]],
            "_grafo": self._grafo(tocadas, releer),
            "migas": [frases.ir(self.nuevo, "historia", self.nuevo.titulo)],
            "cambios": len(cambios),
            "releer": len(releer),
            "contradicciones": len(contradicciones),
        }

    def _enlace(self, escena, texto=None):
        return frases.ir(self.nuevo, self.nuevo.id_escena(escena), texto)

    def _cambios(self):
        """Una línea por cosa distinta."""
        lineas = [["+ escena nueva: ", self._enlace(e)] for e in sorted(self.escenas_nuevas, key=self.orden)]
        for escena in sorted(self.escenas_quitadas, key=dependencias.orden_del_libro(self.viejo)):
            lineas.append([f"− ya no está la escena {escena}. {self.viejo.historia.escenas[escena].titulo}"])
        siguen_antes = [e for e in self.viejo.lectura if e not in self.escenas_quitadas]
        siguen_ahora = [e for e in self.nuevo.lectura if e not in self.escenas_nuevas]
        if siguen_antes != siguen_ahora:
            lineas.append(["Cambió el orden de las escenas en el libro"])
        for escena, antes, _ in self.titulos:
            lineas.append([self._enlace(escena), f": antes se titulaba «{antes}»"])
        for escena, antes, ahora in self.fechas:
            pasa = f": la fecha pasa de {antes or 'sin fecha'} a {ahora or 'sin fecha'}"
            lineas.append([self._enlace(escena), pasa])
        for signo, grafo, aristas in (("+ ", self.nuevo, self.anadidas), ("− ", self.viejo, self.quitadas)):
            for arista in sorted(aristas, key=self._donde_va):
                trozos = frases.linea_arista(grafo, arista)
                lineas.append([signo, *frases.solo_lo_que_existe(self.nuevo, trozos, editar=grafo is self.nuevo)])
        return lineas

    def _donde_va(self, arista):
        escena = arista.get("escena")
        return self.orden(escena) if escena is not None else (-1, ""), arista.get("linea", 0)

    @staticmethod
    def _bloque_cambios(cambios):
        if not cambios:
            return {"h": "Cambió", "lineas": [["Los hechos son los mismos que en esa versión."]]}
        sobran = len(cambios) - MAX_LINEAS * 2
        return {
            "h": f"Cambió · {palabras.cuantos(len(cambios), 'cosa')}",
            "lineas": cambios[: MAX_LINEAS * 2] + ([[f"… y {sobran} más"]] if sobran > 0 else []),
        }

    def _contradiccion(self, motivo, escenas):
        existen = [e for e in escenas if self.nuevo.id_escena(e) in self.nuevo.nodos]
        return [motivo + " · ", *frases.en_fila(self._enlace(e, f"escena {e}") for e in existen)]

    def _grafo(self, tocadas, releer):
        """Las escenas cambiadas, las que releer y lo que cambió entre ellas."""
        grafo = self.nuevo
        nodos = {grafo.id_escena(e): frases.breve(grafo, grafo.id_escena(e), foco=True) for e in tocadas}
        for escena in releer:
            nodos.setdefault(grafo.id_escena(escena), frases.breve(grafo, grafo.id_escena(escena)))
        for arista in self.anadidas:
            for ident in (arista["de"], arista["a"]):
                nodos.setdefault(ident, frases.breve(grafo, ident))
        return list(nodos.values()), self.anadidas

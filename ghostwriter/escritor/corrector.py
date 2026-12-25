"""Pide al modelo que arregle una escena, sin que estropee lo que ya estaba bien."""

from __future__ import annotations

from typing import NamedTuple

from ghostwriter.catalogo.piezas import PULIR, REESCRIBIR
from ghostwriter.escritor import arreglos, retoques
from ghostwriter.lenguaje import instrucciones


class Problema(NamedTuple):
    motivo: str
    cita: str | None = None  # el trozo del texto donde está, si está en un sitio
    falta: bool = False  # si es algo que tendría que estar y no está
    al_final: bool = False  # si va detrás de todo: con añadirlo basta, y lo demás se queda como está
    se_queda: bool = False  # si es cómo suena: la frase se puede decir mejor, pero no quitar


class Corrector:
    """El de una parte: `genero`, con lo que se pide en ella, y `palabras`, las que tiene que tener."""

    def __init__(self, modelo, palabras, oficio, genero):
        self.modelo, self.palabras, self.oficio, self.genero = modelo, palabras, oficio, genero

    def escribir(self, mensajes, semilla):
        return self.modelo.prosa(mensajes, self.palabras, semilla)

    def arreglar(self, mensajes, prosa, problemas, semilla):
        """(texto nuevo, cómo): frase a frase si todo lo que hay que arreglar tiene su sitio en el texto (así no se
        estropea lo demás); la escena entera si algo es de toda la escena (un choque, alguien que falta). Antes, lo que
        solo hay que añadir."""
        faltan = [problema.motivo for problema in problemas if problema.al_final]
        if faltan:
            return self.completar(mensajes, prosa, faltan[0], semilla), "Completada"
        sitios = [
            retoques.localizar(prosa, problema.cita, problema.motivo) if problema.cita else [] for problema in problemas
        ]
        if all(sitios):
            return self.pulir(mensajes, prosa, problemas, sitios, semilla), "Pulida"
        return self.reescribir(mensajes, prosa, problemas, semilla), "Reescrita"

    def completar(self, mensajes, prosa, falta, semilla):
        """Lo que falta, en su propio párrafo al final. Si ya estaba, pero pegado a lo anterior, se separa. Si el modelo
        contesta con más de una frase, la buena es la última: las otras vuelven a contar el final."""
        pedido = {"role": "user", "content": arreglos.COMPLETA.format(prosa=prosa, falta=falta)}
        dicho = retoques.limpiar_prosa(self.modelo.texto([*mensajes[:1], pedido], 120, 0.5, semilla))
        ultima = retoques.en_frases(dicho)[-1][1] if dicho.strip() else ""
        return f"{prosa.removesuffix(ultima).rstrip()}\n\n{ultima}" if ultima else ""

    def pulir(self, mensajes, prosa, problemas, sitios, semilla):
        """Solo las frases marcadas. `sitios`: por cada problema, los índices de sus frases."""
        frases = [frase for _, frase in retoques.en_frases(prosa)]
        marcadas, pueden_irse = {}, set()
        for problema, indices in zip(problemas, sitios):
            for indice in indices[:4]:
                marcadas.setdefault(indice, []).append(problema.motivo)
                if not problema.se_queda:
                    pueden_irse.add(indice)
        lista = [
            f"{indice}. «{frases[indice]}»\n   Problema: " + " / ".join(dict.fromkeys(motivos))
            for indice, motivos in sorted(marcadas.items())
        ]
        pedido = self._pedir(arreglos.PULE, PULIR, prosa=prosa, frases="\n".join(lista[:14]))
        cambios = {}
        antes = mensajes[:2] if self.oficio.pule_con_el_pedido else mensajes[:1]
        for frase in self.modelo.frases([*antes, {"role": "user", "content": pedido}], semilla):
            indice = frase.get("n")
            nueva = retoques.limpiar_prosa(str(frase.get("nueva") or "")).replace("\n", " ").strip()
            suya = isinstance(indice, int) and indice in marcadas
            cabe = suya and (len(nueva) <= 3 * len(frases[indice]) + 40 if nueva else indice in pueden_irse)
            if cabe and not retoques.palabra_a_medias(nueva, prosa):
                cambios[indice] = nueva
        return retoques.sin_ecos(retoques.sustituir(prosa, cambios)) if cambios else ""

    def reescribir(self, mensajes, prosa, problemas, semilla):
        lista = "\n".join(
            f"- «{problema.cita}»: {problema.motivo}" if problema.cita else f"- {problema.motivo}"
            for problema in problemas[:12]
        )
        pedido = self._pedir(arreglos.REESCRIBE, REESCRIBIR, problemas=lista)
        mensajes = [*mensajes, {"role": "assistant", "content": prosa}, {"role": "user", "content": pedido}]
        return self.escribir(mensajes, semilla)

    def pedir_cambio(self, peticion):
        """Cómo se le pasa al modelo lo que pide el autor."""
        return self._pedir(arreglos.CAMBIA, peticion=peticion)

    def _pedir(self, texto, *momentos, **datos):
        dichas = "".join(f"{dicha} " for dicha in instrucciones.reglas(self.genero, *momentos))
        return self.genero.decir(texto).format(conserva=self.oficio.conserva, reglas=dichas, **datos)

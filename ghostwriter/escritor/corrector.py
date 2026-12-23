"""Pide al modelo que arregle una escena, sin que estropee lo que ya estaba bien."""

from __future__ import annotations

from typing import NamedTuple

from ghostwriter.escritor import retoques


class Problema(NamedTuple):
    motivo: str
    cita: str | None = None  # el trozo del texto donde está, si está en un sitio


class Corrector:
    def __init__(self, modelo, palabras):
        self.modelo, self.palabras = modelo, palabras

    def arreglar(self, mensajes, prosa, problemas, semilla):
        """(texto nuevo, cómo): frase a frase si todo lo que hay que arreglar tiene su sitio en el texto (así no se
        estropea lo demás); la escena entera si algo es de toda la escena (un choque, alguien que falta)."""
        sitios = [
            retoques.localizar(prosa, problema.cita, problema.motivo) if problema.cita else [] for problema in problemas
        ]
        if all(sitios):
            return self.pulir(mensajes, prosa, problemas, sitios, semilla), "Pulida"
        return self.reescribir(mensajes, prosa, problemas, semilla), "Reescrita"

    def pulir(self, mensajes, prosa, problemas, sitios, semilla):
        """Solo las frases marcadas. `sitios`: por cada problema, los índices de sus frases."""
        frases = [frase for _, frase in retoques.en_frases(prosa)]
        marcadas = {}
        for problema, indices in zip(problemas, sitios):
            for indice in indices[:4]:
                marcadas.setdefault(indice, []).append(problema.motivo)
        lista = [
            f"{indice}. «{frases[indice]}»\n   Problema: " + " / ".join(dict.fromkeys(motivos))
            for indice, motivos in sorted(marcadas.items())
        ]
        pedido = (
            f"La escena tal como está:\n\n{prosa}\n\nEstas frases tienen problemas:\n\n"
            + "\n".join(lista[:14])
            + "\n\nReescribe cada una (con su número) para corregir su problema, sin "
            "cambiar lo que pasa, quién habla ni el tono, y sin repetir palabras de las frases vecinas. Si una "
            'frase sobra, devuélvela vacía. Devuelve JSON: {"frases": [{"n": número, "nueva": frase}]}.'
        )
        cambios = {}
        for frase in self.modelo.frases([*mensajes[:1], {"role": "user", "content": pedido}], semilla):
            indice = frase.get("n")
            nueva = retoques.limpiar_prosa(str(frase.get("nueva") or "")).replace("\n", " ").strip()
            if isinstance(indice, int) and indice in marcadas and len(nueva) <= 3 * len(frases[indice]) + 40:
                cambios[indice] = nueva
        return retoques.sustituir(prosa, cambios) if cambios else ""

    def reescribir(self, mensajes, prosa, problemas, semilla):
        lista = "\n".join(
            f"- «{problema.cita}»: {problema.motivo}" if problema.cita else f"- {problema.motivo}"
            for problema in problemas[:12]
        )
        pedido = (
            "Reescribe la escena entera corrigiendo esto, sin cambiar lo que pasa ni quién está:\n"
            f"{lista}\nSi el texto cuenta algo que la escena no pide (un secreto, una muerte, un objeto que cambia de "
            "manos), quítalo. Devuelve solo la prosa."
        )
        return self.modelo.prosa(
            [*mensajes, {"role": "assistant", "content": prosa}, {"role": "user", "content": pedido}],
            self.palabras,
            semilla,
        )

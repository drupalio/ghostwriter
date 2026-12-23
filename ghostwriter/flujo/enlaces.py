"""Qué une unas escenas con otras: lo que alguien aprende y luego usa, los objetos, las reglas y las preguntas."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NamedTuple

from ghostwriter.lenguaje.modelo import Hecho
from ghostwriter.lenguaje.vocabulario import DE_HILO, DE_OBJETO

YA_LO_SABE = ("menciona", "revela", "soliloquio", "aparte")


class Paso(NamedTuple):
    """Algo que pasa en una escena."""

    escena: str
    verbo: str
    args: list
    hecho: Hecho


class Motivo(NamedTuple):
    """Por qué una escena lleva a otra."""

    corto: str
    largo: str


@dataclass
class Enlaces:
    motivos: dict  # {(de, a): [Motivo]}
    hilos: dict  # {hilo: [(verbo, escena)]}


def lectura(nucleo):
    """Las escenas en el orden del libro."""
    return list(nucleo.libro.escenas)


def pasos(nucleo, orden=None):
    """[Paso] en el orden de lectura, o en el que se diga; lo que no esté en él (los trasfondos), delante."""
    puesto = {ident: i for i, ident in enumerate(orden or lectura(nucleo))}
    salida = [
        Paso(hecho.escena, verbo, list(args), hecho)
        for verbo, args, _, hecho in nucleo.historia.sucesos
        if hecho.escena is not None
    ]
    for escena in nucleo.historia.escenas.values():
        for verbo, personaje, secreto, oyentes, hecho in escena.saberes:
            salida.append(Paso(escena.id, verbo, [personaje, secreto, *oyentes], hecho))
    return sorted(salida, key=lambda paso: (puesto.get(paso.escena, -1), paso.hecho.linea))


def entre_escenas(nucleo):
    return _Lectura(nucleo).leer()


class _Lectura:
    """Recorre lo que pasa, en el orden en que ocurre, y recuerda de dónde viene cada cosa."""

    def __init__(self, nucleo):
        self.nucleo, self.historia = nucleo, nucleo.historia
        self.enlaces = Enlaces({}, {})
        self.aprende = {}  # (personaje, secreto) -> la escena donde se entera
        self.manos = {}  # objeto -> la última escena donde sale
        self.sucesos = {}  # (suceso, a quién) -> la escena donde pasa

    def leer(self):
        for paso in pasos(self.nucleo, self.nucleo.cronologia):
            if paso.verbo in YA_LO_SABE and len(paso.args) > 1:
                self._usa_lo_que_sabe(paso)
            if paso.verbo in ("descubre", "revela"):
                self._se_entera(paso)
            elif paso.verbo in DE_OBJETO:
                self._objeto(paso)
            elif paso.verbo in ("ocurre", "evita"):
                self._suceso(paso)
            elif paso.verbo in DE_HILO:
                self.enlaces.hilos.setdefault(paso.args[0], []).append((paso.verbo, paso.escena))
        return self.enlaces

    def _unir(self, de, paso, corto, largo):
        if de == paso.escena:
            return
        motivos = self.enlaces.motivos.setdefault((de, paso.escena), [])
        if (corto, largo) not in motivos:
            motivos.append(Motivo(corto, largo))

    def _uno(self, personaje):
        """El mismo nombre para quien tiene varios."""
        return self.nucleo.uno.get(personaje, personaje)

    def _usa_lo_que_sabe(self, paso):
        personaje, secreto = paso.args[:2]
        de = self.aprende.get((self._uno(personaje), secreto))
        if de is not None:
            que = self.historia.secretos.get(secreto, secreto)
            self._unir(de, paso, f"{personaje} ya lo sabe", f"{personaje} ya sabe que «{que}»")

    def _se_entera(self, paso):
        personaje, secreto, *oyentes = paso.args
        for quien in [personaje] if paso.verbo == "descubre" else oyentes:
            self.aprende.setdefault((self._uno(quien), secreto), paso.escena)

    def _objeto(self, paso):
        objeto = paso.args[DE_OBJETO[paso.verbo]]
        if objeto in self.manos:
            self._unir(self.manos[objeto], paso, objeto, f"«{objeto}» viene de ahí")
        self.manos[objeto] = paso.escena

    def _suceso(self, paso):
        suceso, quien = paso.args[0], paso.args[1] if len(paso.args) > 1 else None
        impide = paso.verbo == "evita"
        for causas, efecto, provocado, _, _ in self.historia.reglas:
            if provocado == suceso and (efecto == "impide") == impide:
                for causa in causas:
                    self._por_la_regla(paso, causa, suceso, quien, impide)
        if paso.verbo == "ocurre":
            self.sucesos.setdefault((suceso, quien), paso.escena)

    def _por_la_regla(self, paso, causa, suceso, quien, impide):
        posibles = self.historia.posibles
        largo = f"«{posibles[causa]}» {'impide' if impide else 'lleva a'} «{posibles[suceso]}»"
        for (otro, a_quien), de in self.sucesos.items():
            if otro == causa and (quien is None or a_quien in (quien, None)):
                self._unir(de, paso, "por eso", largo)

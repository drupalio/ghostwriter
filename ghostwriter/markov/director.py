"""M0, el director: recibe una petición, decide qué cadenas intervienen y con qué textos, y junta lo que dicen.

Es la única puerta del motor: entra un mensaje «peticion-prediccion» y sale uno «prediccion». Con la misma semilla y los
mismos textos, la respuesta es siempre la misma.
"""

from __future__ import annotations

import threading

from ghostwriter.contratos import contratos
from ghostwriter.markov import corpus, estudio, fichas, prediccion
from ghostwriter.markov.corpus import Seleccion

NIVEL = {
    "lexica": "lexical",
    "sintactica": "syntactic",
    "semantica": "semantic",
    "discursiva": "discursive",
    "escenas": "discursive",
}
SEMILLA = 7
CUANTOS = 5
DE_ESTILO = {"compare_styles", "compare_corpus", "style_deviation"}

# operación -> (quién la hace, qué cadenas usa, palabras o hechos que hacen falta para decir algo)
OPERACIONES = {
    "predict_continuation": (prediccion.de_frase, ("lexica", "sintactica"), 400),
    "predict_paragraph": (prediccion.de_parrafo, ("lexica", "sintactica", "discursiva"), 1000),
    "predict_scene": (prediccion.de_escena, ("semantica", "escenas"), 10),
    "reword": (prediccion.otras_palabras, ("lexica", "sintactica"), 400),
    "structure_probability": (estudio.probabilidad, ("sintactica", "discursiva"), 400),
    "frequent_sequences": (estudio.secuencias, ("semantica", "discursiva"), 10),
    "repetition": (estudio.repeticiones, ("lexica",), 200),
    "compare_styles": (estudio.comparar, ("lexica",), 200),
    "compare_corpus": (estudio.contra_corpus, ("lexica",), 200),
    "style_deviation": (estudio.desviacion, ("lexica", "sintactica"), 400),
}


class Director:
    def __init__(self, almacen):
        self.corpus = corpus.Corpus(almacen)
        self._turno = threading.RLock()  # las cadenas se comparten: una petición cada vez

    def pedir(self, peticion):
        peticion = contratos.comprobar("peticion-prediccion", peticion)
        with self._turno:
            encargo = Encargo(self.corpus, peticion)
            hacer, niveles, minimo = OPERACIONES[encargo.operacion]
            cadenas = {nivel: self.corpus.cadena(encargo.modelos, nivel) for nivel in niveles}
            vistos = max(_hasta_abajo(cadena) for cadena in cadenas.values())
            salida = {"candidates": [], "patterns": [], "differences": [], "readings": []}
            if vistos < minimo:
                motivo = f"he leído muy poco para esto: {vistos} de los {minimo} pasos que hacen falta"
            else:
                salida |= hacer(encargo, cadenas)
                motivo = salida.pop("reason", None)
            return contratos.sellar(
                "prediccion",
                {
                    "engine": "markov",
                    "operation": encargo.operacion,
                    "context_id": peticion.get("context_id"),
                    "status": "insufficient_data" if motivo else "ok",
                    "reason": motivo,
                    "seed": encargo.semilla,
                    "models_used": [
                        uno
                        for nivel, cadena in cadenas.items()
                        for uno in self._ficha(encargo.operacion, nivel, cadena)
                    ],
                    **salida,
                },
            )

    def _ficha(self, operacion, nivel, cadena):
        """Con qué se ha contestado: cada modelo, y cuánto ha leído."""
        nivel = "stylistic" if operacion in DE_ESTILO else NIVEL[nivel]
        while cadena and cadena.vistos:
            textos = len(self.corpus.textos(corpus.seleccion(cadena.nombre)))
            yield {"name": cadena.nombre, "states": cadena.vistos, "texts": textos, "level": nivel}
            cadena = cadena.base


class Encargo:
    """Una petición ya entendida: qué modelos, con qué contexto y con qué semilla."""

    def __init__(self, leido, peticion):
        self.corpus = leido
        self.operacion = peticion["operation"]
        self.texto = (peticion.get("text") or "").strip()
        self.contexto = peticion.get("context") or {}
        self.semilla = peticion.get("seed", SEMILLA)
        self.cuantos = peticion.get("count", CUANTOS)
        self.modelos = self._elegir(peticion.get("models") or [])
        self.contra = [corpus.seleccion(nombre) for nombre in peticion.get("against") or []]

    def _elegir(self, pedidos):
        """De lo más general a lo más concreto: todo lo leído, y los modelos pedidos. En los que no dicen la voz, la que
        toca por el texto: si va por una réplica, la de los personajes (o la de quien habla)."""
        elegidos = [Seleccion()] + [corpus.seleccion(nombre) for nombre in pedidos]
        voz = self._voz()
        if voz and elegidos[-1].voz == Seleccion().voz:
            elegidos.append(Seleccion(elegidos[-1].donde, voz))
        return list(dict.fromkeys(elegidos))

    def propios(self):
        """Los nombres propios que conoce: los de lo leído, los del texto y los de la escena."""
        return self.corpus.propios() | fichas.propios(self.texto) | set(self.contexto.get("present") or ())

    def _voz(self):
        if self.operacion not in ("predict_continuation", "reword"):
            return None
        ultimo = self.texto.rpartition("\n")[2].strip()
        if ultimo.startswith("—") and ultimo.count("—") % 2:
            quien = self.contexto.get("speaker")
            return f"dice:{quien}" if quien else "dice"
        return self.contexto.get("voice") or "narra"


def _hasta_abajo(cadena):
    """Lo leído por la cadena o por aquella en la que se apoya."""
    return max(cadena.vistos, _hasta_abajo(cadena.base) if cadena.base else 0)

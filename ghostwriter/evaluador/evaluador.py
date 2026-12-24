"""El recorrido: pasa la propuesta por las etapas, guarda cada una y sigue donde se quedó."""

from __future__ import annotations

import hashlib

from ghostwriter.almacen import sesiones
from ghostwriter.evaluador import analizadores, contraste, descomponer, entrada, formal, informe, predictivo, veredicto
from ghostwriter.lenguaje.modelo import ErrorGhost

NUEVA = "new"


def _predictivo(caso, antes):
    """Lo de Markov y, en `all`, todos los hallazgos hasta aquí."""
    dicho = predictivo.predecir(caso, antes)
    return {**dicho, "all": antes["formal"]["findings"] + dicho["findings"]}


# nombre -> (qué se le dice al escritor mientras tanto, la función)
ETAPAS = {
    "intake": ("Viendo de qué habla", entrada.entrada),
    "decomposition": ("Leyendo qué afirma", descomponer.descomponer),
    "analysis": ("Buscando lo que falla y lo que falta", analizadores.analizar),
    "cross_check": ("Contrastando los avisos", contraste.contrastar),
    "formal": ("Comprobándolo con Lean", formal.comprobar),
    "predictive": ("Viendo qué suele pasar", _predictivo),
    "judgment": ("Juntándolo todo", veredicto.juzgar),
    "report": ("Escribiendo el informe", informe.informar),
}


class Evaluador:
    def __init__(self, almacen):
        self.almacen = almacen

    def empezar(self, caso, version_de=None):
        """Una sesión nueva, sin ninguna etapa hecha. `version_de`: la evaluación de la que sale esta idea."""
        return sesiones.crear(self.almacen, caso.archivo, {**caso.propuesta, "version_de": version_de})

    def seguir(self, sesion, caso, avisar=lambda etapa: None):
        """Hace las etapas que faltan y devuelve la «evaluacion». Si la novela ha cambiado, empieza otra vez."""
        guardada = self.abrir(sesion)
        hechas = guardada["etapas"]
        if hechas and hechas.get("intake", {}).get("story") != huella(caso):
            sesiones.empezar_de_nuevo(self.almacen, sesion)
            hechas = {}
        antes = {"session": sesion, "stages": [], **hechas}
        for puesto, (nombre, (dice, hacer)) in enumerate(ETAPAS.items()):
            if nombre not in hechas:
                avisar(dice)
                resultado = hacer(caso, antes)
                if nombre == "intake":
                    resultado = {**resultado, "story": huella(caso)}
                estado = resultado["status"] if nombre == "report" else sesiones.EN_MARCHA
                sesiones.guardar_etapa(self.almacen, sesion, puesto, nombre, resultado, estado)
                antes[nombre] = resultado
            antes["stages"].append({"name": nombre, "status": _como_fue(nombre, antes), "note": _nota(antes[nombre])})
        return antes["report"]

    def evaluar(self, caso, avisar=lambda etapa: None):
        return self.seguir(self.empezar(caso), caso, avisar)

    def abrir(self, sesion):
        guardada = sesiones.leer(self.almacen, sesion)
        if guardada is None:
            raise ErrorGhost("esa evaluación ya no existe")
        return guardada

    def informe(self, sesion):
        """La evaluación terminada, con lo que haya decidido el escritor."""
        guardada = self.abrir(sesion)
        if "report" not in guardada["etapas"]:
            raise ErrorGhost("esa evaluación está a medias: síguela para ver el resultado")
        return {**guardada["etapas"]["report"], "decision": guardada["decision"]}

    def comparar(self, una, otra):
        return informe.comparar(self.informe(una), self.informe(otra))


def huella(caso):
    """Cambia si cambia la novela: entonces lo ya mirado no vale."""
    todo = "\0".join([caso.texto, *caso.prosas.values()])
    return hashlib.sha256(todo.encode()).hexdigest()[:16]


def _como_fue(nombre, antes):
    if nombre == "formal" and antes["formal"]["dictamen"]["status"] == "unchecked":
        return "skipped"
    return "done"


def _nota(resultado):
    if "dictamen" in resultado:
        return resultado["dictamen"].get("reason")
    return "; ".join(resultado.get("notes") or []) or None

"""El evaluador de ideas en la app: evalúa en segundo plano, guarda cada evaluación y recuerda qué decidiste."""

from __future__ import annotations

from ghostwriter.almacen import grafos as guardados
from ghostwriter.almacen import sesiones
from ghostwriter.almacen.base import Almacen
from ghostwriter.contratos import contratos
from ghostwriter.evaluador import caso, predictivo, repaso
from ghostwriter.evaluador.evaluador import ETAPAS, Evaluador
from ghostwriter.formal import lean
from ghostwriter.grafo import modelo
from ghostwriter.ia import ollama
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje import frases
from ghostwriter.lenguaje.modelo import ErrorGhost
from ghostwriter.markov.director import Director
from ghostwriter.taller import organizador

DECISIONES = ("accepted", "discarded", None)
MANERAS = {"continuar": "predict_continuation", "variar": "reword"}
ARRANQUES = 3
CUANTAS = 5


class Evaluaciones:
    """Une los tres motores con la carpeta: de aquí para abajo ninguno sabe de archivos ni de la app."""

    def __init__(self, carpeta, biblioteca, sagas, grafos, tareas, turno):
        self.carpeta, self.biblioteca, self.sagas, self.grafos = carpeta, biblioteca, sagas, grafos
        self.tareas, self.turno = tareas, turno
        self.almacen = Almacen(carpeta.raiz)
        self.director = Director(self.almacen)
        self.evaluador = Evaluador(self.almacen)

    # Mirar

    def lista(self, nombre):
        """Las evaluaciones de una historia, de la última a la primera, y con qué motores se cuenta."""
        self.carpeta.ruta(nombre)
        guardadas = sesiones.lista(self.almacen, nombre)
        return {"evaluaciones": list(map(_en_la_lista, guardadas)), "lean": bool(lean.programa()), "ia": _hay_ia()}

    def ver(self, nombre, sesion):
        """Una evaluación terminada, con sus hechos también en español y lo que cambia frente a la anterior."""
        dicho = self.evaluador.informe(sesion)
        historia = self._nucleo(nombre)[1].libro
        previa = self.evaluador.abrir(sesion)["propuesta"].get("version_de")
        for uno in [*dicho["proposal"]["earlier"], *(p for h in dicho["findings"] for p in h["evidence"])]:
            if uno["kind"] == "fact":
                uno["frase"] = _para_leer(uno["text"], historia)["frase"]
        return {
            **dicho,
            "hechos": [_para_leer(linea, historia) for linea in dicho["proposal"]["facts"]],
            "cambio": self._frente_a(previa, sesion) if previa else None,
        }

    def _frente_a(self, previa, sesion):
        try:
            return self.evaluador.comparar(previa, sesion)
        except ErrorGhost:  # la anterior se borró o se quedó a medias
            return None

    def que_podria_venir(self, nombre, escena):
        """Los pasos más probables detrás de una escena, ya probados con el núcleo."""
        with self.turno:
            pregunta = {"text": "¿Qué podría venir?", "kind": caso.IDEA, "scene": escena}
            este = self._caso(nombre, pregunta, None)
            self._aprender(este)
            return predictivo.que_podria_venir(este)

    def arranques(self, nombre, escena):
        """La «prediccion» con unas frases sueltas para seguir una escena. Tarda: las relee el modelo local, si está."""
        self._poner_al_dia(nombre)
        _, nucleo, prosas = self._nucleo(nombre)
        contexto = {"present": nucleo.historia.escenas[escena].presentes} if escena in nucleo.historia.escenas else {}
        return self._releidas(nombre, "predict_paragraph", prosas.get(escena, ""), ARRANQUES, context=contexto)

    # Cada motor por su lado

    def validar(self, nombre):
        """El «dictamen-formal» de la historia entera."""
        nucleo = self._nucleo(nombre)[1]
        with self.turno:
            return lean.validar(nucleo, nombre)

    def estilo(self, nombre, escena):
        """La «prediccion» que dice cuánto se aparta una escena del resto del libro."""
        este = self._caso(nombre, {"kind": caso.ESCENA, "scene": escena}, None)
        self._aprender(este)
        return predictivo.estilo(este)

    def frases(self, nombre, manera, texto, semilla=None):
        """La «prediccion» con frases hechas de lo leído, para seguir un texto o decirlo de otra manera. Suenan al libro,
        pero no entienden la historia. Con la misma semilla salen las mismas."""
        self._poner_al_dia(nombre)
        return self._releidas(nombre, MANERAS[manera], texto, CUANTAS, **({} if semilla is None else {"seed": semilla}))

    def _releidas(self, nombre, operacion, texto, cuantas, **mas):
        """Las de Markov; si hay modelo local y no está con otra cosa, sin las que no tienen sentido."""
        if self.tareas.leyendo or not _hay_ia():
            return self._markov(nombre, operacion, texto, count=cuantas, **mas)
        dicho = self._markov(nombre, operacion, texto, count=cuantas * repaso.DE_MAS, **mas)
        return contratos.comprobar("prediccion", repaso.releer(dicho, texto, cuantas, MODELO))

    def comparar(self, nombre, con):
        """La «prediccion» con lo que separa el estilo de una historia del de otra, o del de un texto de referencia."""
        self._poner_al_dia(nombre)
        if con.endswith(".ghost"):
            self._poner_al_dia(con)
        return self._markov(nombre, "compare_corpus", against=[f"obra:{con}"])

    def _markov(self, nombre, operacion, texto="", **mas):
        peticion = {"engine": "markov", "operation": operacion, "context_id": nombre, "text": texto, **mas}
        saga, _ = self.sagas.companeros(nombre)
        modelos = [*([f"saga:{saga}"] if saga else []), f"obra:{nombre}"]
        return self.director.pedir(contratos.sellar("peticion-prediccion", {"models": modelos, **peticion}))

    def _poner_al_dia(self, nombre):
        """Markov, al día con lo último guardado de este libro y de los demás de su saga. Solo vuelve a leer las escenas
        que han cambiado."""
        saga, otros = self.sagas.companeros(nombre)
        for libro in [nombre, *otros]:
            try:
                _, nucleo, prosas = self._nucleo(libro)
            except (ErrorGhost, OSError):
                if libro == nombre:
                    raise
                continue  # otro libro a medio escribir no impide seguir con este
            self.director.corpus.aprender_historia(libro, nucleo.libro, prosas, {"saga": saga})

    # Evaluar

    def evaluar(self, pide):
        """Empieza una evaluación, o sigue una que se cortó (`sesion`). La app va preguntando cómo va la tarea.

        `texto`, `escena`, `hechos` (los que confirma el escritor), `busca` (qué quiere conseguir), `version_de` y
        `ia`: si se quiere que lea también el modelo local."""
        self.tareas.exigir_libre(con_ia=False)
        este, sesion = self._preparar(pide)
        pasos = [dice for dice, _ in ETAPAS.values()]

        def trabajo(avance):
            self._aprender(este)
            self.evaluador.seguir(sesion, este, lambda dice: avance(pasos.index(dice) + 1, len(pasos)))
            return {}

        datos = {"archivo": pide["archivo"], "manuscrito": "la idea", "evaluacion": sesion, "pasos": pasos}
        return self.tareas.empezar(trabajo, len(pasos), **datos)

    def evaluar_ahora(self, pide, avisar=lambda dice: None):
        """Lo mismo, sin segundo plano: devuelve la evaluación."""
        este, sesion = self._preparar(pide)
        self._aprender(este)
        return self.evaluador.seguir(sesion, este, avisar)

    def _preparar(self, pide):
        nombre, sesion = pide["archivo"], pide.get("sesion")
        propuesta = {
            "text": pide.get("texto"),
            "scene": pide.get("escena"),
            "kind": pide.get("clase"),
            "facts": pide.get("hechos"),
            "purpose": pide.get("busca"),
        }
        if sesion:
            propuesta = self.evaluador.abrir(sesion)["propuesta"]
        modelo_ = MODELO if pide.get("ia", True) and _hay_ia() else None
        with self.turno:
            este = self._caso(nombre, propuesta, modelo_)
            self._recordar(nombre)
        return este, sesion or self.evaluador.empezar(este, pide.get("version_de"))

    def decidir(self, pide):
        """Lo que decide el escritor. Si ha llevado la idea a la novela, se guarda también cómo queda el grafo."""
        if pide["decision"] not in DECISIONES:
            raise ErrorGhost("decisión desconocida")
        self.evaluador.abrir(pide["sesion"])
        sesiones.decidir(self.almacen, pide["sesion"], pide["decision"])
        if pide["decision"] == "accepted":
            with self.turno:
                self._recordar(pide["archivo"])
        return self.lista(pide["archivo"])

    def borrar(self, pide):
        sesiones.borrar(self.almacen, pide["sesion"])
        return self.lista(pide["archivo"])

    # Lo que necesitan los motores

    def _nucleo(self, nombre):
        with self.turno:
            texto, _, md = self.biblioteca.todo(self.carpeta.ruta(nombre))
            return texto, self.biblioteca.nucleo(texto), organizador.prosas_de(md)

    def _caso(self, nombre, propuesta, modelo_):
        texto, nucleo, prosas = self._nucleo(nombre)
        motores = caso.Motores(lean.validar, self.director.pedir, modelo_)
        return caso.preparar(nombre, propuesta, texto, nucleo, prosas, motores, self.turno)

    def _aprender(self, este):
        self._poner_al_dia(este.archivo)

    def _recordar(self, nombre):
        guardados.recordar(self.almacen, nombre, modelo.exportar(self.grafos.de_historia(nombre)))


def _hay_ia():
    try:
        ollama.comprobar_ia(MODELO)
    except ErrorGhost:
        return False
    return True


def _para_leer(linea, historia):
    linea = caso.sin_marca(linea)
    try:
        return {"texto": linea, "frase": frases.de_linea(linea, historia)}
    except (ErrorGhost, LookupError):  # ya es una frase: «María está en…»
        return {"texto": linea, "frase": linea}


def _en_la_lista(guardada):
    propuesta = guardada["propuesta"]
    return {
        "sesion": guardada["id"],
        "texto": propuesta["text"],
        "clase": propuesta["kind"],
        "escena": propuesta["scene"],
        "estado": guardada["estado"],
        "decision": guardada["decision"],
        "cuando": guardada["tocada"],
    }

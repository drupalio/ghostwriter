"""La carpeta de historias y todo lo que se puede hacer con ella."""

from __future__ import annotations

from pathlib import Path

from ghostwriter.lenguaje import generos
from ghostwriter.nucleo.motor import TURNO
from ghostwriter.saga.formato import EXTENSION
from ghostwriter.taller.analisis import Analisis
from ghostwriter.taller.biblioteca import Biblioteca
from ghostwriter.taller.cambios import Cambios
from ghostwriter.taller.carpeta import Carpeta
from ghostwriter.taller.editor import Editor
from ghostwriter.taller.encargos import Encargos
from ghostwriter.taller.evaluaciones import Evaluaciones
from ghostwriter.taller.flujos import Flujos
from ghostwriter.taller.fuentes import CARPETA, Fuentes
from ghostwriter.taller.grafos import Grafos
from ghostwriter.taller.historial import Historial
from ghostwriter.taller.historias import Historias
from ghostwriter.taller.ideas import Ideas
from ghostwriter.taller.lecturas import Lecturas
from ghostwriter.taller.modelos import Modelos
from ghostwriter.taller.pantalla_saga import PantallaSaga
from ghostwriter.taller.preguntas import Preguntas
from ghostwriter.taller.revisiones import Revisiones
from ghostwriter.taller.sagas import Sagas
from ghostwriter.taller.senales import Senales
from ghostwriter.taller.tareas import Tareas
from ghostwriter.taller.versionado import Versionado
from ghostwriter.taller.word import Word
from ghostwriter.versiones.versiones import Versiones
from ghostwriter.verso.formas import FORMAS


class Taller:
    """La carpeta de historias y todo lo que se puede hacer con ella."""

    def __init__(self, raiz):
        self.turno = TURNO
        self.carpeta = Carpeta(raiz)
        self.versiones = Versiones(self.carpeta.raiz)
        self.historial = Historial(self.carpeta)
        self.biblioteca = Biblioteca(self.carpeta)
        self.sagas = Sagas(self.carpeta, self.biblioteca)
        self.senales = Senales(self.carpeta, self.sagas)
        self.pantalla_saga = PantallaSaga(self.carpeta, self.historial, self.biblioteca, self.sagas, self.senales)
        self.grafos = Grafos(self.carpeta, self.biblioteca, self.sagas, self.versiones)
        self.word = Word(self.carpeta, self.historial, self.turno)
        self.versionado = Versionado(self.carpeta, self.historial, self.biblioteca, self.word, self.versiones)
        self.tareas = Tareas()
        self.modelos = Modelos()
        self.encargos = Encargos(self.tareas)
        self.lecturas = Lecturas(self.carpeta, self.historial, self.biblioteca, self.tareas, self.turno)
        self.ideas = Ideas(self.carpeta, self.biblioteca, self.tareas, self.turno)
        self.historias = Historias(
            self.carpeta,
            self.historial,
            self.biblioteca,
            self.sagas,
            self.senales,
            self.pantalla_saga,
            self.word,
            self.versionado,
            self.ideas,
        )
        self.revisiones = Revisiones(self.carpeta, self.biblioteca)
        self.analisis = Analisis(self.carpeta, self.biblioteca)
        self.editor = Editor(self.carpeta, self.historial, self.biblioteca, self.sagas, self.revisiones, self.turno)
        self.cambios = Cambios(self.carpeta, self.historial, self.biblioteca, self.historias)
        self.fuentes = Fuentes(self.carpeta, self.historial, self.historias)
        self.flujos = Flujos(
            self.carpeta,
            self.historial,
            self.biblioteca,
            self.sagas,
            self.grafos,
            self.versiones,
            self.ideas,
            self.historias,
        )
        self.evaluaciones = Evaluaciones(
            self.carpeta, self.biblioteca, self.sagas, self.grafos, self.tareas, self.turno
        )
        self.preguntas = Preguntas(self)
        # Antes de guardar se mira cómo estaba todo, para tener con qué comparar; después, se avisa a la saga.
        self.historial.antes_de_guardar.append(self.senales.avisar_a_los_demas)
        self.historial.despues_de_guardar += [self.senales.avisar_a_los_demas, self.versionado.tras_guardar]

    def ocupado(self):
        """Si la IA está trabajando en algo, o se está descargando."""
        return self.tareas.leyendo or self.preguntas.pensando or self.modelos.bajando

    def archivos(self):
        propios = lambda final: [
            f for f in self.carpeta.listar(final) if CARPETA not in Path(f).parts
        ]  # sin las fuentes
        textos = [m for m in propios(".md") if Path(m).name.lower() != "readme.md"]
        words = [w for w in propios(".docx") if not Path(w).name.startswith("~$")]  # ~$: el bloqueo de Word
        return {
            "historias": self.carpeta.listar(".ghost"),
            "sagas": self.carpeta.listar(EXTENSION),
            "manuscritos": textos,
            "words": words,
            "generos": generos.para_elegir(),
            "formas": [{"clave": forma.clave, "nombre": forma.nombre, "dice": forma.dice} for forma in FORMAS.values()],
            "tarea": self.tareas.actual,
        }

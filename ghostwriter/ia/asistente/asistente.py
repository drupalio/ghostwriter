"""El asistente: contesta preguntas sobre una historia o una saga consultando el grafo.

Cómo contesta, en orden: `pistas` le da al modelo lo que la pregunta deja ver; el modelo pide lo que le falte con las
herramientas de `consultas`; y antes de dar por buena la respuesta se comprueban las escenas que cita sin haberlas mirado
y se le hace corregir lo que no existe."""

from __future__ import annotations

from ghostwriter.ia import ollama
from ghostwriter.ia.asistente import menciones
from ghostwriter.ia.asistente.consultas import Consultas
from ghostwriter.ia.asistente.novela import Novela
from ghostwriter.ia.asistente.pistas import Pistas
from ghostwriter.ia.asistente.textos import (
    ANTES,
    BREVE,
    COMO_HISTORIA,
    COMO_SAGA,
    CONSULTA,
    CORRIGE,
    MIRA,
    PASOS,
    QUITADA,
    SISTEMA,
    TOPE_CHARLA,
    TOPE_PENSANDO,
    TOPE_RESPUESTA,
    YA,
)
from ghostwriter.ia.ollama import MODELO
from ghostwriter.lenguaje.modelo import ErrorGhost


class Parada(Exception):
    """El escritor ha pedido parar."""


class Asistente:
    """Una conversación con el modelo sobre una novela."""

    def __init__(self, taller, archivo, modelo=None, mundo=None, avisa=None, sigue=None, pensar=False):
        """«avisa(consulta)» se llama en cada consulta, para contarlo; «sigue()» dice si hay que continuar. Con
        «pensar», el modelo razona antes de contestar: acierta más y tarda unas cinco veces más."""
        self.modelo, self.pensar = modelo or MODELO, pensar
        self.avisa, self.sigue = avisa or (lambda consulta: None), sigue or (lambda: True)
        self.novela = Novela(taller, archivo, mundo)
        self.consultas = Consultas(self.novela)
        self.mensajes, self.hechas = [], []  # hechas: las consultas, dichas para el escritor

    def instrucciones(self):
        escenas = self.novela.de_tipo("escena")
        ejemplo = self.novela.nodos[escenas[0]]["clave"] if escenas else "1"
        como = (COMO_SAGA if self.novela.es_saga else COMO_HISTORIA).format(ej=ejemplo)
        sistema = SISTEMA.format(como=como, ej="3 del libro 2" if self.novela.es_saga else ejemplo)
        return f"{sistema}\n\n{self.novela.catalogo()}"

    def preguntar(self, pregunta, antes=()):
        """{«texto»: la respuesta, «dudas»: lo que nombra y no existe, «consultas»: qué miró}. `antes`: las preguntas
        anteriores, [{pregunta, respuesta}]."""
        pregunta = " ".join(str(pregunta or "").split())[:2000]
        if not pregunta:
            raise ErrorGhost("escribe una pregunta")
        self.hechas = []
        self.consultas.miradas.clear()
        self.mensajes = [{"role": "system", "content": self.instrucciones()}]
        for previa in list(antes)[-ANTES:]:
            self._decir(str(previa["pregunta"])[:1000])
            self.mensajes.append({"role": "assistant", "content": str(previa["respuesta"])[:2000]})
        pistas = Pistas(pregunta, self.novela, self.consultas, self._anotar)
        entrada = pistas.texto()
        self._decir(f"{entrada}{BREVE}\n\nPregunta: {pregunta}" if entrada else pregunta)
        texto = self._contestar()
        if not self.hechas:  # ha contestado de memoria, con lo que le sonaba de la lista
            self.mensajes.pop()
            self._decir(CONSULTA)
            texto = self._contestar()
        texto = self._comprobar_escenas(texto, pregunta, pistas.leidas)
        texto = self._corregir_inventos(texto, pregunta)
        if not texto:
            raise ErrorGhost("el modelo no ha contestado nada: prueba a preguntarlo de otra forma")
        return {"texto": texto, "dudas": menciones.inventadas(self.novela, texto), "consultas": self.hechas}

    # Comprobar la respuesta

    def _comprobar_escenas(self, texto, pregunta, leidas):
        """Si habla de escenas que no ha mirado, se le dan y contesta otra vez."""
        faltan = menciones.sin_mirar(self.novela, texto, self.consultas.miradas)
        if not faltan:
            return texto
        self._anotar("Comprueba " + menciones.decir_escenas(self.novela, faltan) + " antes de contestar")
        self.mensajes.pop()  # sin su borrador delante: si lo ve, lo repite aunque el texto diga otra cosa
        escenas = sorted({*leidas, *faltan}, key=self.novela.puesto)
        resumenes = "\n\n".join(map(self.consultas.resumen, escenas))
        self._decir(MIRA.format(escenas=resumenes, pregunta=pregunta))
        return self._cerrar() or texto

    def _corregir_inventos(self, texto, pregunta):
        malas = ", ".join(menciones.inventadas(self.novela, texto))
        if not malas:
            return texto
        self._anotar("Corrige lo que no existe en la historia: " + malas)
        self._decir(CORRIGE.format(malas=malas, pregunta=pregunta))
        return self._cerrar() or texto

    # Hablar con el modelo

    def _contestar(self):
        """Deja que el modelo consulte lo que quiera, hasta PASOS veces, y devuelve lo que contesta."""
        for _ in range(PASOS):
            mensaje = self._charlar()
            llamadas = mensaje.get("tool_calls")
            if not llamadas:
                if mensaje["content"].strip():
                    return mensaje["content"].strip()
                break
            for llamada in llamadas:
                funcion = llamada.get("function") or {}
                nombre, args = funcion.get("name") or "", funcion.get("arguments") or {}
                self._anotar(self.consultas.contar(nombre, args))
                resultado = self.consultas.consultar(nombre, args)
                self.mensajes.append({"role": "tool", "tool_name": nombre, "content": resultado})
        self._decir(YA)
        return self._cerrar()

    def _cerrar(self):
        """La respuesta final, ya sin poder consultar."""
        return self._charlar(con_consultas=False)["content"].strip()

    def _charlar(self, con_consultas=True):
        self._exigir_que_siga()
        self._aligerar()
        respuesta = ollama.charlar(
            self.mensajes,
            self.modelo,
            TOPE_PENSANDO if self.pensar else TOPE_RESPUESTA,
            herramientas=self.consultas.herramientas if con_consultas else None,
            pensar=self.pensar,
        )
        self._exigir_que_siga()
        dicho = respuesta.get("message") or {}
        mensaje = {"role": "assistant", "content": dicho.get("content") or ""}
        if dicho.get("tool_calls") and con_consultas:
            mensaje["tool_calls"] = dicho["tool_calls"]
        self.mensajes.append(mensaje)
        return mensaje

    def _decir(self, texto):
        self.mensajes.append({"role": "user", "content": texto})

    def _anotar(self, consulta):
        self.hechas.append(consulta)
        self.avisa(consulta)

    def _exigir_que_siga(self):
        if not self.sigue():
            raise Parada

    def _aligerar(self):
        """Si la conversación ya no cabe, suelta las consultas más viejas; las dos últimas se quedan siempre."""
        total = sum(len(mensaje["content"]) for mensaje in self.mensajes)
        for mensaje in [mensaje for mensaje in self.mensajes if mensaje["role"] == "tool"][:-2]:
            if total <= TOPE_CHARLA:
                return
            if mensaje["content"] != QUITADA:
                total -= len(mensaje["content"]) - len(QUITADA)
                mensaje["content"] = QUITADA

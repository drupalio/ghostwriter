"""Los hechos, en lenguaje .ghost, que supondría escribir una idea."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas
from ghostwriter.ia.lectura.buscar_hilos import RESPONDE
from ghostwriter.ia.lectura.buscar_objetos import ACCION
from ghostwriter.ia.lectura.cuerpos import HERIDA, MUERTE
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.sintaxis import entrecomillar

HECHOS = """Lees una idea para una escena de novela y dices dos cosas.
- emocion: la que sentiría {}, en una sola palabra, un sustantivo. Piensa en lo que le pasa y en lo que hace.
- intensidad: 1 apenas se nota, 3 normal, 5 fuera de sí. Lo habitual es 2, 3 o 4.
- acciones: qué hace alguien con estos objetos: {}. Solo si la idea lo dice; si no, lista vacía. «da» es entregarlo
  a otro, y «a» es quien lo recibe. «coge» es quedárselo. «usa» es servirse de él. «deja» es soltarlo, perderlo o venderlo. «destruye» es acabar con él."""
SUPONE = """Lees una idea para una escena y una afirmación. ¿Al terminar esa escena la afirmación sería cierta?
sí = la idea lo dice o lo implica claramente. casi = se intenta, se busca, se teme, se sospecha o se insinúa.
no = no tiene que ver."""
DANO = HERIDA + r"|\b(hier|golpe|apuñal|enferm|dispar|atac|agred|empuj|envenen)"
CUENTA = r"\b(confies|revel|cuent|admit|dice|explic|reconoc)"
AVERIGUA = r"\b(descubr|averigu|se entera|encuentr|deduce|comprend|comprueb)"
USA = r"\b(us|emple|apuñal|amenaz|con (el|la|su|un|una))\b|\bapuñal"


def buscar_hechos(idea, historia, vivos, abiertos, modelo):
    """El código busca candidatos y la IA los juzga."""
    return _Idea(idea, historia, vivos, modelo).hechos(abiertos)


class _Idea:
    def __init__(self, texto, historia, vivos, modelo):
        self.texto, self.historia, self.modelo = texto, historia, modelo
        donde = {}
        for personaje in vivos:
            m = re.search(rf"\b{re.escape(personaje)}\b", texto, re.IGNORECASE)
            if m:
                donde[personaje] = m.start()
        self.gente = sorted(donde, key=donde.get)  # en el orden en que salen: el primero es quien actúa
        self.nombres = {palabra for personaje in historia.personajes for palabra in citas.palabras(personaje)}
        self.clave = citas.palabras(texto) - self.nombres

    def hechos(self, abiertos):
        muertos = self._muertos()
        lineas = [f"presentes {', '.join(map(entrecomillar, self.gente))}"] if self.gente else []
        lineas += [f"muere {entrecomillar(muerto)}" for muerto in muertos]
        lineas += self._heridas(muertos) + self._saberes() + self._hilos(abiertos) + self._sucesos()
        if not self.gente:
            return lineas
        return lineas + self._acciones_y_emocion(muertos)

    def _dice(self, patron):
        return re.search(patron, self.texto, re.IGNORECASE)

    def _toca(self, texto):
        """Si habla de lo mismo, sin contar los nombres de los personajes."""
        return self.clave & (citas.palabras(texto) - self.nombres)

    def _supone(self, afirmacion):
        """Si la afirmación sería cierta al acabar la escena, según la IA."""
        veredicto = esquemas.obj(veredicto=esquemas.uno_de(["sí", "casi", "no"]))
        respuesta = ollama.pedir(SUPONE, f"IDEA: {self.texto}\nAFIRMACIÓN: {afirmacion}", veredicto, self.modelo)
        return respuesta["veredicto"] == "sí"

    def _muertos(self):
        if not self._dice(MUERTE):
            return []
        return [personaje for personaje in self.gente if self._supone(f"{personaje} ha muerto")]

    def _heridas(self, muertos):
        if not self._dice(DANO):
            return []
        return [
            f'sufre {entrecomillar(personaje)} "herida"'
            for personaje in self.gente
            if personaje not in muertos and self._supone(f"{personaje} ha recibido una herida en su cuerpo")
        ]

    def _saberes(self):
        if not self.gente:
            return []
        quien, oyente = (*self.gente, None)[:2]
        lineas = []
        for secreto, que in self.historia.secretos.items():
            if not self._toca(que):
                continue
            quien_y_que = f"{entrecomillar(quien)} {entrecomillar(secreto)}"
            if (
                self._dice(CUENTA)
                and oyente
                and self._supone(f"{oyente} sabe esto porque se lo ha dicho {quien}: {que}")
            ):
                lineas.append(f"revela {quien_y_que} a {entrecomillar(oyente)}")
            elif self._dice(AVERIGUA) and self._supone(f"{quien} se ha enterado de esto: {que}"):
                lineas.append(f"descubre {quien_y_que}")
        return lineas

    def _hilos(self, abiertos):
        lineas, preguntas = [], self.historia.hilos
        for hilo in abiertos:
            if not self._toca(preguntas[hilo]):
                continue
            respuesta = ollama.pedir(
                RESPONDE,
                f"PREGUNTA: {preguntas[hilo]}\n\nESCENA: {self.texto}.",
                esquemas.obj(respuesta=TXT, veredicto=esquemas.uno_de(["sí", "a medias", "no"])),
                self.modelo,
            )
            verbo = {"sí": "cierra", "a medias": "avanza"}.get(respuesta["veredicto"])
            if verbo:
                lineas.append(f"{verbo} {entrecomillar(hilo)}")
        return lineas

    def _sucesos(self):
        return [
            f"ocurre {entrecomillar(suceso)}"
            for suceso, que in self.historia.posibles.items()
            if self._toca(que) and self._supone(que)
        ]

    def _acciones_y_emocion(self, muertos):
        protagonista = self.gente[0]
        objetos = [objeto for objeto in self.historia.objetos if citas.nombra(objeto, self.texto)]
        quien = esquemas.uno_de(self.gente)
        accion = esquemas.obj(
            hecho=esquemas.uno_de([*ACCION, "usa"]),
            personaje=quien,
            objeto=esquemas.uno_de(objetos or ["-"]),
            a=esquemas.o_nada(quien),
        )
        respuesta = ollama.pedir(
            HECHOS.format(protagonista, ", ".join(objetos) or "ninguno"),
            self.texto,
            esquemas.obj(emocion=TXT, intensidad=esquemas.uno_de("12345"), acciones=esquemas.lista(accion)),
            self.modelo,
        )
        acciones = map(self._accion, respuesta["acciones"] if objetos else [])
        lineas = list(dict.fromkeys(filter(None, acciones)))
        siente = sintaxis.limpio(respuesta["emocion"]).lower().rstrip(".")
        if siente and len(siente) < 30 and protagonista not in muertos:
            lineas.append(f'emocion {entrecomillar(protagonista)} "{siente}" {respuesta["intensidad"]}')
        return lineas

    def _accion(self, accion):
        """La acción en lenguaje .ghost, o None si la idea no la dice."""
        verbo, receptor = accion["hecho"], accion["a"]
        quien, objeto = entrecomillar(accion["personaje"]), entrecomillar(accion["objeto"])
        if not self._dice(ACCION.get(verbo, USA)):
            return None
        if verbo == "destruye":
            return f"destruye {objeto}"
        if verbo != "da":
            return f"{verbo} {quien} {objeto}"
        return None if receptor in (None, accion["personaje"]) else f"da {quien} {objeto} a {entrecomillar(receptor)}"

"""Qué podría pasar después de una escena."""

from __future__ import annotations

import re

from ghostwriter.ia import esquemas, ollama
from ghostwriter.ia.esquemas import TXT
from ghostwriter.ia.lectura import citas, contexto, cuerpos
from ghostwriter.ia.lectura.cuerpos import MUERTE
from ghostwriter.ia.lectura.hechos import buscar_hechos
from ghostwriter.ia.ollama import CALMA
from ghostwriter.lenguaje import sintaxis
from ghostwriter.lenguaje.modelo import ErrorGhost

FUTURO = """Ayudas a un novelista a pensar qué podría pasar después. Lees su historia hasta donde va y propones
consecuencias de lo que YA ha ocurrido. Responde en español.
Para cada plazo, 4 propuestas muy distintas entre sí:
- corto: en la escena siguiente. La reacción inmediata a lo último que ha pasado.
- medio: unas escenas después. Lo que se complica por culpa de eso.
- largo: hacia el final del libro. Cómo queda alguien o qué se resuelve.
En cada una:
- cita: primero, copia literal de una frase del texto que deja algo pendiente. Usa citas distintas.
- quien: el personaje que actúa.
- porque: por qué eso traería consecuencias, en menos de 15 palabras. Solo con lo que dice el texto: no inventes hechos pasados.
- que: la consecuencia, empezando por el nombre de «quien», en menos de 15 palabras y en presente («Ana huye», no «Ana huyó»). Una acción que cambie la
  historia: alguien descubre, confiesa, traiciona, huye, ataca, pierde o decide algo. No valen gestos, miradas ni sentimientos.
Usa solo personajes que ya existen. Los muertos no actúan. No repitas lo que ya ha pasado."""
# Gestos y estados de ánimo: no hacen avanzar la historia.
FLOJO = r"\bse (siente|sienta|queda (mirando|en silencio|quiet)|muestra)|\bmira (a|al|hacia|fijamente)\b|\bobserva\b"
PLAZOS = {
    "corto": "¿Qué es más probable que pase en la escena siguiente?",
    "medio": "¿Qué es más probable que pase unas escenas más adelante?",
    "largo": "¿Qué es más probable que haya pasado al final del libro?",
}


def buscar_futuros(historia, escenas, modelo, mundo="", avance=lambda paso, total: None):
    """({plazo: [{que, porque, cita, escena, peso}]}, lo descartado), de más a menos probable."""
    texto, muertos = contexto.contexto_hasta(historia, escenas, _muertos_sin_anotar(historia, escenas, modelo), mundo)
    vivos = [personaje for personaje in historia.personajes if personaje not in muertos]
    if not vivos:
        raise ErrorGhost("no queda ningún personaje que pueda actuar")
    abiertos = contexto.hilos_abiertos(historia, [escena for escena, _ in escenas])
    propuesta = esquemas.lista(esquemas.obj(cita=TXT, quien=esquemas.uno_de(vivos), porque=TXT, que=TXT))
    avance(1, len(PLAZOS) + 1)
    respuesta = ollama.pedir(FUTURO, texto, esquemas.obj(**{plazo: propuesta for plazo in PLAZOS}), modelo)
    criba, futuros = _Criba(texto, escenas, muertos), {}
    for n, (plazo, pregunta) in enumerate(PLAZOS.items(), 2):
        avance(n, len(PLAZOS) + 1)
        buenas = criba.pasar(respuesta[plazo])
        if len(buenas) < 3:
            otras = ollama.pedir(
                FUTURO,
                f"{texto}\n\nPropón solo para el plazo {plazo}. Ya están propuestas, busca otras "
                "que no se parezcan:\n- " + "\n- ".join(criba.vistas),
                esquemas.obj(**{plazo: propuesta}),
                modelo,
            )
            buenas += criba.pasar(otras[plazo])
        futuros[plazo] = [
            {**idea, "hechos": buscar_hechos(idea["que"], historia, vivos, abiertos, modelo)}
            for idea in _las_mas_probables(buenas[:4], pregunta, texto, modelo)
        ]
    return futuros, criba.descartes


def _muertos_sin_anotar(historia, escenas, modelo):
    """Quien muere en el texto tampoco actúa, aunque el autor no lo haya apuntado."""
    anotadas = {hecho.escena for verbo, _, _, hecho in historia.sucesos if verbo == "muere"}
    muertos = []
    for escena, texto in escenas:
        if escena in anotadas or not historia.personajes or not re.search(MUERTE, texto, re.IGNORECASE):
            continue
        lineas, _ = cuerpos.buscar_cuerpos(texto, list(historia.personajes), modelo)
        muertos += [sintaxis.trocear(linea)[1][0] for linea in lineas if linea.startswith("muere ")]
    return muertos


class _Criba:
    """Se queda con las propuestas que valen: con una cita del texto, sin gente nueva y sin repetirse."""

    def __init__(self, contexto, escenas, muertos):
        self.sabido = set(re.findall(r"\w+", contexto.lower()))
        self.planos = {escena: " ".join(texto.split()) for escena, texto in escenas}
        self.muertos = muertos
        self.vistas, self.descartes = [], []

    def pasar(self, propuestas):
        buenas = []
        for propuesta in propuestas[:6]:
            que = sintaxis.limpio(propuesta["que"]).rstrip(".")
            escena, cita = self._donde(propuesta["cita"])
            if cita and self._vale(que):
                self.vistas.append(que)
                buenas.append({"que": que, "cita": citas.corta(cita), "escena": escena})
            else:
                self.descartes.append(que)
        return buenas

    def _donde(self, cita):
        """La última escena que dice eso, y cómo lo dice."""
        for escena in reversed(self.planos):
            hallada = citas.citada(cita, self.planos[escena])
            if hallada:
                return escena, hallada
        return None, None

    def _vale(self, que):
        if not que or re.search(FLOJO, que):
            return False
        nombres = re.findall(r"(?<=\s)[A-ZÁÉÍÓÚÑ]\w+", que)
        if any(nombre.lower() not in self.sabido for nombre in nombres):
            return False
        if any(re.match(rf"(don |doña )?{re.escape(muerto)}\b", que, re.IGNORECASE) for muerto in self.muertos):
            return False
        return not any(citas.parecidas(que, vista) for vista in self.vistas)


def _las_mas_probables(ideas, pregunta, contexto, modelo):
    """Hasta tres, de más a menos probable, con su peso entre las tres."""
    if len(ideas) > 1:
        opciones = [idea["que"] for idea in ideas]
        pesos = ollama.pesar(ollama.sondear(pregunta, contexto, opciones, modelo), CALMA)
    else:
        pesos = [1.0] * len(ideas)
    primeras = sorted(zip(pesos, ideas), key=lambda idea: -idea[0])[:3]
    total = sum(peso for peso, _ in primeras) or 1
    return [{**idea, "peso": peso / total} for peso, idea in primeras]

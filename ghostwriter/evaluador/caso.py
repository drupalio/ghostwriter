"""Lo que se está evaluando y con qué: la propuesta, la novela tal como está y los otros dos motores."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field

from ghostwriter.flujo import redaccion
from ghostwriter.flujo.ensayo import con_escena
from ghostwriter.lenguaje import lectura
from ghostwriter.lenguaje.modelo import CONFIRMADO, ErrorGhost
from ghostwriter.lenguaje.vocabulario import MARCA
from ghostwriter.manuscrito.prosa import prosa as lo_que_se_lee
from ghostwriter.nucleo.nucleo import Nucleo

IDEA, TEXTO, ESCENA, OBRA = "idea", "text", "scene", "story"  # las clases de propuesta
PALABRAS_DE_TEXTO = 80  # a partir de aquí, lo que se da es prosa y no una idea contada

# Naturaleza de un hallazgo: tres cosas que no hay que confundir
DEMOSTRABLE, EDITORIAL, RIESGO = "demonstrable", "editorial", "creative_risk"
BLOQUEA, GRAVE, LEVE, NOTA = "blocking", "major", "minor", "note"


@dataclass
class Motores:
    """Los otros dos motores, como funciones que reciben y devuelven mensajes; y el modelo local, si está."""

    formal: Callable  # (núcleo, contexto, núcleo de antes) -> «dictamen-formal»
    prediccion: Callable  # «peticion-prediccion» -> «prediccion»
    modelo: str | None = None  # el de Ollama; None: sin IA


@dataclass
class Caso:
    """Una propuesta sobre una novela. `texto`: el .ghost entero; `prosas`: {escena: lo que se lee}."""

    archivo: str
    propuesta: dict  # text, scene, kind, facts, purpose
    texto: str
    nucleo: Nucleo
    prosas: dict
    motores: Motores
    turno: AbstractContextManager = field(default_factory=nullcontext)  # para usar Z3: solo un hilo a la vez
    _probados: dict = field(default_factory=dict)

    @property
    def clase(self):
        return self.propuesta["kind"]

    @property
    def historia(self):
        return self.nucleo.libro

    @property
    def escena(self):
        """La escena de la que se habla; en una idea, la última que ya habrá pasado."""
        return self.propuesta["scene"]

    @property
    def es_nuevo(self):
        """¿Añade algo a la novela, o se evalúa lo que ya está escrito?"""
        return self.clase in (IDEA, TEXTO)

    def con(self, lineas, detras=None):
        """(núcleo, lo insertado) de la novela con esos hechos en una escena más. ErrorGhost si no se pueden decir."""
        clave = (tuple(lineas), detras or self.escena)
        if clave not in self._probados:
            with self.turno:
                nueva = con_escena(self.nucleo, self.texto, clave[1], lineas)
                self._probados[clave] = Nucleo(lectura.leer(nueva.texto)), nueva
        return self._probados[clave]

    def se_puede_decir(self, linea):
        """El motivo por el que no vale una línea, o None."""
        try:
            self.con([linea])
        except ErrorGhost as error:
            return str(error).partition(": ")[2] or str(error)
        return None


def preparar(archivo, propuesta, texto, nucleo, prosas, motores, turno=None):
    """El caso, con lo que la propuesta no dice: de qué clase es y detrás de qué escena iría."""
    escrito, escena = (propuesta.get("text") or "").strip(), propuesta.get("scene")
    escenas = list(nucleo.libro.escenas)
    if escena is not None and escena not in escenas:
        raise ErrorGhost(f"no hay ninguna escena {escena}")
    clase = propuesta.get("kind")
    if not clase and escrito:
        clase = TEXTO if len(escrito.split()) >= PALABRAS_DE_TEXTO else IDEA
    clase = clase or (ESCENA if escena else OBRA)
    if clase in (IDEA, TEXTO):
        if not escrito:
            raise ErrorGhost("cuenta la idea que quieres evaluar")
        if not escenas:
            raise ErrorGhost("escribe antes alguna escena: una idea se evalúa contra lo que ya hay")
        escena = escena or escenas[-1]
    if clase == ESCENA and not escena:
        raise ErrorGhost("di qué escena quieres evaluar")
    prosas = {ident: limpia for ident, prosa in prosas.items() if (limpia := lo_que_se_lee(prosa).strip())}
    propuesta = {
        "text": escrito,
        "scene": escena,
        "kind": clase,
        "facts": list(propuesta.get("facts") or []),
        "purpose": (propuesta.get("purpose") or "").strip() or None,
    }
    return Caso(archivo, propuesta, texto, nucleo, prosas, motores, turno or nullcontext())


def leida(linea):
    """La línea, marcada como lo que es: una lectura que el escritor no ha confirmado."""
    return linea if linea.rstrip().endswith(MARCA) else f"{linea} {MARCA}"


def sin_marca(linea):
    return linea.partition(" #?")[0].rstrip()


def hallazgo(categoria, naturaleza, gravedad, fuente, descripcion, **mas):
    """Algo que decir de la propuesta. `verified`: lo ha comprobado el código o una segunda opinión."""
    firma = hashlib.sha256(f"{categoria}|{fuente}|{descripcion}".encode()).hexdigest()[:10]
    return {
        "id": f"{categoria}-{firma}",
        "category": categoria,
        "nature": naturaleza,
        "severity": gravedad,
        "source": fuente,
        "certainty": CONFIRMADO,
        "description": descripcion,
        "recommendation": None,
        "evidence": [],
        "verified": True,
        "scenes": [],
        **mas,
    }


def de_hecho(hecho, insertada=None):
    """Un hecho como prueba, con la línea que tiene en la novela (ninguna, si es de la propuesta)."""
    linea = insertada.original(hecho.linea) if insertada else hecho.linea
    return prueba("fact", sin_marca(hecho.texto), hecho.escena, linea)


def prueba(clase, texto, escena=None, linea=None):
    return {"kind": clase, "text": redaccion.corta(" ".join(texto.split()), 300), "scene": escena, "line": linea}

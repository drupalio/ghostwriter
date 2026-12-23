"""Si es verdad, en una escena, lo que pregunta una ley: «muere Ana», «tiene Ana llave», «edad Ana > 40»…"""

from __future__ import annotations

import itertools
import re

import z3

from ghostwriter.lenguaje.vocabulario import COMPARA, EVENTOS_LEY
from ghostwriter.nucleo import edades, lugares, saber
from ghostwriter.nucleo.modelo import ORDEN


class Predicados:
    """Cada respuesta es (verdad, hecho): verdad es True, False o None si no se puede saber, y el hecho es la línea que
    lo dice, si hay una."""

    def __init__(self, nucleo):
        self.nucleo, self.historia = nucleo, nucleo.historia
        self.pasa = _lo_que_pasa(nucleo)
        self._recordado = {}
        self._estados = {
            "presente": self._presente,
            "en": self._en,
            "tiene": self._tiene,
            "vivo": self._vivo,
            "muerto": self._muerto,
            "sabe": self._sabe,
        }

    def literal(self, ident, literal, nombres):
        """[¬] átomo, con cada variable de la ley cambiada por su nombre."""
        negado, atomo = literal
        verdad, hecho = self._atomo(ident, atomo, nombres)
        return (None if verdad is None else verdad != negado), hecho

    def _atomo(self, ident, atomo, nombres):
        predicado, args, operador, valor = atomo
        args = [nombres.get(a, a) for a in args]
        if predicado in EVENTOS_LEY:
            hecho = self.pasa[ident].get((predicado, *args))
            return hecho is not None, hecho
        if predicado in self.historia.posibles:
            return self._ocurre(ident, predicado, *args)
        if predicado in self._estados:
            return self._estados[predicado](ident, *args)
        if predicado == "edad":
            return self._edad(ident, args[0], operador, valor), None
        return self._propiedad(ident, predicado, args[0], operador, nombres.get(valor, valor)), None

    def _recordar(self, clave, calcular):
        if clave not in self._recordado:
            self._recordado[clave] = calcular()
        return self._recordado[clave]

    # Sucesos y estados

    def _ocurre(self, ident, suceso, personaje=None):
        for clave, hecho in self.pasa[ident].items():
            if clave[:2] == ("ocurre", suceso) and (personaje is None or clave[2] in (personaje, None)):
                return True, hecho
        return False, None

    def _con_que_nombre(self, ident, personaje):
        """El nombre con el que está presente en la escena, o None."""
        presentes = self.historia.escenas[ident].presentes
        return next((p for p in presentes if self.nucleo.es(p, personaje)), None)

    def _presente(self, ident, personaje):
        nombre = self._con_que_nombre(ident, personaje)
        return nombre is not None, self.historia.escenas[ident].quienes.get(nombre)

    def _en(self, ident, personaje, lugar):
        donde = self.historia.escenas[ident].lugar
        if self._con_que_nombre(ident, personaje) is None or not donde:
            return False, None
        dentro = lugares.dentro(self.nucleo, donde[0], lugar)
        return dentro, donde[1] if dentro else None

    def _tiene(self, ident, personaje, objeto):
        for clave, hecho in self.pasa[ident].items():
            if clave in (("coge", personaje, objeto), ("usa", personaje, objeto)):
                return True, hecho
            if clave[0] == "da" and clave[2:4] == (objeto, personaje):
                return True, hecho
        return objeto in self._situacion(ident, personaje).get("lleva", []), None

    def _vivo(self, ident, personaje):
        muerto, hecho = self._muerto(ident, personaje)
        return not muerto, hecho

    def _muerto(self, ident, personaje):
        hecho = self.pasa[ident].get(("muere", personaje))
        return hecho is not None or bool(self._situacion(ident, personaje).get("muerto")), hecho

    def _situacion(self, ident, personaje):
        return self.nucleo.situacion.get(ident, {}).get(personaje, {})

    def _sabe(self, ident, personaje, secreto):
        calcular = lambda: self._lo_sabia(ident, personaje, secreto)
        return self._recordar(("sabe", ident, personaje, secreto), calcular), None

    def _lo_sabia(self, ident, personaje, secreto):
        """Como en los huecos: si nada cuenta cómo lo supo, no lo sabe."""
        nucleo = self.nucleo
        fin = (nucleo.inicio[ident] + 1) * ORDEN
        origen = nucleo.fuentes.get((nucleo.uno[personaje], secreto), [])
        if origen is None:
            lo_sabe = saber.sabe_desde(nucleo, personaje, secreto) < fin
        elif origen:
            lo_sabe = z3.Or([momento < fin for momento in origen])
        else:
            return False
        if nucleo.seguro(lo_sabe):
            return True
        return None if nucleo.posible(lo_sabe) else False

    # Valores que se comparan

    def _edad(self, ident, personaje, operador, valor):
        nucleo = self.nucleo
        dias = self._recordar(("dias", ident), lambda: nucleo.extremos(nucleo.inicio[ident]))
        m = re.fullmatch(r"(?:entre (\d+) y )?(\d+) años", edades.decir_edad(nucleo, personaje, dias))
        if not m:
            return None
        minima, maxima = int(m[1] or m[2]), int(m[2])
        respuestas = {COMPARA[operador](anios, valor) for anios in range(minima, maxima + 1)}
        return respuestas.pop() if len(respuestas) == 1 else None

    def _propiedad(self, ident, propiedad, quien, operador, valor):
        """Lo último que se dijo, contando esta escena."""
        rasgos = self._recordar(("rasgos", ident), lambda: self.nucleo.rasgos(ident, incluida=True))
        tiene = rasgos.get(quien, {}).get(propiedad)
        if tiene is None:
            return None
        _, tipo, _, _ = self.historia.propiedades[propiedad]
        return COMPARA[operador](float(tiene) if tipo == "Número" else tiene, valor)


def _lo_que_pasa(nucleo):
    """escena -> {(suceso, argumentos…): hecho}, una vez cada cosa."""
    pasa = {escena: {} for escena in nucleo.historia.escenas}
    for verbo, args, _, hecho in nucleo.historia.sucesos:
        pasa[hecho.escena].setdefault((verbo, *_nombres_de(verbo, args)), hecho)
    for escena in nucleo.historia.escenas.values():
        for verbo, personaje, secreto, _, hecho in escena.saberes:
            if verbo in ("descubre", "revela"):
                pasa[escena.id].setdefault((verbo, personaje, secreto), hecho)
    if nucleo.pruebas:  # lo que hace una persona lo hace con todos sus nombres
        for hechos in pasa.values():
            for (verbo, *args), hecho in list(hechos.items()):
                for otros in itertools.product(*[nucleo.nombres(x) if x in nucleo.uno else [x] for x in args]):
                    hechos.setdefault((verbo, *otros), hecho)
    return pasa


def _nombres_de(verbo, args):
    """Los argumentos por los que se puede preguntar, sin las palabras de enlace ni lo opcional."""
    if verbo == "da":  # da PERSONAJE OBJETO a PERSONAJE
        return args[0], args[1], args[3]
    if verbo == "deja":  # deja PERSONAJE OBJETO [en LUGAR]
        return tuple(args[:2])
    if verbo in ("sufre", "sana"):  # sufre PERSONAJE "qué"
        return (args[0],)
    if verbo == "ocurre":  # ocurre SUCESO [PERSONAJE]
        return args[0], args[1] if len(args) > 1 else None
    return tuple(args)

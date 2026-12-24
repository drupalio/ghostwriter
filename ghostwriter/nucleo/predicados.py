"""Si es verdad, en una escena, lo que pregunta una ley: «muere Ana», «tiene Ana llave», «edad Ana > 40»…"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

from ghostwriter.lenguaje.modelo import Hecho
from ghostwriter.lenguaje.vocabulario import COMPARA, DE_OBJETO, EVENTOS_LEY
from ghostwriter.nucleo import lugares
from ghostwriter.nucleo.formulas import no, o, y


@dataclass(frozen=True)
class Respuesta:
    """Cuándo es verdad y cuándo es mentira. Si no pasa ninguna de las dos, no se sabe."""

    cierto: object
    falso: object
    hecho: Hecho | None = None  # la línea que lo dice, si hay una
    por_silencio: bool | None = None  # cuál de las dos (True o False) sale de que nadie lo cuente, no de algo escrito

    def negada(self):
        callado = None if self.por_silencio is None else not self.por_silencio
        return Respuesta(self.falso, self.cierto, self.hecho, callado)


class Predicados:
    """Contesta con el reloj que se le dé (ver reloj.py)."""

    def __init__(self, nucleo, reloj):
        self.nucleo, self.historia, self.reloj = nucleo, nucleo.historia, reloj
        self.pasan = _lo_que_pasa(nucleo)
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
        negado, (predicado, args, operador, valor) = literal
        clave = (ident, predicado, *[nombres.get(a, a) for a in args], operador, nombres.get(valor, valor))
        if clave not in self._recordado:
            self._recordado[clave] = self._atomo(ident, predicado, clave[2:-2], operador, clave[-1])
        respuesta = self._recordado[clave]
        return respuesta.negada() if negado else respuesta

    def _atomo(self, ident, predicado, args, operador, valor):
        if predicado in EVENTOS_LEY:
            return self._escrito(self.pasan[ident].get((predicado, *args)))
        if predicado in self.historia.posibles:
            return self._ocurre(ident, predicado, *args)
        if predicado in self._estados:
            return self._estados[predicado](ident, *args)
        if predicado == "edad":
            return self._edad(ident, args[0], operador, valor)
        return self._propiedad(ident, predicado, args[0], operador, valor)

    # Sucesos y estados

    def _escrito(self, hecho):
        """Pasa si está escrito; si nadie lo cuenta, no pasa."""
        return Respuesta(self.reloj.pasa(hecho), False, hecho) if hecho else Respuesta(False, True, None, False)

    def _ocurre(self, ident, suceso, personaje=None):
        for clave, hecho in self.pasan[ident].items():
            if clave[:2] == ("ocurre", suceso) and (personaje is None or clave[2] in (personaje, None)):
                return self._escrito(hecho)
        return self._escrito(None)

    def _presente(self, ident, personaje):
        """Con cualquiera de sus nombres."""
        quienes = self.historia.escenas[ident].quienes
        return self._escrito(next((hecho for p, hecho in quienes.items() if self.nucleo.es(p, personaje)), None))

    def _en(self, ident, personaje, lugar):
        presente, donde = self._presente(ident, personaje), self.historia.escenas[ident].lugar
        if presente.cierto is False or not donde:
            return self._escrito(None)
        consta = y(presente.cierto, self.reloj.pasa(donde[1]))
        if lugares.dentro(self.nucleo, donde[0], lugar):
            return Respuesta(consta, False, donde[1])
        return Respuesta(False, consta, donde[1])

    def _tiene(self, ident, personaje, objeto):
        for clave, hecho in self.pasan[ident].items():
            if clave in (("coge", personaje, objeto), ("usa", personaje, objeto)):
                return self._escrito(hecho)
            if clave[0] == "da" and clave[2:4] == (objeto, personaje):
                return self._escrito(hecho)
        manos = self._recordar(("manos", objeto), lambda: _de_mano_en_mano(self.historia, objeto))
        suyo = lambda quien: quien is not None and self.nucleo.es(quien, personaje)
        lo_tiene = self._ultimo(manos, lambda escena: self._antes(escena, ident), suyo)
        return Respuesta(lo_tiene, no(lo_tiene), None, None if manos else False)

    def _vivo(self, ident, personaje):
        """Estar vivo no hay que contarlo."""
        muerto = self._muerto(ident, personaje)
        return Respuesta(muerto.falso, muerto.cierto, muerto.hecho)

    def _muerto(self, ident, personaje):
        muertes = [
            hecho for pasan in self.pasan.values() for clave, hecho in pasan.items() if clave == ("muere", personaje)
        ]
        muerto = o(*[y(self.reloj.pasa(hecho), self._hasta(hecho.escena, ident)) for hecho in muertes])
        return Respuesta(muerto, no(muerto), self.pasan[ident].get(("muere", personaje)), False)

    def _sabe(self, ident, personaje, secreto):
        """Como en los huecos: si nada cuenta cómo lo supo, no lo sabe."""
        return Respuesta(*self.reloj.sabe(ident, personaje, secreto), None, False)

    # Valores que se comparan

    def _edad(self, ident, personaje, operador, valor):
        """Todas las comparaciones se reducen a si ha cumplido ya unos años."""
        ya = lambda anios: Respuesta(*self.reloj.cumplidos(ident, personaje, anios))
        desde, pasados = ya(math.ceil(valor)), ya(math.floor(valor) + 1)
        if operador in ("≥", "<"):
            return desde if operador == "≥" else desde.negada()
        if operador in (">", "≤"):
            return pasados if operador == ">" else pasados.negada()
        igual = Respuesta(y(desde.cierto, pasados.falso), o(desde.falso, pasados.cierto))
        return igual if operador == "=" else igual.negada()

    def _propiedad(self, ident, propiedad, quien, operador, valor):
        """Lo último que se dijo, contando esta escena."""
        _, tipo, _, _ = self.historia.propiedades[propiedad]
        dichos = [
            (hecho.escena, dicho, hecho)
            for cual, de_quien, dicho, _, _, hecho in self.historia.valores
            if cual == propiedad and self.nucleo.es(de_quien, quien)
        ]
        cumple = lambda dicho: COMPARA[operador](float(dicho) if tipo == "Número" else dicho, valor)
        va_antes = lambda escena: self._hasta(escena, ident)
        cierto = self._ultimo(dichos, va_antes, cumple)
        return Respuesta(cierto, self._ultimo(dichos, va_antes, lambda dicho: not cumple(dicho)))

    # Qué fue lo último

    def _antes(self, escena, ident):
        """Lo que va en la ficha (sin escena) vale desde el principio."""
        return escena is None or self.reloj.antes(escena, ident)

    def _hasta(self, escena, ident):
        return escena == ident or self._antes(escena, ident)

    def _ultimo(self, dichos, cuenta, sirve):
        """Si lo último que se dijo, de lo que `cuenta`, es algo que `sirve`. `dichos`: [(escena, qué, hecho)]."""
        formas = []
        for i, (escena, que, hecho) in enumerate(dichos):
            if not sirve(que):
                continue
            despues = [
                o(no(cuenta(otra)), not (j > i) if otra == escena else self._antes(otra, escena) if escena else False)
                for j, (otra, lo_otro, _) in enumerate(dichos)
                if not sirve(lo_otro)
            ]
            formas.append(y(self.reloj.pasa(hecho), cuenta(escena), *despues))
        return o(*formas)

    def _recordar(self, clave, calcular):
        if clave not in self._recordado:
            self._recordado[clave] = calcular()
        return self._recordado[clave]


def _de_mano_en_mano(historia, objeto):
    """[(escena, quién lo tiene desde ahí o None, hecho)], empezando por su ficha."""
    manos = []
    if de := historia.objetos.get(objeto):
        manos.append((None, de[1] if de[0] == "persona" else None, historia.fichas.get(("objeto", objeto))))
    for verbo, args, _, hecho in historia.sucesos:
        if verbo == "muestra" or verbo not in DE_OBJETO or args[DE_OBJETO[verbo]] != objeto:
            continue
        quien = {"coge": args[0], "usa": args[0], "da": args[-1]}.get(verbo)
        manos.append((hecho.escena, quien, hecho))
    return manos


def lo_escrito(historia):
    """(suceso, [argumentos], hecho) de todo lo que pasa y por lo que puede preguntar una ley."""
    for verbo, args, _, hecho in historia.sucesos:
        yield verbo, _nombres_de(verbo, args), hecho
    for escena in historia.escenas.values():
        for verbo, personaje, secreto, _, hecho in escena.saberes:
            if verbo in ("descubre", "revela"):
                yield verbo, (personaje, secreto), hecho


def _lo_que_pasa(nucleo):
    """escena -> {(suceso, argumentos…): hecho}, una vez cada cosa."""
    pasa = {escena: {} for escena in nucleo.historia.escenas}
    for verbo, args, hecho in lo_escrito(nucleo.historia):
        pasa[hecho.escena].setdefault((verbo, *args), hecho)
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

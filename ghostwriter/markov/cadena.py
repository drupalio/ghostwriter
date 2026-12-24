"""Una cadena de Markov de orden variable.

Guarda cuántas veces siguió cada estado a cada contexto. Para predecir mezcla todos los órdenes: cuanto más se ha visto
un contexto largo, más pesa; lo que no se ha visto se reparte con lo que dice el contexto más corto (suavizado de
Witten-Bell con retroceso). Debajo del orden más corto puede haber otra cadena: la del personaje se apoya en la de la
obra, y esta en la del corpus.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from contextlib import contextmanager

INICIO = "<s>"
FIN = "</s>"
FRECUENTES = 150  # candidatos que entran solo por ser frecuentes


class Cadena:
    def __init__(self, orden, nombre="", base=None):
        """`orden`: cuántos estados abarca, contando el que se predice (3 = trigramas)."""
        self.orden, self.nombre, self.base = orden, nombre, base
        self.sigue = defaultdict(Counter)  # contexto (de 0 a orden-1 estados) -> qué lo sigue
        self._totales = {}

    # Aprender

    def aprender(self, secuencia):
        """Añade una secuencia entera."""
        for contexto, estado in pasos(secuencia, self.orden):
            self.contar(contexto, estado)

    def contar(self, contexto, estado, veces=1):
        """`contexto`: de orden-1 estados. Cuenta también para todos los contextos más cortos."""
        for k in range(self.orden):
            self.sigue[contexto[len(contexto) - k :]][estado] += veces
        self._totales.clear()

    def olvidar(self, secuencia):
        """Quita una secuencia. Devuelve lo que ha quitado, para `devolver`: solo lo que de verdad había contado."""
        quitado = []
        for contexto, estado in pasos(secuencia, self.orden):
            for k in range(self.orden):
                corto = contexto[len(contexto) - k :]
                if corto in self.sigue and self.sigue[corto][estado] > 0:
                    quitado.append((corto, estado))
                    self.sigue[corto][estado] -= 1
                    self._limpiar(corto, estado)
        self._totales.clear()
        return quitado

    def _limpiar(self, corto, estado):
        """Lo que ya no se ha visto nunca no cuenta como visto."""
        if not self.sigue[corto][estado]:
            del self.sigue[corto][estado]
            if not self.sigue[corto]:
                del self.sigue[corto]

    def devolver(self, quitado):
        for corto, estado in quitado:
            self.sigue[corto][estado] += 1
        self._totales.clear()

    @property
    def vistos(self):
        """Cuántos estados se han aprendido, contando repeticiones."""
        return self._total(())[0] if () in self.sigue else 0

    def vocabulario(self):
        suyo = set(self.sigue[()]) if () in self.sigue else set()
        return suyo | self.base.vocabulario() if self.base else suyo

    def _total(self, contexto):
        if contexto not in self._totales:
            suyos = self.sigue[contexto]
            self._totales[contexto] = (sum(suyos.values()), len(suyos))
        return self._totales[contexto]

    # Predecir

    def _escalera(self, contexto):
        """[(lo que siguió, veces, cuántos distintos, contexto, modelo)] de lo más general a lo más concreto: los
        contextos vistos en la cadena de debajo y, encima, los de esta."""
        escalones = self.base._escalera(contexto) if self.base else []
        contexto = _con_inicio(contexto, self.orden)
        for k in range(self.orden):
            corto = contexto[len(contexto) - k :]
            if corto not in self.sigue:
                break
            escalones.append((self.sigue[corto], *self._total(corto), corto, self.nombre))
        return escalones

    def probabilidad(self, contexto, estado):
        return _subir(self._escalera(contexto), estado, 1 / self._tamano())

    def _tamano(self):
        """Todo lo conocido, y uno más: lo que nunca se ha visto."""
        if "tamano" not in self._totales:
            self._totales["tamano"] = len(self.vocabulario()) + 1
        return self._totales["tamano"]

    def apoyo(self, contexto, estado):
        """Cuántos estados de los de antes tenía delante alguna vez que se vio este (0: nunca con esos)."""
        return max((len(corto) for siguen, _, _, corto, _ in self._escalera(contexto) if estado in siguen), default=0)

    def candidatos(self, contexto):
        """Lo que podría seguir: lo visto tras algún trozo del contexto y lo más frecuente."""
        suyos = set()
        for siguen, _, _, corto, _ in self._escalera(contexto):
            suyos |= siguen.keys() if corto else {estado for estado, _ in siguen.most_common(FRECUENTES)}
        return suyos

    def distribucion(self, contexto, cuantos=None):
        """[(estado, probabilidad)], de más a menos probable."""
        escalera, suelo = self._escalera(contexto), 1 / self._tamano()
        suyos = [(estado, _subir(escalera, estado, suelo)) for estado in self.candidatos(contexto)]
        return sorted(suyos, key=lambda uno: (-uno[1], uno[0]))[:cuantos]

    def factores(self, contexto, estado):
        """De dónde sale una probabilidad: [{model, order, context, seen, of, share}], de lo que más pesa a lo que
        menos. `share`: qué parte de la probabilidad pone cada contexto."""
        total, resto, partes = self.probabilidad(contexto, estado), 1.0, []
        for siguen, veces, distintos, corto, modelo in reversed(self._escalera(contexto)):
            if siguen[estado]:
                parte = resto * siguen[estado] / (veces + distintos) / total
                partes.append(_factor(modelo, corto, siguen[estado], veces, parte))
            resto *= distintos / (veces + distintos)
        sin_ver = resto / self._tamano() / total
        if sin_ver > 0.01:
            partes.append(_factor("sin datos", (), 0, 0, sin_ver))
        return sorted(partes, key=lambda parte: -parte["share"])

    def bits(self, secuencia):
        """Lo que sorprende cada estado de una secuencia: [(estado, bits)]. Cuantos más bits, menos se esperaba."""
        return [
            (estado, -math.log2(self.probabilidad(contexto, estado)))
            for contexto, estado in pasos(secuencia, self.orden)
        ]

    def sorpresa(self, secuencia):
        """La media de bits por estado."""
        todos = [bits for _, bits in self.bits(secuencia)]
        return sum(todos) / len(todos) if todos else 0.0


@contextmanager
def sin_haber_leido(cadena, secuencias):
    """La cadena (y aquellas en las que se apoya) como si no hubiera leído esas secuencias."""
    pisos = [cadena]
    while pisos[-1].base:
        pisos.append(pisos[-1].base)
    quitado = [(piso, piso.olvidar(secuencia)) for piso in pisos for secuencia in secuencias]
    try:
        yield cadena
    finally:
        for piso, suyo in quitado:
            piso.devolver(suyo)


def pasos(secuencia, orden):
    """(contexto, estado) de cada estado de la secuencia, con su principio y su final."""
    entera = [INICIO] * (orden - 1) + [*secuencia, FIN]
    for i in range(orden - 1, len(entera)):
        yield tuple(entera[i - orden + 1 : i]), entera[i]


def _subir(escalera, estado, p):
    """La probabilidad de abajo arriba: en cada escalón, lo no visto se reparte con lo que decía el de debajo."""
    for siguen, veces, distintos, _, _ in escalera:
        p = (siguen.get(estado, 0) + distintos * p) / (veces + distintos)
    return p


def _con_inicio(contexto, orden):
    contexto = tuple(contexto)
    return ((INICIO,) * (orden - 1) + contexto)[len(contexto) :] if orden > 1 else ()


def _factor(modelo, contexto, veces, de, parte):
    return {
        "model": modelo,
        "order": len(contexto) + 1,
        "context": " ".join(contexto),
        "seen": veces,
        "of": de,
        "share": round(min(parte, 1.0), 4),
    }

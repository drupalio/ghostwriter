"""El motor lógico: acepta reglas mientras puedan ser verdad todas a la vez (con Z3)."""

from __future__ import annotations

import threading

import z3

from ghostwriter.nucleo.modelo import Conflicto

ESPERA = 5000  # milisegundos que se le dan a Z3 para cada pregunta

# Z3 no admite varios hilos a la vez y es uno para todo el programa: quien pueda coincidir con otro, que lo use con este
# cerrojo. El mismo hilo puede volver a entrar.
TURNO = threading.RLock()

# Python suelta lo que ya no se usa desde el hilo que le toca, sin pedir turno. En este modo, Z3 deja esas bajas en cola.
z3.Z3_enable_concurrent_dec_ref(z3.main_ctx().ref())


class Motor:
    """Añade las reglas una a una, en orden de lectura. La que no cabe con las anteriores es una contradicción:
    se informa y se deja fuera."""

    def __init__(self, exenciones):
        """`exenciones(regla)`: las (escena, motivo) en las que el escritor ha dicho que la contradicción es adrede."""
        self.exenciones = exenciones
        self.solver = z3.Solver()
        self.solver.set("timeout", ESPERA)
        self.aceptadas = {}  # marca -> regla
        self.conflictos = []
        self.intencionales = []  # (conflicto, escena, motivo)
        self.sin_resolver = []  # reglas que Z3 no ha sabido decidir a tiempo
        self._modelo = None  # última cronología válida encontrada

    def suponer(self, *formulas):
        """Algo que se da por cierto sin que nadie lo haya escrito."""
        self.solver.add(*formulas)

    def probar(self, regla):
        marca = z3.Bool(f"r{self.solver.num_scopes()}_{len(self.solver.assertions())}")
        self.solver.add(z3.Implies(marca, regla.formula))
        exentas = self.exenciones(regla)
        resultado = self._cabe(regla, marca)
        if resultado == z3.unknown:
            self.sin_resolver.append(regla)
        elif resultado == z3.unsat:
            conflicto = self._explicar(regla, marca)
            if exentas:
                self.intencionales.append((conflicto, *exentas[0]))
            else:
                self.conflictos.append(conflicto)
        elif not exentas:
            self.aceptadas[marca] = regla

    def _cabe(self, regla, marca):
        if self._modelo is not None and z3.is_true(self._modelo.eval(regla.formula)):
            return z3.sat  # la cronología anterior ya cumple esta regla
        resultado = self.solver.check([*self.aceptadas, marca])
        if resultado == z3.sat:
            self._modelo = self.solver.model()
        return resultado

    def _explicar(self, regla, marca):
        """El conflicto, con las líneas justas que chocan."""
        dichos = {}
        if regla.en_detalle:
            formula, dichos = regla.en_detalle()
            detalle = z3.Bool(f"{marca}_en_detalle")
            self.solver.add(z3.Implies(detalle, formula))
            if self.solver.check([*self.aceptadas, *dichos, detalle]) == z3.unsat:
                marca = detalle
            else:  # no le ha dado tiempo: se explica con lo que ya se sabía
                self.solver.check([*self.aceptadas, marca])
        hechos = list(regla.hechos)
        for m in self._minimo(marca):
            if not m.eq(marca):
                hechos += [dichos[m]] if m in dichos else self.aceptadas[m].hechos
        por_linea = {hecho.linea: hecho for hecho in hechos}
        return Conflicto(regla, sorted(por_linea.values(), key=lambda hecho: hecho.linea))

    def _minimo(self, marca):
        """Reduce el conflicto hasta que no sobre ninguna regla."""
        chocan = list(self.solver.unsat_core())
        for m in list(chocan):
            resto = [x for x in chocan if not x.eq(m)]
            if not m.eq(marca) and self.solver.check(resto) == z3.unsat:
                chocan = resto
        return chocan

    def cronologia(self, ademas=()):
        """Una cronología que cumple todo lo aceptado y, si se puede, también `ademas`."""
        for formulas in (ademas, ()):
            self.solver.push()
            self.solver.add(*formulas)
            cabe = self.solver.check(list(self.aceptadas)) == z3.sat
            modelo = self.solver.model() if cabe else None
            self.solver.pop()
            if cabe:
                return modelo
        return self._modelo

    def lineas_aceptadas(self):
        return {hecho.linea for regla in self.aceptadas.values() for hecho in regla.hechos}

    # Preguntas sobre lo aceptado

    def posible(self, formula):
        """False solo si las reglas aceptadas lo descartan con seguridad."""
        self.solver.push()
        self.solver.add(formula)
        resultado = self.solver.check(list(self.aceptadas))
        self.solver.pop()
        return resultado != z3.unsat

    def extremos(self, variable):
        """[mínimo, máximo] que puede valer, o None si no se puede saber."""
        salida = []
        for sentido in ("minimize", "maximize"):
            optimizador = z3.Optimize()
            optimizador.set("timeout", ESPERA)
            optimizador.add(self.solver.assertions())
            optimizador.add(list(self.aceptadas))
            getattr(optimizador, sentido)(variable)
            if optimizador.check() != z3.sat:
                return None
            salida.append(optimizador.model().eval(variable, model_completion=True).as_long())
        return salida

"""Lo que las reglas del mundo dicen que tendría que pasar.

Un suceso se anota como (nombre, a quién le pasa); sin persona (None) vale para cualquiera.
"""

from __future__ import annotations


def casan(suceso, otros):
    """¿Está ya el mismo suceso, para la misma persona, entre los otros?"""
    nombre, quien = suceso
    return any(otro == nombre and (q == quien or q is None or quien is None) for otro, q in otros)


def dadas(causas, quien, hechos):
    """¿Han pasado todas las causas, a esa persona o en general?"""
    return all((causa, quien) in hechos or (causa, None) in hechos for causa in causas)


def impedido(nucleo, suceso, hechos):
    """La regla que impide el suceso con lo que ha pasado, o None."""
    nombre, quien = suceso
    return next(
        (
            regla
            for regla in nucleo.historia.reglas
            if regla[1] == "impide" and regla[2] == nombre and dadas(regla[0], quien, hechos)
        ),
        None,
    )


def _de_cada_causa(causas, quien):
    """Las dos formas en que puede haber pasado cada causa: a esa persona o en general."""
    return [(causa, a_quien) for causa in causas for a_quien in (quien, None)]


def consecuencias(nucleo, activo, espera):
    """Encadena las reglas hacia delante: qué debería y qué podría pasar."""
    pred = {
        suceso: {"seguro": seguro, "regla": regla, "linea": hecho.linea, "paso": 1}
        for suceso, (seguro, hecho, regla) in espera.items()
    }
    cambio = True
    while cambio:
        cambio = False
        for i, (causas, efecto, resultado, _, _) in enumerate(nucleo.historia.reglas):
            if efecto == "impide":
                continue
            todo = {**activo, **pred}
            for quien in {quien for nombre, quien in todo if nombre in causas}:
                suceso = (resultado, quien)
                usa = [causa for causa in _de_cada_causa(causas, quien) if causa in pred]
                if (
                    not usa
                    or casan(suceso, activo)
                    or not dadas(causas, quien, todo)
                    or impedido(nucleo, suceso, activo)
                ):
                    continue
                seguro = efecto == "causa" and _es_seguro(causas, quien, activo, pred)
                if suceso not in pred or seguro and not pred[suceso]["seguro"]:
                    previo = pred[usa[0]]
                    pred[suceso] = {
                        "seguro": seguro,
                        "regla": i,
                        "linea": previo["linea"],
                        "paso": previo["paso"] + 1,
                    }
                    cambio = True
    return [{"suceso": nombre, "quien": quien, **x} for (nombre, quien), x in pred.items()]


def _es_seguro(causas, quien, activo, pred):
    """Pasará con seguridad si cada causa ha pasado ya o pasará con seguridad."""
    return all(
        any(c in activo or c in pred and pred[c]["seguro"] for c in _de_cada_causa([causa], quien)) for causa in causas
    )


def seguir(nucleo):
    """Recorre la historia aplicando las reglas del mundo; deja en `nucleo.momentos` cómo está antes de cada escena
    y al final."""
    _comprobar_contrarias(nucleo)
    curso = _Curso(nucleo)
    nucleo.momentos = []
    for ident in nucleo.cronologia:
        nucleo.momentos.append(curso.momento())
        curso.vivir(ident)
    nucleo.momentos.append(curso.momento())
    curso.comprobar_final()


def _comprobar_contrarias(nucleo):
    reglas = nucleo.historia.reglas
    for causas, efecto, resultado, _, hecho in reglas:
        if efecto == "impide" and any(
            otra[1] == "causa" and otra[2] == resultado and set(causas) <= set(otra[0]) for otra in reglas
        ):
            que = nucleo.historia.posibles[resultado]
            nucleo.preguntar(f"Dos reglas se contradicen: lo mismo causa e impide «{que}»", hecho)


class _Curso:
    """Lo que ha pasado hasta ahora y lo que, por las reglas, falta por pasar."""

    def __init__(self, nucleo):
        self.nucleo, self.historia = nucleo, nucleo.historia
        self.activo = {}  # suceso -> hecho
        self.espera = {}  # suceso -> (seguro, hecho que lo provoca, número de regla)
        self.por_escena = {}
        for suceso in self.historia.sucesos:
            if suceso[0] in ("ocurre", "evita"):
                self.por_escena.setdefault(suceso[3].escena, []).append(suceso)

    def momento(self):
        return {
            "activos": [{"suceso": s, "quien": q, "escena": hecho.escena} for (s, q), hecho in self.activo.items()],
            "predicciones": consecuencias(self.nucleo, self.activo, self.espera),
        }

    def vivir(self, ident):
        pasa, evitado = self._lo_de(ident)
        self._olvidar(self.activo, evitado)
        self._olvidar(self.espera, evitado)
        antes = dict(self.activo)
        self.activo.update({suceso: hecho for suceso, (_, hecho) in pasa.items()})
        for suceso, (porque, hecho) in pasa.items():
            if not porque:
                self._comprobar(ident, suceso, hecho, {**antes, **{x: 1 for x in pasa if x != suceso}})
        self._olvidar(self.espera, pasa)
        self._esperar(pasa, evitado)

    def _lo_de(self, ident):
        """Lo que pasa en la escena (suceso -> (porqué, hecho)) y lo que se evita."""
        pasa, evitado = {}, set()
        for verbo, args, porque, hecho in self.por_escena.get(ident, []):
            suceso = (args[0], args[1] if len(args) > 1 else None)
            if verbo == "ocurre":
                pasa[suceso] = (porque, hecho)
            else:
                evitado.add(suceso)
        return pasa, evitado

    @staticmethod
    def _olvidar(tabla, sucesos):
        for suceso in [suceso for suceso in tabla if casan(suceso, sucesos)]:
            del tabla[suceso]

    def _comprobar(self, ident, suceso, hecho, lo_demas):
        """Lo que ocurre sin un «porque» no puede estar impedido ni salir de la nada."""
        freno = impedido(self.nucleo, suceso, lo_demas)
        if freno:
            causas = " y ".join(f"«{self.historia.posibles[causa]}»" for causa in freno[0])
            self.nucleo.preguntar(f"En la escena {ident} ocurre {self._decir(suceso)}, pero lo impide {causas}", hecho)
        elif not self._tiene_origen(suceso):
            self.nucleo.preguntar(
                f"En la escena {ident} ocurre {self._decir(suceso)}, pero no ha pasado nada de lo que lo provoca",
                hecho,
            )

    def _tiene_origen(self, suceso):
        """Si alguna regla dice de dónde sale, tiene que haberse dado una; si no hay reglas, puede pasar sin más."""
        nombre, quien = suceso
        origen = [
            causas for causas, efecto, otro, _, _ in self.historia.reglas if efecto != "impide" and otro == nombre
        ]
        personas = {quien} if quien else {q for _, q in self.activo}
        return not origen or any(dadas(causas, persona, self.activo) for causas in origen for persona in personas)

    def _esperar(self, pasa, evitado):
        """Lo que las reglas anuncian a partir de lo que acaba de pasar."""
        for i, (causas, efecto, resultado, _, _) in enumerate(self.historia.reglas):
            if efecto == "impide":
                continue
            for quien in {quien for nombre, quien in self.activo if nombre in causas}:
                nuevas = [pasa[causa][1] for causa in _de_cada_causa(causas, quien) if causa in pasa]
                suceso = (resultado, quien)
                if (
                    nuevas
                    and dadas(causas, quien, self.activo)
                    and not casan(suceso, pasa)
                    and not casan(suceso, evitado)
                    and not impedido(self.nucleo, suceso, self.activo)
                    and (efecto == "causa" or not self._ya_contado(suceso))
                ):
                    self.espera[suceso] = (efecto == "causa", nuevas[0], i)

    def _ya_contado(self, suceso):
        return casan(suceso, self.activo) or suceso in self.espera and self.espera[suceso][0]

    def _decir(self, suceso):
        nombre, quien = suceso
        return f"«{self.historia.posibles[nombre]}»" + (f" ({quien})" if quien else "")

    def comprobar_final(self):
        for suceso, (seguro, hecho, _) in self.espera.items():
            if seguro:
                self.nucleo.deber(
                    f"Por tus reglas, tras la escena {hecho.escena} debería pasar {self._decir(suceso)}, y no pasa",
                    hecho,
                )

"""Lo que sabe quien lee y lo que el libro le debe."""

from __future__ import annotations

from dataclasses import dataclass, field


def seguir(nucleo):
    """Hilos y secretos en el orden del libro, que es como los vive quien lee."""
    lectura = _Lectura(nucleo)
    lectura.comprobar_lo_que_necesita()
    lectura.comprobar_menciones()
    lectura.comprobar_secretos()
    lectura.comprobar_hilos()
    lectura.comprobar_presentaciones()
    nucleo.se_entera_en = lectura.donde_se_entera()
    for ident in lectura.puesto:
        nucleo.lector[ident] = lectura.al_empezar(ident)


@dataclass
class _Hilo:
    """Los hechos en los que se toca un hilo."""

    abre: list = field(default_factory=list)
    avanza: list = field(default_factory=list)
    cierra: list = field(default_factory=list)


class _Lectura:
    """El recorrido de quien lee: solo vive las escenas del libro, no los trasfondos."""

    def __init__(self, nucleo):
        self.nucleo, self.historia = nucleo, nucleo.historia
        self.escenas = nucleo.libro.escenas
        self.puesto = {ident: i for i, ident in enumerate(self.escenas)}
        self.hilos = {hilo: _Hilo() for hilo in self.historia.hilos}
        self.citados = [
            (verbo, personaje, secreto, hecho)
            for escena in self.escenas.values()
            for verbo, personaje, secreto, _, hecho in escena.saberes
        ]
        self.necesita = []  # (secreto, hecho)
        self.calla = set()  # (escena, secreto): «lector ignora»
        self.presenta = {}  # personaje -> hecho
        self.lo_sabe_en = {}  # secreto -> puesto de la escena en la que se entera
        self._leer_sucesos()
        self._leer_saberes()

    def _leer_sucesos(self):
        for verbo, args, _, hecho in self.historia.sucesos:
            if hecho.escena not in self.puesto:
                continue
            if verbo in ("abre", "avanza", "cierra"):
                getattr(self.hilos[args[0]], verbo).append(hecho)
            elif verbo == "presenta":
                self.presenta.setdefault(args[0], hecho)
            elif verbo == "lector" and args[0] == "sabe":
                self._se_entera(args[1], hecho)
            elif verbo == "lector" and args[0] == "ignora":
                self.calla.add((hecho.escena, args[1]))
            elif verbo == "lector" and args[0] == "necesita":
                self.necesita.append((args[1], hecho))

    def _leer_saberes(self):
        """Si un personaje lo cuenta o lo descubre, el lector se entera, salvo «lector ignora»."""
        for verbo, _, secreto, hecho in self.citados:
            if verbo != "menciona" and (hecho.escena, secreto) not in self.calla:
                self._se_entera(secreto, hecho)

    def _se_entera(self, secreto, hecho):
        cuando = self.puesto[hecho.escena]
        self.lo_sabe_en[secreto] = min(cuando, self.lo_sabe_en.get(secreto, cuando))

    # Preguntas sencillas

    def _cuando(self, hecho):
        return self.puesto[hecho.escena]

    def _se_entera_en(self, secreto):
        """El puesto de la escena en la que lo sabe; si nunca, uno más allá del final."""
        return self.lo_sabe_en.get(secreto, len(self.puesto))

    def _nombre(self, puesto):
        return list(self.puesto)[puesto]

    def _y_cuando_lo_sabra(self, secreto):
        if secreto in self.lo_sabe_en:
            return f"no lo sabe hasta la {self._nombre(self.lo_sabe_en[secreto])}"
        return "nadie se lo cuenta"

    def donde_se_entera(self):
        """{secreto: escena en la que quien lee se entera}"""
        return {secreto: self._nombre(puesto) for secreto, puesto in self.lo_sabe_en.items()}

    # Lo que se comprueba

    def comprobar_lo_que_necesita(self):
        for secreto, hecho in self.necesita:
            if self._se_entera_en(secreto) > self._cuando(hecho):
                self.nucleo.preguntar(
                    f"Para entender la escena {hecho.escena}, el lector necesita saber "
                    f"«{self.historia.secretos[secreto]}», y {self._y_cuando_lo_sabra(secreto)}",
                    hecho,
                )

    def comprobar_menciones(self):
        for verbo, personaje, secreto, hecho in self.citados:
            if verbo != "menciona" or secreto not in self.lo_sabe_en or (hecho.escena, secreto) in self.calla:
                continue
            if self._se_entera_en(secreto) > self._cuando(hecho):
                self.nucleo.preguntar(
                    f"{personaje} habla de «{self.historia.secretos[secreto]}» en la escena {hecho.escena}, "
                    f"pero el lector {self._y_cuando_lo_sabra(secreto)}",
                    hecho,
                )

    def comprobar_secretos(self):
        for secreto, texto in self.historia.secretos.items():
            queda_abierto = ("secreto", secreto) in self.historia.abiertos
            if self.puesto and secreto not in self.lo_sabe_en and not queda_abierto:
                self.nucleo.deber(f"El lector nunca se entera de «{texto}»", self.historia.fichas["secreto", secreto])

    def comprobar_hilos(self):
        for nombre, hilo in self.hilos.items():
            self._comprobar_planteamiento(nombre, hilo)
            if self.puesto and ("hilo", nombre) not in self.historia.abiertos:
                self._comprobar_cierre(nombre, hilo)

    def _comprobar_planteamiento(self, nombre, hilo):
        """No se retoma ni se resuelve lo que todavía no se ha planteado."""
        planteado = min((self._cuando(hecho) for hecho in hilo.abre), default=None)
        for hecho in hilo.avanza + hilo.cierra:
            if planteado is not None and self._cuando(hecho) >= planteado:
                continue
            hace = "resuelve" if hecho in hilo.cierra else "retoma"
            falta = (
                "que nadie ha planteado"
                if planteado is None
                else f"que no se plantea hasta la {self._nombre(planteado)}"
            )
            self.nucleo.preguntar(f"La escena {hecho.escena} {hace} «{self.historia.hilos[nombre]}», {falta}", hecho)

    def _comprobar_cierre(self, nombre, hilo):
        texto = self.historia.hilos[nombre]
        if not (hilo.abre or hilo.avanza or hilo.cierra):
            self.nucleo.deber(f"El hilo «{texto}» no aparece en ninguna escena", self.historia.fichas["hilo", nombre])
        elif hilo.abre and self._sigue_abierto(hilo, len(self.puesto)):
            ultimo = max(hilo.abre + hilo.avanza, key=self._cuando)
            self.nucleo.deber(
                f"El hilo «{texto}» sigue abierto; se toca por última vez en la escena {ultimo.escena}", ultimo
            )

    def _sigue_abierto(self, hilo, puesto):
        """¿Se ha planteado antes de ese punto del libro sin que se haya resuelto después?"""
        ultima = lambda hechos: max((self._cuando(h) for h in hechos if self._cuando(h) < puesto), default=-1)
        return ultima(hilo.abre) > ultima(hilo.cierra)

    def comprobar_presentaciones(self):
        if not self.presenta:  # solo si el autor lleva la cuenta de las presentaciones
            return
        for personaje in self.historia.personajes:
            sale = next((escena for escena in self.escenas.values() if personaje in escena.presentes), None)
            hecho = self.presenta.get(personaje)
            if not sale or hecho and self._cuando(hecho) <= self.puesto[sale.id]:
                continue
            cuando = f"no se le presenta hasta la {hecho.escena}" if hecho else "nadie le presenta"
            self.nucleo.preguntar(f"{personaje} aparece en la escena {sale.id}, pero {cuando}", sale.quienes[personaje])

    # Lo que tiene en la cabeza

    def al_empezar(self, ident):
        """Lo que sabe, lo que cree y lo que espera quien lee al empezar una escena."""
        puesto = self.puesto[ident]
        lector = {
            "sabe": [secreto for secreto in self.historia.secretos if self._se_entera_en(secreto) < puesto],
            "hilos": [nombre for nombre, hilo in self.hilos.items() if self._sigue_abierto(hilo, puesto)],
        }
        mismos = [(a, b) for a, b, hecho in self.historia.identidades if self._cuando(hecho) < puesto]
        if mismos:
            lector["mismos"] = mismos
        cree = self._lo_que_cree(puesto)
        if cree:
            lector["cree"] = cree
        return lector

    def _lo_que_cree(self, puesto):
        """secreto -> la última versión que ha oído, si aún no sabe la verdad."""
        oidas = [v for v in self.nucleo.versiones if self.puesto.get(v["escena"], puesto) < puesto]
        oidas.sort(key=lambda v: (self.puesto[v["escena"]], v["linea"]))
        return {v["secreto"]: v for v in oidas if self._se_entera_en(v["secreto"]) >= puesto}
